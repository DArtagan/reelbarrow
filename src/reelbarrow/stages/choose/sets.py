"""A re-rip of a disc the library holds, the job's raw copy the whole disc, a
Blu-ray's backup or a DVD's image: the job's set of copies weighed against
the library's (*A set replaced for a better one*, in the design's
*Confidence*). The library's raw copy is of the same form, or a DVD's MKVs.

One of three outcomes:

- **the library's set is as good or better**, copy for copy: the job's is
  deleted, and the library doesn't change (`NothingToAdd`);
- **the job's is**, copy for copy, whatever it adds: each of the library's
  copies is deleted as the job's moves into its place (`Replaces`);
- **anything else**: review, a `choose` check saying what stood in the way.
  That is each side having something better, or two copies not told apart,
  or the library holding something this can't place: a video the job has
  no counterpart of, or a file no filing writes.

How the two raw copies compare, and what the filed one loses, is the filed
one's to say, a kind for each form it is in (`filed_raw`).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow import disc_record
from reelbarrow.analyse import (
    PAIRING_TOLERANCE,
    BlurayDisc,
    DvdDisc,
    File,
    Properties,
    Unmeasured,
    Video,
)
from reelbarrow.manifest import Manifest, RawForm
from reelbarrow.model import (
    BlurayPlaylist,
    DeleteFile,
    DeleteFolder,
    DvdTitle,
    Edit,
    MakeFolder,
    Operation,
    Rename,
    Rule,
    Sidecar,
    Write,
)
from reelbarrow.needs import (
    Answers,
    LibraryEntry,
    PlaylistTracks,
    VideoPackets,
    VideoProperties,
)
from reelbarrow.stages import Checks
from reelbarrow.stages.choose.filed_raw import FiledRaw, Raw, filed_raw
from reelbarrow.stages.choose.outcome import (
    Found,
    NotApplicable,
    NothingToAdd,
    Outcome,
    Refused,
    Replaces,
    Unanswered,
    deleted,
    job_deleted,
    tracks_of,
)
from reelbarrow.stages.choose.transcodes import Better, Verdict, better
from reelbarrow.stages.join import Copy, Joined, RawCopy
from reelbarrow.stages.lay_out import ARTWORK, IGNORE_MARKERS, ignore_markers

# A filing's case, in the film's folder (`case.case_name`).
_CASE = re.compile(r"^reelbarrow-[a-z2-7]{12}\.json$")


@dataclass(frozen=True)
class _Pair:
    """One of the job's copies, and the library's of the same disc title."""

    copy: Copy
    filed: File
    verdict: Verdict


def weigh_sets(
    job: Manifest,
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    answers: Answers,
) -> Outcome[NothingToAdd | Replaces]:
    """The job's set against the library's of the same disc. Not applicable
    where the library has none of this disc in this form, nor MKVs of it.

    Asks in turn, each once the one before is found: the lengths of the
    library's videos, the streams of those paired, and last what the raw copies
    hold, gigabytes of each, only where the transcodes leave one set the
    winner."""
    raw = joined.raw
    record = next(
        (
            op.path
            for op in operations
            if isinstance(op, Write) and op.sidecar is Sidecar.DISC_JSON
        ),
        None,
    )
    if raw is None or raw.form is RawForm.MKV_TITLES or record is None:
        return NotApplicable()
    found = filed_raw(raw, str(PurePosixPath(record).parent), entry, answers)
    if not isinstance(found, Found):
        return found
    filed = found.value
    if not entry.as_filed:
        return Refused.because("the film's folder isn't the one a filing would make")

    paired = _paired(joined.copies, raw, entry, answers)
    if not isinstance(paired, Found):
        return paired
    weighed = _weighed(paired.value, raw, answers)
    if not isinstance(weighed, Found):
        return weighed
    pairs = weighed.value

    lost = [p for p in pairs if p.verdict.better is Better.FILED]
    won = [p for p in pairs if p.verdict.better is Better.JOB]
    added = _unpaired(joined.copies, pairs)
    unplaced = _unplaced(entry, filed, pairs)
    if lost and (won or added):
        return Refused.because(
            f"the library's is the better of {_names(p.filed for p in lost)}, and the "
            f"job's of, or alone in having, "
            f"{_names([*(p.copy.transcode for p in won), *(c.transcode for c in added)])}"
        )
    if (won or added) and unplaced:
        return Refused.because(
            f"the library holds what the job has no copy of: {_names(unplaced)}"
        )

    compared = filed.against(job, raw, joined.identity, answers)
    if not isinstance(compared, Found):
        return compared
    kept = compared.value
    if kept.which is Raw.JOB and (lost or unplaced):
        what = (
            f"its transcode of {_names(p.filed for p in lost)} is the better"
            if lost
            else f"it holds what the job has no copy of: {_names(unplaced)}"
        )
        return Refused.because(f"{kept.why}, but {what}", raw.folder.path)

    check = Checks()
    for pair in pairs:
        said = {
            Better.FILED: "the better, stays",
            Better.SAME: "the same",
            Better.JOB: "the lesser, is replaced",
        }[pair.verdict.better]
        detail = f"{pair.filed.path}, {said}: {pair.verdict.why}"
        check(Rule.CHOOSE, True, detail, path=pair.copy.transcode.path)
    for copy in added:
        detail = "the library has no copy of its disc title: added"
        check(Rule.CHOOSE, True, detail, path=copy.transcode.path)
    check(Rule.CHOOSE, True, kept.why, path=raw.folder.path)

    (folder,) = entry.folders
    if kept.which is Raw.FILED and not won and not added:
        check(
            Rule.LIBRARY,
            True,
            f"{folder.path} holds this disc already, and a copy as good or better of "
            "every title: nothing is filed, and the library is unchanged",
        )
        reasons = {
            p.copy.transcode.path: f"{p.filed.path}, as good or better, stays: "
            f"{p.verdict.why}"
            for p in pairs
        }
        return Found(
            NothingToAdd(job_deleted(operations, joined, reasons)), check.checks
        )

    filing = _replacing(operations, joined, entry, filed, pairs, kept.which)
    for path, marked in ignore_markers(filing).items():
        held = entry.holds(f"{path}/.ignore")
        check(
            Rule.IGNORE_MARKERS,
            held or marked,
            ".ignore there before anything moves in"
            if held or marked
            else "something moves in before .ignore is written",
            path=path,
        )
    check(
        Rule.LIBRARY,
        True,
        f"{folder.path} holds this disc already, and the job a copy as good or better "
        f"of everything in it: {len(won)} replaced, {len(added)} added",
    )
    return Found(Replaces(filing), check.checks)


def _names(files) -> str:
    return ", ".join(file.name for file in files)


def _unpaired(copies: Sequence[Copy], pairs: Sequence[_Pair]) -> list[Copy]:
    """The job's copies the library has none of."""
    paired = {p.copy.transcode.path for p in pairs}
    return [c for c in copies if c.transcode.path not in paired]


