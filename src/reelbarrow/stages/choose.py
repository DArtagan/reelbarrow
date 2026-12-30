"""Choose: a job's copies weighed against the library's copies of the same
places (*The planner's structure*, choose; *Any order*, in the design).

Built for a job that has nothing to add: the library holds its every copy,
the same or better. The library's copies stay and the job's are deleted, so
the plan files nothing and changes nothing in the library. Two ways a job
has nothing to add, in order:

- **Every copy the same** (`_identical`). Each place a copy would be filed
  at is its place in the library, so a copy competes with the library's
  file at its target. Two files are the same by what they hold, never by
  name or size: a video by every stream's packets (`StreamHashes`), so a
  copy whose audio differs isn't taken for one whose video alone matches,
  and any other file, a raw image among them, by its bytes (`FileHash`).
  Filing's edit writes tags and flags, never packets.
- **Every copy bettered** (`_bettered`). A job that ripped its DVD to MKVs
  alone, where the library holds the disc's image and a transcode as good or
  better of each title the job transcoded.
  - The image is of the job's disc by its CRC64, the one id such a job has
    (`ImageDirectory`). Required, since nothing about the titles tells two
    pressings of one edit apart.
  - The image is whole, and holds each of the job's MKVs, as pairing finds
    of an image's own (`join.cell_runs`).
  - Each transcode has one of the library's, of the same disc title by its
    length and chapters, and no two have the same one. Which of the two is
    better is `transcodes.better`'s.

The library is read for what it holds of the film (`LibraryEntry`, the
answer lay out already has) and its files' measurements alone, never for
what a file in it says, such as `disc.json`, nor by what a file in it is
called.

Anything else leaves the plan as lay out made it, for the rules of the tiers
after these. Where the second way was open to a job and one of its copies
failed it, a `choose` check says which and why.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow.analyse import (
    DvdCell,
    DvdDisc,
    Encoding,
    File,
    Folder,
    Hash,
    ImageFiles,
    Probed,
    Streams,
    Video,
)
from reelbarrow.manifest import RawForm
from reelbarrow.model import DeleteFile, DeleteFolder, Operation, Rename, Rule, Step
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    FileHash,
    ImageDirectory,
    LibraryEntry,
    StreamHashes,
    VideoEncoding,
    VideoProbe,
)
from reelbarrow.stages import Checks
from reelbarrow.stages.join import (
    Copy,
    DiscIdentity,
    Joined,
    RawCopy,
    cell_runs,
    pairing,
)
from reelbarrow.stages.lay_out import emptied
from reelbarrow.transcodes import Better, Transcode, better


@dataclass(frozen=True)
class NothingToAdd:
    """The job's every copy found in the library, the same or better: the
    operations that delete the job's own."""

    operations: list[Operation]


def choose(
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    answers: Answers,
) -> Step[NothingToAdd | None]:
    """The job's deletion, where the library holds its every copy, the same
    or better; None where it doesn't, with a check of what it lacks where a
    rule could say."""
    same = _identical(operations, joined, entry, answers)
    if same.needs or same.value is not None:
        return same
    return _bettered(joined, entry, answers)


def _identical(
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    answers: Answers,
) -> Step[NothingToAdd | None]:
    """Whether every copy lay out would file is already in the library at
    its place, each the same file; None where any isn't.

    Asks each pair's measurement, a video's and its library file's streams,
    any other file's and its library file's bytes, only once every copy has
    a library file at its place: a re-rip that adds anything the library
    lacks costs nothing more to plan. None until they are answered."""
    pairs: list[tuple[File, File]] = []
    for move in (op for op in operations if isinstance(op, Rename)):
        ours, theirs = _file(joined, move.source), entry.file(move.target)
        if ours is None or theirs is None:
            return Step(None)
        pairs.append((ours, _listed(theirs)))
    # A copy lay out doesn't place, one classify couldn't, is weighed by
    # nothing here.
    if {c.transcode.path for c in joined.copies} - {ours.path for ours, _ in pairs}:
        return Step(None)
    if not pairs:
        return Step(None)
    asked = {pair: _needs(pair) for pair in pairs}
    missing = answers.missing(frozenset(n for two in asked.values() for n in two))
    if missing:
        return Step(None, needs=missing)
    if not all(_same(answers[one], answers[other]) for one, other in asked.values()):
        return Step(None)
    check = Checks()
    folders = ", ".join(f.path for f in entry.folders)
    check(
        Rule.LIBRARY,
        True,
        f"{folders} holds this disc already, every copy the same: nothing is "
        "filed, and the library is unchanged",
    )
    for (ours, theirs), (one, _) in asked.items():
        check(
            Rule.IDENTICAL,
            True,
            f"{theirs.path}: "
            + (
                "every stream's packets the same"
                if isinstance(one, StreamHashes)
                else "byte for byte"
            ),
            path=ours.path,
        )
    return Step(NothingToAdd(_deleted(operations, pairs)), check.checks)


