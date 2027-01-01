"""The files a manifest's job holds, and their measurements.

Two documents, each holding what a different part reads:

- **The analysis** (`Analysis`): every folder and file the job's folders
  hold, with each one's size and modification time, found by a walk that
  reads no media. A case records it, and the executor walks it again
  before filing.
- **The measurements** are needs (`reelbarrow.needs`), each keyed by the
  file it measures, answered by the measurer or from an earlier case of
  the same manifest where the file is unchanged: a video's properties
  (`Properties`), its streams' packets (`Packets`), and a raw folder's disc
  (`Read`). Each kind of need says which entries of
  the analysis it is asked of, so every file is measured. One kind is
  asked by a stage instead: how much audio a long title shares with the
  feature (`Overlap`), which classify asks once it has found the
  feature.

The planner's first stage, measure, joins the two (`Measured`): the form
every later stage reads, each video with its measurements and each raw
folder with its disc. `reelbarrow analyse` prints it.

This module holds types alone, which the planner imports.
`reelbarrow.analyse.measure` lists and measures the share, and only the
gatherer runs it.

A field is here only because a rule reads it, and its description says what
for. A new rule that reads more adds a field, and raises `MEASURE_VERSION`
where it changes what is measured.
"""

import hashlib
import json
import math
from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import PurePosixPath
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from reelbarrow.intake import FoundBy

SCHEMA = 2
# Raised by any change to what `reelbarrow.analyse.measure` records, or how:
# a field added to a measurement, or a fix to how a length is read. An
# earlier case's measurement of another version is never reused, and the
# file is measured afresh. `tests/test_measure_version.py` holds it: any
# change to the measuring code fails it until this is raised, or the change
# is declared not to affect measurements by recording its hash below alone.
MEASURE_VERSION = 5
MEASURING_SHA256 = "c24c350dddc1c3830dcd27b2c711d26f26836e25de1c964b4f746a8060537717"
# A DVD title's MKV and its transcode, in length and at each chapter's start
# (*Confidence*, a transcode is raw title X). MakeMKV's MKV is HandBrake's
# source, and a transcode's length equals its MKV's to the millisecond (E33).
PAIRING_TOLERANCE = 0.25
# HandBrake drops a chapter that starts this close to a title's end, from an
# MKV as from a Blu-ray playlist (E35): job 34's MKV has one at 1.03 s before
# its end, and its transcode, of equal length, doesn't.
HANDBRAKE_LAST_CHAPTER = 1.5
# Read for their properties; nothing else on the share is a video ARM
# makes or keeps.
VIDEO_SUFFIXES = frozenset({".mkv", ".mp4", ".m4v"})


class Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Strict(BaseModel):
    """A measurement as an answer gives it: exact, so the forms of one
    need's answer can't be mistaken for each other, and strict, so the
    reader refuses what the case's schema refuses (`"1"` is no count).
    None holds a datetime, which strictness would refuse as JSON gives it."""

    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


# --- The measurements, as answers give them ----------------------------------


class Unmeasured(Strict):
    """A video that couldn't be measured, and why."""

    error: str


class AudioTrack(Strict):
    codec: str | None
    language: str | None
    channels: int
    default: bool


class SubtitleTrack(Strict):
    codec: str | None
    language: str | None
    default: bool
    forced: bool


def default_track(audio: Sequence[AudioTrack]) -> AudioTrack | None:
    """The track a player starts with: the first flagged default, or the
    first of all. None: there is none."""
    return next((t for t in audio if t.default), next(iter(audio), None))


class Tracks(Strict):
    """A disc title's tracks, what a transcode of it could keep: a Blu-ray
    playlist's, read from the backup, or a DVD title's, its MKV's."""

    audio: list[AudioTrack] = Field(description="Each audio track, in order.")
    subtitles: list[SubtitleTrack] = Field(description="Each subtitle track, in order.")

    @property
    def default_audio(self) -> AudioTrack | None:
        """A Blu-ray flags none, and plays its first."""
        return default_track(self.audio)


