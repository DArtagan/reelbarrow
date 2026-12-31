"""Choose: a job's copies weighed against the library's copies of the same
places (*The planner's structure*, choose; *Any order*, in the design).

Built for a job that has nothing to add: the library holds its every copy,
the same or better. The library's copies stay and the job's are deleted, so
the plan files nothing and changes nothing in the library. Two ways a job
has nothing to add, in order:

- **Every copy the same** (`_identical`). Each place a copy would be filed
  at is its place in the library, so a copy competes with the library's
  file at its target. Two files are the same by what they hold, never by
  name or size: a video by every stream's packets (`VideoPackets`), so a
  copy whose audio differs isn't taken for one whose video alone matches,
  and any other file, a raw image among them, by its bytes (`FileHash`).
  Filing's edit writes tags and flags, never packets.
- **Every copy bettered** (`_bettered`). A job that ripped its DVD to MKVs
  alone, where the library holds the disc's image and a transcode as good or
  better of each title the job transcoded.
  - The image is of the job's disc by its CRC64, the one id such a job has
    (`DvdDisc.crc64`). Required, since nothing about the titles tells two
    pressings of one edit apart.
  - The image is whole, and holds each of the job's MKVs, as pairing finds
    of an image's own (`DvdTitle.runs_of`).
  - Each transcode has one of the library's, of the same disc title by its
    length and chapters, and no two have the same one. Which of the two is
    better is `transcodes.better`'s, the module beside this one.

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

from reelbarrow.analyse import (
    DvdDisc,
    DvdTitle,
    File,
    Hash,
    Packets,
    Properties,
    Unmeasured,
    UnreadDisc,
    Video,
)
from reelbarrow.manifest import RawForm
from reelbarrow.model import DeleteFile, DeleteFolder, Operation, Rename, Rule, Step
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    FileHash,
    LibraryEntry,
    VideoPackets,
    VideoProperties,
)
from reelbarrow.stages import Checks, emptied
from reelbarrow.stages.choose.transcodes import Better, better
from reelbarrow.stages.join import (
    Copy,
    DiscIdentity,
    Joined,
    RawCopy,
)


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
        pairs.append((ours, theirs.listed))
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
            Rule.CHOOSE,
            True,
            f"{theirs.path}: "
            + (
                "every stream's packets the same"
                if isinstance(one, VideoPackets)
                else "byte for byte"
            ),
            path=ours.path,
        )
    return Step(NothingToAdd(_deleted(operations, pairs)), check.checks)


def _needs(pair: tuple[File, File]) -> tuple[VideoPackets | FileHash, ...]:
    """What says whether the two are the same: a video's packets, since
    filing edits its tags, else the bytes."""
    ours, theirs = pair
    if ours.is_video and theirs.is_video:
        return VideoPackets.of(ours), VideoPackets.of(theirs)
    return FileHash.of(ours), FileHash.of(theirs)


def _same(one: object, other: object) -> bool:
    """Both measured, and the same."""
    if isinstance(one, Packets) and isinstance(other, Packets):
        return one.same_as(other)
    if isinstance(one, Hash) and isinstance(other, Hash):
        return one == other
    return False


def _file(joined: Joined, path: str) -> File | None:
    """The job's file at `path`, as its listing found it."""
    folders = [joined.completed] if joined.completed is not None else []
    if joined.raw is not None:
        folders.append(joined.raw.folder)
    for folder in folders:
        found = folder.file(path)
        if found is not None:
            return found.listed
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
    if not entry.images or not isinstance(joined.identity, DiscIdentity):
        return Step(None)
    check = Checks()
    if not entry.as_filed:
        # The fold of an entry from before reelbarrow, a rename among it.
        return _not(check, "the film's folder isn't the one a filing would make")
    held = _held(raw, joined.identity, entry, answers)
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


def _not[T](check: Checks, why: str, path: str | None = None) -> Step[T | None]:
    """The job weighed no further, and why."""
    check(Rule.CHOOSE, False, why, path=path)
    return Step(None, check.checks)


