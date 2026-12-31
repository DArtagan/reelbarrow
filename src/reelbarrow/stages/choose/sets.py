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

The two raw copies are compared by their bytes, never by a record of how
either was checked. The library's `disc.json` isn't read, and needn't be:

- **the same bytes**: the one filed stays. If the job's hashes passed as it
  was ripped, the filed one is as good as checked too;
- **not the same**: one was misread. A Blu-ray's job whose hashes passed has
  the good one, checked against the disc's own table. Otherwise nothing says
  which, and a DVD has no such table, whatever its `hashes` says.

A DVD's image replaces the MKVs filed of the disc where it holds every one. The
job has what MakeMKV extracted from its image, so each filed MKV is compared
with that, stream by stream (`VideoPackets`): the same packets, and the image
holds it. That is what each holds, so no id of the disc is asked, nor the filed
folder's name read, which alone says which disc it is of.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from pathlib import PurePosixPath

from reelbarrow import disc_record
from reelbarrow.analyse import (
    PAIRING_TOLERANCE,
    BlurayDisc,
    DvdDisc,
    File,
    Folder,
    Hash,
    MeasuredFile,
    Packets,
    Properties,
    Unmeasured,
    Video,
)
from reelbarrow.manifest import CheckState, Manifest, RawForm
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
    Step,
    Write,
)
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    FileHash,
    FolderHash,
    LibraryEntry,
    PlaylistTracks,
    VideoPackets,
    VideoProperties,
)
from reelbarrow.stages import Checks
from reelbarrow.stages.choose.outcome import (
    NothingToAdd,
    Replaces,
    deleted,
    job_deleted,
    tracks_of,
)
from reelbarrow.stages.choose.transcodes import Better, Verdict, better
from reelbarrow.stages.join import (
    BACKUP_FOLDERS,
    STAMP,
    Copy,
    DiscIdentity,
    Joined,
    RawCopy,
)
from reelbarrow.stages.lay_out import ARTWORK, IGNORE_MARKERS, ignore_markers

# A filing's case, in the film's folder (`case.case_name`).
_CASE = re.compile(r"^reelbarrow-[a-z2-7]{12}\.json$")


@dataclass(frozen=True)
class _Pair:
    """One of the job's copies, and the library's of the same disc title."""

    copy: Copy
    filed: File
    verdict: Verdict


@dataclass(frozen=True)
class _FiledMkvs:
    """The library's MKVs of the job's disc: the folder under `raw/` holding
    them, and each with those as long as it that MakeMKV extracted from the
    job's image."""

    folder: Folder
    as_long: list[tuple[File, list[MeasuredFile]]]


class _Raw(Enum):
    SAME = "same"
    # The job's is the good one.
    JOB = "job"
    UNDECIDED = "undecided"


