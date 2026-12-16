"""The executor: an automatic plan carried out on the share, or refused.

`Writer` is the one place anything under the video root is changed, and the
one place dry run is checked (*Rules that protect the library*, in
`AGENTS.md`). While `dry_run` is true it refuses every change before touching
the share, and the executor reports each as refused; the deployment also
mounts the share read-only while dry run is on, so a bug here meets `EROFS`.
No other module writes under the video root, nor runs a tool that writes,
which `tests/test_write_guard.py` holds; the manifest exporter, which never
mounts the library, writes only in its own output directory.

Carrying out a plan is step 7 of *The service*, in the design:

1. The plan's basis is compared with the share. If anything differs, nothing
   is done, and the manifest is planned again. A unit already filed is never
   filed again: its film's folder is in the library, and its files have left
   `import/`. The library is asked again which of its folders hold the film,
   so one of the film's appearing since planning, under any name, is seen.
2. Every sidecar is rendered, so a provider that can't be reached stops the
   filing before anything has moved.
3. The operations, in the plan's order: the feature's edit, folders,
   renames, sidecars, then leftovers. If one fails, the rest aren't
   attempted, and nothing is undone automatically: the report says what was
   done and what wasn't, so a person can resolve it.
4. The case (`Case`), what the plan was made from with the same account,
   is written into the film's folder as `reelbarrow-<hash>.json`
   (`case_folder`), whether the filing finished or stopped, once that
   folder has been made. It is the library's own history of the
   filing, kept with the film and in the share's snapshots. A filing that
   stops before the folder is made has put nothing in the library, and its
   report alone says why. A process that dies part way writes none, and the
   next plan, finding the share part filed, goes to review. A plan that
   deletes empty folders and does nothing else, a failed job's, has nothing
   in the library to keep a case with. The report carries the case either
   way (`Report.case`), so the case folder keeps it where one is set
   (`reelbarrow.case_dir`).
5. Plex scans each film folder touched, since its own change detection can't
   be relied on over CIFS.
"""

import base64
import hashlib
import json
import os
import stat
import subprocess
import xml.etree.ElementTree as ET
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from enum import StrEnum
from importlib.metadata import version
from pathlib import Path, PurePosixPath
from typing import Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    model_validator,
)

from reelbarrow.analyse import Analysis
from reelbarrow.analysis.probe import Probe, probe
from reelbarrow.analysis.tools import AnalysisError
from reelbarrow.fanart import FanartError
from reelbarrow.library import ShareLibrary
from reelbarrow.manifest import Manifest, ShareRef
from reelbarrow.model import (
    Basis,
    DeleteFile,
    DeleteFolder,
    Edit,
    FilmFolders,
    Gate,
    MakeFolder,
    Operation,
    PathState,
    Plan,
    Rename,
    SubtitleFlags,
    TargetTags,
    Write,
)
from reelbarrow.needs import Evidence
from reelbarrow.plan import manifest_sha256
from reelbarrow.plex import Plex, PlexError
from reelbarrow.sidecars import Rendered, SidecarError, Sources, render
from reelbarrow.tmdb import TmdbError


class Refused(Exception):
    """Dry run is on: nothing on the share is changed."""


class WriterError(Exception):
    """The share isn't as the operation needs it, so it isn't attempted."""


# A tag's level when its target gives none (Matroska's specification).
DEFAULT_LEVEL = 50


