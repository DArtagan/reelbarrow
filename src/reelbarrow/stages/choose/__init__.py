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
    (`DvdDisc.crc64`). Nothing about the titles' lengths tells two pressings of
    one edit apart.
  - The image is whole, and holds each of the job's MKVs, as pairing finds
    of an image's own (`DvdTitle.runs_of`).
  - A disc can have no CRC64 to give. Then the image is found by what it holds
    alone: each MKV's every stream is among those of the cells it would be
    (`TitleStreams`, `CellStreams`), which no other pressing's are.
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

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from reelbarrow.analyse import (
    DvdDisc,
    DvdTitle,
    File,
    MeasuredFile,
    Packets,
    Properties,
    Unmeasured,
    UnreadDisc,
    Video,
)
from reelbarrow.manifest import Manifest, RawForm
from reelbarrow.model import DeleteFile, Operation, Rename, Rule
from reelbarrow.needs import (
    Answers,
    CellStreams,
    DiscStructure,
    LibraryEntry,
    TitleStreams,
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
    Unidentified,
)

# A DVD's own subtitle tracks, as ffprobe names their codec.
PICTURES = "dvd_subtitle"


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
    identity = joined.identity
    if not entry.images or (isinstance(identity, Unidentified) and identity.disagree):
        return NotApplicable()
    check = Checks()
    if not entry.as_filed:
        # The fold of an entry from before reelbarrow, a rename among it.
        return Refused.because("the film's folder isn't the one a filing would make")
    crc64 = identity.crc64 if isinstance(identity, DiscIdentity) else None
    held = (
        _held_by_streams(raw, entry, answers)
        if crc64 is None
        else _held(raw, crc64, entry, answers)
    )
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
    return Found(NothingToAdd(operations, by_contents=crc64 is None), check.checks)


def _held(
    raw: RawCopy, crc64: str, entry: LibraryEntry, answers: Answers
) -> Outcome[list[str]]:
    """Why each of the job's MKVs can go, in their order: the library's image
    with the disc's CRC64 holds it. Refused where one isn't held, or no whole
    image is of this disc."""
    check = Checks()
    path = raw.folder.path
    found = _image_of(crc64, entry, path, answers)
    if not isinstance(found, Found):
        return found
    image, titles = found.value
    stretches, lacking = _stretches(raw, titles)
    if lacking:
        return Refused.because(f"{image.name}: {'; '.join(lacking)}", path)
    check(
        Rule.CHOOSE,
        True,
        f"{image.path} is this disc, CRC64 {crc64}, whole, and holds each "
        f"of the {len(stretches)} MKVs",
        path=path,
    )
    return Found([s.reason(image) for s in stretches], check.checks)


@dataclass(frozen=True)
class _Stretch:
    """One of the job's MKVs, and the cells of an image's title that are as long
    and have its chapters."""

    mkv: MeasuredFile
    title: DvdTitle
    first: int
    last: int

    def reason(self, image: File) -> str:
        """Why the MKV can go, the image holding it."""
        return (
            f"held by {image.path}, as disc title {self.title.disc_title}'s cells "
            f"{self.first + 1} to {self.last}"
        )

    @property
    def sectors(self) -> tuple[tuple[int, int], ...] | None:
        """The image's sectors it plays. None: where its title set lies wasn't
        read."""
        if self.title.start is None:
            return None
        place = self.title.place(self.first, self.last)
        return tuple((start, end) for _, start, end in place)


def _stretches(
    raw: RawCopy, titles: Sequence[DvdTitle]
) -> tuple[list[_Stretch], list[str]]:
    """Where an image of these titles would hold each of the job's MKVs, in
    their order, and what to say of each it has no one place for."""
    found = []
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
        found.append(_Stretch(mkv, *runs[0]))
    return found, lacking