def weigh_sets(
    job: Manifest,
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    answers: Answers,
) -> Step[NothingToAdd | Replaces | None]:
    """The job's set against the library's of the same disc. None, with no
    check, where the library has none of this disc in this form, nor MKVs of
    it.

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
        return Step(None)
    disc = entry.under(str(PurePosixPath(record).parent))
    mkvs = None
    if disc is None:
        found_mkvs = _filed_mkvs(raw, entry, answers)
        if found_mkvs.needs or found_mkvs.value is None:
            # With no check, another disc's: a later tier's.
            return Step(None, found_mkvs.checks, found_mkvs.needs)
        mkvs = found_mkvs.value
        disc = mkvs.folder
    if not entry.as_filed:
        return _refused("the film's folder isn't the one a filing would make")

    paired = _paired(joined.copies, raw, entry, answers)
    if paired.needs or paired.value is None:
        return Step(None, paired.checks, paired.needs)
    weighed = _weighed(paired.value, raw, answers)
    if weighed.needs or weighed.value is None:
        return Step(None, weighed.checks, weighed.needs)
    pairs = weighed.value

    lost = [p for p in pairs if p.verdict.better is Better.FILED]
    won = [p for p in pairs if p.verdict.better is Better.JOB]
    added = _unpaired(joined.copies, pairs)
    unplaced = _unplaced(entry, disc, raw, pairs, mkvs)
    if lost and (won or added):
        return _refused(
            f"the library's is the better of {_names(p.filed for p in lost)}, and the "
            f"job's of, or alone in having, "
            f"{_names([*(p.copy.transcode for p in won), *(c.transcode for c in added)])}"
        )
    if (won or added) and unplaced:
        return _refused(
            f"the library holds what the job has no copy of: {_names(unplaced)}"
        )

    compared = (
        _raw_copies(job, raw, disc, joined.identity, answers)
        if mkvs is None
        else _image_over(raw, mkvs, answers)
    )
    if compared.needs:
        return Step(None, needs=compared.needs)
    found, why = compared.value
    if found is _Raw.UNDECIDED:
        return _refused(why, raw.folder.path)
    if found is _Raw.JOB and (lost or unplaced):
        what = (
            f"its transcode of {_names(p.filed for p in lost)} is the better"
            if lost
            else f"it holds what the job has no copy of: {_names(unplaced)}"
        )
        return _refused(f"{why}, but {what}", raw.folder.path)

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
    check(Rule.CHOOSE, True, why, path=raw.folder.path)

    (folder,) = entry.folders
    if found is _Raw.SAME and not won and not added:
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
        return Step(
            NothingToAdd(job_deleted(operations, joined, reasons)), check.checks
        )

    filing = _replacing(operations, joined, entry, disc, pairs, found, mkvs)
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
    return Step(Replaces(filing), check.checks)


def _refused[T](why: str, path: str | None = None) -> Step[T | None]:
    """Neither set taken over the other, and why."""
    check = Checks()
    check(Rule.CHOOSE, False, why, path=path)
    return Step(None, check.checks)


def _names(files) -> str:
    return ", ".join(file.name for file in files)


def _unpaired(copies: Sequence[Copy], pairs: Sequence[_Pair]) -> list[Copy]:
    """The job's copies the library has none of."""
    paired = {p.copy.transcode.path for p in pairs}
    return [c for c in copies if c.transcode.path not in paired]


def _unplaced(
    entry: LibraryEntry,
    disc: Folder,
    raw: RawCopy,
    pairs: Sequence[_Pair],
    mkvs: _FiledMkvs | None,
) -> list[File]:
    """Each library file that is neither a copy the job has a counterpart of
    nor one a filing writes beside them. Replacing the set would leave it
    beside another's, or lose it."""
    (film,) = entry.folders
    paired = {p.filed.path for p in pairs}
    if mkvs is not None:
        paired |= {file.path for file, _ in mkvs.as_long}
    beside = {f"{film.path}/{name}" for name in ("movie.nfo", *ARTWORK)}
    beside |= {f"{film.path}/raw/{name}" for name in IGNORE_MARKERS}
    beside.add(f"{disc.path}/{disc_record.FILENAME}")

    def placed(file: File) -> bool:
        if file.path in paired | beside:
            return True
        parent = str(PurePosixPath(file.path).parent)
        if parent == film.path:
            return _CASE.match(file.name) is not None
        if mkvs is not None or not file.path.startswith(f"{disc.path}/"):
            return False
        if raw.form is RawForm.DVD_IMAGE:
            return parent == disc.path and file in entry.images
        top = PurePosixPath(file.path).relative_to(disc.path).parts
        return len(top) > 1 and top[0] in BACKUP_FOLDERS

    return [file for file in film.files if not placed(file)]


# --- The transcodes -----------------------------------------------------------


