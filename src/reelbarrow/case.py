"""The case: everything about one unit of work, in one file named
`reelbarrow-<hash>.json` (*What a case holds*, step 7 of *The service*, in
the design).

It is the record every part reads or writes: the command line makes it
once a plan is made (`Case.made`), the case folder keeps it
(`reelbarrow.case_folder`), the executor carries its plan out and writes it
into the film's folder (`reelbarrow.executor`), and replay plans it again
(`reelbarrow.replay`). So it lives apart from all of them, and holds no
behaviour but its own: its name, its hash, and reading and writing itself.

It holds the plan's evidence whole, each fact once: the manifest, the
analysis, and every need the planner was given with its answer
(`answers`). So `evidence` plans its plan again, asking nothing, and the
executor asks every recorded need again before filing.

A case of an older schema is read through its upgrades, each to the next,
and keeps the hash its file is named by. Schema 1 kept its answers apart
from its needs (`_from_schema_1`); schema 2 held its measurements in its
analysis (`_from_schema_2`); schema 3 asked the library a path at a time
and measured a video's MD5 (`_from_schema_3`); schema 4 held a video's
subtitle tracks apart from its other properties (`_from_schema_4`). An answer an
upgrade can't carry is dropped. A measurement it carries is of an older
`measure_version`, or 0 where none was recorded, so no later run reuses
it.

Each upgrade reads and writes JSON alone, in the form its schema had,
never through today's models: they change, and what an old file says
doesn't.

`python -m reelbarrow.case` writes its schema, `docs/case.schema.json`.
"""

import base64
import hashlib
import json
from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    PrivateAttr,
    RootModel,
    ValidationInfo,
    create_model,
    field_serializer,
    model_validator,
)

from reelbarrow import provenance
from reelbarrow.analyse import Analysis, Folder, Measured
from reelbarrow.manifest import Manifest
from reelbarrow.model import Answer, NothingLeft, Plan, Unit
from reelbarrow.needs import (
    KINDS,
    Answers,
    AnyNeed,
    CarriedOut,
    Evidence,
    ServiceReply,
)
from reelbarrow.stages.measure import measure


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
    # Today's evidence couldn't be had to compare, a source unreadable, so
    # nothing was done; the next run plans it again.
    NOT_CHECKED = "not_checked"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Step(Model):
    step: str
    path: str | None = Field(
        description="What it acted on: an operation's `path`, or a rename's "
        "`source`, so a step lines up with its operation and the checks "
        "about that path; the case's file; the folder Plex scans. Null: "
        "about the plan as a whole, as the check of its evidence is."
    )
    outcome: Outcome
    detail: str


class Recorded(Model):
    """One need the planner was given, and the answer as its source gave
    it: TMDB's or TheDiscDB's reply trimmed, what the library said beside
    the path or film the need names, or the unit's filings, as the case
    folder holds them."""

    need: AnyNeed
    given: JsonValue

    @classmethod
    def of(cls, answer: Answer) -> "Recorded":
        return cls.model_validate({"need": answer.need, "given": answer.given})

    @property
    def answer(self) -> Answer:
        return self.need.answered(self.given)


def recorded(answers: Iterable[Answer]) -> list[Recorded]:
    """Answers as a case records them: in order by each need's kind, then
    its fields, so a case reads, and diffs, the same however it was
    planned."""
    return sorted(map(Recorded.of, answers), key=_order)


