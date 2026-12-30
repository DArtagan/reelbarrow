"""Join: what a job's unit holds, as copies, its raw copy, and its disc.

One `Copy` for each video the completed folder holds: the disc title it is a
transcode of, its raw source where the raw copy is MKVs, and the TheDiscDB
label of the entry matching its disc title in number and length. Beside
them, the raw folder that is the job's, the disc's identity, and
TheDiscDB's reply for it. No later stage goes back to the manifest or the
analysis for what is here.

A transcode is raw title X by the raw's form (*Confidence*): a DVD's MKV
that equals it in length and chapters, one to one; a DVD image's title the
manifest's `titles` pair it with, through its MKV, which equals the
transcode and is one unbroken run of the title's cells; a Blu-ray playlist
the manifest's `titles` pair it with, whose transcode HandBrake predicts at
its length.

A failed job that left no file is joined apart (`nothing_to_file`): there is
no copy to make of it, and the folders it names are leftovers. A job with
no file on the share at all is the `nothing_left` stage's.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath
from typing import assert_never

from reelbarrow import thediscdb
from reelbarrow.analyse import (
    BlurayDisc,
    DvdCell,
    DvdDisc,
    File,
    Folder,
    Measured,
    MeasuredFile,
    MeasuredRawFolder,
    Playlist,
    UnreadDisc,
    Video,
)
from reelbarrow.analyse import DvdTitle as ImageTitle
from reelbarrow.intake import FoundBy
from reelbarrow.manifest import (
    CheckState,
    Disc,
    Manifest,
    RawForm,
    State,
    Title,
    TitleReason,
)
from reelbarrow.model import (
    BlurayPlaylist,
    Check,
    DiscTitle,
    DvdTitle,
    ExtractedTitle,
    Rule,
    Step,
)
from reelbarrow.needs import Answers, DiscLabels
from reelbarrow.stages import Checks
from reelbarrow.thediscdb import Label, ReleaseRecord, Reply

# A DVD title's MKV and its transcode, in length and at each chapter's start
# (*Confidence*, a transcode is raw title X). MakeMKV's MKV is HandBrake's
# source, and a transcode's length equals its MKV's to the millisecond (E33).
PAIRING_TOLERANCE = 0.25
# HandBrake drops a chapter that starts this close to a title's end, from an
# MKV as from a Blu-ray playlist (E35): job 34's MKV has one at 1.03 s before
# its end, and its transcode, of equal length, doesn't.
HANDBRAKE_LAST_CHAPTER = 1.5
# A Blu-ray transcode's video against the length HandBrake's is predicted at
# from its playlist (*Confidence*): within two frames on 22 transcodes (E35).
# The video's own length, not the file's: a Matroska file is as long as its
# longest stream, and job 25's `title_26.mkv` runs its audio 0.25 s past its
# video, as every re-encode of that playlist does.
BLURAY_PAIRING_TOLERANCE = 0.15
# An entry matching a disc title by number is its label only where its length
# agrees too (*Extras*, in the design). On our 47 Blu-rays TheDiscDB knows, 20
# of 219 playlist entries didn't agree. Each one labelled something other than
# what plays: a menu loop's one pass, a play-all's parts, or a feature 13
# minutes shorter.
# TheDiscDB keeps whole seconds, cut rather than rounded: Dredd's 00452.mpls
# plays 867.909 s and is 0:14:27 there. So a disc title agrees when its length,
# cut the same way, is within a second.
LABEL_LENGTH_TOLERANCE = 1
# What a Blu-ray backup's folder holds at its top (*What a raw folder holds*):
# the disc's structure, the AACS data MakeMKV moved aside, and the stamp. The
# stamp is the raw copy's record from before the manifest held it, and
# `disc.json` supersedes it.
BACKUP_FOLDERS = frozenset({"BDMV", "CERTIFICATE", "MAKEMKV"})
STAMP = "arm-job.json"
# The folder of a DVD image's raw copy that holds the MKVs MakeMKV extracted
# from the image, which HandBrake transcoded (*What a raw folder holds*).
EXTRACTED = "titles"
# A cell this small holds no frame: MakeMKV counts it among a title's kept
# cells, and its MKV has nothing of it, so the title's TheDiscDB length
# counts it. The Shack's (job 127) are 7 and 17 sectors, and with them the
# length gives MakeMKV's own on 74 of the 79 titles whose log is kept
# (2026-12-20). The smallest cell an MKV holds on the share's images is 73.
FRAMELESS_SECTORS = 20
# A DVD title of still pictures: its MKV holds a frame for each of its cells
# and no more, where a title of video runs for its cells' seconds. Of the
# share's 159 extracted MKVs two are, at 0.0004 and 0.03 s a cell; the next
# is 30 s a cell (2026-12-20). A frame is a 25th of a second at the longest,
# PAL's.
STILL_FRAME = 1 / 25


@dataclass(frozen=True)
class Copy:
    """A disc title as one file holds it: so far, a transcode in the job's
    completed folder, measured. A video that couldn't be measured is no copy:
    the completed folder's check names it, and the plan goes to review."""

    # Its file, by path and name: what it measured is `video`.
    transcode: File
    video: Video
    # The disc title it is a transcode of; None until paired.
    title: DiscTitle | None = None
    # Its raw MKV, where the raw copy is MKVs.
    source: MeasuredFile | None = None
    # TheDiscDB's label for its disc title, and the entry that gave it.
    label: Label | None = None
    label_entry: str | None = None

    @property
    def name(self) -> str:
        return self.transcode.name