class Writer:
    """Every change under the video root: make a folder, rename, write a new
    file, edit a Matroska file, delete a file, or remove an empty folder.

    Nothing is ever overwritten or copied. A folder is never removed with
    what it holds. An edit changes a file's metadata and never its
    streams."""

    def __init__(self, video_root: Path, *, dry_run: bool = True) -> None:
        self.video_root = video_root
        self.dry_run = dry_run

    def _refuse_in_dry_run(self) -> None:
        if self.dry_run:
            raise Refused("dry run")

    def _path(self, path: str) -> Path:
        """This process's path to an entry, its own name unresolved, so a
        link is acted on as itself; a link among its folders is refused."""
        share = PurePosixPath(ShareRef(path=path).path)
        root = self.video_root.resolve()
        parent = (root / share.parent).resolve()
        if parent != root / share.parent:
            raise WriterError(f"{path}: a folder above it is a link")
        return parent / share.name

    def make_folder(self, path: str) -> None:
        self._refuse_in_dry_run()
        try:
            os.mkdir(self._path(path))
        except FileExistsError as error:
            raise WriterError(f"{path} is already there") from error

    def rename(self, source: str, target: str) -> None:
        """Within the share's one filesystem, onto nothing."""
        self._refuse_in_dry_run()
        old, new = self._path(source), self._path(target)
        found = os.lstat(old)
        if not (stat.S_ISREG(found.st_mode) or stat.S_ISDIR(found.st_mode)):
            raise WriterError(f"{source} is neither a file nor a folder")
        # rename() replaces a file silently. The basis was compared moments
        # ago and one worker files, so checking here, just before, is enough.
        if os.path.lexists(new):
            raise WriterError(f"{target} is already there")
        if os.lstat(new.parent).st_dev != found.st_dev:
            raise WriterError(f"{source} and {target} are on different filesystems")
        os.rename(old, new)

    def write(self, path: str, content: bytes) -> None:
        """A new file; refused if anything is at its path."""
        self._refuse_in_dry_run()
        target = self._path(path)
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        try:
            fd = os.open(target, flags, 0o666)
        except FileExistsError as error:
            raise WriterError(f"{path} is already there") from error
        try:
            view = memoryview(content)
            while view:
                view = view[os.write(fd, view) :]
            os.fsync(fd)
        except BaseException:
            os.close(fd)
            os.unlink(target)
            raise
        os.close(fd)

    def delete_file(self, path: str) -> None:
        """Delete a regular file; a folder, a link, or anything else at the
        path is refused."""
        self._refuse_in_dry_run()
        target = self._path(path)
        if not stat.S_ISREG(os.lstat(target).st_mode):
            raise WriterError(f"{path} isn't a file")
        os.unlink(target)

    def delete_folder(self, path: str) -> None:
        """An empty folder; one holding anything is refused by the
        filesystem."""
        self._refuse_in_dry_run()
        folder = self._path(path)
        if not stat.S_ISDIR(os.lstat(folder).st_mode):
            raise WriterError(f"{path} isn't a folder")
        os.rmdir(folder)

    def edit(
        self,
        path: str,
        title: str,
        tags: Sequence[TargetTags],
        subtitles: Sequence[SubtitleFlags] = (),
    ) -> str:
        """Sets a Matroska file's segment title, global tags and subtitle
        tracks' forced flags in place, in one run of mkvpropedit; returns what
        it kept and checked.

        mkvpropedit rewrites only the file's metadata: on job 34's transcode,
        983 bytes at its head and 502 appended, every stream's hash unchanged.
        Killed part way, it can leave that metadata damaged, which a second
        run can't always mend, so the file is checked before it is edited and
        after: mkvinfo finds no fault; ffprobe reads back the title, every
        tag and each subtitle track's flag as set, and every other track's
        flags as they were; and the duration and chapters are as they were.

        mkvpropedit can't add to a file's global tags, only replace them all
        (`--tags global:`). So the file's own are read first, and the ones
        it is given are those plus `tags`. Where both have a tag of one name
        at one level, `tags`' is the one written (`merged_tags`)."""
        self._refuse_in_dry_run()
        file = self._path(path)
        if not stat.S_ISREG(os.lstat(file).st_mode):
            raise WriterError(f"{path} isn't a file")
        _sound(file, path, "")
        before = _probe(file, path)
        found = len(before.of_type("subtitle"))
        if any(track.track > found for track in subtitles):
            raise WriterError(f"{path} has {found} subtitle tracks")
        kept, document = merged_tags(
            _tool(["mkvextract", str(file), "tags", "-"]), tags
        )

        # mkvpropedit reads tags only from a file it can seek in, which a pipe
        # isn't; a file in memory is one, and is written nowhere.
        fd = os.memfd_create("tags.xml")
        try:
            view = memoryview(document)
            while view:
                view = view[os.write(fd, view) :]
            result = subprocess.run(
                [
                    "mkvpropedit",
                    str(file),
                    "--tags",
                    f"global:/proc/self/fd/{fd}",
                    "--edit",
                    "info",
                    "--set",
                    f"title={title}",
                    *(
                        argument
                        for track in subtitles
                        for argument in (
                            "--edit",
                            f"track:s{track.track}",
                            "--set",
                            f"flag-forced={int(track.forced)}",
                        )
                    ),
                ],
                pass_fds=(fd,),
                capture_output=True,
                check=False,
            )
        finally:
            os.close(fd)
        if result.returncode != 0:
            raise WriterError(
                f"{path}: mkvpropedit exited {result.returncode}: "
                + _said(result.stdout + result.stderr)
            )

        edited = "was edited, but "
        _sound(file, path, edited)
        after = _probe(file, path)
        wrong = [] if after.tags.get("title") == title else ["the segment title"]
        # ffprobe names a global tag by its target's type: `MOVIE/TITLE`.
        wrong += [
            f"{target.type}/{name}"
            for target in tags
            for name, value in target.simple.items()
            if after.tags.get(f"{target.type}/{name}") != value
        ]
        wrong += _flags_unlike(before, after, subtitles)
        if wrong:
            raise WriterError(
                f"{path} {edited}ffprobe doesn't read back {', '.join(wrong)}"
            )
        if after.duration != before.duration:
            raise WriterError(
                f"{path} {edited}its duration is {after.duration} s, "
                f"not {before.duration} s"
            )
        if _starts(after) != _starts(before):
            raise WriterError(f"{path} {edited}its chapters changed")
        return (
            (f"kept {', '.join(kept)}; " if kept else "")
            + f"read back, {before.duration} s and {len(before.chapters)} "
            + "chapters as before"
        )


