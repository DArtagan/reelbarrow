"""Choose: a job's copies weighed against the library's copies of the same
places (*The planner's structure*, choose; *Any order*, in the design).

A job has nothing to add where the library holds its every copy, the same or
better: the library's stay and the job's are deleted, so the plan files
nothing and changes nothing in the library. Or its set of copies is the
better, and replaces the library's. In order:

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
    better is `transcodes.better`'s, a module beside this one.
- **One set the better** (`sets.weigh_sets`). A job that kept its disc whole,
  as a Blu-ray's backup or a DVD's image, where the library holds the same
  disc in the same form, or a DVD's MKVs, which the image holds. Whichever set
  is as good or better copy for copy is kept.

The library is read for what it holds of the film (`LibraryEntry`, the
answer lay out already has) and its files' measurements alone, never for
what a file in it says, such as `disc.json`, nor by what a file in it is
called.

Anything else leaves the plan as lay out made it, for the rules of the tiers
after these (`NotApplicable`). Where the second or third way was open to a job
and one of its copies failed it, a `choose` check says which and why
(`Refused`).
"""

from collections.abc import Sequence

from reelbarrow.analyse import (
    DvdDisc,
    DvdTitle,
    File,
    Properties,
    Unmeasured,
    UnreadDisc,
    Video,
)
from reelbarrow.manifest import Manifest, RawForm
from reelbarrow.model import DeleteFile, Operation, Rename, Rule
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    LibraryEntry,
    VideoPackets,
    VideoProperties,
)
from reelbarrow.stages import Checks, emptied
from reelbarrow.stages.choose.outcome import (
    Found,
    NotApplicable,
    NothingToAdd,
    Outcome,
    Refused,
    Replaces,
    Unanswered,
    job_deleted,
    tracks_of,
)
from reelbarrow.stages.choose.same import Same, compare, sides
from reelbarrow.stages.choose.sets import weigh_sets
from reelbarrow.stages.choose.transcodes import Better, better
from reelbarrow.stages.join import (
    Copy,
    DiscIdentity,
    Joined,
    RawCopy,
)


def choose(
    job: Manifest,
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    answers: Answers,
) -> Outcome[NothingToAdd | Replaces]:
    """The job's deletion, where the library holds its every copy, the same
    or better; or the operations that put its copies in the place of the
    library's, where they are."""
    same = _identical(operations, joined, entry, answers)
    if not isinstance(same, NotApplicable):
        return same
    if joined.raw is not None and joined.raw.form is not RawForm.MKV_TITLES:
        return weigh_sets(job, operations, joined, entry, answers)
    return _bettered(joined, entry, answers)


def _identical(
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    answers: Answers,
) -> Outcome[NothingToAdd | Replaces]:
    """Whether every copy lay out would file is already in the library at
    its place, each the same file. Not applicable where any isn't, or can't be
    compared: the rules after this one weigh it.

    Asks each pair's measurement, a video's and its library file's streams,
    any other file's and its library file's bytes, only once every copy has
    a library file at its place: a re-rip that adds anything the library
    lacks costs nothing more to plan."""
    pairs: list[tuple[File, File]] = []
    for move in (op for op in operations if isinstance(op, Rename)):
        ours, theirs = _file(joined, move.source), entry.file(move.target)
        if ours is None or theirs is None:
            return NotApplicable()
        pairs.append((ours, theirs.listed))
    # A copy lay out doesn't place, one classify couldn't, is weighed by
    # nothing here.
    if {c.transcode.path for c in joined.copies} - {ours.path for ours, _ in pairs}:
        return NotApplicable()
    if not pairs:
        return NotApplicable()
    asked = [sides(ours, theirs) for ours, theirs in pairs]
    compared = compare(asked, answers)
    if isinstance(compared, Unanswered):
        return compared
    if not all(isinstance(result, Same) for result in compared):
        return NotApplicable()
    check = Checks()
    folders = ", ".join(f.path for f in entry.folders)
    check(
        Rule.LIBRARY,
        True,
        f"{folders} holds this disc already, every copy the same: nothing is "
        "filed, and the library is unchanged",
    )
    for (ours, theirs), (one, _) in zip(pairs, asked, strict=True):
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
    reasons = {
        ours.path: f"the same as {theirs.path}, which stays" for ours, theirs in pairs
    }
    return Found(NothingToAdd(job_deleted(operations, joined, reasons)), check.checks)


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


