"""`reelbarrow analyse`'s document: the files a manifest's unit of work
holds, measured.

The document is what the planner reads, from the share or from a fixture
(*Testing*, layer 1, in the design). So a fixture is the command's output,
captured where the media is. This module holds the document's types alone,
which the planner imports. `reelbarrow.analyse.measure` measures the share,
and only the gatherer runs it.

A field is here only because a rule reads it, and its description says what
for. A new rule that reads more adds a field, and the case that needs it
captures it.
"""

from datetime import datetime
from pathlib import PurePosixPath
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from reelbarrow.intake import FoundBy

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
    video_duration: float | None = Field(
        default=None,
        description="Seconds, the video stream's own, which the container's "
        "is longer than where audio runs past it. A Blu-ray transcode is "
        "paired by it, as HandBrake's predicted length is where its video "
        "stops. Null: not measured, as a raw copy's isn't.",
    )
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


class Unmeasured(Model):
    """A video that couldn't be measured, and why."""

    error: str


class Entry(Model):
    path: str = Field(description="From the share's root, as a manifest's.")
    mtime: AwareDatetime


class File(Entry):
    size: int
    video: Video | Unmeasured | None = Field(
        default=None,
        description="A video file's measurements, or why they couldn't be "
        "taken. Null: not a video.",
    )

    @property
    def name(self) -> str:
        return PurePosixPath(self.path).name

    @property
    def is_video(self) -> bool:
        return PurePosixPath(self.path).suffix.lower() in VIDEO_SUFFIXES

    @model_validator(mode="after")
    def _video_or_not(self) -> Self:
        if self.is_video != (self.video is not None):
            raise ValueError(
                f"{self.path}: a video is measured or says why not, and only a video"
            )
        return self


class Folder(Entry):
    """A folder and everything under it, flat: each entry's path says where
    it is, so a reader wanting every file or every path needn't walk a tree."""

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


ContentHash = Annotated[
    str,
    Field(
        pattern=r"^[0-9A-F]{32}$",
        description="TheDiscDB's content hash, 32 uppercase hex digits.",
    ),
]


class BlurayDisc(Model):
    """A Blu-ray backup, its structure read."""

    kind: Literal["bluray"] = "bluray"
    content_hash: ContentHash
    playlists: list[Playlist] = Field(description="Its playlists, in name order.")


class DvdDisc(Model):
    """A DVD, as a `VIDEO_TS` folder or an image, its structure read."""

    kind: Literal["dvd"] = "dvd"
    content_hash: ContentHash


class UnreadDisc(Model):
    """A disc's structure that couldn't be read, and why."""

    kind: Literal["unread"] = "unread"
    error: str


RawDisc = Annotated[BlurayDisc | DvdDisc | UnreadDisc, Field(discriminator="kind")]


class RawFolder(Folder):
    found: FoundBy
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
    # Left out where empty, so an analysis written before the field, and
    # its case's hash, are as they were.
    unreadable: list[str] = Field(
        default=[],
        exclude_if=lambda paths: not paths,
        description="Paths the manifest records whose state the share refuses "
        "to tell, such as a name ending in a space over SMB. Neither there nor "
        "missing, so the plan goes to review.",
    )

    model_config = ConfigDict(extra="ignore", frozen=True, populate_by_name=True)

    def to_json(self) -> dict:
        return self.model_dump(mode="json", by_alias=True)

    @property
    def listing(self) -> dict[str, tuple[int | None, datetime]]:
        """Every folder and file it found, by path: a file's size, a
        folder's None, and each one's time. What the executor walks again
        and compares before filing, so a file changed since planning stops
        it."""
        found: dict[str, tuple[int | None, datetime]] = {}
        for folder in [self.completed, *self.raw]:
            if folder is None:
                continue
            found[folder.path] = (None, folder.mtime)
            found |= {entry.path: (None, entry.mtime) for entry in folder.folders}
            found |= {file.path: (file.size, file.mtime) for file in folder.files}
        return found