def _paired(
    copies: Sequence[Copy], raw: RawCopy, entry: LibraryEntry, answers: Answers
) -> Step[list[tuple[Copy, File, Properties]] | None]:
    """Each of the job's copies the library has one of, with it: the one
    video of its length and chapters. None where which is whose can't be
    told: a video that fits two copies or a copy two videos fit, or one
    another title of the disc fits too, so the length doesn't say which it is
    of. A name says neither, as it follows TheDiscDB's labels and ARM's."""
    asked = {file.path: VideoProperties.of(file) for file in entry.transcodes}
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Step(None, needs=missing)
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
    return Step(None, check.checks) if check.checks else Step(found)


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
) -> Step[list[_Pair] | None]:
    """Which of each two is the better. None where any can't be told."""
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
        return Step(None, needs=missing)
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
    return Step(None, check.checks) if check.checks else Step(pairs)


# --- The raw copies -----------------------------------------------------------


def _raw_copies(
    job: Manifest,
    raw: RawCopy,
    disc: Folder,
    identity: object,
    answers: Answers,
) -> Step[tuple[_Raw, str]]:
    """Which of the job's raw copy and the library's in `disc` to keep, and
    why."""
    if raw.form is RawForm.DVD_IMAGE:
        return _images(job, raw, disc, answers)
    return _backups(job, raw, disc, identity, answers)


def _filed_mkvs(
    raw: RawCopy, entry: LibraryEntry, answers: Answers
) -> Step[_FiledMkvs | None]:
    """The library's folder of MKVs that the job's image may replace, and for
    each MKV, those MakeMKV extracted from the image that it could be the same
    as, by length and chapters. Whether any is the same is `_image_over`'s to
    say, by their packets.

    None, with no check, where the job's raw copy isn't a DVD's image, or no
    filed MKV matches an extracted one: those filed are another disc's. None,
    with a failed check, where MKVs in more than one folder match, or only some
    of a folder's do."""
    if raw.form is not RawForm.DVD_IMAGE:
        return Step(None)
    folders: dict[str, list[File]] = {}
    for film in entry.folders:
        for file in film.files:
            folder = PurePosixPath(file.path).parent
            # One folder a disc: an entry from before reelbarrow has its raw
            # copy in `raw/` itself, which holds more than one disc's.
            if file.is_video and str(folder.parent) == f"{film.path}/raw":
                folders.setdefault(str(folder), []).append(file)
    asked = {
        file.path: VideoProperties.of(file)
        for files in folders.values()
        for file in files
    }
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Step(None, needs=missing)

    def as_long(file: File) -> list[MeasuredFile]:
        properties = answers[asked[file.path]]
        if isinstance(properties, Unmeasured):
            return []
        return [
            ours
            for ours in raw.files
            if isinstance(ours.video, Video) and ours.video.same_title_as(properties)
        ]

    found = []
    for path, files in folders.items():
        alike = [(file.listed, as_long(file)) for file in files]
        if any(ours for _, ours in alike):
            folder = entry.under(path)
            assert folder is not None
            found.append(_FiledMkvs(folder, alike))
    if not found:
        return Step(None)
    if len(found) > 1:
        paths = ", ".join(mkvs.folder.path for mkvs in found)
        return _refused(
            f"{paths} each hold MKVs as long as the disc's", raw.folder.path
        )
    (mkvs,) = found
    alone = [file for file, ours in mkvs.as_long if not ours]
    if alone:
        return _refused(
            f"{mkvs.folder.path}: MakeMKV extracted nothing from the job's image of "
            f"the length and chapters of {_names(alone)}",
            raw.folder.path,
        )
    return Step(mkvs)


