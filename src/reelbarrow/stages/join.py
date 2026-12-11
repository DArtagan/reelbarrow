"""Join: what a job's unit holds, as copies, its raw copy and its disc.

One `Copy` for each video the completed folder holds: the disc title it is a
transcode of, its raw source where the raw copy is MKVs, and the TheDiscDB
label of the entry matching its disc title in number and length. Beside
them, the raw folder that is the job's, the disc's identity, and
TheDiscDB's reply for it. No later stage goes back to the manifest or the
analysis for what is here.

A transcode is raw title X by the raw's form (*Confidence*): a DVD's MKV
that equals it in length and chapters, one to one; a Blu-ray playlist the
manifest's `titles` pair it with, whose transcode HandBrake predicts at its
length.

A failed job that left no file is joined apart (`nothing_to_file`): there is
no copy to make of it, and the folders it names are leftovers.
"""

import math
from collections.abc import Mapping
from dataclasses import dataclass, field, replace
from pathlib import PurePosixPath

from reelbarrow import thediscdb
from reelbarrow.analyse import Analysis, File, Folder, Playlist, RawFolder, Video
from reelbarrow.intake import RawFound
from reelbarrow.manifest import Disc, Manifest, RawForm, State, Title
from reelbarrow.model import DiscTitle, PathState, Rule, Step
from reelbarrow.stages import Checks
from reelbarrow.thediscdb import Label, ReleaseRecord

# A DVD title's MKV and its transcode, in length and at each chapter's start
# (*Confidence*, a transcode is raw title X). MakeMKV's MKV is HandBrake's
# source, and a transcode's length equals its MKV's to the millisecond (E33).
PAIRING_TOLERANCE = 0.25
# HandBrake drops a chapter that starts this close to a title's end, from an
# MKV as from a Blu-ray playlist (E35): job 34's MKV has one at 1.03 s before
# its end, and its transcode, of equal length, doesn't.
HANDBRAKE_LAST_CHAPTER = 1.5
# A Blu-ray transcode against the length HandBrake's is predicted at from its
# playlist (*Confidence*): within two frames on 22 transcodes (E35).
BLURAY_PAIRING_TOLERANCE = 0.15
# An entry matching a disc title by number is its label only where its length
# agrees too: on our 47 Blu-rays TheDiscDB knows, every playlist entry that
# didn't, 20 of 219, labelled something other than what plays, a menu loop's
# one pass, a play-all's parts, a feature 13 minutes shorter (*Extras*, in the
# design). TheDiscDB keeps whole seconds, cut rather than rounded: Dredd's
# 00452.mpls plays 867.909 s and is 0:14:27 there. So a disc title agrees when
# its length, cut the same way, is within a second.
LABEL_LENGTH_TOLERANCE = 1
# What a Blu-ray backup's folder holds at its top (*What a raw folder holds*):
# the disc's structure, the AACS data MakeMKV moved aside, and the raw copy's
# record from before the manifest held it, which `disc.json` supersedes.
BACKUP_FOLDERS = frozenset({"BDMV", "CERTIFICATE", "MAKEMKV"})
STAMP = "arm-job.json"


@dataclass(frozen=True)
class Copy:
    """A disc title as one file holds it: so far, a transcode in the job's
    completed folder."""

    transcode: File
    # The disc title it is a transcode of; None until paired.
    title: DiscTitle | None = None
    # Its raw MKV, where the raw copy is MKVs.
    source: File | None = None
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

    folder: RawFolder
    form: RawForm

    @property
    def files(self) -> list[File]:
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
    # Every copy paired with its disc title, and every raw MKV with a copy.
    paired: bool
    identity: DiscIdentity | Unidentified
    # Every path read, for the plan's basis.
    paths: list[PathState]
    # TheDiscDB's release records of the disc, and its reply as recorded, by
    # content hash: empty where it wasn't asked.
    records: list[ReleaseRecord] = field(default_factory=list)
    thediscdb: dict[str, dict] = field(default_factory=dict)


@dataclass(frozen=True)
class Leftovers:
    # Each folder of a failed job's, every one empty of files.
    folders: list[Folder]
    # Every path read, for the plan's basis.
    paths: list[PathState]