def _flags_unlike(
    before: Probe, after: Probe, subtitles: Sequence[SubtitleFlags]
) -> list[str]:
    """Each track whose flags ffprobe doesn't read back as `subtitles` set
    them, or as they were."""
    setting = {track.track: track.forced for track in subtitles}
    if [s.index for s in before.streams] != [s.index for s in after.streams]:
        return ["its tracks"]
    wrong = []
    number = 0
    for was, now in zip(before.streams, after.streams, strict=True):
        forced = was.forced
        name = f"track {was.index}'s flags"
        if was.codec_type == "subtitle":
            number += 1
            forced = setting.get(number, was.forced)
            name = f"subtitle s{number}'s flags"
        if (now.default, now.forced) != (was.default, forced):
            wrong.append(name)
    return wrong


def merged_tags(existing: bytes, tags: Sequence[TargetTags]) -> tuple[list[str], bytes]:
    """The global tags to write, as mkvpropedit reads them, and the names kept
    from `existing`.

    `existing` is mkvextract's XML of the file's tags. The tags written are
    those of `existing`, less any name `tags` sets at the same level, then
    `tags` themselves.

    A tag aimed at a track, an edition, a chapter, or an attachment isn't
    global. `--tags global:` leaves such a tag alone, so it is left out here."""
    setting = {(t.level, name.upper()) for t in tags for name in t.simple}
    found = ET.fromstring(existing) if existing.strip() else ET.Element("Tags")
    merged = ET.Element("Tags")
    kept: list[str] = []
    for tag in found.findall("Tag"):
        targets = tag.find("Targets")
        if targets is not None and any(t.tag.endswith("UID") for t in targets):
            continue
        level = int(tag.findtext("Targets/TargetTypeValue") or DEFAULT_LEVEL)
        for simple in tag.findall("Simple"):
            name = simple.findtext("Name") or ""
            if (level, name.upper()) in setting:
                tag.remove(simple)
            else:
                kept.append(name)
        if tag.find("Simple") is not None:
            merged.append(tag)
    for target in tags:
        ours = ET.SubElement(merged, "Tag")
        targets = ET.SubElement(ours, "Targets")
        ET.SubElement(targets, "TargetTypeValue").text = str(target.level)
        ET.SubElement(targets, "TargetType").text = target.type
        for name, value in target.simple.items():
            simple = ET.SubElement(ours, "Simple")
            ET.SubElement(simple, "Name").text = name
            ET.SubElement(simple, "String").text = value
    return kept, ET.tostring(merged, encoding="utf-8", xml_declaration=True)