@dataclass(frozen=True)
class RawCopy:
    """The job's raw folder: MKVs written while it ran, or a Blu-ray backup
    its manifest records."""

    folder: MeasuredRawFolder
    form: RawForm

    @property
    def files(self) -> Sequence[MeasuredFile]:
        return self.folder.files

    @property
    def top(self) -> list[str]:
        """The paths at the folder's top: a backup's, moved whole."""
        top = PurePosixPath(self.folder.path)
        entries = [f.path for f in self.folder.folders] + [
            f.path for f in self.folder.files
        ]
        return sorted(p for p in entries if PurePosixPath(p).parent == top)


@dataclass(frozen=True)
class DiscIdentity:
    """Which disc a job's raw copy is (*Disc identity*, in the design).

    TheDiscDB's content hash where there is one, the producer's from the disc
    or reelbarrow's from the raw copy; ARM's CRC64 for a DVD with neither, as
    one ripped to MKVs alone before the producer recorded the hash.
    """

    # TheDiscDB's content hash it is filed under, as ripped or from the raw
    # copy; None for a DVD known by its CRC64 alone.
    content_hash: str | None
    # ARM's CRC64 for a DVD, kept beside the content hash as its own record.
    crc64: str | None
    # How it was decided, for a person.
    detail: str

    def __post_init__(self) -> None:
        if not self.content_hash and not self.crc64:
            raise ValueError("a disc is identified by its content hash or CRC64")

    @property
    def folder_id(self) -> str:
        """The id in braces that ends its folder's name in `raw/`."""
        if self.content_hash:
            return f"thediscdb-{self.content_hash}"
        return f"dvd-{self.crc64}"


@dataclass(frozen=True)
class Unidentified:
    """A disc with neither id, or whose content hashes disagree, which is a
    person's to look into."""

    detail: str


@dataclass(frozen=True)
class Joined:
    copies: list[Copy]
    # The completed folder, whose emptying is a leftover once every file in
    # it has moved: its paths alone.
    completed: Folder | None
    # None: no raw copy that can be planned yet; the checks say why.
    raw: RawCopy | None
    # Every copy paired with its disc title, and every raw MKV with a copy.
    paired: bool
    # The manifest's titles were compared for wholes and parts
    # (`raw.titles_compared`), so no two kept titles are a whole and its parts.
    titles_compared: bool
    identity: DiscIdentity | Unidentified
    # TheDiscDB's release records of the disc: none where it doesn't know
    # the disc, or the disc has no content hash to ask by.
    records: list[ReleaseRecord] = field(default_factory=list)


@dataclass(frozen=True)
class Leftovers:
    # Each folder of a failed job's, every one empty of files.
    folders: list[Folder]


def join(job: Manifest, analysis: Measured, answers: Answers) -> Step[Joined | None]:
    """Needs TheDiscDB's reply for the disc's content hash, where it has
    one; None until it is answered. `analysis` is `job`'s, measured
    (`stages.measure`)."""
    check = Checks()
    check(Rule.STATE, job.state is State.SUCCEEDED, f"the job {job.state}")
    check.extend(_recorded_paths(analysis))

    copies: list[Copy] = []
    completed = analysis.completed
    if completed is not None:
        videos = [f for f in completed.files if f.is_video]
        others = [f.name for f in completed.files if not f.is_video]
        unread = [f.name for f in videos if not isinstance(f.video, Video)]
        check(
            Rule.COMPLETED_FOLDER,
            bool(videos) and not others and not unread,
            f"{len(videos)} videos"
            + (f"; besides them {', '.join(others)}" if others else "")
            + (f"; not measured: {', '.join(unread)}" if unread else ""),
            path=completed.path,
        )
        copies = [
            Copy(transcode=f, video=f.video)
            for f in videos
            if isinstance(f.video, Video)
        ]
    else:
        check(Rule.COMPLETED_FOLDER, False, "none to file")

    identity = disc_identity(job, analysis)
    check(Rule.DISC_IDENTITY, isinstance(identity, DiscIdentity), identity.detail)
    raw = check.take(_raw(job, analysis))
    copies, paired = check.take(_pair(job, raw, copies))

    records: list[ReleaseRecord] = []
    content_hash = identity.content_hash if isinstance(identity, DiscIdentity) else None
    if content_hash:
        labels = DiscLabels(content_hash)
        if labels not in answers:
            return Step(None, check.checks, frozenset({labels}))
        records = check.take(_thediscdb(content_hash, answers[labels]))
        copies = _labelled(copies, thediscdb.agreed(records))

    return Step(
        Joined(
            copies=copies,
            completed=completed,
            raw=raw,
            paired=paired,
            titles_compared=job.raw is not None and bool(job.raw.titles_compared),
            identity=identity,
            records=records,
        ),
        check.checks,
    )


