"""`reelbarrow analyse`: the files a manifest's unit of work holds, measured.

The document is what the planner reads, from the share or from a fixture
(*Testing*, layer 1, in the design), so a fixture is this command's output,
captured where the media is. It holds only what a rule reads: each file's size
and modification time, which a plan's basis records; a video's length and
chapter starts, which identify the feature and pair it with its raw source;
for a completed folder's videos, each subtitle track's flags and events,
which tell a full track wrongly forced from a forced-only one, and the video
stream's MD5, which finds two copies of one title; and for a raw
folder holding a disc's structure, the disc's content hash, its identity,
and for a Blu-ray backup each playlist's clips and predicted transcode
length, which pair a transcode with its playlist and find its TheDiscDB
label.
Each new rule that reads more adds a field here, and the case that needs it
captures it. It identifies nothing and plans nothing, and writes no files.
"""

import os
from datetime import UTC, datetime
from functools import partial
from pathlib import Path, PurePosixPath
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from reelbarrow import intake
from reelbarrow.analysis import bluray, content_hash, video
from reelbarrow.analysis.probe import probe, subtitle_events
from reelbarrow.analysis.tools import AnalysisError
from reelbarrow.intake import RawFound, RawIndex
from reelbarrow.manifest import Manifest, ShareRef

SCHEMA = 1
# Probed for length and chapters; nothing else on the share is a video ARM
# makes or keeps.
VIDEO_SUFFIXES = frozenset({".mkv", ".mp4", ".m4v"})


class Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Subtitle(Model):
    codec: str | None
    language: str | None
    default: bool
    forced: bool
    events: int = Field(description="Lines of text or pictures put on screen.")


class Video(Model):
    duration: float = Field(description="Seconds, the container's.")
    chapters: list[float] = Field(
        description="Each chapter's start, in seconds. Empty: none listed."
    )
    subtitles: list[Subtitle] | None = Field(
        default=None,
        description="Each subtitle track, in the file's order. Null: not "
        "counted, as a raw copy's aren't: counting reads the whole file, and "
        "only a transcode's flags are edited.",
    )
    md5: Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")] | None = Field(
        default=None,
        description="MD5 of the video stream's packets, undecoded: equal in two "
        "files, the same video. Null: not measured, as a raw copy's isn't, "
        "since only a transcode is classified.",
    )


class Entry(Model):
    path: str = Field(description="From the share's root, as a manifest's.")
    mtime: AwareDatetime


class File(Entry):
    size: int
    video: Video | None = Field(
        default=None, description="A video file's measurements. Null: not a video."
    )
    error: str | None = Field(
        default=None, description="Why a video couldn't be measured."
    )

    @property
    def name(self) -> str:
        return PurePosixPath(self.path).name

    @property
    def is_video(self) -> bool:
        return PurePosixPath(self.path).suffix.lower() in VIDEO_SUFFIXES


class Folder(Entry):
    folders: list[Entry] = Field(description="Every folder under it, at any depth.")
    files: list[File] = Field(description="Every file under it, at any depth.")


class Clip(Model):
    """One play item of a Blu-ray playlist: a clip between two times."""

    clip: str = Field(description="Its number, which names its `.m2ts`.")
    start: int = Field(description="Its in time, in the clip's 45 kHz ticks.")
    end: int = Field(description="Its out time, in the clip's 45 kHz ticks.")


class Playlist(Model):
    """A Blu-ray backup's playlist, a disc title, as `analysis.bluray` reads
    it: what it plays, and how long its transcode comes out."""

    playlist: str = Field(description="Its file name in `BDMV/PLAYLIST/`.")
    seconds: float = Field(description="Its length, its play items' summed.")
    handbrake_seconds: float | None = Field(
        description="The length HandBrake's transcode of it comes out at "
        "(`Playlist.handbrake_duration`). Null: a clip it plays has no "
        "`.clpi`, so it can't be predicted."
    )
    clips: list[Clip] = Field(description="Its play items, in play order.")


class RawDisc(Model):
    """The disc a raw folder holds, as its structure identifies it."""

    content_hash: Annotated[str, Field(pattern=r"^[0-9A-F]{32}$")] | None = Field(
        default=None,
        description="TheDiscDB's content hash, 32 uppercase hex digits. "
        "Null: not computed, and `error` says why.",
    )
    error: str | None = Field(
        default=None, description="Why the content hash couldn't be computed."
    )
    playlists: list[Playlist] | None = Field(
        default=None,
        description="A Blu-ray backup's playlists, in name order. Null: not a "
        "Blu-ray backup, or not read, and `playlists_error` says why.",
    )
    playlists_error: str | None = Field(
        default=None, description="Why a Blu-ray backup's playlists weren't read."
    )

    @model_validator(mode="after")
    def _hash_or_why_not(self) -> Self:
        if (self.content_hash is None) == (self.error is None):
            raise ValueError("a raw disc has its content hash or an error, one")
        if self.playlists is not None and self.playlists_error is not None:
            raise ValueError("a raw disc's playlists or why not, not both")
        return self


class RawFolder(Folder):
    found: RawFound
    disc: RawDisc | None = Field(
        default=None,
        description="Null: the folder holds no disc structure, as a DVD "
        "ripped to MKVs alone doesn't.",
    )