def _needs(pair: tuple[File, File]) -> tuple[StreamHashes | FileHash, ...]:
    """What says whether the two are the same: a video's streams, whose
    tags filing edits, else the bytes."""
    ours, theirs = pair
    if ours.is_video and theirs.is_video:
        return StreamHashes(*_key(ours)), StreamHashes(*_key(theirs))
    return FileHash.of(ours), FileHash.of(theirs)


def _key(file: File) -> tuple:
    return file.path, file.size, file.mtime


def _same(one: object, other: object) -> bool:
    """Both measured, and the same."""
    if isinstance(one, Streams) and isinstance(other, Streams):
        return one == other
    if isinstance(one, Hash) and isinstance(other, Hash):
        return one == other
    return False


def _listed(file: File) -> File:
    """`file` as a listing found it: its path, size, and time alone."""
    return File(path=file.path, mtime=file.mtime, size=file.size)


def _file(joined: Joined, path: str) -> File | None:
    """The job's file at `path`, as its listing found it."""
    folders = [joined.completed] if joined.completed is not None else []
    if joined.raw is not None:
        folders.append(joined.raw.folder)
    for folder in folders:
        found = folder.file(path)
        if found is not None:
            return _listed(found)
    return None


def _deleted(
    operations: Sequence[Operation], pairs: list[tuple[File, File]]
) -> list[Operation]:
    """Each of the job's copies deleted, the library's staying, and then
    lay out's own leftovers: what MakeMKV extracted, which the image
    holds, the raw copy's stamp, and the job's folders, emptied. The edits,
    the library's folders, and the sidecars go: the library has them
    already, and nothing of it changes."""
    deletions: list[Operation] = [
        DeleteFile(path=ours.path, reason=f"the same as {theirs.path}, which stays")
        for ours, theirs in pairs
    ]
    deleting = {ours.path for ours, _ in pairs}
    deletions += [
        op
        for op in operations
        if isinstance(op, DeleteFile | DeleteFolder) and op.path not in deleting
    ]
    return deletions


def _bettered(
    joined: Joined, entry: LibraryEntry, answers: Answers
) -> Step[NothingToAdd | None]:
    """Whether the library holds the disc's image and a transcode as good or
    better of each of the job's, a job whose raw copy is MKVs alone.

    Asks in turn, each once the one before is found: the library's images,
    the structure of the one of this disc, its videos' lengths, and last the
    streams of those paired, which read whole files."""
    raw = joined.raw
    if raw is None or raw.form is not RawForm.MKV_TITLES or not joined.paired:
        # Another form of raw copy, or a job whose own checks have failed.
        return Step(None)
    images = [
        f
        for folder in entry.folders
        for f in folder.files
        if PurePosixPath(f.path).suffix.lower() == ".iso"
    ]
    if not images or not isinstance(joined.identity, DiscIdentity):
        return Step(None)
    check = Checks()
    if len(entry.folders) != 1 or not _named_for(entry):
        # The fold of an entry from before reelbarrow, a rename among it.
        return _not(check, "the film's folder isn't the one a filing would make")
    held = _held(raw, joined.identity, images, entry, answers)
    if held.needs or held.value is None:
        return Step(None, held.checks, held.needs)
    check.extend(held.checks)
    weighed = _weighed(joined.copies, entry, answers)
    if weighed.needs or weighed.value is None:
        return Step(None, weighed.checks, weighed.needs)
    check.extend(weighed.checks)
    (folder,) = entry.folders
    check(
        Rule.LIBRARY,
        True,
        f"{folder.path} holds this disc already, and a copy as good or better of "
        "every title: nothing is filed, and the library is unchanged",
    )
    operations: list[Operation] = [
        DeleteFile(path=copy.transcode.path, reason=reason)
        for copy, reason in zip(joined.copies, weighed.value, strict=True)
    ]
    operations += [
        DeleteFile(path=mkv.path, reason=reason)
        for mkv, reason in zip(raw.files, held.value, strict=True)
    ]
    completed = joined.completed
    deleting = {c.transcode.path for c in joined.copies}
    if completed is not None and {f.path for f in completed.files} == deleting:
        operations += emptied(completed, "the job's completed folder")
    operations += emptied(raw.folder, "the job's raw folder")
    return Step(NothingToAdd(operations), check.checks)