def _image_over(
    raw: RawCopy, mkvs: _FiledMkvs, answers: Answers
) -> Step[tuple[_Raw, str]]:
    """Whether the job's image holds each of the library's MKVs: one that
    MakeMKV extracted from it has every stream's packets the same. Join has
    found the image to hold each of those."""
    disc = raw.folder.disc
    if not isinstance(disc, DvdDisc) or disc.bytes_missing != 0:
        # The MKVs are deleted for it, so its own directory has to say it is
        # whole, beside MakeMKV's check.
        return Step((_Raw.UNDECIDED, "the job's image isn't told to be whole"))
    asked = {
        file.path: VideoPackets.of(file)
        for filed, ours in mkvs.as_long
        for file in (filed, *ours)
    }
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Step((_Raw.UNDECIDED, "not measured"), needs=missing)
    packets = {path: answers[need] for path, need in asked.items()}
    for path, value in packets.items():
        if isinstance(value, Unmeasured):
            return Step((_Raw.UNDECIDED, f"{path} not compared: {value.error}"))

    def held(filed: File, ours: Sequence[File]) -> bool:
        theirs = packets[filed.path]
        assert isinstance(theirs, Packets)
        return any(
            isinstance(one := packets[file.path], Packets) and theirs.same_as(one)
            for file in ours
        )

    unlike = [filed for filed, ours in mkvs.as_long if not held(filed, ours)]
    if unlike:
        why = (
            f"{mkvs.folder.path}: {_names(unlike)} isn't the same as what MakeMKV "
            "extracted from the job's image, so the image isn't told to hold it"
        )
        return Step((_Raw.UNDECIDED, why))
    count = len(mkvs.as_long)
    why = (
        f"the job's image holds {'the MKV' if count == 1 else f'each of the {count} MKVs'}"
        f" in {mkvs.folder.path}, every stream's packets the same as MakeMKV "
        "extracted from it, and replaces "
        f"{'it' if count == 1 else 'them'}"
    )
    return Step((_Raw.JOB, why))


def _images(
    job: Manifest, raw: RawCopy, disc: Folder, answers: Answers
) -> Step[tuple[_Raw, str]]:
    assert job.raw is not None
    assert job.raw.image is not None
    ours = raw.folder.file(job.raw.image.path)
    assert ours is not None
    filed = [f for f in disc.files if f.name.lower().endswith(".iso")]
    if len(filed) != 1:
        return Step((_Raw.UNDECIDED, f"{disc.path} holds {len(filed)} images, not one"))
    (theirs,) = filed
    why = (
        f"{theirs.path} isn't the same, so one of the two was misread, and nothing on "
        "a DVD says which"
    )
    unlike = (_Raw.UNDECIDED, why)
    if ours.size != theirs.size:
        return Step(unlike)
    asked = (FileHash.of(ours), FileHash.of(theirs))
    missing = answers.missing(frozenset(asked))
    if missing:
        return Step(unlike, needs=missing)
    hashes = [answers[need] for need in asked]
    for value in hashes:
        if not isinstance(value, Hash):
            return Step((_Raw.UNDECIDED, f"not compared: {value.error}"))
    if hashes[0] != hashes[1]:
        return Step(unlike)
    return Step((_Raw.SAME, f"{theirs.path}, the same byte for byte, stays"))