def join(
    job: Manifest, analysis: Analysis, thediscdb_replies: Mapping[str, dict]
) -> Step[Joined]:
    """`thediscdb_replies` is TheDiscDB's reply for the disc's content hash,
    by hash, as the gatherer asked it before planning."""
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
    copies, paired = _pair(job, raw, copies, check)

    records: list[ReleaseRecord] = []
    asked: dict[str, dict] = {}
    content_hash = (
        identity.disc.thediscdb_content_hash
        if isinstance(identity, DiscIdentity)
        else None
    )
    if content_hash:
        records, asked = _thediscdb(content_hash, thediscdb_replies, check)
        copies = _labelled(copies, raw, thediscdb.agreed(records))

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
            paired=paired,
            identity=identity,
            paths=paths,
            records=records,
            thediscdb=asked,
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
    """The job's raw copy, if it is one that can be planned: MKVs alone,
    written while the job ran, or a whole Blu-ray backup its manifest
    records."""
    if job.raw is not None:
        if job.raw.form is RawForm.BLURAY_BACKUP:
            return _backup(job, analysis, check)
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
    return RawCopy(folder, RawForm.MKV_TITLES)


def _backup(job: Manifest, analysis: Analysis, check: Checks) -> RawCopy | None:
    """A Blu-ray backup the manifest records: whole by both its checks, the
    disc's structure at its top and nothing else, its playlists read, and its
    titles recorded."""
    assert job.raw is not None
    found = [f for f in analysis.raw if f.found is RawFound.RECORDED]
    if not found:
        # Its folder isn't on the share, which `recorded paths` says.
        check(Rule.RAW_COPY, False, f"{job.raw.folder.path} isn't on the share")
        return None
    (folder,) = found
    sizes, hashes = job.raw.check.sizes, job.raw.check.hashes
    if not check(
        Rule.RAW_COPY,
        job.raw.check.whole,
        f"{folder.path}, a Blu-ray backup, recorded: sizes {sizes}, hashes {hashes}",
    ):
        return None
    raw = RawCopy(folder, RawForm.BLURAY_BACKUP)
    names = [PurePosixPath(p).name for p in raw.top]
    folders = {PurePosixPath(f.path).name for f in folder.folders} & set(names)
    unknown = [
        n for n in names if n not in (BACKUP_FOLDERS if n in folders else {STAMP})
    ]
    playlists = folder.disc.playlists if folder.disc is not None else None
    why = (f"; besides them {', '.join(unknown)}" if unknown else "") + (
        ""
        if playlists is not None
        else f"; not read: {folder.disc.error}"
        if folder.disc is not None and folder.disc.error
        else "; not read"
    )
    if not check(
        Rule.RAW_FOLDER,
        "BDMV" in folders and not unknown and playlists is not None,
        f"{', '.join(names)}"
        + (f": {len(playlists)} playlists" if playlists is not None else "")
        + why,
    ):
        return None
    if not check(
        Rule.RAW_COPY,
        job.titles is not None,
        "its titles are recorded"
        if job.titles is not None
        else "its titles aren't recorded, so no transcode is paired with one",
    ):
        return None
    return raw


def _pair(
    job: Manifest, raw: RawCopy | None, copies: list[Copy], check: Checks
) -> tuple[list[Copy], bool]:
    """Each copy with the disc title it is a transcode of, by the raw's
    form; and whether every copy, and every raw MKV, was paired."""
    if raw is None:
        return copies, False
    if raw.form is RawForm.BLURAY_BACKUP:
        return _pair_playlists(job, raw, copies, check)
    return _pair_mkvs(raw, copies, check)