def _named_for(entry: LibraryEntry) -> bool:
    """Whether the film's one folder has the name a filing would give it."""
    return PurePosixPath(entry.folders[0].path).name == entry.key.folder_name


def _not[T](check: Checks, why: str, path: str | None = None) -> Step[T | None]:
    """The job weighed no further, and why."""
    check(Rule.CHOOSE, False, why, path=path)
    return Step(None, check.checks)


def _held(
    raw: RawCopy,
    identity: DiscIdentity,
    images: list[File],
    entry: LibraryEntry,
    answers: Answers,
) -> Step[list[str] | None]:
    """Why each of the job's MKVs can go, in their order: the library's image
    of the same disc holds it. None where one isn't held, or no whole image
    is of this disc."""
    check = Checks()
    path = raw.folder.path
    if identity.crc64 is None:
        return _not(check, "no CRC64 to find the disc's image by", path)
    asked = {image.path: ImageDirectory.of(image) for image in images}
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Step(None, needs=missing)
    ours: list[tuple[File, ImageFiles]] = []
    others: list[str] = []
    for image in images:
        found = answers[asked[image.path]]
        if not isinstance(found, ImageFiles):
            others.append(f"{image.name} not read: {found.error}")
        elif found.crc64 != identity.crc64:
            others.append(f"{image.name}'s is {found.crc64}")
        elif image.size < found.end:
            others.append(
                f"{image.name} is this disc's, and ends {found.end - image.size:,} "
                "bytes short"
            )
        else:
            ours.append((image, found))
    if not ours:
        return _not(
            check,
            f"no whole image of this disc, CRC64 {identity.crc64}, in the library: "
            + "; ".join(others),
            path,
        )
    image, files = ours[0]
    folder = _around(image, entry)
    structure = DiscStructure(folder.path, folder.contents)
    if structure not in answers:
        return Step(None, needs=frozenset({structure}))
    disc = answers[structure].disc
    if not isinstance(disc, DvdDisc) or disc.titles is None:
        return _not(check, f"{image.name}'s titles not read", path)
    starts = {title_set.vts: title_set.start for title_set in files.title_sets}
    reasons = []
    lacking = []
    for mkv in raw.files:
        assert isinstance(mkv.video, Video)
        # Each title holding it, by where on the image it plays.
        held = [
            (_where(title.cells[first:last], starts), title.disc_title, first, last)
            for title in disc.titles
            for first, last in cell_runs(title, mkv.video)
        ]
        if not held or len({where for where, *_ in held}) != 1:
            lacking.append(
                f"{mkv.name} fits "
                + (
                    f"{len(held)} places of the image that differ"
                    if held
                    else "none of the image's titles"
                )
            )
            continue
        _, number, first, last = held[0]
        reasons.append(
            f"held by {image.path}, as disc title {number}'s cells {first + 1} to "
            f"{last}"
        )
    if lacking:
        return _not(check, f"{image.name}: {'; '.join(lacking)}", path)
    check(
        Rule.CHOOSE,
        True,
        f"{image.path} is this disc, CRC64 {identity.crc64}, whole, and holds each "
        f"of the {len(reasons)} MKVs",
        path=path,
    )
    return Step(reasons, check.checks)


def _where(
    cells: Sequence[DvdCell], starts: dict[int, int]
) -> tuple[tuple[int, int, int], ...]:
    """The sectors of the image that cells play, each run as (title set,
    first, last). Two title sets in one place on the disc give the same: *The
    Shack*'s three list one copy of the film. A title set whose place isn't
    known is known by its number alone."""
    return tuple(
        (0, starts[c.vts] + c.start, starts[c.vts] + c.end)
        if c.vts in starts
        else (c.vts, c.start, c.end)
        for c in cells
    )