def nothing_to_file(job: Manifest, analysis: Measured) -> Step[Leftovers] | None:
    """A failed job's folders, if there are any and none holds a file;
    None for any other job. A failed job with no folder on the share has
    nothing to delete, and nothing left (`stages.nothing_left`).

    Only a failed job: one that succeeded and left nothing made its output
    somewhere no manifest says, which is a person's to look into. Only the
    folders the manifest names, and the raw folders intake found for it, are
    looked at: a folder last changed while the job ran but named otherwise,
    such as its `transcode/` folder, is a leftover nothing here can see.

    Its state is final, so nothing more of the job's will be put in them. A
    later job can be given the same folder, as jobs 2 and 3 were, and the
    analysis holds each folder's modification time, which the executor
    compares before filing, so one written into since planning isn't
    deleted."""
    if job.state is not State.FAILED:
        return None
    folders: list[Folder] = [analysis.completed] if analysis.completed else []
    folders += analysis.raw
    if not folders or any(folder.files for folder in folders):
        return None
    check = Checks()
    check(Rule.STATE, True, "the job failed, and left no file")
    check.extend(_recorded_paths(analysis, failed=True))
    check(Rule.LEFTOVERS, True, f"empty: {', '.join(f.path for f in folders)}")
    return Step(Leftovers(folders=folders), check.checks)


def _recorded_paths(analysis: Measured, *, failed: bool = False) -> list[Check]:
    """Whether every path the manifest records is on the share. One the
    share won't say the state of fails it too: it may hold files.

    A failed job's path that isn't there passes, `failed`: its state is
    final, so nothing of it is lost, and nothing is there to delete. ARM
    records a raw folder before it makes it, and job 119's `mkdir` failed
    on its name, so the folder its record names never was."""
    problems = []
    if analysis.missing and not failed:
        problems.append(f"not on the share: {', '.join(analysis.missing)}")
    if analysis.unreadable:
        problems.append(
            "the share won't say whether these are there: "
            + ", ".join(analysis.unreadable)
        )
    fine = "every path the manifest records is on the share"
    if analysis.missing and failed:
        fine = (
            "the failed job's folders not on the share have nothing to "
            f"delete: {', '.join(analysis.missing)}"
        )
    return [
        Check(
            rule=Rule.RECORDED_PATHS,
            passed=not problems,
            detail="; ".join(problems) or fine,
        )
    ]


def _raw(job: Manifest, analysis: Measured) -> Step[RawCopy | None]:
    """The job's raw copy, if it is one that can be planned: MKVs alone,
    written while the job ran, or a whole Blu-ray backup its manifest
    records."""
    check = Checks()
    if job.raw is not None:
        if job.raw.form is RawForm.BLURAY_BACKUP:
            return _backup(job, analysis)
        if job.raw.form is RawForm.DVD_IMAGE:
            return _image(job, analysis)
        check(
            Rule.RAW_COPY,
            False,
            f"a recorded {job.raw.form} isn't planned yet",
            path=job.raw.folder.path,
        )
        return Step(None, check.checks)
    found = [f for f in analysis.raw if f.found is FoundBy.WRITTEN_DURING_RUN]
    if not check(
        Rule.RAW_COPY,
        len(found) == 1,
        path=found[0].path if len(found) == 1 else None,
        detail="no MKV was written while the job ran"
        if not found
        else (
            f"MKVs written while the job ran in {len(found)} folders: "
            + ", ".join(f.path for f in found)
            if len(found) > 1
            else "written while the job ran"
        ),
    ):
        return Step(None, check.checks)
    (folder,) = found
    files = folder.files
    unpaired = [
        f.name
        for f in files
        if not isinstance(f.video, Video)
        or PurePosixPath(f.path).suffix.lower() != ".mkv"
    ]
    if not check(
        Rule.RAW_FOLDER,
        bool(files) and not unpaired and not folder.folders,
        path=folder.path,
        detail=f"{len(files)} MKVs"
        + (f"; besides them {', '.join(unpaired)}" if unpaired else "")
        + (
            f"; folders {', '.join(f.path for f in folder.folders)}"
            if folder.folders
            else ""
        ),
    ):
        return Step(None, check.checks)
    return Step(RawCopy(folder, RawForm.MKV_TITLES), check.checks)