def _tool(command: list[str]) -> bytes:
    """One of MKVToolNix's readers: its output, or WriterError."""
    result = subprocess.run(command, capture_output=True, check=False)
    if result.returncode != 0:
        raise WriterError(
            f"{command[0]} exited {result.returncode}: "
            + _said(result.stdout + result.stderr)
        )
    # mkvextract's XML starts with a byte-order mark.
    return result.stdout.removeprefix(b"\xef\xbb\xbf")


def _sound(file: Path, path: str, edited: str) -> None:
    """mkvinfo exits 1 for a warning and 2 for an error: a fault in the
    file's structure that ffprobe passes over in silence."""
    result = subprocess.run(["mkvinfo", str(file)], capture_output=True, check=False)
    if result.returncode != 0:
        raise WriterError(
            f"{path} {edited}mkvinfo finds fault with it: "
            + _said(result.stdout + result.stderr)
        )


def _probe(file: Path, path: str) -> Probe:
    try:
        return probe(file)
    except AnalysisError as error:
        raise WriterError(f"{path}: {error}") from error


def _starts(probed: Probe) -> list[float]:
    return [chapter.start for chapter in probed.chapters]


def _said(output: bytes) -> str:
    """A tool's complaint: its warnings and errors, or its last line."""
    lines = output.decode(errors="replace").strip().splitlines()
    faults = [line for line in lines if line.startswith(("Warning:", "Error:"))]
    return " ".join(faults or lines[-1:]) or "nothing said"


class Outcome(StrEnum):
    DONE = "done"
    # Dry run: not attempted.
    REFUSED = "refused"
    FAILED = "failed"
    # A step before it failed.
    NOT_RUN = "not_run"
    # Nothing to do: an artwork neither provider has.
    SKIPPED = "skipped"


class Result(StrEnum):
    FILED = "filed"
    # Dry run: every change refused, the share as it was.
    DRY_RUN = "dry_run"
    # An operation failed part way; each step says whether it was done.
    INCOMPLETE = "incomplete"
    # Nothing done, and the manifest is to be planned again.
    BASIS_CHANGED = "basis_changed"
    # A sidecar couldn't be rendered, so nothing was done.
    NOT_RENDERED = "not_rendered"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Step(Model):
    step: str
    path: str | None = Field(
        description="What it acted on: an operation's `path`, or a rename's "
        "`source`, so a step lines up with its operation and the checks "
        "about that path; the case's file; the folder Plex scans. Null: "
        "about the plan as a whole, as the basis is."
    )
    outcome: Outcome
    detail: str


class Report(Model):
    source: str
    id: str
    result: Result
    steps: list[Step]
    case: "Case | None" = Field(
        default=None,
        exclude=True,
        description="The case with what carrying the plan out did, where an "
        "operation was attempted and so the share may have changed: what the "
        "case folder keeps. None: nothing was attempted, as in dry run.",
    )

    def to_json(self) -> dict:
        return self.model_dump(mode="json")

    @property
    def succeeded(self) -> bool:
        return self.result in (Result.FILED, Result.DRY_RUN) and not any(
            step.outcome is Outcome.FAILED for step in self.steps
        )


class Replies(Model):
    """The replies the planner was given, trimmed, by service and then by
    request, as the unit's clients recorded them by the time the plan was
    made: its evidence, and nothing else. A need answered later is one more
    entry of this kind."""

    tmdb: dict[str, dict] = Field(default_factory=dict)
    thediscdb: dict[str, dict] = Field(
        default_factory=dict,
        description="TheDiscDB's reply for the disc, by content hash. Empty: "
        "not asked, the disc having no content hash.",
    )


class SidecarReplies(Model):
    """What the sidecars asked while the plan was carried out, beyond the
    plan's evidence, trimmed and by request: part of carrying it out, so
    never hashed."""

    tmdb: dict[str, dict] = Field(
        default_factory=dict,
        description="TMDB's replies the planner wasn't given: a film's "
        "credits and images.",
    )
    fanart: dict[str, dict] = Field(default_factory=dict)