def _around(file: File, entry: LibraryEntry) -> Folder:
    """The folder in the library that holds `file`, listed as the library's
    answer lists it."""
    path = str(PurePosixPath(file.path).parent)
    for film in entry.folders:
        if film.path == path:
            return film
        for under in film.folders:
            if under.path == path:
                return Folder(
                    path=path,
                    mtime=under.mtime,
                    folders=[f for f in film.folders if f.path.startswith(f"{path}/")],
                    files=[f for f in film.files if f.path.startswith(f"{path}/")],
                )
    raise ValueError(f"{file.path} is in none of the film's folders")


def _weighed(
    copies: Sequence[Copy], entry: LibraryEntry, answers: Answers
) -> Step[list[str] | None]:
    """Why each of the job's transcodes can go, in their order: the library
    has one of the same disc title, the same or better. None where it lacks
    one, or one of the job's is better or can't be told."""
    check = Checks()
    paired = _paired(copies, entry, answers)
    if paired.needs or paired.value is None:
        return Step(None, paired.checks, paired.needs)
    encodings, hashes = {}, {}
    for copy, filed in zip(copies, paired.value, strict=True):
        assert copy.source is not None
        for file in (copy.transcode, filed, copy.source):
            encodings[file.path] = VideoEncoding.of(file)
        for file in (copy.transcode, filed):
            hashes[file.path] = StreamHashes(*_key(file))
    missing = answers.missing(frozenset([*encodings.values(), *hashes.values()]))
    if missing:
        return Step(None, needs=missing)

    def transcode(file: File) -> Transcode | None:
        encoding = answers[encodings[file.path]]
        streams = answers[hashes[file.path]]
        if isinstance(encoding, Encoding) and isinstance(streams, Streams):
            return Transcode(encoding, streams)
        return None

    reasons = []
    for copy, filed in zip(copies, paired.value, strict=True):
        assert copy.source is not None
        ours, theirs = transcode(copy.transcode), transcode(filed)
        source = answers[encodings[copy.source.path]]
        path = copy.transcode.path
        if ours is None or theirs is None or not isinstance(source, Encoding):
            check(Rule.CHOOSE, False, f"not measured beside {filed.path}", path=path)
            continue
        verdict = better(theirs, ours, source)
        passed = verdict.better in (Better.FILED, Better.SAME)
        said = {
            Better.FILED: "the better",
            Better.SAME: "the same",
            Better.JOB: "the lesser",
            Better.UNDECIDED: "not told from it",
        }[verdict.better]
        if check(
            Rule.CHOOSE, passed, f"{filed.path} is {said}: {verdict.why}", path=path
        ):
            reasons.append(f"{filed.path}, {said}, stays: {verdict.why}")
    if len(reasons) != len(copies):
        return Step(None, [c for c in check.checks if not c.passed])
    return Step(reasons, check.checks)


def _paired(
    copies: Sequence[Copy], entry: LibraryEntry, answers: Answers
) -> Step[list[File] | None]:
    """The library's transcode of each copy's disc title, in the copies'
    order: the one video whose length and chapters are the title's MKV's, as
    the copy's are, and no other copy's. None where one has none, or more
    than one."""
    check = Checks()
    videos = [
        _listed(file)
        for folder in entry.folders
        for file in folder.files
        if file.is_video
        # Its raw copies, which are no transcodes.
        and "raw" not in PurePosixPath(file.path).relative_to(folder.path).parts[:-1]
    ]
    probes = {file.path: VideoProbe(*_key(file)) for file in videos}
    missing = answers.missing(frozenset(probes.values()))
    if missing:
        return Step(None, needs=missing)
    lengths = {
        path: Video(duration=found.duration, chapters=found.chapters)
        for path, need in probes.items()
        if isinstance(found := answers[need], Probed)
    }
    fits = []
    for copy in copies:
        assert copy.source is not None
        source = copy.source.video
        assert isinstance(source, Video)
        fits.append(
            [
                f
                for f in videos
                if f.path in lengths and pairing(source, lengths[f.path])[0]
            ]
        )
    for copy, found in zip(copies, fits, strict=True):
        shared = [
            other.name
            for other, theirs in zip(copies, fits, strict=True)
            if other is not copy and {f.path for f in theirs} & {f.path for f in found}
        ]
        if len(found) != 1 or shared:
            names = ", ".join(f.name for f in found)
            check(
                Rule.CHOOSE,
                False,
                "the library has no transcode of its length and chapters"
                if not found
                else f"{names} could be {' and '.join(shared)}'s too"
                if shared
                else f"{names} each match its length and chapters",
                path=copy.transcode.path,
            )
    if check.checks:
        return Step(None, check.checks)
    return Step([found[0] for found in fits])
