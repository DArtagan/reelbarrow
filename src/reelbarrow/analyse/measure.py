"""Listing and measuring a manifest's job's files on the share.

The gatherer's: it runs the analysis tools, so the planner never imports it
(`tests/test_planner_imports.py`). Two halves:

- **`listing`** walks the job's folders, reading no media, into the
  analysis a case records: every folder and file, its size and time.
- **`measure`** makes one measurement need's measurement: a video's
  properties, its packets, a file's bytes hashed or a folder's, a raw folder's
  disc, a playlist's tracks, a DVD title's streams in its MKV or an image, or how
  much audio two videos share. A measurement that
  fails is its answer, saying why, rather than raised, so one unreadable
  file or disc sends its unit to review and the rest are measured.

It writes nothing. A change to what any of it records, or how, raises
`analyse.MEASURE_VERSION` (`tests/test_measure_version.py`).
"""

import os
import re
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import BaseModel

from reelbarrow import intake
from reelbarrow.analyse import (
    SCHEMA,
    Analysis,
    AudioTrack,
    BlurayDisc,
    DvdCell,
    DvdDisc,
    DvdTitle,
    Encoding,
    File,
    Folder,
    Hash,
    Overlap,
    Packets,
    PlayItem,
    Playlist,
    Properties,
    RawDisc,
    RawFolder,
    Read,
    StreamPackets,
    Subfolder,
    SubtitleTrack,
    Tracks,
    Unmeasured,
    UnreadDisc,
)
from reelbarrow.analysis import (
    bluray,
    content_hash,
    crc64,
    dvd,
    matroska,
    udf,
    video,
    whole,
)
from reelbarrow.analysis.alignment import align
from reelbarrow.analysis.fingerprint import Fingerprint, fingerprint
from reelbarrow.analysis.probe import Probe, Stream, probe
from reelbarrow.analysis.tools import AnalysisError
from reelbarrow.intake import RawIndex
from reelbarrow.manifest import Manifest, ShareRef
from reelbarrow.needs import (
    AudioOverlap,
    CellStreams,
    DiscStructure,
    FileHash,
    FileMeasurement,
    FolderHash,
    FolderMeasurement,
    Measurement,
    PlaylistTracks,
    TitleStreams,
    VideoPackets,
    VideoProperties,
)
from reelbarrow.run_cache import cached_per_run


def listing(job: Manifest, video_root: Path, raw_index: RawIndex) -> Analysis:
    """The job's analysis: its folders, walked, and nothing read."""
    location = intake.locate(job, video_root, raw_index)
    completed = None
    if location.completed is not None:
        completed = folder(video_root, location.completed)
    raw = [
        RawFolder(**dict(folder(video_root, found.path)), found=found.found)
        for found in location.raw
    ]
    return Analysis(
        schema=SCHEMA,
        source=job.source,
        id=job.id,
        completed=completed,
        raw=raw,
        missing=list(location.missing),
        unreadable=list(location.unreadable),
    )


def folder(video_root: Path, path: str) -> Folder:
    """A folder and everything under it, as the walk finds it."""
    resolved = ShareRef(path=path).resolve(video_root)
    folders: list[Subfolder] = []
    files: list[File] = []
    for share, stat, is_folder in intake.walk(video_root, path):
        if is_folder:
            folders.append(Subfolder(path=share, mtime=_time(stat.st_mtime)))
        else:
            files.append(
                File(path=share, mtime=_time(stat.st_mtime), size=stat.st_size)
            )
    return Folder(
        path=path,
        mtime=_time(resolved.stat().st_mtime),
        folders=folders,
        files=files,
    )