# The bits of a case's SHA-256 its name keeps: 12 characters of base32,
# 5 bits each. Two of 100,000 cases share a name about 1 in 230 million
# times, so a name can be compared across a whole corpus, not only within
# one job's cases.
CASE_HASH_BITS = 60


class Case(Model):
    """Everything about one unit of work, in one file named
    `reelbarrow-<hash>.json`: what the planner was given, the plan it made,
    and, once the plan is carried out, what that did."""

    # Why it holds what it does, where it is written, and how it is named are
    # the design's (*What a case holds*, step 7 of *The service*): the
    # docstring above is the schema's description, for a reader of the file.

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        populate_by_name=True,
        title="reelbarrow case",
    )

    schema_: Literal[1] = Field(alias="schema", default=1)
    source: str
    id: str
    version: str = Field(description="reelbarrow's, that planned it.")
    planned: AwareDatetime
    manifest: Manifest = Field(description="As it was when it was planned.")
    analysis: Analysis = Field(description="`reelbarrow analyse`'s document.")
    replies: Replies = Field(
        description="TMDB's and TheDiscDB's, trimmed, as the planner was "
        "given them: its evidence, which the hash covers."
    )
    plan: Plan
    # What carrying the plan out did: the outcome, never hashed. Left out:
    # not carried out.
    result: Literal[Result.FILED, Result.INCOMPLETE] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    started: AwareDatetime | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    finished: AwareDatetime | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    steps: list[Step] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
        description="Each operation, in the plan's order. Left out, with "
        "the rest of the outcome: the plan wasn't carried out.",
    )
    sidecar_replies: SidecarReplies | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
        description="What the sidecars asked while the plan was carried out. "
        "Left out: not carried out. A fixture keeps them without the rest of "
        "the outcome, so a test can carry its plan out.",
    )

    @model_validator(mode="after")
    def _carried_out_whole(self) -> Self:
        outcome = (self.result, self.started, self.finished, self.steps)
        if any(part is None for part in outcome) and any(
            part is not None for part in outcome
        ):
            raise ValueError("result, started, finished, and steps go together")
        # A fixture keeps what the sidecars asked, so its plan can be carried
        # out in a test, without the rest of an outcome; a case carried out
        # always has them.
        if self.result is not None and self.sidecar_replies is None:
            raise ValueError("a case carried out keeps its sidecar_replies")
        asked_twice = self.sidecar_replies and (
            self.sidecar_replies.tmdb.keys() & self.replies.tmdb.keys()
        )
        if asked_twice:
            raise ValueError(f"{sorted(asked_twice)} are the plan's evidence")
        for given in (self.manifest, self.analysis, self.plan):
            if (given.source, given.id) != (self.source, self.id):
                raise ValueError(f"{given.id}'s {type(given).__name__}")
        return self

    @field_serializer("manifest")
    def _manifest(self, manifest: Manifest) -> dict:
        # Its own form, which leaves out what was never recorded.
        return manifest.to_json()

    @property
    def evidence(self) -> Evidence:
        """What the planner starts from: the manifest and the analysis, no
        need answered yet. Its recorded answers are `answerers.Recording`'s,
        so planning this with them makes the case's plan again."""
        return Evidence(self.manifest, self.analysis)

    @property
    def hashed(self) -> dict:
        """What its hash covers, as JSON: every answer the planner had, each
        counted once. That is the analysis, the replies it was given, and
        the plan's basis, which holds the rest (the manifest's own hash, the
        library's answer, and every path's state). The manifest is the
        basis's `manifest_sha256`, and the unit's `source` and `id` are the
        analysis's. Never the outcome, `planned`, or `version`."""
        return {
            "analysis": self.analysis.to_json(),
            "replies": self.replies.model_dump(mode="json"),
            "basis": self.plan.basis.model_dump(mode="json"),
        }

    @property
    def hash(self) -> str:
        """Its name's hash: the first 60 bits of the SHA-256 of `hashed`,
        as canonical JSON, in 12 characters of lowercase base32.
        Lowercase alone, since the share is SMB's, which takes two names
        differing only in case for one.

        Planning the same evidence again gives the same hash, a case carried
        out keeps the name it was planned under, and any case's name is
        computed again from its own contents."""
        canonical = json.dumps(
            self.hashed,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        digest = hashlib.sha256(canonical.encode()).digest()
        # Base32 turns each 5 bytes into 8 characters, each of 5 bits, so
        # the first 10 bytes give 16, and the first 12 of those are the
        # first 60 bits.
        characters = CASE_HASH_BITS // 5
        return base64.b32encode(digest[:10]).decode()[:characters].lower()

    @classmethod
    def made(cls, plan: Plan, evidence: Evidence, planned: datetime) -> "Case":
        """A plan just made, as its case: `evidence` is what it was made
        from. The services' replies among its answers are the case's
        `replies`, and the library's are in the plan's basis already."""
        answers = evidence.answers
        return cls(
            source=plan.source,
            id=plan.id,
            version=version("reelbarrow"),
            planned=planned,
            manifest=evidence.manifest,
            analysis=evidence.analysis,
            replies=Replies(
                tmdb=dict(sorted(answers.replies("tmdb").items())),
                thediscdb=dict(sorted(answers.replies("thediscdb").items())),
            ),
            plan=plan,
        )

    @classmethod
    def read(cls, data: bytes | str) -> "Case":
        """A case as written by any reelbarrow of its `schema`: fields this
        one doesn't know are ignored, so a newer writer's case loads."""
        return cls.model_validate_json(data, extra="ignore")

    def to_bytes(self) -> bytes:
        return (
            self.model_dump_json(by_alias=True, indent=2, ensure_ascii=False) + "\n"
        ).encode()


# A report carries the case it carried out, which is defined after it.
Report.model_rebuild()


def case_name(hash: str) -> str:
    return f"reelbarrow-{hash}.json"


CASE_SCHEMA_FILE = Path(__file__).parents[2] / "docs" / "case.schema.json"


def case_schema() -> dict:
    """The case's JSON Schema, as `docs/case.schema.json` holds it: what a
    writer may produce, strictly. `python -m reelbarrow.executor` writes it."""
    document = Case.model_json_schema(by_alias=True, mode="validation")
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://github.com/DArtagan/reelbarrow/blob/main/docs/case.schema.json",
        **document,
    }


