"""Measuring a manifest's unit of work on the share, into `reelbarrow
analyse`'s document.

The gatherer's: it runs the analysis tools, so the planner never imports it
(`tests/test_planner_imports.py`). Functions, each given what it reads and
returning a document's value, as the planner's stages are. A measurement
that fails is recorded in the document as why, rather than raised, so one
unreadable file or disc sends its unit to review and the rest are measured.
It writes nothing.
"""

import os
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from reelbarrow import intake
from reelbarrow.analyse import (
    SCHEMA,
    VIDEO_SUFFIXES,
    Analysis,
    BlurayDisc,
    DvdDisc,
    Entry,
    File,
    Folder,
    PlayItem,
    Playlist,
    RawDisc,
    RawFolder,
    Subtitle,
    Unmeasured,
    UnreadDisc,
    Video,
)
from reelbarrow.analysis import bluray, content_hash, video
from reelbarrow.analysis.probe import Probe, probe, subtitle_events
from reelbarrow.analysis.tools import AnalysisError
from reelbarrow.intake import RawIndex
from reelbarrow.manifest import Manifest, ShareRef


def analyse(job: Manifest, video_root: Path, raw_index: RawIndex) -> Analysis:
    location = intake.locate(job, video_root, raw_index)
    completed = None
    if location.completed is not None:
        completed = folder(video_root, location.completed, transcodes=True)
    raw = []
    for found in location.raw:
        measured = folder(video_root, found.path)
        raw.append(
            RawFolder(
                **dict(measured),
                found=found.found,
                disc=disc(video_root, measured),
            )
        )
    return Analysis(
        schema=SCHEMA,
        source=job.source,
        id=job.id,
        completed=completed,
        raw=raw,
        missing=list(location.missing),
        unreadable=list(location.unreadable),
    )


def folder(video_root: Path, path: str, *, transcodes: bool = False) -> Folder:
    """A folder and everything under it. With `transcodes`, a completed
    folder's, each video's subtitle tracks are counted and its video's MD5
    taken too: its copies are the ones classified and edited, and both read
    the whole file."""
    resolved = ShareRef(path=path).resolve(video_root)
    folders: list[Entry] = []
    files: list[File] = []
    for share, stat, is_folder in intake.walk(video_root, path):
        if is_folder:
            folders.append(Entry(path=share, mtime=_time(stat.st_mtime)))
        else:
            files.append(file(video_root, share, stat, transcodes=transcodes))
    return Folder(
        path=path,
        mtime=_time(resolved.stat().st_mtime),
        folders=folders,
        files=files,
    )


def file(
    video_root: Path, path: str, stat: os.stat_result, *, transcodes: bool
) -> File:
    measured: Video | Unmeasured | None = None
    if PurePosixPath(path).suffix.lower() in VIDEO_SUFFIXES:
        try:
            measured = _video(ShareRef(path=path).resolve(video_root), transcodes)
        except (AnalysisError, ValueError) as error:
            measured = Unmeasured(error=str(error))
    return File(
        path=path, mtime=_time(stat.st_mtime), size=stat.st_size, video=measured
    )


def _video(path: Path, transcode: bool) -> Video:
    measured = probe(path)
    if measured.duration is None:
        raise AnalysisError("ffprobe gives no duration")
    subtitles = None
    if transcode:
        tracks = measured.of_type("subtitle")
        events = subtitle_events(path)
        if len(events) != len(tracks):
            raise AnalysisError(
                f"{len(tracks)} subtitle tracks, but events counted for {len(events)}"
            )
        subtitles = [
            Subtitle(
                codec=track.codec_name,
                language=track.language,
                default=track.default,
                forced=track.forced,
                events=count,
            )
            for track, count in zip(tracks, events, strict=True)
        ]
    return Video(
        duration=measured.duration,
        video_duration=_video_duration(measured) if transcode else None,
        chapters=[chapter.start for chapter in measured.chapters],
        subtitles=subtitles,
        md5=video.md5(path) if transcode else None,
    )


def _video_duration(measured: Probe) -> float:
    """The one video stream's own length. Cover art, which ffprobe shows as
    a video stream, is left out by its disposition, as `video.md5` leaves it
    out by `0:V`."""
    streams = [s for s in measured.of_type("video") if not s.attached_pic]
    if len(streams) != 1:
        raise AnalysisError(f"{len(streams)} video streams, not one")
    (stream,) = streams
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
            return DvdDisc(content_hash=content_hash.video_ts(root))
        if len(images) == 1:
            image = ShareRef(path=images[0].path).resolve(video_root)
            return DvdDisc(content_hash=content_hash.image(image))
    except (AnalysisError, OSError) as error:
        return UnreadDisc(error=str(error))
    if len(images) > 1:
        return UnreadDisc(error=f"{len(images)} images in one folder")
    return None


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
    )


def _time(seconds: float) -> datetime:
    return datetime.fromtimestamp(seconds, UTC)