def _unplaced(
    entry: LibraryEntry, filed: FiledRaw, pairs: Sequence[_Pair]
) -> list[File]:
    """Each library file that is neither a copy the job has a counterpart of
    nor one a filing writes beside them. Replacing the set would leave it
    beside another's, or lose it."""
    (film,) = entry.folders
    paired = {p.filed.path for p in pairs}
    beside = {f"{film.path}/{name}" for name in ("movie.nfo", *ARTWORK)}
    beside |= {f"{film.path}/raw/{name}" for name in IGNORE_MARKERS}
    beside.add(f"{filed.folder.path}/{disc_record.FILENAME}")

    def placed(file: File) -> bool:
        if file.path in paired | beside or filed.owns(file):
            return True
        parent = str(PurePosixPath(file.path).parent)
        return parent == film.path and _CASE.match(file.name) is not None

    return [file for file in film.files if not placed(file)]


# --- The transcodes -----------------------------------------------------------


def _paired(
    copies: Sequence[Copy], raw: RawCopy, entry: LibraryEntry, answers: Answers
) -> Outcome[list[tuple[Copy, File, Properties]]]:
    """Each of the job's copies the library has one of, with it: the one
    video of its length and chapters. Refused where which is whose can't be
    told: a video that fits two copies or a copy two videos fit, or one
    another title of the disc fits too, so the length doesn't say which it is
    of. A name says neither, as it follows TheDiscDB's labels and ARM's."""
    asked = {file.path: VideoProperties.of(file) for file in entry.transcodes}
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Unanswered(missing)
    check = Checks()
    found: list[tuple[Copy, File, Properties]] = []
    for file in entry.transcodes:
        properties = answers[asked[file.path]]
        if isinstance(properties, Unmeasured):
            # In no pair, so what replaces the set would find it unplaced.
            continue
        fits = [c for c in copies if c.video.same_title_as(properties)]
        found += [(copy, file.listed, properties) for copy in fits]
    for copy in copies:
        files = [(file, p) for c, file, p in found if c is copy]
        shared = [
            c.name for c, f, _ in found if c is not copy and f in [f for f, _ in files]
        ]
        others = [t for _, p in files for t in _other_titles(copy, raw, p)]
        if len(files) <= 1 and not shared and not others:
            continue
        said = _names(file for file, _ in files)
        check(
            Rule.CHOOSE,
            False,
            f"{said} each match its length and chapters"
            if len(files) > 1
            else f"{said} could be {' and '.join(shared)}'s too"
            if shared
            else f"{said} could be of {', '.join(others)} too, by its length",
            path=copy.transcode.path,
        )
    return Refused(check.checks) if check.checks else Found(found)