def _backups(
    job: Manifest, raw: RawCopy, disc: Folder, identity: object, answers: Answers
) -> Step[tuple[_Raw, str]]:
    assert job.raw is not None
    # Each file's size, by its path from its own folder: unequal, the two can't
    # hold the same files, and neither is read.
    ours, theirs = (
        {
            name: file.size
            for file in folder.files
            if (name := str(PurePosixPath(file.path).relative_to(folder.path)))
            != record
        }
        for folder, record in (
            (raw.folder, STAMP),
            (disc, disc_record.FILENAME),
        )
    )
    same = (
        _Raw.SAME,
        f"{disc.path}'s {len(theirs)} files, the same byte for byte, stay",
    )
    if ours == theirs:
        asked = []
        for top in sorted({PurePosixPath(name).parts[0] for name in ours}):
            one = raw.folder.folder(f"{raw.folder.path}/{top}")
            other = disc.folder(f"{disc.path}/{top}")
            assert one is not None
            assert other is not None
            asked.append((FolderHash.of(one), FolderHash.of(other)))
        missing = answers.missing(frozenset(need for two in asked for need in two))
        if missing:
            return Step(same, needs=missing)
        alike = True
        for two in asked:
            hashes = [answers[need] for need in two]
            for value in hashes:
                if not isinstance(value, Hash):
                    return Step((_Raw.UNDECIDED, f"not compared: {value.error}"))
            alike = alike and hashes[0] == hashes[1]
        if alike:
            return Step(same)
    unlike = f"{disc.path}'s files aren't the same"
    if job.raw.check.hashes is not CheckState.PASSED:
        return Step(
            (
                _Raw.UNDECIDED,
                f"{unlike}, and the job's weren't checked against the disc's hashes",
            )
        )
    alone = sorted(theirs.keys() - ours.keys())
    if alone:
        return Step((_Raw.UNDECIDED, f"{unlike}: the job's has no {', '.join(alone)}"))
    structure = DiscStructure(disc.path, disc.contents)
    if structure not in answers:
        return Step(same, needs=frozenset({structure}))
    read = answers[structure].disc
    assert isinstance(identity, DiscIdentity)
    if not isinstance(read, BlurayDisc) or read.content_hash != identity.content_hash:
        return Step((_Raw.UNDECIDED, f"{unlike}, nor is it told to be of this disc"))
    why = (
        f"{unlike}, and the job's were checked against the disc's own hashes, so "
        "they replace them"
    )
    return Step((_Raw.JOB, why))


# --- The operations -----------------------------------------------------------


def _replacing(
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    disc: Folder,
    pairs: Sequence[_Pair],
    raw: _Raw,
    mkvs: _FiledMkvs | None,
) -> list[Operation]:
    """Lay out's operations as they file into a folder already there.

    Each file the library loses is deleted just before the one replacing it
    moves in, so a filing stopped between the two has the new one still in
    `import/`. A copy that is the same in its place stays, and the job's is
    deleted with the leftovers. A folder already there isn't made, and a
    sidecar already there is written again, since its source may have
    changed: but `raw/`'s markers, which are empty.

    MKVs an image replaces are in a folder of their own, so nothing moves into
    their place. They go last of the library's, once the image and its
    `disc.json` are there."""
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
                if raw is _Raw.SAME:
                    ours += deleted(
                        joined.raw.folder,
                        op.source,
                        "the same as the library's, which stays",
                    )
                    continue
                if entry.holds(op.target):
                    out += deleted(
                        disc, op.target, "not the same as the job's, which is checked"
                    )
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
                    out.append(_again(op, disc, joined.raw, raw))
            case DeleteFile() | DeleteFolder():
                tail.append(op)
    moved = {op.target for op in out if isinstance(op, Rename)}
    superseded = _superseded(mkvs) if mkvs is not None else []
    return [*out, *superseded, *_emptied(entry, gone, moved), *ours, *tail]


def _superseded(mkvs: _FiledMkvs) -> list[Operation]:
    """The deletion of the MKVs an image replaces, and of their folder."""
    held = {file.path for file, _ in mkvs.as_long}
    return [
        *(
            DeleteFile(
                path=file.path,
                reason="an MKV of the disc, which its image holds"
                if file.path in held
                else "the record of the disc as MKVs, which the image's supersedes",
            )
            for file in mkvs.folder.files
        ),
        *(
            DeleteFolder(path=path, reason="the disc's folder of MKVs, emptied")
            for path in mkvs.folder.deepest_first
        ),
    ]


def _again(op: Write, disc: Folder, raw: RawCopy, kept: _Raw) -> Write:
    """A sidecar written in place of the one there. `disc.json` names the
    image by the name it is kept under, the filed one's where that stays."""
    content = op.content
    if (
        op.sidecar is Sidecar.DISC_JSON
        and raw.form is RawForm.DVD_IMAGE
        and kept is _Raw.SAME
        and content is not None
    ):
        (image,) = [f for f in disc.files if f.name.lower().endswith(".iso")]
        content = content | {"raw": content["raw"] | {"image": {"path": image.name}}}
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