def _held(
    raw: RawCopy, identity: DiscIdentity, entry: LibraryEntry, answers: Answers
) -> Step[list[str] | None]:
    """Why each of the job's MKVs can go, in their order: the library's image
    of the same disc holds it. None where one isn't held, or no whole image
    is of this disc."""
    check = Checks()
    path = raw.folder.path
    if identity.crc64 is None:
        return _not(check, "no CRC64 to find the disc's image by", path)
    found = _image_of(identity.crc64, entry, answers)
    if found.needs:
        return Step(None, needs=found.needs)
    if isinstance(found.value, str):
        return _not(check, found.value, path)
    image, titles = found.value
    reasons = []
    lacking = []
    for mkv in raw.files:
        assert isinstance(mkv.video, Video)
        # Each run of a title's cells that is it.
        runs = [
            (title, first, last)
            for title in titles
            for first, last in title.runs_of(mkv.video)
        ]
        places = {title.place(first, last) for title, first, last in runs}
        if len(places) != 1:
            lacking.append(
                f"{mkv.name} fits "
                + (
                    f"{len(places)} places of the image that differ"
                    if places
                    else "none of the image's titles"
                )
            )
            continue
        title, first, last = runs[0]
        reasons.append(
            f"held by {image.path}, as disc title {title.disc_title}'s cells "
            f"{first + 1} to {last}"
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


def _image_of(
    crc64: str, entry: LibraryEntry, answers: Answers
) -> Step[tuple[File, list[DvdTitle]] | str]:
    """The library's whole image of the disc with this CRC64, and its titles;
    or why it has none."""
    asked = {}
    for image in entry.images:
        folder = entry.around(image)
        asked[image.path] = DiscStructure(folder.path, folder.contents)
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Step("not measured", needs=missing)
    others = []
    for image in entry.images:
        disc = answers[asked[image.path]].disc
        if not isinstance(disc, DvdDisc):
            why = disc.error if isinstance(disc, UnreadDisc) else "not a DVD's"
            others.append(f"{image.name} not read: {why}")
        elif disc.crc64 is None:
            why = disc.directory_unread or "its directory not measured"
            others.append(f"{image.name} not read: {why}")
        elif disc.crc64 != crc64:
            others.append(f"{image.name}'s is {disc.crc64}")
        elif disc.bytes_missing != 0:
            others.append(
                f"{image.name} is this disc's, and ends {disc.bytes_missing:,} "
                "bytes short"
            )
        elif disc.titles is None:
            others.append(
                f"{image.name} is this disc's, and its titles not read: "
                f"{disc.titles_unread}"
            )
        else:
            return Step((image, disc.titles))
    return Step(
        f"no whole image of this disc, CRC64 {crc64}, in the library: "
        + "; ".join(others)
    )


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
    asked = [VideoPackets.of(filed) for filed, _ in paired.value]
    missing = answers.missing(frozenset(asked))
    if missing:
        return Step(None, needs=missing)
    reasons = []
    for copy, (filed, properties), need in zip(
        copies, paired.value, asked, strict=True
    ):
        packets = answers[need]
        path = copy.transcode.path
        if isinstance(packets, Unmeasured):
            why = f"{filed.path} not measured: {packets.error}"
            check(Rule.CHOOSE, False, why, path=path)
            continue
        verdict = better(Video.of(properties, packets), copy.video, _source_of(copy))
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


def _source_of(copy: Copy) -> Video:
    """The raw MKV a copy was made from, measured: paired, so it was."""
    assert copy.source is not None
    assert isinstance(copy.source.video, Video)
    return copy.source.video


def _paired(
    copies: Sequence[Copy], entry: LibraryEntry, answers: Answers
) -> Step[list[tuple[File, Properties]] | None]:
    """The library's transcode of each copy's disc title, and its properties,
    in the copies' order: the one video whose length and chapters are the
    title's MKV's, as the copy's are, and no other copy's. None where one has
    none, or more than one."""
    check = Checks()
    asked = {file.path: VideoProperties.of(file) for file in entry.transcodes}
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Step(None, needs=missing)
    videos = [
        (file.listed, properties)
        for file in entry.transcodes
        if isinstance(properties := answers[asked[file.path]], Properties)
    ]
    fits = [
        [
            (file, properties)
            for file, properties in videos
            if _source_of(copy).is_source_of(properties)[0]
        ]
        for copy in copies
    ]
    for copy, found in zip(copies, fits, strict=True):
        paths = {file.path for file, _ in found}
        shared = [
            other.name
            for other, theirs in zip(copies, fits, strict=True)
            if other is not copy and paths & {file.path for file, _ in theirs}
        ]
        if len(found) != 1 or shared:
            said = ", ".join(file.name for file, _ in found)
            check(
                Rule.CHOOSE,
                False,
                "the library has no transcode of its length and chapters"
                if not found
                else f"{said} could be {' and '.join(shared)}'s too"
                if shared
                else f"{said} each match its length and chapters",
                path=copy.transcode.path,
            )
    if check.checks:
        return Step(None, check.checks)
    return Step([found[0] for found in fits])