def measure(video_root: Path, need: Measurement) -> BaseModel:
    """`need`'s measurement, made now: what its answer holds
    (`Measurement.made`). A measurement that fails is an `Unmeasured`, or
    an `UnreadDisc`, saying why."""
    target = ShareRef(path=need.at).resolve(video_root)
    match need:
        case VideoProperties():
            return _failed_as_unmeasured(lambda: _properties(target))
        case VideoPackets():
            return _failed_as_unmeasured(lambda: _packets(target))
        case FileHash():
            return _failed_as_unmeasured(lambda: Hash(sha256=whole.file_hash(target)))
        case DiscStructure():
            return Read(disc=disc(video_root, folder(video_root, need.path)))
        case FolderHash():
            names = [
                str(PurePosixPath(f.path).relative_to(need.path))
                for f in folder(video_root, need.path).files
            ]
            return _failed_as_unmeasured(
                lambda: Hash(sha256=whole.folder_hash(target, names))
            )
        case PlaylistTracks():
            return _failed_as_unmeasured(lambda: _tracks(target, need.playlist))
        case TitleStreams():
            return _failed_as_unmeasured(lambda: _streams(video.title_streams(target)))
        case CellStreams():
            return _failed_as_unmeasured(
                lambda: _streams(video.cell_streams(target, need.sectors))
            )
        case AudioOverlap():
            one, other = (
                ShareRef(path=video.path).resolve(video_root) for video in need.videos
            )
            return _failed_as_unmeasured(lambda: _overlap(one, other))
    raise TypeError(f"no measurement of {need!r}")


def _streams(hashed: list[tuple[video.Kind, str]]) -> Packets:
    """A DVD title's streams, uncounted: only whether two are the same is
    asked."""
    return Packets(
        streams=[StreamPackets(kind=kind, sha256=sha256) for kind, sha256 in hashed]
    )


def _tracks(root: Path, playlist: str) -> Tracks:
    """A backup's playlist's tracks. A disc flags none of them default or
    forced: a player starts with the first audio track, and shows no
    subtitles until asked."""
    audio, subtitles = [], []
    for track in bluray.tracks(root, playlist):
        flags = {"codec": track.codec, "language": track.language, "default": False}
        if track.channels is not None:
            audio.append(AudioTrack(**flags, channels=track.channels))
        else:
            subtitles.append(SubtitleTrack(**flags, forced=False))
    return Tracks(audio=audio, subtitles=subtitles)


def _overlap(one: Path, other: Path) -> Overlap:
    """How much of the shorter's audio is found in the longer's."""
    found = align(_fingerprint(one).frames, _fingerprint(other).frames)
    return Overlap(
        windows=len(found.windows),
        matched=sum(1 for window in found.windows if window.matched),
        coverage=round(found.coverage, 4),
    )


@cached_per_run
def _fingerprint(path: Path) -> Fingerprint:
    """A file's fingerprint, kept for the run, so a video compared with
    several others is decoded once. Kept by its path alone: the measurer
    refuses a file changed since it was listed before it measures
    (`unchanged`), and a run is one process (`run_cache`)."""
    return fingerprint(path)


def _failed_as_unmeasured(measuring) -> BaseModel:
    try:
        return measuring()
    except (AnalysisError, ValueError) as error:
        return Unmeasured(error=str(error))


def _packets(path: Path) -> Packets:
    return Packets(
        streams=[
            StreamPackets(kind=kind, sha256=sha256, count=count)
            for kind, sha256, count in video.stream_packets(path)
        ]
    )


def _properties(path: Path) -> Properties:
    measured = probe(path)
    if measured.duration is None:
        raise AnalysisError("ffprobe gives no duration")
    try:
        video_duration, unread = _video_duration(measured), None
    except AnalysisError as error:
        video_duration, unread = None, str(error)
    try:
        encoding, encoding_unread = _encoding(path, measured), None
    except AnalysisError as error:
        encoding, encoding_unread = None, str(error)
    return Properties(
        duration=measured.duration,
        video_duration=video_duration,
        video_unread=unread,
        chapters=[chapter.start for chapter in measured.chapters],
        subtitles=[
            SubtitleTrack(
                codec=track.codec_name,
                language=track.language,
                default=track.default,
                forced=track.forced,
            )
            for track in measured.of_type("subtitle")
        ],
        encoding=encoding,
        encoding_unread=encoding_unread,
    )


