"""Join: what a job's unit holds, as copies, its raw copy and its disc.

One `Copy` for each video the completed folder holds, the raw folder written
while the job ran with its MKVs, and the disc's identity; and, once the
feature is known, which of the raw MKVs is its source (*Confidence*, a
transcode is raw title X). No later stage goes back to the manifest or the
analysis for what is here.

A failed job that left no file is joined apart (`nothing_to_file`): there is
no copy to make of it, and the folders it names are leftovers.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow.analyse import Analysis, File, Folder, RawFolder, Video
from reelbarrow.intake import RawFound
from reelbarrow.manifest import Disc, Manifest, State
from reelbarrow.model import PathState, Rule, Step
from reelbarrow.stages import Checks

# A DVD title's MKV and its transcode, in length and at each chapter's start
# (*Confidence*, a transcode is raw title X). MakeMKV's MKV is HandBrake's
# source, and a transcode's length equals its MKV's to the millisecond (E33).
PAIRING_TOLERANCE = 0.25
# HandBrake drops a chapter that starts this close to a title's end, from an
# MKV as from a Blu-ray playlist (E35): job 34's MKV has one at 1.03 s before
# its end, and its transcode, of equal length, doesn't.
HANDBRAKE_LAST_CHAPTER = 1.5


@dataclass(frozen=True)
class Copy:
    """A disc title as one file holds it: so far, a transcode in the job's
    completed folder."""

    transcode: File

    @property
    def name(self) -> str:
        return self.transcode.name


@dataclass(frozen=True)
class RawCopy:
    """The job's raw folder, written while it ran, holding MKVs alone."""

    folder: RawFolder

    @property
    def files(self) -> list[File]:
        return self.folder.files


@dataclass(frozen=True)
class DiscIdentity:
    """Which disc a job's raw copy is (*Disc identity*, in the design).

    TheDiscDB's content hash where there is one, the producer's from the disc
    or reelbarrow's from the raw copy; ARM's CRC64 for a DVD with neither, as
    one ripped to MKVs alone before the producer recorded the hash.
    """

    # The manifest's disc, with the content hash it is filed under.
    disc: Disc
    # How it was decided, for a person.
    detail: str

    def __post_init__(self) -> None:
        if not self.disc.thediscdb_content_hash and not self.disc.crc64:
            raise ValueError("a disc is identified by its content hash or CRC64")

    @property
    def folder_id(self) -> str:
        """The id in braces that ends its folder's name in `raw/`."""
        if self.disc.thediscdb_content_hash:
            return f"thediscdb-{self.disc.thediscdb_content_hash}"
        return f"dvd-{self.disc.crc64}"


@dataclass(frozen=True)
class Unidentified:
    """A disc with neither id, or whose content hashes disagree, which is a
    person's to look into."""

    detail: str


@dataclass(frozen=True)
class Joined:
    copies: list[Copy]
    # The completed folder, whose emptying is a leftover once every file in
    # it has moved.
    completed: Folder | None
    # None: no raw copy that can be planned yet; the checks say why.
    raw: RawCopy | None
    identity: DiscIdentity | Unidentified
    # Every path read, for the plan's basis.
    paths: list[PathState]


@dataclass(frozen=True)
class Leftovers:
    # Each folder of a failed job's, every one empty of files.
    folders: list[Folder]
    # Every path read, for the plan's basis.
    paths: list[PathState]


def join(job: Manifest, analysis: Analysis) -> Step[Joined]:
    if (analysis.source, analysis.id) != (job.source, job.id):
        raise ValueError(f"{analysis.source} {analysis.id}'s analysis, not {job.id}'s")
    check = Checks()
    check(Rule.STATE, job.state is State.SUCCEEDED, f"the job {job.state}")
    _recorded_paths(analysis, check)

    copies: list[Copy] = []
    completed = analysis.completed
    if completed is not None:
        videos = [f for f in completed.files if f.is_video]
        others = [f.name for f in completed.files if not f.is_video]
        unread = [f.name for f in videos if f.video is None]
        check(
            Rule.COMPLETED_FOLDER,
            bool(videos) and not others and not unread,
            f"{len(videos)} videos"
            + (f"; besides them {', '.join(others)}" if others else "")
            + (f"; not measured: {', '.join(unread)}" if unread else ""),
        )
        copies = [Copy(transcode=f) for f in videos]
    else:
        check(Rule.COMPLETED_FOLDER, False, "none to file")

    identity = disc_identity(job, analysis)
    check(Rule.DISC_IDENTITY, isinstance(identity, DiscIdentity), identity.detail)
    raw = _raw(job, analysis, check)

    paths: list[PathState] = []
    if completed is not None:
        paths += _entries(completed)
    for folder in analysis.raw:
        paths += _entries(folder)
    return Step(
        Joined(
            copies=copies,
            completed=completed,
            raw=raw,
            identity=identity,
            paths=paths,
        ),
        check.checks,
    )