def _held_by_streams(
    raw: RawCopy, entry: LibraryEntry, answers: Answers
) -> Outcome[list[str]]:
    """Why each of the job's MKVs can go, in their order, for a disc with no
    CRC64: a whole image in the library holds the same streams in the cells that
    are as long. An id would say only which disc it is, and this says what was
    asked of it, that the image has all the MKVs do.

    Reads the MKVs and those cells whole, so it is asked only of an image whose
    titles fit every MKV."""
    path = raw.folder.path
    structures = {
        image.path: DiscStructure(folder.path, folder.contents)
        for image in entry.images
        for folder in [entry.around(image)]
    }
    missing = answers.missing(frozenset(structures.values()))
    if missing:
        return Unanswered(missing)
    others = []
    fits: list[tuple[File, list[_Stretch], list[CellStreams]]] = []
    for image in entry.images:
        disc = answers[structures[image.path]].disc
        if not isinstance(disc, DvdDisc) or disc.titles is None:
            others.append(f"{image.name} isn't read as a DVD's")
            continue
        if disc.bytes_missing != 0:
            others.append(f"{image.name} isn't told to be whole")
            continue
        stretches, lacking = _stretches(raw, disc.titles)
        cells = [
            CellStreams.at_sectors(image, s.sectors)
            for s in stretches
            if s.sectors is not None
        ]
        if lacking or len(cells) != len(raw.files):
            others.append(
                f"{image.name}: "
                + ("; ".join(lacking) or "where its titles lie isn't read")
            )
            continue
        fits.append((image, stretches, cells))

    titles = {mkv.path: TitleStreams.of(mkv.listed) for mkv in raw.files}
    if fits:
        missing = answers.missing(
            frozenset([*titles.values(), *(c for _, _, cells in fits for c in cells)])
        )
        if missing:
            return Unanswered(missing)
    for image, stretches, cells in fits:
        unlike = [
            why
            for stretch, asked in zip(stretches, cells, strict=True)
            if (
                why := _unlike(
                    stretch.mkv, answers[titles[stretch.mkv.path]], answers[asked]
                )
            )
        ]
        if unlike:
            others.append(f"{image.name}: {'; '.join(unlike)}")
            continue
        check = Checks()
        count = len(stretches)
        check(
            Rule.CHOOSE,
            True,
            f"{image.path} is whole, and holds "
            f"{'the MKV' if count == 1 else f'each of the {count} MKVs'}, every video, "
            "audio, and subtitle stream the same: no id of the disc is needed",
            path=path,
        )
        return Found([s.reason(image) for s in stretches], check.checks)
    return Refused.because(
        "no CRC64 to find the disc's image by, and no image in the library is found "
        f"to hold the MKVs: {'; '.join(others)}",
        path,
    )


def _unlike(
    mkv: MeasuredFile, ours: Packets | Unmeasured, theirs: Packets | Unmeasured
) -> str | None:
    """Why an image's cells aren't found to hold an MKV; None where they do. A
    text track isn't looked for: a DVD's subtitles are pictures, so it is the
    closed captions, which MakeMKV reads out of the picture."""
    for measured in (ours, theirs):
        if isinstance(measured, Unmeasured):
            return f"{mkv.name} not compared: {measured.error}"
    assert isinstance(ours, Packets)
    assert isinstance(theirs, Packets)
    assert isinstance(mkv.video, Video)
    tracks = mkv.video.subtitles
    subtitles = [s for s in ours.streams if s.kind == "subtitle"]
    if tracks is None or len(tracks) != len(subtitles):
        return f"{mkv.name} not compared: its subtitle tracks aren't told apart"
    captions = [
        stream
        for track, stream in zip(tracks, subtitles, strict=True)
        if track.codec != PICTURES
    ]
    lacking = [s for s in theirs.lacks(ours) if s not in captions]
    if not lacking:
        return None
    counted = Counter(s.kind for s in lacking)
    said = " and ".join(f"{n} {kind}" for kind, n in counted.items())
    return (
        f"{mkv.name} isn't the same, {said} stream{'' if len(lacking) == 1 else 's'} "
        "of it not in the image"
    )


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