def _other_titles(copy: Copy, raw: RawCopy, filed: Properties) -> list[str]:
    """The disc's other titles that `filed`, a video as long as `copy`, could
    be of: each as long too, and playing something else. A DVD's title is
    looked at whole, or short of a cell at either end, as MakeMKV trims one:
    some stretch of a film is as long as any short extra."""
    disc = raw.folder.disc
    match copy.title:
        case BlurayPlaylist(filename=filename, twins=twins):
            assert isinstance(disc, BlurayDisc)
            length = filed.video_duration or filed.duration
            return [
                p.name
                for p in disc.playlists
                if p.name.lower() not in {filename.lower(), *twins}
                and abs(p.handbrake_duration - length) <= PAIRING_TOLERANCE
            ]
        case DvdTitle(number=number):
            assert isinstance(disc, DvdDisc)
            assert disc.titles is not None
            assert copy.source is not None
            assert isinstance(copy.source.video, Video)
            source = copy.source.video
            own = {
                title.place(*run)
                for title in disc.titles
                if title.disc_title == number
                for run in title.runs_of(source)
            }
            return [
                f"disc title {title.disc_title}"
                for title in disc.titles
                if any(
                    first <= 1
                    and last >= len(title.cells) - 1
                    and title.place(first, last) not in own
                    for first, last in title.runs_of(source)
                )
            ]
    raise ValueError(f"{copy.name} is of no title of the disc")


def _weighed(
    paired: Sequence[tuple[Copy, File, Properties]], raw: RawCopy, answers: Answers
) -> Outcome[list[_Pair]]:
    """Which of each two is the better. Refused where any can't be told."""
    tracks = {
        copy.transcode.path: PlaylistTracks(
            raw.folder.path, raw.folder.contents, copy.title.filename
        )
        for copy, _, _ in paired
        if isinstance(copy.title, BlurayPlaylist)
    }
    packets = {file.path: VideoPackets.of(file) for _, file, _ in paired}
    missing = answers.missing(frozenset([*tracks.values(), *packets.values()]))
    if missing:
        return Unanswered(missing)
    check = Checks()
    pairs = []
    for copy, file, properties in paired:
        path = copy.transcode.path
        streams = answers[packets[file.path]]
        if isinstance(streams, Unmeasured):
            detail = f"{file.path} not measured: {streams.error}"
            check(Rule.CHOOSE, False, detail, path=path)
            continue
        source = answers[tracks[path]] if path in tracks else tracks_of(copy)
        verdict = better(Video.of(properties, streams), copy.video, source)
        if verdict.better is Better.UNDECIDED:
            detail = f"{file.path} is not told from it: {verdict.why}"
            check(Rule.CHOOSE, False, detail, path=path)
            continue
        pairs.append(_Pair(copy, file, verdict))
    return Refused(check.checks) if check.checks else Found(pairs)