def _bettered(
    joined: Joined, entry: LibraryEntry, answers: Answers
) -> Outcome[NothingToAdd | Replaces]:
    """Whether the library holds the disc's image and a transcode as good or
    better of each of the job's, a job whose raw copy is MKVs alone.

    Asks in turn, each once the one before is found: the library's images,
    the structure of the one of this disc, its videos' lengths, and last the
    streams of those paired, which read whole files."""
    raw = joined.raw
    if raw is None or raw.form is not RawForm.MKV_TITLES or not joined.paired:
        # Another form of raw copy, or a job whose own checks have failed.
        return NotApplicable()
    if not entry.images or not isinstance(joined.identity, DiscIdentity):
        return NotApplicable()
    check = Checks()
    if not entry.as_filed:
        # The fold of an entry from before reelbarrow, a rename among it.
        return Refused.because("the film's folder isn't the one a filing would make")
    held = _held(raw, joined.identity, entry, answers)
    if not isinstance(held, Found):
        return held
    check.extend(held.checks)
    weighed = _weighed(joined.copies, entry, answers)
    if not isinstance(weighed, Found):
        return weighed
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
    return Found(NothingToAdd(operations), check.checks)


def _held(
    raw: RawCopy, identity: DiscIdentity, entry: LibraryEntry, answers: Answers
) -> Outcome[list[str]]:
    """Why each of the job's MKVs can go, in their order: the library's image
    of the same disc holds it. Refused where one isn't held, or no whole image
    is of this disc."""
    check = Checks()
    path = raw.folder.path
    if identity.crc64 is None:
        return Refused.because("no CRC64 to find the disc's image by", path)
    found = _image_of(identity.crc64, entry, path, answers)
    if not isinstance(found, Found):
        return found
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
        return Refused.because(f"{image.name}: {'; '.join(lacking)}", path)
    check(
        Rule.CHOOSE,
        True,
        f"{image.path} is this disc, CRC64 {identity.crc64}, whole, and holds each "
        f"of the {len(reasons)} MKVs",
        path=path,
    )
    return Found(reasons, check.checks)


def _image_of(
    crc64: str, entry: LibraryEntry, raw: str, answers: Answers
) -> Outcome[tuple[File, list[DvdTitle]]]:
    """The library's whole image of the disc with this CRC64, and its titles.
    Refused where it has none, about the job's raw folder, `raw`."""
    asked = {}
    for image in entry.images:
        folder = entry.around(image)
        asked[image.path] = DiscStructure(folder.path, folder.contents)
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Unanswered(missing)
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
            return Found((image, disc.titles))
    return Refused.because(
        f"no whole image of this disc, CRC64 {crc64}, in the library: "
        + "; ".join(others),
        raw,
    )


def _weighed(
    copies: Sequence[Copy], entry: LibraryEntry, answers: Answers
) -> Outcome[list[str]]:
    """Why each of the job's transcodes can go, in their order: the library
    has one of the same disc title, the same or better. Refused where it lacks
    one, or one of the job's is better or can't be told."""
    check = Checks()
    paired = _paired(copies, entry, answers)
    if not isinstance(paired, Found):
        return paired
    asked = [VideoPackets.of(filed) for filed, _ in paired.value]
    missing = answers.missing(frozenset(asked))
    if missing:
        return Unanswered(missing)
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
        verdict = better(Video.of(properties, packets), copy.video, tracks_of(copy))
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
        return Refused([c for c in check.checks if not c.passed])
    return Found(reasons, check.checks)


def _source_of(copy: Copy) -> Video:
    """The raw MKV a copy was made from, measured: paired, so it was."""
    assert copy.source is not None
    assert isinstance(copy.source.video, Video)
    return copy.source.video


def _paired(
    copies: Sequence[Copy], entry: LibraryEntry, answers: Answers
) -> Outcome[list[tuple[File, Properties]]]:
    """The library's transcode of each copy's disc title, and its properties,
    in the copies' order: the one video whose length and chapters are the
    title's MKV's, as the copy's are, and no other copy's. Refused where one has
    none, or more than one."""
    check = Checks()
    asked = {file.path: VideoProperties.of(file) for file in entry.transcodes}
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Unanswered(missing)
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
        return Refused(check.checks)
    return Found([found[0] for found in fits])