def _backup(job: Manifest, analysis: Measured) -> Step[RawCopy | None]:
    """A Blu-ray backup the manifest records: whole as far as its checks can
    still say (`Check.whole_enough`), the disc's structure at its top and
    nothing else, and its playlists read. Whether the manifest records its
    titles is pairing's to say."""
    assert job.raw is not None
    check = Checks()
    folder = check.take(_recorded_folder(job, analysis))
    if folder is None:
        return Step(None, check.checks)
    sizes, hashes = job.raw.check.sizes, job.raw.check.hashes
    lost = (
        ", the hash check's result not kept"
        if sizes is CheckState.PASSED and hashes is CheckState.NOT_RUN
        else ""
    )
    if not check(
        Rule.RAW_COPY,
        job.raw.check.whole_enough,
        f"a Blu-ray backup, recorded: sizes {sizes}, hashes {hashes}{lost}",
        path=folder.path,
    ):
        return Step(None, check.checks)
    raw = RawCopy(folder, RawForm.BLURAY_BACKUP)
    names = [PurePosixPath(p).name for p in raw.top]
    folders = {PurePosixPath(f.path).name for f in folder.folders} & set(names)
    unknown = [
        n for n in names if n not in (BACKUP_FOLDERS if n in folders else {STAMP})
    ]
    disc = folder.disc
    playlists = disc.playlists if isinstance(disc, BlurayDisc) else None
    why = (f"; besides them {', '.join(unknown)}" if unknown else "") + (
        ""
        if playlists is not None
        else f"; not read: {disc.error}"
        if isinstance(disc, UnreadDisc)
        else "; not read"
    )
    if not check(
        Rule.RAW_FOLDER,
        "BDMV" in folders and not unknown and playlists is not None,
        f"{', '.join(names)}"
        + (f": {len(playlists)} playlists" if playlists is not None else "")
        + why,
        path=folder.path,
    ):
        return Step(None, check.checks)
    return Step(raw, check.checks)


def _recorded_folder(
    job: Manifest, analysis: Measured
) -> Step[MeasuredRawFolder | None]:
    """The raw folder the manifest records, as the analysis found it."""
    assert job.raw is not None
    check = Checks()
    found = [f for f in analysis.raw if f.found is FoundBy.RECORDED]
    if not found:
        # Its folder isn't on the share, which `recorded paths` says.
        path = job.raw.folder.path
        check(Rule.RAW_COPY, False, f"{path} isn't on the share", path=path)
        return Step(None, check.checks)
    (folder,) = found
    return Step(folder, check.checks)


def _image(job: Manifest, analysis: Measured) -> Step[RawCopy | None]:
    """A DVD image the manifest records: whole by both its checks, the image
    and its `titles/` at its top and nothing else but a stamp, and its
    titles read. The copy is whole only where both checks passed: an image
    is checked as it is ripped, so neither is left `not_run` by a record
    written afterwards, as a Blu-ray's `hashes` can be."""
    assert job.raw is not None
    check = Checks()
    folder = check.take(_recorded_folder(job, analysis))
    if folder is None:
        return Step(None, check.checks)
    sizes, hashes = job.raw.check.sizes, job.raw.check.hashes
    if not check(
        Rule.RAW_COPY,
        sizes is CheckState.PASSED and hashes is CheckState.PASSED,
        f"a DVD image, recorded: sizes {sizes}, hashes {hashes}",
        path=folder.path,
    ):
        return Step(None, check.checks)
    raw = RawCopy(folder, RawForm.DVD_IMAGE)
    image = job.raw.image.path if job.raw.image is not None else None
    names = [PurePosixPath(p).name for p in raw.top]
    folders = {PurePosixPath(f.path).name for f in folder.folders} & set(names)
    unknown = [
        PurePosixPath(p).name
        for p in raw.top
        if p != image
        and not (PurePosixPath(p).name == EXTRACTED and EXTRACTED in folders)
        and not (PurePosixPath(p).name == STAMP and STAMP not in folders)
    ]
    disc = folder.disc
    titles = disc.titles if isinstance(disc, DvdDisc) else None
    why = (
        (f"; besides them {', '.join(unknown)}" if unknown else "")
        + ("" if image in raw.top else "; the recorded image isn't at its top")
        + (
            ""
            if titles is not None
            else f"; titles not read: {disc.titles_unread}"
            if isinstance(disc, DvdDisc) and disc.titles_unread
            else f"; not read: {disc.error}"
            if isinstance(disc, UnreadDisc)
            else "; its titles not read"
        )
    )
    if not check(
        Rule.RAW_FOLDER,
        image in raw.top and not unknown and titles is not None,
        f"{', '.join(names)}"
        + (f": {len(titles)} titles" if titles is not None else "")
        + why,
        path=folder.path,
    ):
        return Step(None, check.checks)
    return Step(raw, check.checks)


def _pair(
    job: Manifest, raw: RawCopy | None, copies: list[Copy]
) -> Step[tuple[list[Copy], bool]]:
    """Each copy with the disc title it is a transcode of, by the raw's
    form; and whether every copy, and every raw MKV, was paired."""
    if raw is None:
        return Step((copies, False))
    if raw.form is RawForm.BLURAY_BACKUP:
        return _pair_playlists(job, raw, copies)
    if raw.form is RawForm.DVD_IMAGE:
        return _pair_image(job, raw, copies)
    return _pair_mkvs(raw, copies)