def differences(
    basis: Basis,
    manifest: Manifest,
    stat_path: Callable[[str], PathState],
    film_folders: Callable[[str, int], FilmFolders],
) -> list[str]:
    """What of a plan's basis the share, the library, and the manifest no
    longer match."""
    found = []
    if manifest_sha256(manifest) != basis.manifest_sha256:
        found.append("the manifest")
    answers = basis.library.films if basis.library is not None else []
    found += [
        f"the library's folders for {answered.name}"
        for answered in answers
        if film_folders(answered.name, answered.tmdb_id) != answered
    ]
    for planned in basis.paths:
        now = stat_path(planned.path)
        if now.present != planned.present:
            found.append(f"{planned.path} {'appeared' if now.present else 'went'}")
        elif planned.present and (
            (planned.size is not None and now.size != planned.size)
            or (planned.mtime is not None and now.mtime != planned.mtime)
        ):
            found.append(f"{planned.path} changed")
    return found


def _path(op: Operation) -> str:
    return op.source if isinstance(op, Rename) else op.path


def touched_folders(plan: Plan, libraries: Sequence[str]) -> list[str]:
    """Each folder directly in a library that an operation writes into: the
    film folders Plex scans once the plan is carried out."""
    folders: dict[str, None] = {}
    for op in plan.operations:
        if isinstance(op, DeleteFile | DeleteFolder):
            continue
        path = op.target if isinstance(op, Rename) else op.path
        for library in libraries:
            if path.startswith(f"{library}/"):
                name = path[len(library) + 1 :].split("/")[0]
                folders[f"{library}/{name}"] = None
    return list(folders)