# A pixel format's depth, where it names one: `yuv420p10le`. One that
# doesn't, such as `yuv420p`, has eight bits a sample.
_DEPTH = re.compile(r"p(\d+)(?:le|be)$")


def _encoding(path: Path, measured: Probe) -> Encoding:
    """How a video is encoded, by its probe, and what wrote it."""
    picture = _picture(measured)
    if picture.width is None or picture.height is None:
        raise AnalysisError("ffprobe gives the video stream no size")
    if picture.pixel_format is None or picture.frame_rate is None:
        raise AnalysisError("ffprobe gives no pixel format or frame rate")
    audio = []
    for track in measured.of_type("audio"):
        if track.channels is None:
            raise AnalysisError(f"ffprobe gives stream {track.index} no channels")
        audio.append(
            AudioTrack(
                codec=track.codec_name,
                language=track.language,
                channels=track.channels,
                default=track.default,
            )
        )
    is_matroska = "matroska" in measured.format_name.split(",")
    written = matroska.written(path) if is_matroska else matroska.Written(None, None)
    depth = _DEPTH.search(picture.pixel_format)
    return Encoding(
        matroska=is_matroska,
        width=picture.width,
        height=picture.height,
        frame_rate=picture.frame_rate,
        bits=int(depth[1]) if depth else 8,
        audio=audio,
        application=written.application,
        encoded=written.date,
    )


def _picture(measured: Probe) -> Stream:
    """The one video stream. Cover art, which ffprobe shows as a video
    stream, is left out by its disposition, as `video.stream_packets` leaves
    it out by `0:V`."""
    streams = [s for s in measured.of_type("video") if not s.attached_pic]
    if len(streams) != 1:
        raise AnalysisError(f"{len(streams)} video streams, not one")
    return streams[0]


def _video_duration(measured: Probe) -> float:
    """The one video stream's own length."""
    stream = _picture(measured)
    if stream.duration is None:
        raise AnalysisError("ffprobe gives the video stream no duration")
    return stream.duration


def disc(video_root: Path, measured: Folder) -> RawDisc | None:
    """The disc in a raw folder: a Blu-ray backup's `BDMV/`, a `VIDEO_TS/`,
    or one DVD image at its top. None: the folder holds no disc's
    structure, as a DVD ripped to MKVs alone doesn't."""
    root = ShareRef(path=measured.path).resolve(video_root)
    top = PurePosixPath(measured.path)
    images = [
        f
        for f in measured.files
        if PurePosixPath(f.path).parent == top
        and PurePosixPath(f.path).suffix.lower() == ".iso"
    ]
    try:
        # A Blu-ray backup's BDMV/ first: MakeMKV's backup is the disc's
        # structure, and an image beside it is no other disc's.
        if (root / "BDMV").is_dir():
            return _bluray(root)
        if (root / "VIDEO_TS").is_dir():
            return _dvd(content_hash.video_ts(root), root)
        if len(images) == 1:
            image = ShareRef(path=images[0].path).resolve(video_root)
            return _dvd(content_hash.image(image), image)
    except (AnalysisError, OSError) as error:
        return UnreadDisc(error=str(error))
    if len(images) > 1:
        return UnreadDisc(error=f"{len(images)} images in one folder")
    return None