def _pair_mkvs(raw: RawCopy, copies: list[Copy]) -> Step[tuple[list[Copy], bool]]:
    """Each transcode with the one MKV that equals it in length and
    chapters, one to one."""
    check = Checks()
    files = raw.files
    candidates: dict[str, list[tuple[MeasuredFile, tuple[bool, str]]]] = {}
    for copy in copies:
        candidates[copy.name] = [
            (mkv, pairing(mkv.video, copy.video))
            for mkv in files
            if isinstance(mkv.video, Video)
        ]
    # Each MKV, and the transcodes it equals.
    sources = {
        mkv.path: [
            name
            for name, found in candidates.items()
            for other, (paired, _) in found
            if paired and other.path == mkv.path
        ]
        for mkv in files
    }
    paired_all = True
    out: list[Copy] = []
    for copy in copies:
        found = candidates[copy.name]
        matches = [(mkv, detail) for mkv, (paired, detail) in found if paired]
        if len(matches) == 1 and sources[matches[0][0].path] == [copy.name]:
            ((mkv, detail),) = matches
            check(
                Rule.PAIRING,
                True,
                f"{mkv.name} is its source: {detail}",
                path=copy.transcode.path,
            )
            out.append(replace(copy, source=mkv, title=ExtractedTitle(mkv.name)))
            continue
        paired_all = False
        if len(found) == 1 and not matches:
            # One MKV, and it isn't the source: what differs is the reason.
            ((mkv, (_, detail)),) = found
            check(
                Rule.PAIRING,
                False,
                f"{mkv.name} is its source: {detail}",
                path=copy.transcode.path,
            )
        elif not matches:
            check(
                Rule.PAIRING,
                False,
                f"none of the {len(found)} MKVs is its source",
                path=copy.transcode.path,
            )
        else:
            check(
                Rule.PAIRING,
                False,
                ", ".join(mkv.name for mkv, _ in matches)
                + " each equal it, or one is another's too",
                path=copy.transcode.path,
            )
        out.append(copy)
    # An MKV no transcode equals, beside copies all paired: a copy that
    # failed has said why already.
    unused = [mkv for mkv in files if not sources[mkv.path]]
    if paired_all:
        for mkv in unused:
            check(Rule.PAIRING, False, "no transcode of it", path=mkv.path)
    return Step((out, paired_all and not unused), check.checks)


def _pair_playlists(
    job: Manifest, raw: RawCopy, copies: list[Copy]
) -> Step[tuple[list[Copy], bool]]:
    """Each transcode with the playlist the manifest's titles give it, its
    length within two frames of HandBrake's predicted from the playlist."""
    check = Checks()
    if job.titles is None:
        # Made only failing: "no transcode recorded" below is the same rule
        # about the same titles, and a plan makes a rule and path once.
        check(
            Rule.PAIRING,
            False,
            "the manifest records no titles, so no transcode can be paired",
        )
        return Step((copies, False), check.checks)
    disc = raw.folder.disc
    assert isinstance(disc, BlurayDisc)
    playlists = {p.name.lower(): p for p in disc.playlists}
    by_transcode: dict[str, list[Title]] = {}
    for title in job.titles:
        if title.transcode is not None:
            by_transcode.setdefault(title.transcode.path, []).append(title)
    unrecorded = [
        str(t.key) for t in job.titles if "transcode" not in t.model_fields_set
    ]
    paired_all = not unrecorded
    if unrecorded:
        check(
            Rule.PAIRING,
            False,
            f"no transcode recorded, nor why not, for {', '.join(unrecorded)}",
        )
    out: list[Copy] = []
    for copy in copies:
        titles = by_transcode.pop(copy.transcode.path, [])
        number = titles[0].playlist if len(titles) == 1 else None
        if number is None:
            paired_all = False
            check(
                Rule.PAIRING,
                False,
                f"the transcode of {len(titles)} of the manifest's titles"
                if titles
                else "no title's transcode in the manifest",
                path=copy.transcode.path,
            )
            out.append(copy)
            continue
        (title,) = titles
        playlist = playlists.get(number.lower())
        video = copy.video
        if playlist is None:
            paired_all = False
            check(
                Rule.PAIRING,
                False,
                f"{title.playlist}'s transcode: no such playlist in the backup",
                path=copy.transcode.path,
            )
            out.append(copy)
            continue
        if video.video_duration is None:
            paired_all = False
            check(
                Rule.PAIRING,
                False,
                f"{title.playlist}'s transcode: its video stream's length isn't "
                "measured",
                path=copy.transcode.path,
            )
            out.append(copy)
            continue
        apart = abs(video.video_duration - playlist.handbrake_duration)
        paired = apart <= BLURAY_PAIRING_TOLERANCE
        paired_all = paired_all and paired
        check(
            Rule.PAIRING,
            paired,
            f"{title.playlist}'s transcode: its video "
            f"{video.video_duration:.3f} s against "
            f"{playlist.handbrake_duration:.3f} s predicted, {apart:.3f} s apart",
            path=copy.transcode.path,
        )
        out.append(
            replace(
                copy,
                title=BlurayPlaylist(
                    filename=number,
                    seconds=playlist.duration,
                    twins=_twins(playlist, disc.playlists),
                    whole_clip=_whole_clip(playlist),
                    plays=tuple(
                        (item.clip, item.start, item.end) for item in playlist.items
                    ),
                ),
            )
            if paired
            else copy
        )
    for path in by_transcode:
        paired_all = False
        check(Rule.PAIRING, False, "a recorded transcode, and no copy", path=path)
    return Step((out, paired_all), check.checks)