def case_folder(plan: Plan, libraries: Sequence[str]) -> str | None:
    """Where a plan's case is kept: the one film folder its operations write
    into, so every filing into the library keeps one, with or without a
    disc, and a fold that replaces a disc's folder keeps the case of the
    filing before it. None: the plan writes into no library folder, as a
    failed job's deletions don't. A plan that writes into two is refused
    until a situation needs it (situation 6, two films on a disc)."""
    folders = touched_folders(plan, libraries)
    if len(folders) > 1:
        raise ValueError(
            f"{plan.id}'s plan writes into {len(folders)} film folders: "
            + ", ".join(folders)
        )
    return folders[0] if folders else None


class Executor:
    def __init__(
        self,
        writer: Writer,
        libraries: Sequence[str],
        plex: Plex | None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.writer = writer
        self.libraries = list(libraries)
        self.plex = plex
        self.clock = clock

    def carry_out(self, planned: Case, sources: Sources) -> Report:
        """Carry out a plan made, given as its case (`Case.made`).
        `sources` are the unit's own: what they recorded while it was planned
        and filed goes into the case written."""
        plan, manifest = planned.plan, planned.manifest
        if planned.result is not None:
            raise ValueError(f"{plan.source} {plan.id} was carried out already")
        if plan.gate is not Gate.AUTOMATIC:
            raise ValueError(f"{plan.source} {plan.id} is for {plan.gate}")
        folder = case_folder(plan, self.libraries)
        if folder is None and not all(
            isinstance(op, DeleteFolder) for op in plan.operations
        ):
            raise ValueError(f"{plan.id}'s plan has no place for its case")
        hash = planned.hash

        steps: list[Step] = []

        def report(result: Result, case: Case | None = None) -> Report:
            return Report(
                source=plan.source, id=plan.id, result=result, steps=steps, case=case
            )

        def step(name: str, outcome: Outcome, detail: str) -> Step:
            return Step(step=name, path=None, outcome=outcome, detail=detail)

        # The planner's own measure of a path, and its own question of the
        # library, so the two compare exactly. A plan asks of the film
        # library, the first of the libraries.
        library = ShareLibrary(self.writer.video_root, self.libraries[0])
        changed = differences(plan.basis, manifest, library.stat, library.film_folders)
        if changed:
            detail = f"changed since planned: {', '.join(changed)}"
            steps.append(step("basis", Outcome.FAILED, detail))
            return report(Result.BASIS_CHANGED)
        detail = f"the manifest and {len(plan.basis.paths)} paths as planned"
        steps.append(step("basis", Outcome.DONE, detail))

        rendered: dict[int, Rendered] = {}
        try:
            for index, op in enumerate(plan.operations):
                if isinstance(op, Write):
                    rendered[index] = render(op, sources)
        except (SidecarError, TmdbError, FanartError) as error:
            steps.append(step("sidecars", Outcome.FAILED, str(error)))
            return report(Result.NOT_RENDERED)

        def done(op: Operation, outcome: Outcome, detail: str = "") -> Step:
            return Step(
                step=op.op,
                path=_path(op),
                outcome=outcome,
                detail=f"{op.reason}: {detail}" if detail else op.reason,
            )

        started = self.clock()
        failed = False
        operations: list[Step] = []
        for index, op in enumerate(plan.operations):
            outcome, detail = self._apply(op, rendered.get(index))
            operations.append(done(op, outcome, detail))
            if outcome is Outcome.FAILED:
                failed = True
                break
        # An operation stopped before is in the case too, as not run.
        operations += [
            done(op, Outcome.NOT_RUN) for op in plan.operations[len(operations) :]
        ]
        steps += operations

        # Kept where anything was attempted, which may have changed the
        # share: in dry run every change is refused, and nothing is.
        attempted = any(s.outcome in (Outcome.DONE, Outcome.FAILED) for s in operations)
        case = (
            planned.model_copy(
                update={
                    # What the sidecars asked beyond the plan's evidence.
                    "sidecar_replies": SidecarReplies(
                        tmdb={
                            request: reply
                            for request, reply in sorted(sources.tmdb.recorded.items())
                            if request not in planned.replies.tmdb
                        },
                        fanart=dict(sorted(sources.fanart.recorded.items())),
                    ),
                    "result": Result.INCOMPLETE if failed else Result.FILED,
                    "started": started,
                    "finished": self.clock(),
                    "steps": operations,
                }
            )
            if attempted
            else None
        )

        # Folders deleted, and nothing filed: no case in the library, and
        # nothing to scan.
        if folder is None:
            if failed:
                return report(Result.INCOMPLETE, case)
            return report(Result.DRY_RUN if self.writer.dry_run else Result.FILED, case)

        # Stopped before the film's folder was made: nothing is in the
        # library, so there is no history of a filing to keep there.
        path = f"{folder}/{case_name(hash)}"
        unmade = [
            step.outcome is not Outcome.DONE
            for op, step in zip(plan.operations, operations, strict=True)
            if isinstance(op, MakeFolder) and op.path == folder
        ]
        if failed and any(unmade):
            steps.append(
                Step(
                    step="case",
                    path=path,
                    outcome=Outcome.NOT_RUN,
                    detail="the case: nothing was filed",
                )
            )
            return report(Result.INCOMPLETE, case)

        if case is None:
            # Dry run: the case it would write, so the step reports it
            # refused, as every change is.
            steps.append(
                Step(step="case", path=path, outcome=Outcome.REFUSED, detail="the case")
            )
        else:
            steps.append(self._case(path, case))
        if failed:
            return report(Result.INCOMPLETE, case)

        steps += [
            self._scan(touched) for touched in touched_folders(plan, self.libraries)
        ]
        return report(Result.DRY_RUN if self.writer.dry_run else Result.FILED, case)

    def _case(self, path: str, case: Case) -> Step:
        def step(outcome: Outcome, detail: str) -> Step:
            return Step(step="case", path=path, outcome=outcome, detail=detail)

        try:
            # Validated whole, as a reader would, before it is written.
            content = Case.model_validate(case.model_dump(by_alias=True)).to_bytes()
            self.writer.write(path, content)
        except Refused:
            return step(Outcome.REFUSED, "the case")
        except (WriterError, OSError, ValueError) as error:
            return step(Outcome.FAILED, f"the case: {error}")
        return step(Outcome.DONE, f"the case, as {case.result}")

    def _apply(self, op: Operation, rendered: Rendered | None) -> tuple[Outcome, str]:
        detail = rendered.detail if rendered is not None else ""
        try:
            match op:
                case Edit():
                    return Outcome.DONE, self.writer.edit(
                        op.path, op.title, op.tags, op.subtitles
                    )
                case MakeFolder():
                    self.writer.make_folder(op.path)
                case Rename():
                    self.writer.rename(op.source, op.target)
                case Write():
                    assert rendered is not None
                    if rendered.content is None:
                        return Outcome.SKIPPED, detail
                    self.writer.write(op.path, rendered.content)
                case DeleteFile():
                    self.writer.delete_file(op.path)
                case DeleteFolder():
                    self.writer.delete_folder(op.path)
        except Refused:
            return Outcome.REFUSED, detail
        except (WriterError, OSError, ValueError) as error:
            return Outcome.FAILED, str(error)
        return Outcome.DONE, detail

    def _scan(self, folder: str) -> Step:
        def step(outcome: Outcome, detail: str) -> Step:
            return Step(step="plex_scan", path=folder, outcome=outcome, detail=detail)

        if self.writer.dry_run:
            return step(Outcome.REFUSED, "dry run")
        if self.plex is None:
            return step(Outcome.FAILED, "Plex isn't configured")
        try:
            return step(Outcome.DONE, self.plex.scan(folder))
        except PlexError as error:
            return step(Outcome.FAILED, str(error))


def render_report(report: Report) -> str:
    """A report as a person reads it."""
    lines = [f"{report.source} {report.id}: {report.result}"]
    for step in report.steps:
        lines.append(f"  {step.outcome:<8} {step.step:<13} {step.path or ''}".rstrip())
        lines.append(f"  {'':<8} {'':<13} {step.detail}")
    return "\n".join(lines)


if __name__ == "__main__":
    CASE_SCHEMA_FILE.write_text(json.dumps(case_schema(), indent=2) + "\n")
    print("docs/case.schema.json")