def _dvd(hashed: str, path: Path) -> DvdDisc:
    """A DVD's content hash, and its titles where lsdvd reads them. A disc
    whose titles it can't read keeps its hash, which is its identity, and
    says why: pairing reads the titles, and fails without them."""
    known, starts = _directory(path)
    try:
        titles = dvd.structure(path).titles
    except AnalysisError as error:
        return DvdDisc(content_hash=hashed, titles_unread=str(error), **known)
    return DvdDisc(
        content_hash=hashed,
        **known,
        titles=[
            DvdTitle(
                disc_title=title.disc_title,
                fps=title.fps,
                duration=round(title.duration, 6),
                chapters=[round(start, 6) for start in title.chapter_starts],
                cells=[
                    DvdCell(
                        vts=int(cell.source),
                        start=cell.start,
                        end=cell.end,
                        seconds=round(cell.seconds, 6),
                    )
                    for cell in title.cells
                ],
                start=starts.get(title.vts),
            )
            for title in titles
        ],
    )


# The first of the files a title set's titles are in, which its cells'
# sectors are counted from; `VTS_nn_0.VOB` holds its menus.
_TITLES = re.compile(r"^VTS_(\d\d)_1\.VOB$")


def _directory(path: Path) -> tuple[dict[str, Any], dict[int, int]]:
    """What an image's own directory says of the disc, as `DvdDisc`'s fields,
    and the sector each title set's titles start at. A `VIDEO_TS` folder has
    none of it. One that can't be read says why, and leaves the disc its
    hash and titles, which are read apart; one read that gives no CRC64 says
    why, and the rest."""
    if path.is_dir():
        return {}, {}
    try:
        files = udf.video_ts_files(path)
    except AnalysisError as error:
        return {"directory_unread": str(error)}, {}
    end = max((end for f in files for _, end in f.extents), default=0) * udf.SECTOR
    starts = {
        int(found[1]): f.extents[0][0]
        for f in files
        if (found := _TITLES.match(f.name.upper())) and f.extents
    }
    known: dict[str, Any] = {"bytes_missing": max(0, end - path.stat().st_size)}
    try:
        known["crc64"] = crc64.image(path, files)
    except AnalysisError as error:
        known["directory_unread"] = str(error)
    return known, starts


def _bluray(root: Path) -> BlurayDisc:
    """A Blu-ray backup's content hash and playlists, from one reading of
    its structure. A backup a playlist of which plays a clip with no `.clpi`
    is refused whole: every one on the share reads (93 of 93, in the pod,
    2026-12-10)."""
    backup = bluray.Backup.from_folder(root)
    return BlurayDisc(
        content_hash=content_hash.bluray(backup.clips.values()),
        playlists=[
            Playlist(
                name=playlist.name,
                duration=round(playlist.duration, 6),
                handbrake_duration=round(backup.handbrake_duration(playlist), 6),
                items=[
                    PlayItem(
                        clip=str(item.source),
                        start=item.start,
                        end=item.end,
                        whole=backup.plays_whole(item),
                    )
                    for item in playlist.items
                ],
            )
            for playlist in backup.playlists
        ],
        clips=len(backup.clips),
        clips_short=bluray.short(root, backup.clips.values()),
    )


def unchanged(video_root: Path, need: Measurement) -> str | None:
    """Why what `need` measures is no longer what it names, or None where
    it still is: a file's size and time as the need was keyed by, a
    folder's contents as its listing hashed them. The measurer asks it
    first, so a file's new content is never measured under its old key."""
    match need:
        case FileMeasurement() | AudioOverlap():
            for path, size, mtime in need.files:
                try:
                    found = os.stat(
                        ShareRef(path=path).resolve(video_root),
                        follow_symlinks=False,
                    )
                except FileNotFoundError:
                    return f"{path} went"
                if (found.st_size, _time(found.st_mtime)) != (size, mtime):
                    return f"{path} changed"
            return None
        case FolderMeasurement():
            if not ShareRef(path=need.path).resolve(video_root).is_dir():
                return f"{need.path} went"
            if folder(video_root, need.path).contents != need.contents:
                return f"{need.path} changed"
            return None
    raise TypeError(f"no measurement of {need!r}")


def _time(seconds: float) -> datetime:
    return datetime.fromtimestamp(seconds, UTC)