@dataclass(frozen=True)
class _Held:
    """What the image holds of one extracted MKV: whether it holds it, the
    sentence saying so, and the cells it was extracted from."""

    held: bool
    detail: str
    cells: tuple[DvdCell, ...] = ()
    # Its length as MakeMKV reports it, and TheDiscDB lists it
    # (`analyse.makemkv_seconds`). None: not held.
    seconds: int | None = None
    # A title of still pictures, held whole by the image.
    stills: bool = False


def _pair_image(
    job: Manifest, raw: RawCopy, copies: list[Copy]
) -> Step[tuple[list[Copy], bool]]:
    """Each transcode with the disc title the manifest's titles give it,
    through that title's MKV in `titles/`: the transcode equals the MKV, as
    any DVD's MKV and its transcode (`pairing`), and the MKV is one unbroken
    run of the image title's cells. MakeMKV trims a title's ends (the cells
    a copy protection pads it with, and on a play-all whatever follows them)
    and the MKV holds what is left, so the run is found, not assumed to be
    every cell. Every MKV in `titles/` must be one the image holds, or a
    title of stills, since `titles/` is deleted once the image is filed."""
    check = Checks()
    if job.titles is None:
        check(
            Rule.PAIRING,
            False,
            "the manifest records no titles, so no transcode can be paired",
        )
        return Step((copies, False), check.checks)
    disc = raw.folder.disc
    assert isinstance(disc, DvdDisc)
    assert disc.titles is not None
    on_image = {title.disc_title: title for title in disc.titles}
    files = {f.path: f for f in raw.files}
    held: dict[str, _Held] = {}
    for title in job.titles:
        if title.extracted is not None and title.disc_title is not None:
            held[title.extracted.path] = _holds(
                title, files.get(title.extracted.path), on_image.get(title.disc_title)
            )

    paired_all = True
    unrecorded = [
        str(t.key)
        for t in job.titles
        if "transcode" not in t.model_fields_set
        and not (t.extracted is not None and held[t.extracted.path].stills)
    ]
    if unrecorded:
        paired_all = False
        check(
            Rule.PAIRING,
            False,
            f"no transcode recorded, nor why not, for {', '.join(unrecorded)}",
        )
    by_transcode: dict[str, list[Title]] = {}
    for title in job.titles:
        if title.transcode is not None:
            by_transcode.setdefault(title.transcode.path, []).append(title)
    out: list[Copy] = []
    for copy in copies:
        titles = by_transcode.pop(copy.transcode.path, [])
        if len(titles) != 1 or titles[0].extracted is None:
            paired_all = False
            check(
                Rule.PAIRING,
                False,
                f"the transcode of {len(titles)} of the manifest's titles"
                if len(titles) > 1
                else "its title's MKV isn't recorded"
                if titles
                else "no title's transcode in the manifest",
                path=copy.transcode.path,
            )
            out.append(copy)
            continue
        (title,) = titles
        assert title.extracted is not None
        assert title.disc_title is not None
        mkv = files.get(title.extracted.path)
        found = held[title.extracted.path]
        if mkv is None or not isinstance(mkv.video, Video):
            paired_all = False
            check(
                Rule.PAIRING,
                False,
                f"disc title {title.disc_title}: {found.detail}",
                path=copy.transcode.path,
            )
            out.append(copy)
            continue
        equal, detail = pairing(mkv.video, copy.video)
        paired = equal and found.held and not found.stills
        paired_all = paired_all and paired
        check(
            Rule.PAIRING,
            paired,
            f"disc title {title.disc_title}, through {mkv.name}: {detail}; "
            + found.detail,
            path=copy.transcode.path,
        )
        out.append(
            replace(
                copy,
                source=mkv,
                title=DvdTitle(
                    number=title.disc_title,
                    seconds=found.seconds,
                    plays=tuple((c.vts, c.start, c.end) for c in found.cells),
                ),
            )
            if paired
            else copy
        )
    for path in by_transcode:
        paired_all = False
        check(Rule.PAIRING, False, "a recorded transcode, and no copy", path=path)

    # Every file in titles/, each an MKV the image holds, as it is deleted.
    extracted = f"{raw.folder.path}/{EXTRACTED}"
    inside = [f for f in raw.files if f.path.startswith(f"{extracted}/")]
    if inside:
        faults = [
            f"{f.name}: " + (held[f.path].detail if f.path in held else "no title's")
            for f in inside
            if f.path not in held or not held[f.path].held
        ]
        stills = [
            f"disc title {t.disc_title}'s {held[t.extracted.path].detail}"
            for t in job.titles
            if t.extracted is not None
            and t.extracted.path in held
            and held[t.extracted.path].stills
        ]
        paired_all = paired_all and not faults
        check(
            Rule.PAIRING,
            not faults,
            "; ".join(faults)
            if faults
            else f"{len(inside)} MKVs, each held by the image"
            + (f"; {'; '.join(stills)}" if stills else ""),
            path=extracted,
        )
    return Step((out, paired_all), check.checks)


