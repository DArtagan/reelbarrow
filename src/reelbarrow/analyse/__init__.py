"""`reelbarrow analyse`'s document: the files a manifest's unit of work
holds, measured.

The document is what the planner reads, from the share or from a fixture
(*Testing*, layer 1, in the design). So a fixture is the command's output,
captured where the media is. This module holds the document's types alone,
which the planner imports. `reelbarrow.analyse.measure` measures the share,
and only the gatherer runs it.

It holds only what a rule reads, each for the rule named:

- each file's size and modification time, for a plan's basis;
- a video's length and chapter starts, to identify the feature and pair it
  with its raw source;
- for a completed folder's videos, each subtitle track's flags and events, to
  tell a full track wrongly forced from a forced-only one;
- for those videos too, the video stream's MD5, to find two copies of one
  title;
- for a raw folder holding a disc's structure, the disc's content hash, which
  identifies it;
- for a Blu-ray backup, each playlist's play items and predicted transcode
  length, to pair a transcode with its playlist and find its TheDiscDB label.

Each new rule that reads more adds a field here, and the case that needs it
captures it.
"""

from pathlib import PurePosixPath
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from reelbarrow.intake import RawFound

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


class PlayItem(Model):
    """One stretch of a clip a Blu-ray playlist plays."""

    clip: str = Field(description="The clip's number, which names its `.m2ts`.")
    start: int = Field(description="Its in time, in the clip's 45 kHz ticks.")
    end: int = Field(description="Its out time, in the clip's 45 kHz ticks.")
    whole: bool = Field(
        description="It plays the clip from its first frame to its last, as "
        "its `.clpi` times them: a clip TheDiscDB labels is that extra only "
        "where it is played whole."
    )


class Playlist(Model):
    """A Blu-ray backup's playlist, a disc title: what it plays, and how
    long its transcode comes out."""

    name: str = Field(description="Its file name in `BDMV/PLAYLIST/`.")
    duration: float = Field(description="Seconds, its play items' summed.")
    handbrake_duration: float = Field(
        description="Seconds HandBrake's transcode of it comes out at "
        "(`analysis.bluray.Backup.handbrake_duration`)."
    )
    items: list[PlayItem] = Field(description="Its play items, in play order.")


class RawDisc(Model):
    """The disc a raw folder holds, as its structure identifies it: read,
    or why not."""

    content_hash: Annotated[str, Field(pattern=r"^[0-9A-F]{32}$")] | None = Field(
        default=None,
        description="TheDiscDB's content hash, 32 uppercase hex digits. "
        "Null: the disc couldn't be read, and `error` says why.",
    )
    playlists: list[Playlist] | None = Field(
        default=None,
        description="A Blu-ray backup's playlists, in name order. Null: not a "
        "Blu-ray backup, or not read.",
    )
    error: str | None = Field(
        default=None, description="Why the disc couldn't be read."
    )

    @model_validator(mode="after")
    def _read_or_why_not(self) -> Self:
        if (self.content_hash is None) == (self.error is None):
            raise ValueError("a raw disc has its content hash or an error, one")
        if self.error is not None and self.playlists is not None:
            raise ValueError("a raw disc that couldn't be read has no playlists")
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