def nothing_to_file(job: Manifest, analysis: Analysis) -> Step[Leftovers] | None:
    """A failed job's folders, if none holds a file; None for any other job.

    Only a failed job: one that succeeded and left nothing made its output
    somewhere no manifest says, which is a person's to look into. Only the
    folders the manifest names, and the raw folders intake found for it, are
    looked at: a folder last changed while the job ran but named otherwise,
    such as its `transcode/` folder, is a leftover nothing here can see.

    Its state is final, so nothing more of the job's will be put in them. A
    later job can be given the same folder, as jobs 2 and 3 were, and the
    basis holds each folder's modification time, so one written into since
    planning isn't deleted."""
    if (analysis.source, analysis.id) != (job.source, job.id):
        raise ValueError(f"{analysis.source} {analysis.id}'s analysis, not {job.id}'s")
    if job.state is not State.FAILED:
        return None
    folders: list[Folder] = [analysis.completed] if analysis.completed else []
    folders += analysis.raw
    if any(folder.files for folder in folders):
        return None
    check = Checks()
    check(Rule.STATE, True, "the job failed, and left no file")
    _recorded_paths(analysis, check)
    check(
        Rule.LEFTOVERS,
        True,
        f"empty: {', '.join(folder.path for folder in folders)}"
        if folders
        else "no folder of the job's is on the share",
    )
    paths = [state for folder in folders for state in _entries(folder)]
    return Step(Leftovers(folders=folders, paths=paths), check.checks)


def _recorded_paths(analysis: Analysis, check: Checks) -> None:
    check(
        Rule.RECORDED_PATHS,
        not analysis.missing,
        "every path the manifest records is on the share"
        if not analysis.missing
        else f"not on the share: {', '.join(analysis.missing)}",
    )


def _raw(job: Manifest, analysis: Analysis, check: Checks) -> RawCopy | None:
    """The raw folder written while the job ran, if it holds MKVs and
    nothing else."""
    if job.raw is not None:
        check(Rule.RAW_COPY, False, f"a recorded {job.raw.form} isn't planned yet")
        return None
    found = [f for f in analysis.raw if f.found is RawFound.WRITTEN_DURING_RUN]
    if not check(
        Rule.RAW_COPY,
        len(found) == 1,
        "no MKV was written while the job ran"
        if not found
        else (
            f"MKVs written while the job ran in {len(found)} folders: "
            + ", ".join(f.path for f in found)
            if len(found) > 1
            else f"{found[0].path}, written while the job ran"
        ),
    ):
        return None
    (folder,) = found
    files = folder.files
    unpaired = [
        f.name
        for f in files
        if f.video is None or PurePosixPath(f.path).suffix.lower() != ".mkv"
    ]
    if not check(
        Rule.RAW_FOLDER,
        bool(files) and not unpaired and not folder.folders,
        f"{len(files)} MKVs"
        + (f"; besides them {', '.join(unpaired)}" if unpaired else "")
        + (
            f"; folders {', '.join(f.path for f in folder.folders)}"
            if folder.folders
            else ""
        ),
    ):
        return None
    return RawCopy(folder)


def source(raw: RawCopy, feature: Copy) -> Step[list[File]]:
    """The raw copy's MKVs, if they are the feature's source and nothing
    else."""
    check = Checks()
    transcode = feature.transcode
    if transcode.video is None:
        return Step([])
    files = raw.files
    if len(files) != 1:
        check(Rule.PAIRING, False, f"{len(files)} MKVs for one transcode")
        return Step([], check.checks)
    (mkv,) = files
    assert mkv.video is not None
    paired, detail = pairing(mkv.video, transcode.video)
    check(Rule.PAIRING, paired, f"{mkv.name} is {transcode.name}'s source: {detail}")
    return Step(files if paired else [], check.checks)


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


def disc_identity(job: Manifest, analysis: Analysis) -> DiscIdentity | Unidentified:
    disc = job.disc or Disc()
    recorded = disc.thediscdb_content_hash
    measured = {
        folder.disc.content_hash
        for folder in analysis.raw
        if folder.disc is not None and folder.disc.content_hash is not None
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
            disc.model_copy(update={"thediscdb_content_hash": content_hash}),
            f"TheDiscDB content hash {content_hash}, {source}",
        )
    if disc.type == "dvd" and disc.crc64:
        return DiscIdentity(disc, f"a DVD with no content hash, CRC64 {disc.crc64}")
    unhashed = [
        f"{folder.path}: {folder.disc.error}"
        for folder in analysis.raw
        if folder.disc is not None and folder.disc.error
    ]
    return Unidentified(
        "no content hash"
        + (f" ({'; '.join(unhashed)})" if unhashed else "")
        + (", and no CRC64" if disc.type == "dvd" else "")
    )


def _entries(folder: Folder) -> list[PathState]:
    states = [PathState(path=folder.path, present=True, mtime=folder.mtime)]
    states += [
        PathState(path=f.path, present=True, mtime=f.mtime) for f in folder.folders
    ]
    states += [
        PathState(path=f.path, present=True, size=f.size, mtime=f.mtime)
        for f in folder.files
    ]
    return states