def _pair_mkvs(
    raw: RawCopy, copies: list[Copy], check: Checks
) -> tuple[list[Copy], bool]:
    """Each transcode with the one MKV that equals it in length and
    chapters, one to one."""
    files = raw.files
    candidates: dict[str, list[tuple[File, tuple[bool, str]]]] = {}
    for copy in copies:
        video = copy.transcode.video
        if video is not None:
            candidates[copy.name] = [
                (mkv, pairing(mkv.video, video))
                for mkv in files
                if mkv.video is not None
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
        found = candidates.get(copy.name)
        if found is None:
            out.append(copy)
            paired_all = False
            continue
        matches = [(mkv, detail) for mkv, (paired, detail) in found if paired]
        if len(matches) == 1 and sources[matches[0][0].path] == [copy.name]:
            ((mkv, detail),) = matches
            check(Rule.PAIRING, True, f"{mkv.name} is {copy.name}'s source: {detail}")
            out.append(replace(copy, source=mkv, title=DiscTitle(extracted=mkv.name)))
            continue
        paired_all = False
        if len(found) == 1 and not matches:
            # One MKV, and it isn't the source: what differs is the reason.
            ((mkv, (_, detail)),) = found
            check(Rule.PAIRING, False, f"{mkv.name} is {copy.name}'s source: {detail}")
        elif not matches:
            check(
                Rule.PAIRING,
                False,
                f"{copy.name}: none of the {len(found)} MKVs is its source",
            )
        else:
            check(
                Rule.PAIRING,
                False,
                f"{copy.name}: "
                + ", ".join(mkv.name for mkv, _ in matches)
                + " each equal it, or one is another's too",
            )
        out.append(copy)
    # An MKV no transcode equals, beside copies all paired: a copy that
    # failed has said why already.
    unused = [mkv.name for mkv in files if not sources[mkv.path]]
    if unused and paired_all:
        check(Rule.PAIRING, False, f"no transcode of {', '.join(unused)}")
    return out, paired_all and not unused


def _pair_playlists(
    job: Manifest, raw: RawCopy, copies: list[Copy], check: Checks
) -> tuple[list[Copy], bool]:
    """Each transcode with the playlist the manifest's titles give it, its
    length within two frames of HandBrake's predicted from the playlist."""
    assert job.titles is not None
    assert raw.folder.disc is not None
    assert raw.folder.disc.playlists is not None
    playlists = {p.name.lower(): p for p in raw.folder.disc.playlists}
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
                f"{copy.name} is the transcode of {len(titles)} of the manifest's "
                "titles"
                if titles
                else f"{copy.name} is no title's transcode in the manifest",
            )
            out.append(copy)
            continue
        (title,) = titles
        playlist = playlists.get(number.lower())
        video = copy.transcode.video
        if playlist is None or video is None:
            paired_all = False
            check(
                Rule.PAIRING,
                False,
                f"{copy.name}, {title.playlist}: "
                + (
                    "no such playlist in the backup"
                    if playlist is None
                    else "not measured"
                ),
            )
            out.append(copy)
            continue
        apart = abs(video.duration - playlist.handbrake_duration)
        paired = apart <= BLURAY_PAIRING_TOLERANCE
        paired_all = paired_all and paired
        check(
            Rule.PAIRING,
            paired,
            f"{copy.name} is {title.playlist}'s transcode: {video.duration:.3f} s "
            f"against {playlist.handbrake_duration:.3f} s predicted, "
            f"{apart:.3f} s apart",
        )
        out.append(
            replace(
                copy,
                title=DiscTitle(
                    playlist=title.playlist,
                    seconds=playlist.duration,
                    whole_clip=_whole_clip(playlist),
                ),
            )
            if paired
            else copy
        )
    for path in by_transcode:
        paired_all = False
        check(Rule.PAIRING, False, f"{path}, a recorded transcode, isn't a copy")
    return out, paired_all


def _thediscdb(
    content_hash: str, replies: Mapping[str, dict], check: Checks
) -> tuple[list[ReleaseRecord], dict[str, dict]]:
    """TheDiscDB's release records of the disc, from the reply the gatherer
    recorded. Not asked is a question unanswered, never "unknown"."""
    if content_hash not in replies:
        check(Rule.THEDISCDB, False, f"TheDiscDB wasn't asked about {content_hash}")
        return [], {}
    reply = replies[content_hash]
    try:
        records = thediscdb.records(reply)
    except (ValueError, KeyError, TypeError) as error:
        check(Rule.THEDISCDB, False, f"TheDiscDB's reply not understood: {error}")
        return [], {content_hash: reply}
    if not records:
        check(Rule.THEDISCDB, True, f"TheDiscDB doesn't know {content_hash}")
        return [], {content_hash: reply}
    labelled = len(thediscdb.agreed(records))
    films = sorted({f"{r.film!r} ({r.year})" for r in records})
    check(
        Rule.THEDISCDB,
        True,
        f"TheDiscDB knows {content_hash} as {', '.join(films)}: "
        f"{len(records)} release record{'' if len(records) == 1 else 's'}, "
        f"{labelled} entries labelled where they agree",
    )
    return records, {content_hash: reply}