def _holds(
    title: Title, mkv: MeasuredFile | None, on_image: ImageTitle | None
) -> _Held:
    """Whether the image holds a title's MKV: as one unbroken run of the
    image title's cells, equal to it in length and in every chapter's
    start; or, where the manifest records no transcode or says so, as a
    title of stills, a frame of the MKV for each cell."""
    if mkv is None:
        return _Held(False, "its MKV isn't in the raw folder")
    if not isinstance(mkv.video, Video):
        why = mkv.video.error if mkv.video is not None else "not a video"
        return _Held(False, f"its MKV, {mkv.name}, not measured: {why}")
    if on_image is None:
        return _Held(False, f"the image has no disc title {title.disc_title}")
    video, cells = mkv.video, on_image.cells
    no_transcode = "transcode" not in title.model_fields_set or (
        title.reason is TitleReason.STILLS
    )
    if no_transcode and cells and video.duration <= len(cells) * STILL_FRAME:
        return _Held(
            True,
            f"MKV, {video.duration:.2f} s for {len(cells)} cells, shows stills",
            stills=True,
        )
    if title.reason is TitleReason.STILLS:
        return _Held(
            False,
            f"recorded as stills, and its MKV runs {video.duration:.2f} s for "
            f"{len(cells)} cells",
        )
    runs = cell_runs(on_image, video)
    if len(runs) != 1:
        return _Held(
            False,
            f"{video.duration:.3f} s and {len(chapter_starts(video))} chapters, "
            + (
                f"which {len(runs)} runs of disc title {title.disc_title}'s cells fit"
                if runs
                else f"no run of disc title {title.disc_title}'s {len(cells)} cells"
            ),
        )
    ((first, last),) = runs
    kept = _with_frameless(cells, first, last)
    where = (
        f"its {len(cells)} cells"
        if (first, last) == (0, len(cells))
        else f"cells {first + 1} to {last} of its {len(cells)}"
    )
    return _Held(
        True,
        f"the image holds it, as {where}",
        cells=tuple(cells[first:last]),
        seconds=on_image.makemkv_seconds(kept),
    )


def cell_runs(on_image: ImageTitle, video: Video) -> list[tuple[int, int]]:
    """Each unbroken run of the title's cells, by its first and the one
    after its last, that plays as long as `video` within the pairing's
    tolerance and has its chapters at the same starts: the title's
    chapters that fall within the run, from its start, with one at 0."""
    cells = on_image.cells
    bounds = [0.0]
    for cell in cells:
        bounds.append(bounds[-1] + cell.seconds)
    theirs = chapter_starts(video)
    found = []
    for first in range(len(cells)):
        for last in range(first + 1, len(cells) + 1):
            start, end = bounds[first], bounds[last]
            if abs(end - start - video.duration) > PAIRING_TOLERANCE:
                continue
            # A chapter at a cell's start, to within the rounding of lengths.
            ours = [
                s - start for s in on_image.chapters if start - 0.01 <= s < end - 0.01
            ]
            if not ours or ours[0] > 0.01:
                ours = [0.0, *ours]
            if len(ours) == len(theirs) and all(
                abs(a - b) <= PAIRING_TOLERANCE
                for a, b in zip(ours, theirs, strict=True)
            ):
                found.append((first, last))
    return found


def _with_frameless(
    cells: Sequence[DvdCell], first: int, last: int
) -> Sequence[DvdCell]:
    """A run of cells, and the frameless cells either side of it, which
    MakeMKV counts as kept though its MKV holds nothing of them."""
    while first > 0 and _frameless(cells[first - 1]):
        first -= 1
    while last < len(cells) and _frameless(cells[last]):
        last += 1
    return cells[first:last]


def _frameless(cell: DvdCell) -> bool:
    return cell.end - cell.start <= FRAMELESS_SECTORS


def _thediscdb(content_hash: str, reply: Reply) -> Step[list[ReleaseRecord]]:
    """TheDiscDB's release records of the disc, from its reply."""
    check = Checks()
    try:
        records = reply.records()
    except (ValueError, KeyError, TypeError) as error:
        check(Rule.THEDISCDB, False, f"TheDiscDB's reply not understood: {error}")
        return Step([], check.checks)
    if not records:
        check(Rule.THEDISCDB, True, f"TheDiscDB doesn't know {content_hash}")
        return Step([], check.checks)
    labelled = len(thediscdb.agreed(records))
    films = sorted({f"{r.film!r} ({r.year})" for r in records})
    check(
        Rule.THEDISCDB,
        True,
        f"TheDiscDB knows {content_hash} as {', '.join(films)}: "
        f"{len(records)} release record{'' if len(records) == 1 else 's'}, "
        f"{labelled} entries labelled where they agree",
    )
    return Step(records, check.checks)


def _labelled(copies: list[Copy], labels: dict[str, Label]) -> list[Copy]:
    out = []
    for copy in copies:
        found = None if copy.title is None else label_for(copy.title, labels)
        out.append(
            copy
            if found is None
            else replace(copy, label=found[1], label_entry=found[0])
        )
    return out


def _whole_clip(playlist: Playlist) -> str | None:
    """The one clip a playlist plays, where it plays all of it and nothing
    else. TheDiscDB lists many an extra by its clip. A playlist playing only
    part of that clip (as a menu loop does) isn't that extra."""
    if len(playlist.items) == 1 and playlist.items[0].whole:
        return playlist.items[0].clip
    return None