def _order(answer: Recorded) -> str:
    return json.dumps(
        RootModel[AnyNeed](answer.need).model_dump(mode="json"), sort_keys=True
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

    schema_: Literal[5] = Field(alias="schema", default=5)
    source: str
    id: str
    version: str = Field(
        description="The reelbarrow that planned it: a release, `0.10.1`, or "
        "code after one, the release with its commit, `0.10.1+gfee1b67`."
    )
    planned: AwareDatetime
    manifest: Manifest = Field(description="As it was when it was planned.")
    analysis: Analysis = Field(
        description="The unit's listing: every folder and file its paths "
        "hold, with each one's size and time. Its measurements are among "
        "the `answers`."
    )
    answers: list[Recorded] = Field(
        description="Every need the planner was given, and its answer, "
        "each once, ordered by the need: its evidence beside the manifest "
        "and the analysis, which the hash covers, and which the executor "
        "asks again before filing. A measurement's answer is "
        "`{measure_version, measured}`."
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

    # A case of an older schema: the name its file has, and the hash its
    # evidence has in today's form, which the name stands for. Changed
    # evidence (a copy with another manifest, say) has another hash, and
    # so its own name.
    _named: tuple[str, str] | None = PrivateAttr(default=None)

    @model_validator(mode="after")
    def _named_as(self, info: ValidationInfo) -> Self:
        """Given `named` in its context by an upgrade, keep that name."""
        named = (info.context or {}).get("named")
        if named is not None:
            self._named = (named, _hashed(self.hashed))
        return self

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
        needs = [recorded.need for recorded in self.answers]
        if len(set(needs)) != len(needs):
            raise ValueError("a need answered twice")
        asked_twice = self.sidecar_replies and (
            self.sidecar_replies.tmdb.keys() & self.tmdb_requests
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
    def tmdb_requests(self) -> frozenset[str]:
        """Each TMDB request the planner was given the reply to: the
        evidence's, which the sidecars' own replies never repeat."""
        return frozenset(
            recorded.need.recorded_as
            for recorded in self.answers
            if isinstance(recorded.need, ServiceReply)
            and recorded.need.service == "tmdb"
        )

    @property
    def evidence(self) -> Evidence:
        """What its plan was made from, whole: the manifest, the analysis,
        and every answer. Planning it asks nothing."""
        return Evidence(
            self.manifest,
            self.analysis,
            Answers(recorded.answer for recorded in self.answers),
        )

    @property
    def measured(self) -> Measured:
        """Its analysis with every measurement it recorded joined in, as
        the planner's stages read it (`stages.measure`). A case holds every
        measurement of its analysis, so it is never short of one."""
        measured = measure(self.analysis, self.evidence.answers).value
        if measured is None:
            raise ValueError(f"{self.source} {self.id}'s case lacks a measurement")
        return measured

    @property
    def unit(self) -> Unit:
        """The unit it is a case of."""
        return Unit(self.source, self.id)

    @property
    def left(self) -> NothingLeft | None:
        """Why its plan is nothing left, where it is (`Plan.nothing_left`):
        filed, where the case folder recorded a case carrying the manifest
        out, and gone where it recorded none. None for any other plan."""
        if not self.plan.nothing_left:
            return None
        asked = CarriedOut.of(self.unit)
        answers = self.evidence.answers
        return NothingLeft.FILED if answers[asked] else NothingLeft.GONE

    @property
    def hashed(self) -> dict:
        """What its hash covers, as JSON: everything the planner had, each
        fact once. That is the manifest, by its hash; the analysis, whose
        `source` and `id` are the unit's; and every answer. Never the plan,
        which follows from these, nor the outcome, `planned`, or
        `version`."""
        return {
            "manifest_sha256": self.manifest.sha256,
            "analysis": self.analysis.to_json(),
            "answers": [recorded.model_dump(mode="json") for recorded in self.answers],
        }

    @property
    def hash(self) -> str:
        """Its name's hash: the first 60 bits of the SHA-256 of `hashed`,
        as canonical JSON, in 12 characters of lowercase base32.
        Lowercase alone, since the share is SMB's, which takes two names
        differing only in case for one.

        Planning the same evidence again gives the same hash, a case carried
        out keeps the name it was planned under, and any case's name is
        computed again from its own contents. A case of an older schema
        keeps the hash it was written under, computed from its file as
        written."""
        hashed = _hashed(self.hashed)
        if self._named is not None and self._named[1] == hashed:
            return self._named[0]
        return hashed

    @classmethod
    def made(cls, plan: Plan, evidence: Evidence, planned: datetime) -> "Case":
        """A plan just made, as its case: `evidence` is what it was made
        from, every answer recorded once."""
        return cls(
            source=plan.source,
            id=plan.id,
            version=provenance.version(),
            planned=planned,
            manifest=evidence.manifest,
            analysis=evidence.analysis,
            answers=recorded(evidence.answers),
            plan=plan,
        )

    @classmethod
    def read(cls, data: bytes | str) -> "Case":
        """A case as written by any reelbarrow of this `schema`, or of an
        older one through its upgrades: fields this one doesn't know are
        ignored, so a newer writer's case loads. One of an unknown `schema`
        is refused, never guessed at."""
        document = json.loads(data)
        schema = document.get("schema") if isinstance(document, dict) else None
        if schema == 1:
            return _from_schema_4(
                *_from_schema_3(*_from_schema_2(*_from_schema_1(document)))
            )
        if schema == 2:
            return _from_schema_4(*_from_schema_3(*_from_schema_2(document)))
        if schema == 3:
            return _from_schema_4(*_from_schema_3(document))
        if schema == 4:
            return _from_schema_4(document)
        return cls.model_validate(document, extra="ignore")

    def to_bytes(self) -> bytes:
        return (
            self.model_dump_json(by_alias=True, indent=2, ensure_ascii=False) + "\n"
        ).encode()


def _hashed(document: dict) -> str:
    """The first 60 bits of `document`'s SHA-256, as canonical JSON, in
    12 characters of lowercase base32."""
    canonical = json.dumps(
        document, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    digest = hashlib.sha256(canonical.encode()).digest()
    # Base32 turns each 5 bytes into 8 characters, each of 5 bits, so the
    # first 10 bytes give 16, and the first 12 of those are the first 60
    # bits.
    characters = CASE_HASH_BITS // 5
    return base64.b32encode(digest[:10]).decode()[:characters].lower()


# The measuring version an upgraded case's measurements are recorded at:
# none that measures today, so none is ever reused from it.
UPGRADED_MEASURE_VERSION = 0


def _from_schema_1(document: dict) -> tuple[dict, str]:
    """A case of schema 1 as schema 2 holds it, and the name its file has.

    Schema 1 kept the services' replies by request (`replies`) and what
    the library answered in the plan's `basis`: every path it read or
    wrote, with its state, and the film's folders. Schema 2 holds each as
    the answer to its need, so each becomes one: a TMDB reply by its
    request, TheDiscDB's by its content hash, each library path the plan
    wrote as a `library_path`, and the film's folders as a
    `library_folders`. The job's own paths in the basis are its listing's,
    which the analysis holds already. The plan keeps its decision, its
    basis dropped.

    Its name is schema 1's: the hash of its analysis, replies, and basis,
    as written. The one schema 1 case still read is the filing of *Monte
    Carlo or Bust!* (job 34), from before the case folder kept filings."""
    # Refused as a case of no schema where it lacks what the upgrade reads,
    # rather than failing part way with a KeyError.
    _Schema1.model_validate(document)
    named = _hashed(
        {
            "analysis": document["analysis"],
            "replies": document["replies"],
            "basis": document["plan"]["basis"],
        }
    )
    basis = document["plan"]["basis"]
    replies = document["replies"]
    answers: list[dict] = []
    for request, reply in replies.get("tmdb", {}).items():
        kind, _, key = request.partition("/")
        need = (
            {"kind": "tmdb_find", "imdb_id": key}
            if kind == "find"
            else {"kind": "tmdb_movie", "tmdb_id": int(key)}
        )
        answers.append({"need": need, "given": reply})
    answers += [
        {"need": {"kind": "disc_labels", "content_hash": key}, "given": reply}
        for key, reply in replies.get("thediscdb", {}).items()
    ]
    for film in (basis.get("library") or {}).get("films", []):
        answers.append(
            {
                "need": {
                    "kind": "library_folders",
                    "name": film["name"],
                    "tmdb_id": film["tmdb_id"],
                },
                "given": {"folders": film["folders"]},
            }
        )
    analysed = _listed(document["analysis"])
    for state in basis["paths"]:
        if state["path"] in analysed:
            continue
        stated = {
            key: value
            for key, value in state.items()
            if key != "path" and value is not None
        }
        answers.append(
            {"need": {"kind": "library_path", "path": state["path"]}, "given": stated}
        )
    upgraded = {
        **document,
        "schema": 2,
        "answers": answers,
        "plan": {
            **{k: v for k, v in document["plan"].items() if k != "basis"},
            "schema": 2,
        },
    }
    del upgraded["replies"]
    return upgraded, named


class _Schema1Basis(BaseModel):
    model_config = ConfigDict(extra="allow")
    manifest_sha256: str
    paths: list[dict[str, JsonValue]]
    library: dict[str, JsonValue] | None = None


class _Schema1Plan(BaseModel):
    model_config = ConfigDict(extra="allow")
    basis: _Schema1Basis


class _Schema1(BaseModel):
    """What a schema 1 case must hold for its upgrade: the rest is read as
    schema 2 reads it, so a file missing any of these is refused as a case
    of no schema, never half read."""

    model_config = ConfigDict(extra="allow")
    analysis: dict[str, JsonValue]
    replies: dict[str, dict[str, JsonValue]]
    plan: _Schema1Plan


def _listed(analysis: dict) -> set[str]:
    """Every path a schema 1 or 2 analysis lists: its folders and files."""
    folders = [analysis.get("completed"), *analysis.get("raw", [])]
    return {
        entry["path"]
        for folder in folders
        if folder
        for entry in [folder, *folder.get("folders", []), *folder.get("files", [])]
    }


def _written_name(document: dict) -> str:
    """The name a case of schema 2, 3, or 4 was written under: the hash of its
    manifest's, its analysis, and its answers, as written."""
    return _hashed(
        {
            "manifest_sha256": Manifest.model_validate(document["manifest"]).sha256,
            "analysis": document["analysis"],
            "answers": document["answers"],
        }
    )


def _from_schema_2(document: dict, named: str | None = None) -> tuple[dict, str]:
    """A case of schema 2, whose analysis held its measurements, as schema
    3 holds it, and the name its file has: the analysis its listing alone,
    each measurement an answer to its need, recorded at
    `UPGRADED_MEASURE_VERSION`, so replay reads it as recorded and no run
    reuses it. `named` is a schema 1 case's, upgraded through this."""
    named = named or _written_name(document)
    analysis = document["analysis"]
    answers: list[dict] = []

    def answer(need: dict, measured: dict | None) -> None:
        given = {"measure_version": UPGRADED_MEASURE_VERSION, "measured": measured}
        answers.append({"need": need, "given": given})

    def listed(folder: dict, *, transcodes: bool) -> dict:
        for file in folder["files"]:
            if (video := file.get("video")) is None:
                continue
            key = {part: file[part] for part in ("path", "size", "mtime")}
            if "error" in video:
                # A video that couldn't be measured failed every one alike,
                # its streams' hashes, which schema 4 asks, among them.
                kinds = ["video_probe"]
                if transcodes:
                    kinds += ["subtitle_tracks", "stream_hashes"]
                for kind in kinds:
                    answer({"kind": kind, **key}, {"error": video["error"]})
                continue
            probed = {
                "duration": video["duration"],
                "video_duration": video.get("video_duration"),
                "chapters": video["chapters"],
            }
            answer({"kind": "video_probe", **key}, probed)
            if transcodes:
                tracks = video.get("subtitles")
                counted = None if tracks is None else {"subtitles": tracks}
                answer({"kind": "subtitle_tracks", **key}, counted)
        # As a listing: what was measured of a file is an answer.
        return {
            **folder,
            "files": [
                {k: v for k, v in file.items() if k != "video"}
                for file in folder["files"]
            ],
        }

    completed = analysis.get("completed")
    if completed is not None:
        completed = listed(completed, transcodes=True)
    raw = []
    for folder in analysis["raw"]:
        found = {
            k: v for k, v in listed(folder, transcodes=False).items() if k != "disc"
        }
        contents = Folder.model_validate(found).contents
        need = {
            "kind": "disc_structure",
            "path": found["path"],
            "contents": contents,
        }
        answer(need, folder.get("disc"))
        raw.append(found)
    upgraded = {
        **document,
        "schema": 3,
        "analysis": {**analysis, "schema": 2, "completed": completed, "raw": raw},
        "answers": [*document["answers"], *answers],
    }
    return upgraded, named


def _from_schema_3(document: dict, named: str | None = None) -> tuple[dict, str]:
    """A case of schema 3 as schema 4 holds it, and the name its file
    has; `named` is an older schema's, upgraded through this.

    Schema 3 asked the library a path at a time (`library_path`) and which
    folders held the film (`library_folders`), and measured a transcode's
    video MD5 (`video_md5`). Schema 4 asks what the library holds of the
    film (`library_entries`), and hashes each stream with SHA-256
    (`stream_hashes`). Each old answer becomes what it says of the new:

    - the library holding no folder of the film becomes its entries, none:
      every path it wrote was in that folder, so absent. Where it held one,
      the case recorded some of its paths and no listing, so its library
      answers are dropped, and replay reports it unanswerable;
    - a video MD5 is dropped: a SHA-256 can't be made from it. Replay of a
      case with a transcode reports it unanswerable for the streams'
      hashes, and the next run hashes each file.

    Every other answer, a filing among them, is kept as it was."""
    named = named or _written_name(document)
    answers = document["answers"]
    library = [a for a in answers if a["need"]["kind"] in _SCHEMA_3_LIBRARY]
    kept = [
        a for a in answers if a["need"]["kind"] not in _SCHEMA_3_LIBRARY | {"video_md5"}
    ]
    kept += _schema_3_library(library)
    return {**document, "schema": 4, "answers": kept}, named


_SCHEMA_3_LIBRARY = frozenset({"library_path", "library_folders"})


def _schema_3_library(answers: list[dict]) -> list[dict]:
    """A schema 3 case's library answers as `library_entries`: none of the
    film's folders, where the library held none and no path it wrote was
    there. Anything else can't be said as a listing, and is dropped."""
    folders = [a for a in answers if a["need"]["kind"] == "library_folders"]
    present = any(
        a["given"].get("present")
        for a in answers
        if a["need"]["kind"] == "library_path"
    )
    if len(folders) != 1 or folders[0]["given"]["folders"] or present:
        return []
    need = folders[0]["need"]
    return [
        {
            "need": {
                "kind": "library_entries",
                "name": need["name"],
                "tmdb_id": need["tmdb_id"],
            },
            "given": {"folders": []},
        }
    ]


# Schema 4's measurements of a video that schema 5 still has, by its names.
_SCHEMA_4_VIDEO = {"video_probe": "video_properties", "stream_hashes": "video_packets"}


def _from_schema_4(document: dict, named: str | None = None) -> Case:
    """A case of schema 4 as this schema holds it, keeping the name its
    file has; `named` is an older schema's, upgraded through this.

    Schema 4 measured a video three ways: its container (`video_probe`), its
    streams' hashes (`stream_hashes`), and its subtitle tracks, each with its
    events (`subtitle_tracks`). Schema 5 has two: what the video says of
    itself (`video_properties`), its subtitle tracks among it, and what its
    streams hold (`video_packets`), hashed and counted, a subtitle stream's
    events being its packets. A case with no streams' hashes has nowhere to
    keep the events, and couldn't be planned again without the hashes anyway.

    A plan's `identical` checks, each a copy the library holds the same,
    are `choose`'s, which says the same or better.

    What schema 5 measures besides, how a video is encoded and a DVD image's
    CRC64, wasn't measured, and is left out: a rule that reads one says it
    wasn't, and the next run measures it."""
    named = named or _written_name(document)

    def key(need: dict) -> tuple:
        return need["path"], need["size"], need["mtime"]

    counted = {
        key(a["need"]): a["given"]["measured"]
        for a in document["answers"]
        if a["need"]["kind"] == "subtitle_tracks"
    }

    def with_tracks(kind: str, measured: dict, tracks: dict) -> dict:
        """A video's properties, or its packets, with what `tracks` said of
        its subtitles; or why they couldn't be counted, as its packets'."""
        if "error" in measured:
            return measured
        if "error" in tracks:
            return tracks if kind == "stream_hashes" else measured
        if kind == "video_probe":
            listed = [
                {k: v for k, v in track.items() if k != "events"}
                for track in tracks["subtitles"]
            ]
            return {**measured, "subtitles": listed}
        events = iter([track["events"] for track in tracks["subtitles"]])
        return {
            "streams": [
                {**stream, "count": next(events, None)}
                if stream["kind"] == "subtitle"
                else stream
                for stream in measured["streams"]
            ]
        }

    answers = []
    for old in document["answers"]:
        need, given = old["need"], old["given"]
        kind = need["kind"]
        if kind == "subtitle_tracks":
            continue
        if kind in _SCHEMA_4_VIDEO:
            need = {**need, "kind": _SCHEMA_4_VIDEO[kind]}
            tracks = counted.get(key(need))
            if tracks is not None:
                measured = with_tracks(kind, given["measured"], tracks)
                given = {**given, "measured": measured}
        answers.append({"need": need, "given": given})
    every = sorted(map(Recorded.model_validate, answers), key=_order)
    upgraded = {
        **document,
        "schema": 5,
        "answers": [a.model_dump(mode="json") for a in every],
        "plan": {
            **document["plan"],
            "checks": [
                {**check, "rule": "choose"} if check["rule"] == "identical" else check
                for check in document["plan"]["checks"]
            ],
        },
    }
    return Case.model_validate(upgraded, extra="ignore", context={"named": named})


def case_name(hash: str) -> str:
    return f"reelbarrow-{hash}.json"


CASE_SCHEMA_FILE = Path(__file__).parents[2] / "docs" / "case.schema.json"


def _answers_schema() -> dict:
    """`Recorded` in the schema, each kind of need with the form its
    answer takes (`given_form`), one variant each, picked by the need's
    `kind`. Pydantic types `Recorded.given` as any JSON, since a case reads
    it through its need; this documents what that reading takes."""
    defs: dict = {}
    names = []
    for kind in KINDS:
        name = f"{kind.__name__}Answer"
        # One kind of need and its answer's form, for the schema alone: a
        # case reads answers as `Recorded`, each by its need (`Need.read`).
        variant = create_model(
            name,
            __config__=ConfigDict(extra="forbid"),
            need=(kind, ...),
            given=(kind.given_form, ...),
        )
        document = variant.model_json_schema(
            mode="validation", ref_template="#/$defs/{model}"
        )
        defs |= document.pop("$defs", {})
        defs[name] = {**document, "title": name}
        names.append(name)
    # Each variant's `need` fixes its `kind`, so exactly one matches: JSON
    # Schema's `discriminator` can't reach the `kind` inside `need`.
    defs["Recorded"] = {
        "description": Recorded.__doc__,
        "oneOf": [{"$ref": f"#/$defs/{name}"} for name in names],
    }
    return defs


def case_schema() -> dict:
    """The case's JSON Schema, as `docs/case.schema.json` holds it: what a
    writer may produce, strictly, each answer in the form its need reads.
    `python -m reelbarrow.case` writes it."""
    document = Case.model_json_schema(by_alias=True, mode="validation")
    document["$defs"] |= _answers_schema()
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://github.com/DArtagan/reelbarrow/blob/main/docs/case.schema.json",
        **document,
    }


if __name__ == "__main__":
    CASE_SCHEMA_FILE.write_text(json.dumps(case_schema(), indent=2) + "\n")
    print("docs/case.schema.json")