class Encoding(Strict):
    """How a video is encoded: with its subtitle tracks, what says which of
    two transcodes of one disc title is the better
    (`stages.choose.transcodes`)."""

    matroska: bool = Field(
        description="Matroska, which can carry the identity and subtitle "
        "flags reelbarrow writes."
    )
    width: int
    height: int
    frame_rate: str = Field(description="As ffprobe gives it: `24000/1001`.")
    bits: int = Field(description="Bits a sample of the picture.")
    audio: list[AudioTrack] = Field(description="Each audio track, in order.")
    application: str | None = Field(
        description="What wrote the file, a Matroska file's writing "
        "application: `HandBrake 1.11.2 2026070600`. Null: it doesn't say."
    )
    encoded: (
        Annotated[str, Field(pattern=r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")] | None
    ) = Field(
        description="When it was written, in UTC, by a Matroska file's date, "
        "which an edit of its tags leaves as it was. Null: it doesn't say."
    )

    @property
    def default_audio(self) -> AudioTrack | None:
        """The track a player starts with. None: it has no audio."""
        return default_track(self.audio)

    def same_picture(self, other: "Encoding") -> bool:
        """Whether their frames are of one size, at one rate."""
        return (self.width, self.height, self.frame_rate) == (
            other.width,
            other.height,
            other.frame_rate,
        )


class Properties(Strict):
    """What a video says of itself and of each of its streams, read without
    reading it whole: its length, chapters, tracks, and encoding. What its
    streams hold is `Packets`."""

    duration: float = Field(description="Seconds, the container's.")
    video_duration: float | None = Field(
        default=None,
        description="Seconds, the video stream's own, which the container's "
        "is longer than where audio runs past it. A Blu-ray transcode is "
        "paired by it, as HandBrake's predicted length is where its video "
        "stops. Null: not read, `video_unread` saying why, or measured "
        "before it was taken of every video.",
    )
    video_unread: str | None = Field(
        default=None,
        exclude_if=lambda why: why is None,
        description="Why the video stream's length couldn't be read: not one "
        "video stream, or one with no length.",
    )
    chapters: list[float] = Field(
        description="Each chapter's start, in seconds. Empty: none listed."
    )
    subtitles: list[SubtitleTrack] | None = Field(
        default=None,
        description="Each subtitle track, in order. Null: measured before "
        "they were taken of every video.",
    )
    encoding: Encoding | None = Field(
        default=None,
        description="Null: not read, `encoding_unread` saying why, or measured "
        "before it was taken.",
    )
    encoding_unread: str | None = Field(
        default=None,
        exclude_if=lambda why: why is None,
        description="Why how it is encoded couldn't be read.",
    )

    @property
    def chapter_starts(self) -> list[float]:
        """Each chapter's start. An MKV with one chapter lists none, and it
        starts at 0."""
        return self.chapters or [0.0]

    def same_title_as(self, other: "Properties") -> bool:
        """Whether two transcodes are of one disc title, as far as their
        lengths and chapters say: equal in both."""
        ours, theirs = self.chapter_starts, other.chapter_starts
        return (
            abs(self.duration - other.duration) <= PAIRING_TOLERANCE
            and len(ours) == len(theirs)
            and all(
                abs(a - b) <= PAIRING_TOLERANCE
                for a, b in zip(ours, theirs, strict=True)
            )
        )

    def is_source_of(self, transcode: "Properties") -> tuple[bool, str]:
        """Whether this, a DVD title's MKV, is a transcode's source, and by
        what: equal in length and in every chapter's start."""
        length = abs(self.duration - transcode.duration)
        ours, theirs = self.chapter_starts, transcode.chapter_starts
        stub = ""
        if (
            len(ours) == len(theirs) + 1
            and self.duration - ours[-1] < HANDBRAKE_LAST_CHAPTER
        ):
            stub = f", and the source's last, {self.duration - ours[-1]:.2f} s from"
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


Sha256Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


# A stream with no packets: the hash of nothing.
_NOTHING = hashlib.sha256().hexdigest()


class StreamPackets(Strict):
    """One stream's packets: the pieces a file stores it in."""

    kind: Literal["video", "audio", "subtitle"]
    sha256: Sha256Digest = Field(
        description="SHA-256 of them, undecoded: equal in two files, the same stream."
    )
    count: int | None = Field(
        default=None,
        exclude_if=lambda count: count is None,
        description="How many. A subtitle stream has one for each line of text "
        "or picture put on screen. Left out: not counted, as in a DVD title's "
        "streams, or a case upgraded from an older schema.",
    )


class Hash(Strict):
    sha256: Sha256Digest = Field(
        description="SHA-256 of the file's bytes, whole, or of every file's in "
        "a folder with its path there: equal in two, the same."
    )


class Packets(Strict):
    """What a video's streams hold, found by reading it whole. What it says of
    the same streams, their codecs, languages, and flags, is `Properties`,
    which filing edits; it never edits a packet."""

    streams: list[StreamPackets] = Field(
        description="Each video, audio, and subtitle stream, in the file's "
        "order: one video stream, then its audio and subtitles."
    )

    @model_validator(mode="after")
    def _one_video(self) -> Self:
        # A transcode has one video stream; one with more isn't a copy of
        # one disc title, and its properties say so too.
        videos = [s for s in self.streams if s.kind == "video"]
        if len(videos) != 1:
            raise ValueError(f"{len(videos)} video streams, not one")
        return self

    @property
    def video(self) -> StreamPackets:
        """The video stream's."""
        return next(s for s in self.streams if s.kind == "video")

    def same_as(self, other: "Packets") -> bool:
        """Whether the two files hold the same picture, sound, and subtitles,
        every stream in the same order: interchangeable copies, whatever
        their tags. By the hashes alone, since the same packets are as many,
        counted or not."""
        return [(s.kind, s.sha256) for s in self.streams] == [
            (s.kind, s.sha256) for s in other.streams
        ]

    def lacks(self, other: "Packets") -> list[StreamPackets]:
        """Each of the other's streams that none here is the same as, whatever
        the order. One that holds nothing is lacked by none."""
        ours = {(s.kind, s.sha256) for s in self.streams}
        return [
            s
            for s in other.streams
            if (s.kind, s.sha256) not in ours and s.sha256 != _NOTHING
        ]


class Overlap(Strict):
    """How much of two videos' audio is the same, by Chromaprint
    (`analysis.alignment`): the shorter's audio, in 15-second windows,
    each looked for in the longer's."""

    windows: int = Field(description="The shorter's whole windows.")
    matched: int = Field(description="Those found in the longer.")
    coverage: float = Field(
        description="The share of the shorter's audio found in the longer, "
        "0 to 1: its matched windows' frames over all of its frames."
    )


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
    clips: int | None = Field(
        default=None,
        description="How many clips it has a `.clpi` for: the disc's every clip, "
        "which a backup stopped part way has too. Null: measured before they "
        "were counted.",
    )
    clips_short: list[str] | None = Field(
        default=None,
        description="Each of them whose `.m2ts` is absent, or shorter than its "
        "`.clpi` records: none, and the backup is whole. Null: measured before "
        "it was looked for.",
    )


# A DVD's IFO keeps time in its own seconds: 30 frames to a second on an
# NTSC disc, whose video runs at 30000/1001, so each is 1.001 s of playback;
# PAL's are playback seconds. Lengths here are in playback seconds, scaled
# from the IFO's by this, by the frame rate the IFO flags.
IFO_SECOND = {25.0: 1.0, 29.97: 1001 / 1000}


def makemkv_seconds(fps: float, cells: Iterable[float]) -> int:
    """A DVD title's length as MakeMKV reports it, and so as TheDiscDB
    lists it: each of its cells' whole seconds of the IFO's clock, summed
    (E33). `cells` are their lengths in playback seconds. On *The Princess
    Bride*'s image it gives TheDiscDB's lengths exactly, the feature 23 s
    short of what plays."""
    scale = IFO_SECOND[fps]
    return sum(math.floor(seconds / scale + 1e-9) for seconds in cells)


class DvdCell(Model):
    """One cell of a DVD title: a run of sectors of its title set, played
    for its seconds."""

    vts: int = Field(description="The title set whose sectors it counts in.")
    start: int = Field(description="Its first sector.")
    end: int = Field(description="The sector after its last.")
    seconds: float = Field(description="Seconds of playback, scaled as lengths.")


class DvdTitle(Model):
    """A DVD title, as lsdvd reads it from the image's IFOs
    (`analysis.dvd`): what pairs a transcode with it, names it from
    TheDiscDB, and tells its stills."""

    disc_title: int = Field(description="The DVD's own title number.")
    fps: float = Field(
        description="29.97 or 25, as the IFO flags it: what its cells' seconds "
        "are counted in, as MakeMKV and TheDiscDB count them."
    )
    duration: float = Field(description="Seconds of playback.")
    chapters: list[float] = Field(description="Each chapter's start, in seconds.")
    cells: list[DvdCell] = Field(description="What it plays, cell by cell.")
    start: int | None = Field(
        default=None,
        description="The image's sector its cells' sectors count from, where its "
        "title set's titles lie. Null: not of an image, or not read.",
    )

    def makemkv_seconds(self, cells: Sequence[DvdCell]) -> int:
        """The length of `cells` of this title as MakeMKV, and so TheDiscDB,
        counts it (`makemkv_seconds`): given the cells MakeMKV kept."""
        return makemkv_seconds(self.fps, (cell.seconds for cell in cells))

    def runs_of(self, video: Properties) -> list[tuple[int, int]]:
        """Each unbroken run of its cells that an MKV of it could be, by its
        first and the one after its last: one that plays as long as `video`
        within the pairing's tolerance and has its chapters at the same
        starts. They are the title's chapters that fall within the run, from
        its start, with one at 0."""
        bounds = [0.0]
        for cell in self.cells:
            bounds.append(bounds[-1] + cell.seconds)
        theirs = video.chapter_starts
        found = []
        for first in range(len(self.cells)):
            for last in range(first + 1, len(self.cells) + 1):
                start, end = bounds[first], bounds[last]
                if abs(end - start - video.duration) > PAIRING_TOLERANCE:
                    continue
                # A chapter at a cell's start, to within the rounding of lengths.
                ours = [
                    s - start for s in self.chapters if start - 0.01 <= s < end - 0.01
                ]
                if not ours or ours[0] > 0.01:
                    ours = [0.0, *ours]
                if len(ours) == len(theirs) and all(
                    abs(a - b) <= PAIRING_TOLERANCE
                    for a, b in zip(ours, theirs, strict=True)
                ):
                    found.append((first, last))
        return found

    def place(self, first: int, last: int) -> tuple[tuple[int, int, int], ...]:
        """The sectors of the image that a run of its cells plays, from
        `first` to the one before `last`: each its title set, first sector,
        and the one after its last. Two title sets can lie in one place, and
        titles of each then give the same, as title set 0; where a set lies
        isn't always known, and then its number tells it apart."""
        return tuple(
            (cell.vts, cell.start, cell.end)
            if self.start is None
            else (0, self.start + cell.start, self.start + cell.end)
            for cell in self.cells[first:last]
        )


class DvdDisc(Model):
    """A DVD, as a `VIDEO_TS` folder or an image, its structure read."""

    kind: Literal["dvd"] = "dvd"
    content_hash: ContentHash
    titles: list[DvdTitle] | None = Field(
        default=None,
        description="Its titles, in number order. Null: not read, "
        "`titles_unread` saying why, or measured before they were read.",
    )
    titles_unread: str | None = Field(
        default=None,
        exclude_if=lambda why: why is None,
        description="Why lsdvd couldn't read its titles.",
    )
    crc64: Annotated[str, Field(pattern=r"^[0-9a-f]{16}$")] | None = Field(
        default=None,
        description="pydvdid's CRC64, as ARM takes it of the disc, from an "
        "image's own directory: equal, the image is of that disc. An image "
        "re-stamped when it was made has another. Null: not of an image, "
        "or none could be had, `directory_unread` saying why.",
    )
    bytes_missing: int | None = Field(
        default=None,
        description="How far an image ends short of the last of its files, by "
        "its own directory: 0 is whole. Null: not of an image, or its "
        "directory not read.",
    )
    directory_unread: str | None = Field(
        default=None,
        exclude_if=lambda why: why is None,
        description="Why the image's directory, or a CRC64 from it, couldn't be read.",
    )


class UnreadDisc(Model):
    """A disc's structure that couldn't be read, and why."""

    kind: Literal["unread"] = "unread"
    error: str


RawDisc = Annotated[BlurayDisc | DvdDisc | UnreadDisc, Field(discriminator="kind")]


class Read(Strict):
    """A raw folder's disc, as its structure reads."""

    disc: RawDisc | None = Field(
        description="Null: the folder holds no disc structure, as a DVD "
        "ripped to MKVs alone doesn't."
    )


# --- The analysis, which a case records ---------------------------------------


class Node(Model):
    """Anything a listing finds on the share: a file or a folder, by its
    path and modification time."""

    path: str = Field(description="From the share's root, as a manifest's.")
    mtime: AwareDatetime


class Subfolder(Node):
    """A folder found under another (`Folder.folders`): its path and time
    alone, since its files are listed in the folder above it."""


class File(Node):
    size: int

    @property
    def name(self) -> str:
        return PurePosixPath(self.path).name

    @property
    def is_video(self) -> bool:
        return PurePosixPath(self.path).suffix.lower() in VIDEO_SUFFIXES

    @property
    def listed(self) -> "File":
        """This file as a listing found it: its path, size, and time alone,
        whatever was measured of it."""
        return File(path=self.path, mtime=self.mtime, size=self.size)


class Folder(Node):
    """A folder and everything under it, flat: each node's path says where
    it is, so a reader wanting every file or every path needn't walk a tree."""

    folders: list[Subfolder] = Field(description="Every folder under it, at any depth.")
    # A Sequence, not a list, so a measured folder can hold measured files
    # and still be a folder (`MeasuredFolder`): a list's items can't be
    # narrowed by a subclass.
    files: Sequence[File] = Field(description="Every file under it, at any depth.")

    def file(self, path: str) -> File | None:
        """The file at `path`, under this folder; None where it holds none
        there."""
        return next((f for f in self.files if f.path == path), None)

    def folder(self, path: str) -> "Folder | None":
        """The folder at `path`, listed: this one, or one under it; None
        where neither is."""
        if path == self.path:
            return self
        found = next((f for f in self.folders if f.path == path), None)
        if found is None:
            return None
        under = f"{path}/"
        return Folder(
            path=path,
            mtime=found.mtime,
            folders=[f for f in self.folders if f.path.startswith(under)],
            files=[f for f in self.files if f.path.startswith(under)],
        )

    @property
    def deepest_first(self) -> list[str]:
        """Its path and those of the folders under it, deepest first, the
        order they can be removed in."""
        under = sorted(
            (f.path for f in self.folders), key=lambda p: p.count("/"), reverse=True
        )
        return [*under, self.path]

    def holds(self, path: str) -> bool:
        """Whether anything is at `path`: this folder, a folder under it,
        or a file."""
        return (
            path == self.path
            or any(f.path == path for f in self.folders)
            or self.file(path) is not None
        )

    @property
    def listing(self) -> dict[str, tuple[int | None, datetime]]:
        """Every node by path, this folder's own among them: a file's size
        and a folder's None, and each one's time. Two listings equal, the
        folder holds what it did."""
        found: dict[str, tuple[int | None, datetime]] = {self.path: (None, self.mtime)}
        found |= {sub.path: (None, sub.mtime) for sub in self.folders}
        found |= {file.path: (file.size, file.mtime) for file in self.files}
        return found

    @property
    def contents(self) -> str:
        """A hash of every path under it, with each file's size and each
        node's time: equal, the folder holds what it did. A disc's
        structure is keyed by it (`needs.DiscStructure`), so a folder whose
        contents changed is read again."""
        nodes = sorted(
            [(s.path, None, s.mtime.isoformat()) for s in self.folders]
            + [(f.path, f.size, f.mtime.isoformat()) for f in self.files]
        )
        canonical = json.dumps(nodes, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canonical.encode()).hexdigest()


class RawFolder(Folder):
    found: FoundBy


class Analysis(Model):
    """What the job's folders hold, found without reading media."""

    schema_: Literal[2] = Field(alias="schema")
    source: str
    id: str
    completed: Folder | None = Field(
        description="The completed folder. Null: none recorded, or not there."
    )
    raw: list[RawFolder] = Field(description="Each raw folder intake found.")
    missing: list[str] = Field(
        description="Paths the manifest records that aren't on the share."
    )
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
            if folder is not None:
                found |= folder.listing
        return found


# --- The analysis measured, which the planner's stages read ------------------
#
# Held in memory alone, never recorded: each type is its analysis type, a
# subclass of it, with the measurements joined in, and named for it. So a
# measured file is a file, and a measured folder a folder, with its
# `contents` and every other property the analysis's type has.


class Video(Properties):
    """A video's measurements, joined: its properties, and for a transcode
    its packets."""

    packets: Packets | None = Field(
        default=None,
        description="Its streams' packets. Null: not measured, as a raw copy's "
        "aren't, since only a transcode is classified, and only its flags are "
        "edited.",
    )

    @classmethod
    def of(cls, properties: Properties, packets: Packets | None = None) -> Self:
        """A video by its properties, with its packets where they were read."""
        return cls(**dict(properties), packets=packets)

    @model_validator(mode="after")
    def _alike(self) -> Self:
        """The properties and the packets are of the same subtitle tracks,
        which are matched by their order."""
        if self.subtitles is not None and self.packets is not None:
            read = sum(s.kind == "subtitle" for s in self.packets.streams)
            if read != len(self.subtitles):
                raise ValueError(
                    f"{len(self.subtitles)} subtitle tracks, but {read} read"
                )
        return self

    @property
    def subtitle_events(self) -> list[tuple[SubtitleTrack, int]] | None:
        """Each subtitle track with its events, the lines of text or pictures
        it puts on screen: a packet each. None: not listed, or not
        counted."""
        if self.subtitles is None or self.packets is None:
            return None
        events = [
            s.count
            for s in self.packets.streams
            if s.kind == "subtitle" and s.count is not None
        ]
        if len(events) != len(self.subtitles):
            return None
        return list(zip(self.subtitles, events, strict=True))


class MeasuredFile(File):
    video: Video | Unmeasured | None = Field(
        default=None,
        description="A video file's measurements, or why they couldn't be "
        "taken. Null: not a video.",
    )

    @model_validator(mode="after")
    def _video_or_not(self) -> Self:
        if self.is_video != (self.video is not None):
            raise ValueError(
                f"{self.path}: a video is measured or says why not, and only a video"
            )
        return self


class MeasuredFolder(Folder):
    """A folder of the analysis, each of its videos measured: the same
    folder, its files measured files."""

    files: Sequence[MeasuredFile]


class MeasuredRawFolder(MeasuredFolder):
    """A raw folder of the analysis, its files measured and its disc
    read."""

    found: FoundBy
    disc: RawDisc | None = Field(
        default=None,
        description="Null: the folder holds no disc structure, as a DVD "
        "ripped to MKVs alone doesn't.",
    )


class Measured(Model):
    """The analysis with every measurement joined in: what the planner's
    stages read, and what `reelbarrow analyse` prints."""

    source: str
    id: str
    completed: MeasuredFolder | None
    raw: list[MeasuredRawFolder]
    missing: list[str]
    unreadable: list[str] = []

    def to_json(self) -> dict:
        return self.model_dump(mode="json")