class Analysis(Model):
    schema_: Literal[1] = Field(alias="schema")
    source: str
    id: str
    completed: Folder | None = Field(
        description="The completed folder. Null: none recorded, or not there."
    )
    raw: list[RawFolder] = Field(description="Each raw folder intake found.")
    missing: list[str] = Field(
        description="Paths the manifest records that aren't on the share."
    )

    model_config = ConfigDict(extra="ignore", frozen=True, populate_by_name=True)

    def to_json(self) -> dict:
        return self.model_dump(mode="json", by_alias=True)


def _time(seconds: float) -> datetime:
    return datetime.fromtimestamp(seconds, UTC)


def measure(video_root: Path, path: str, *, subtitles: bool = False) -> Folder:
    """A folder and everything under it; with `subtitles`, each video's
    subtitle tracks counted and its video's MD5 taken too, a completed
    folder's, as its copies are the ones classified and edited."""
    resolved = ShareRef(path=path).resolve(video_root)
    folders: list[Entry] = []
    files: list[File] = []
    for share, stat, is_folder in intake.walk(video_root, path):
        if is_folder:
            folders.append(Entry(path=share, mtime=_time(stat.st_mtime)))
        else:
            files.append(_file(video_root, share, stat, subtitles))
    return Folder(
        path=path,
        mtime=_time(resolved.stat().st_mtime),
        folders=folders,
        files=files,
    )


def _file(video_root: Path, path: str, stat: os.stat_result, subtitles: bool) -> File:
    file = File(path=path, mtime=_time(stat.st_mtime), size=stat.st_size)
    if not file.is_video:
        return file
    resolved = ShareRef(path=path).resolve(video_root)
    try:
        measured = probe(resolved)
        events = subtitle_events(resolved) if subtitles else None
        digest = video.md5(resolved) if subtitles else None
    except (AnalysisError, ValueError) as error:
        return file.model_copy(update={"error": str(error)})
    if measured.duration is None:
        return file.model_copy(update={"error": "ffprobe gives no duration"})
    tracks = measured.of_type("subtitle")
    if events is not None and len(events) != len(tracks):
        return file.model_copy(
            update={
                "error": f"{len(tracks)} subtitle tracks, but events counted "
                f"for {len(events)}"
            }
        )
    measured_video = Video(
        duration=measured.duration,
        chapters=[chapter.start for chapter in measured.chapters],
        md5=digest,
        subtitles=None
        if events is None
        else [
            Subtitle(
                codec=track.codec_name,
                language=track.language,
                default=track.default,
                forced=track.forced,
                events=count,
            )
            for track, count in zip(tracks, events, strict=True)
        ],
    )
    return file.model_copy(update={"video": measured_video})


def disc(video_root: Path, folder: Folder) -> RawDisc | None:
    """The disc in a raw folder: a Blu-ray backup's `BDMV/`, a `VIDEO_TS/`,
    or one DVD image at its top."""
    root = ShareRef(path=folder.path).resolve(video_root)
    top = PurePosixPath(folder.path)
    images = [
        f
        for f in folder.files
        if PurePosixPath(f.path).parent == top
        and PurePosixPath(f.path).suffix.lower() == ".iso"
    ]
    # A Blu-ray backup's BDMV/ first: MakeMKV's backup is the disc's
    # structure, and an image beside it is no other disc's.
    if (root / "BDMV").is_dir():
        compute = partial(content_hash.bluray, root)
        try:
            found = RawDisc(content_hash=compute())
        except (AnalysisError, OSError) as error:
            found = RawDisc(error=str(error))
        try:
            return found.model_copy(update={"playlists": playlists(root)})
        except (AnalysisError, OSError) as error:
            return found.model_copy(update={"playlists_error": str(error)})
    elif (root / "VIDEO_TS").is_dir():
        compute = partial(content_hash.video_ts, root)
    elif len(images) == 1:
        compute = partial(
            content_hash.image, ShareRef(path=images[0].path).resolve(video_root)
        )
    elif len(images) > 1:
        return RawDisc(error=f"{len(images)} images in one folder")
    else:
        return None
    try:
        return RawDisc(content_hash=compute())
    except (AnalysisError, OSError) as error:
        return RawDisc(error=str(error))


def playlists(root: Path) -> list[Playlist]:
    """A Blu-ray backup's playlists, given the folder holding its `BDMV/`."""
    clips = bluray.clips(root)
    found = []
    for playlist in bluray.playlists(root):
        try:
            predicted: float | None = playlist.handbrake_duration(clips)
        except AnalysisError:
            predicted = None
        found.append(
            Playlist(
                playlist=playlist.playlist,
                seconds=round(playlist.duration, 6),
                handbrake_seconds=None if predicted is None else round(predicted, 6),
                clips=[
                    Clip(clip=str(item.source), start=item.start, end=item.end)
                    for item in playlist.items
                ],
            )
        )
    return found


def analyse(job: Manifest, video_root: Path, raw_index: RawIndex) -> Analysis:
    location = intake.locate(job, video_root, raw_index)
    completed = None
    if location.completed is not None:
        completed = measure(video_root, location.completed, subtitles=True)
    raw = []
    for folder in location.raw:
        measured = measure(video_root, folder.path)
        raw.append(
            RawFolder(
                **dict(measured),
                found=folder.found,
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
    )