# --- The operations -----------------------------------------------------------


def _replacing(
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    filed: FiledRaw,
    pairs: Sequence[_Pair],
    raw: Raw,
) -> list[Operation]:
    """Lay out's operations as they file into a folder already there.

    Each file the library loses is deleted just before the one replacing it
    moves in, so a filing stopped between the two has the new one still in
    `import/`. A copy that is the same in its place stays, and the job's is
    deleted with the leftovers. A folder already there isn't made, and a
    sidecar already there is written again, since its source may have
    changed: but `raw/`'s markers, which are empty.

    What the filed raw copy loses, and when, is its form's to say
    (`FiledRaw.making_way`, `superseded`)."""
    by_copy = {p.copy.transcode.path: p for p in pairs}
    assert joined.raw is not None
    raw_path = joined.raw.folder.path
    targets = {op.source: op.target for op in operations if isinstance(op, Rename)}
    stays = {
        path: f"the same as {pair.filed.path}, which stays"
        for path, pair in by_copy.items()
        if pair.verdict.better is Better.SAME and pair.filed.path == targets[path]
    }
    out: list[Operation] = []
    gone: set[str] = set()
    # The job's own copies of what stays, deleted once everything is filed.
    ours: list[Operation] = []

    def drop(file: File | None, reason: str) -> None:
        if file is not None and file.path not in gone:
            gone.add(file.path)
            out.append(DeleteFile(path=file.path, reason=reason))

    tail: list[Operation] = []
    for op in operations:
        match op:
            case Edit():
                if op.path not in stays:
                    out.append(op)
            case MakeFolder():
                if not entry.holds(op.path):
                    out.append(op)
            case Rename() if op.source.startswith(f"{raw_path}/"):
                if raw is Raw.FILED:
                    ours += deleted(
                        joined.raw.folder,
                        op.source,
                        "the same as the library's, which stays",
                    )
                    continue
                out += filed.making_way(op.target)
                out.append(op)
            case Rename():
                if op.source in stays:
                    ours.append(DeleteFile(path=op.source, reason=stays[op.source]))
                    continue
                if op.source in by_copy:
                    pair = by_copy[op.source]
                    drop(pair.filed, f"replaced by the job's: {pair.verdict.why}")
                # Another title's, under the name this one now has: its own
                # replacement has yet to move.
                drop(entry.file(op.target), "replaced by the job's of its own title")
                out.append(op)
            case Write():
                if not entry.holds(op.path):
                    out.append(op)
                elif op.sidecar is not Sidecar.IGNORE_MARKER:
                    out.append(_again(op, filed, raw))
            case DeleteFile() | DeleteFolder():
                tail.append(op)
    moved = {op.target for op in out if isinstance(op, Rename)}
    superseded = filed.superseded() if raw is Raw.JOB else []
    return [*out, *superseded, *_emptied(entry, gone, moved), *ours, *tail]


def _again(op: Write, filed: FiledRaw, kept: Raw) -> Write:
    """A sidecar written in place of the one there: `disc.json` as the filed
    raw copy has it, where that stays."""
    content = op.content
    if op.sidecar is Sidecar.DISC_JSON and kept is Raw.FILED and content is not None:
        content = filed.recorded(content)
    return op.model_copy(update={"replaces": True, "content": content})


def _emptied(entry: LibraryEntry, gone: set[str], moved: set[str]) -> list[Operation]:
    """The deletion of each of the film's folders of extras left with nothing
    in it: its last extra replaced by one TheDiscDB now files elsewhere."""
    (film,) = entry.folders
    left = [f.path for f in film.files if f.path not in gone] + sorted(moved)
    return [
        DeleteFolder(path=path, reason="its extras filed in other folders, emptied")
        for path in film.deepest_first
        if any(g.startswith(f"{path}/") for g in gone)
        and not any(kept.startswith(f"{path}/") for kept in left)
    ]