def _labelled(
    copies: list[Copy], raw: RawCopy | None, labels: dict[str, Label]
) -> list[Copy]:
    if not labels:
        return copies
    playlists = (
        raw.folder.disc.playlists
        if raw is not None and raw.folder.disc is not None
        else None
    ) or []
    out = []
    for copy in copies:
        if copy.title is None:
            out.append(copy)
            continue
        found = label_for(copy.title, labels, twins(copy.title, playlists))
        out.append(
            copy
            if found is None
            else replace(copy, label=found[1], label_entry=found[0])
        )
    return out


def _whole_clip(playlist: Playlist) -> str | None:
    """The one clip a playlist plays, where it plays all of it and nothing
    else: TheDiscDB lists many an extra by its clip, and a playlist playing
    part of that clip, as a menu loop does, isn't that extra."""
    if len(playlist.items) == 1 and playlist.items[0].whole:
        return playlist.items[0].clip
    return None


def twins(title: DiscTitle, playlists: list[Playlist]) -> tuple[str, ...]:
    """The other playlists that play exactly what a Blu-ray disc title does,
    the same clips between the same times. They are one disc title where a
    TheDiscDB label is matched (Will, 2026-12-07): job 79's `00800.mpls`
    and `00612.mpls` are byte-identical, and TheDiscDB listed the one,
    ARM's HandBrake transcoded the other, each the first of two by its own
    order."""
    if title.playlist is None:
        return ()
    by_name = {p.name.lower(): p for p in playlists}
    own = by_name.get(title.playlist.lower())
    if own is None:
        return ()
    return tuple(
        p.name.lower() for p in playlists if p is not own and p.items == own.items
    )


def _listed(
    title: DiscTitle, labels: dict[str, Label], twins: tuple[str, ...]
) -> tuple[str, Label] | None:
    """The entry listing a disc title by number, and its label: a DVD title
    number; else a Blu-ray playlist, its own entry or, where it has none, a
    playlist that plays the same, if they agree; else the one clip it plays
    whole."""
    if title.disc_title is not None:
        # TheDiscDB numbers a DVD's titles `01`, `02`.
        by_number = {int(s): (s, label) for s, label in labels.items() if s.isdigit()}
        return by_number.get(title.disc_title)
    if title.playlist is None:
        return None
    # The playlist's own entry first: a clip it plays may also be listed, as
    # something else. A playlist playing several clips, or part of one, is
    # none of them.
    own = title.playlist.lower()
    if own in labels:
        return own, labels[own]
    listed = {twin: labels[twin] for twin in twins if twin in labels}
    if len(set(listed.values())) == 1:
        twin = min(listed)
        return twin, listed[twin]
    if listed:
        return None
    if title.whole_clip is not None:
        clip = f"{title.whole_clip}.m2ts".lower()
        if clip in labels:
            return clip, labels[clip]
    return None


def label_for(
    title: DiscTitle, labels: dict[str, Label], twins: tuple[str, ...] = ()
) -> tuple[str, Label] | None:
    """The TheDiscDB entry, and its label, matching a disc title in number
    and in length (*Extras*, in the design)."""
    found = _listed(title, labels, twins)
    if found is None or title.seconds is None:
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


def content_hash(job: Manifest, analysis: Analysis) -> str | None:
    """The content hash the disc is identified by, if any: what the gatherer
    asks TheDiscDB about before planning."""
    identity = disc_identity(job, analysis)
    if isinstance(identity, DiscIdentity):
        return identity.disc.thediscdb_content_hash
    return None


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