def _twins(playlist: Playlist, playlists: list[Playlist]) -> tuple[str, ...]:
    """The other playlists that play exactly what one does, the same clips
    between the same times. They are one disc title where a TheDiscDB label
    is matched (Will, 2026-12-07): two such playlists on one disc are
    byte-identical, and TheDiscDB can list the one while ARM's HandBrake
    transcodes the other, each the first of two by its own order."""
    return tuple(
        other.name.lower()
        for other in playlists
        if other is not playlist and other.items == playlist.items
    )


def _listed(title: DiscTitle, labels: dict[str, Label]) -> tuple[str, Label] | None:
    """The entry listing a disc title by number, and its label.

    - A DVD title is listed by its number.
    - A Blu-ray playlist is listed by its own entry. Where it has none, its
      twins' entries list it if they agree. Failing those, the one clip it
      plays whole lists it.
    - MakeMKV's numbering is no entry of TheDiscDB's.
    """
    match title:
        case DvdTitle(number=number):
            # TheDiscDB numbers a DVD's titles `01`, `02`.
            by_number = {
                int(s): (s, label) for s, label in labels.items() if s.isdigit()
            }
            return by_number.get(number)
        case BlurayPlaylist(filename=filename, twins=twins, whole_clip=clip):
            # Its own entry first: a clip it plays may also be listed, as
            # something else.
            own = filename.lower()
            if own in labels:
                return own, labels[own]
            listed = {twin: labels[twin] for twin in twins if twin in labels}
            if listed:
                if len(set(listed.values())) > 1:
                    return None
                twin = min(listed)
                return twin, listed[twin]
            entry = None if clip is None else f"{clip}.m2ts".lower()
            if entry is not None and entry in labels:
                return entry, labels[entry]
            return None
        case ExtractedTitle():
            return None
        case _:
            assert_never(title)


def label_for(title: DiscTitle, labels: dict[str, Label]) -> tuple[str, Label] | None:
    """The TheDiscDB entry, and its label, matching a disc title in number
    and in length (*Extras*, in the design)."""
    found = _listed(title, labels)
    if found is None or isinstance(title, ExtractedTitle) or title.seconds is None:
        return None
    listed = found[1].duration.total_seconds()
    if abs(listed - math.floor(title.seconds)) > LABEL_LENGTH_TOLERANCE:
        return None
    return found


def chapter_starts(video: Video) -> list[float]:
    # An MKV with one chapter lists none, and it starts at 0.
    return video.chapters or [0.0]


def pairing(source: Video, transcode: Video) -> tuple[bool, str]:
    """Whether a DVD title's MKV is a transcode's source: equal in length and
    in every chapter's start."""
    length = abs(source.duration - transcode.duration)
    ours, theirs = chapter_starts(source), chapter_starts(transcode)
    stub = ""
    if (
        len(ours) == len(theirs) + 1
        and source.duration - ours[-1] < HANDBRAKE_LAST_CHAPTER
    ):
        stub = f", and the source's last, {source.duration - ours[-1]:.2f} s from"
        stub += " its end, which HandBrake drops"
        ours = ours[:-1]
    if len(ours) != len(theirs):
        return False, f"{len(ours)} chapters against {len(theirs)}"
    worst = max(abs(a - b) for a, b in zip(ours, theirs, strict=True))
    detail = (
        f"lengths {length:.3f} s apart, {len(ours)} chapters within {worst:.3f} s"
        + stub
    )
    return length <= PAIRING_TOLERANCE and worst <= PAIRING_TOLERANCE, detail


def disc_identity(job: Manifest, analysis: Measured) -> DiscIdentity | Unidentified:
    disc = job.disc or Disc()
    recorded = disc.thediscdb_content_hash
    measured = {
        folder.disc.content_hash
        for folder in analysis.raw
        if isinstance(folder.disc, BlurayDisc | DvdDisc)
    }
    if len(measured) > 1:
        return Unidentified(
            f"raw folders of {len(measured)} different discs: "
            + ", ".join(sorted(measured))
        )
    computed = next(iter(measured), None)
    if recorded and computed and recorded != computed:
        return Unidentified(
            f"content hash {recorded} as ripped, {computed} from the raw copy"
        )
    content_hash = recorded or computed
    if content_hash:
        source = (
            "as ripped and from the raw copy"
            if recorded and computed
            else "as ripped"
            if recorded
            else "from the raw copy"
        )
        return DiscIdentity(
            content_hash, disc.crc64, f"TheDiscDB content hash {content_hash}, {source}"
        )
    if disc.type == "dvd" and disc.crc64:
        return DiscIdentity(
            None, disc.crc64, f"a DVD with no content hash, CRC64 {disc.crc64}"
        )
    unhashed = [
        f"{folder.path}: {folder.disc.error}"
        for folder in analysis.raw
        if isinstance(folder.disc, UnreadDisc)
    ]
    return Unidentified(
        "no content hash"
        + (f" ({'; '.join(unhashed)})" if unhashed else "")
        + (", and no CRC64" if disc.type == "dvd" else "")
    )
