"""A Blu-ray backup's structure: its clips and the playlists that play them.

A clip is one stream on the disc (`BDMV/STREAM/<name>.m2ts`), and its
`BDMV/CLIPINF/<name>.clpi` describes it. A playlist
(`BDMV/PLAYLIST/<name>.mpls`) is a disc title. It holds play items and the
chapter marks on them; each play item is a stretch of a clip between an in and
an out time. Many playlists can play one clip, whole or a stretch at a time: a
menu loop plays a long clip five seconds at a time.
"""

import json
import struct
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Self

from reelbarrow.analysis.segments import Segment
from reelbarrow.analysis.tools import AnalysisError, run

# A clip's times count a 45 kHz clock.
TICKS = 45000
# A clip's .m2ts holds 192-byte source packets.
PACKET = 192
# A playlist mark of this type is a chapter; type 2 is a link point.
_ENTRY_MARK = 1
# HandBrake drops a chapter that starts within this many seconds of a title's
# end (libhb/bd.c, 1.10 and 1.11).
HANDBRAKE_CHAPTER_MARGIN = 1.5
# Where a .clpi's ClipInfo records its source packet count: the 4-byte
# number_of_source_packets, after the header, ClipInfo's length, and its
# fields before (ARM's patch reads it at the same offset).
_PACKETS_AT = 56
# An EP_map entry's stream type for video.
_EP_VIDEO = 1


@dataclass(frozen=True, slots=True)
class Clip:
    # Its number, which names its files in BDMV/CLIPINF/ and BDMV/STREAM/ and a
    # play item's clip.
    name: str
    # Its .m2ts's length in 192-byte packets, which the content hash reads.
    packets: int
    # When its first frame is presented and its last ends, in the 45 kHz ticks
    # a play item's in and out times count: a play item between these two
    # times plays the whole clip.
    span: tuple[int, int]
    # Where its video can be entered: each I-picture's time on the clip's 45 kHz
    # clock, rounded down to 256 ticks as the EP map stores it. libbluray finds a
    # mark at the last of these at or before it, from the same rounded values.
    entry_points: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Playlist:
    # Its file name in BDMV/PLAYLIST/, as the stamp's `playlist` gives it.
    name: str
    # Each play item's clip between its in and out times, in play order.
    items: tuple[Segment, ...]
    # Each chapter's mark: the play item it falls in, and its time on that
    # item's clip.
    chapter_marks: tuple[tuple[int, int], ...]

    @property
    def duration(self) -> float:
        return sum(item.seconds for item in self.items)

    @property
    def item_starts(self) -> tuple[float, ...]:
        """Where each play item begins, in seconds from the start of the playlist."""
        starts, elapsed = [], 0.0
        for item in self.items:
            starts.append(elapsed)
            elapsed += item.seconds
        return tuple(starts)

    @property
    def chapter_starts(self) -> tuple[float, ...]:
        """Where each chapter begins, in seconds from the start of the playlist."""
        starts = self.item_starts
        return tuple(
            starts[item] + (stamp - self.items[item].start) / TICKS
            for item, stamp in self.chapter_marks
        )


@dataclass(frozen=True, slots=True)
class Backup:
    """A backup's clips and playlists, every clip a playlist plays among its
    clips."""

    clips: dict[str, Clip]
    playlists: tuple[Playlist, ...]

    def __post_init__(self) -> None:
        for playlist in self.playlists:
            for item in playlist.items:
                if item.source not in self.clips:
                    raise AnalysisError(
                        f"{playlist.name} plays clip {item.source}, which has no .clpi"
                    )

    @classmethod
    def from_folder(cls, root: Path) -> Self:
        """The backup in a folder, given the folder holding its `BDMV/`.

        Raises AnalysisError where its structure can't be read, or a playlist
        plays a clip it has no information for: a backup missing a `.clpi`
        is broken, and nothing about it is predicted."""
        return cls(clips=clips(root), playlists=playlists(root))

    def handbrake_duration(self, playlist: Playlist) -> float:
        """The length HandBrake's transcode of a playlist comes out at, in seconds.

        The playlist's own, unless a chapter starts within 1.5 s of its end.
        HandBrake drops that chapter, and its reader ends the encode when playback
        reaches it, which libbluray does at the clip's last entry point at or
        before the mark. On 22 transcodes this is within two frames of the file
        (E35); a tolerance on the playlist's length is up to a second wrong.
        """
        duration, starts = playlist.duration, playlist.item_starts
        for (item, stamp), start in zip(
            playlist.chapter_marks, playlist.chapter_starts, strict=True
        ):
            if duration - start >= HANDBRAKE_CHAPTER_MARGIN:
                continue
            segment = playlist.items[item]
            before = [
                p
                for p in self.clips[str(segment.source)].entry_points
                if segment.start <= p <= stamp
            ]
            point = max(before, default=segment.start)
            return starts[item] + (point - segment.start) / TICKS
        return duration

    def plays_whole(self, item: Segment) -> bool:
        """Whether a play item plays its clip from its first frame to its last.

        To the tick, as the deployment repository's `arm-title-selection`
        measured on four of our backups (jobs 78, 79, 80, and 83). Of 5,043
        play items, 4,598 play their clip's span exactly. Another 145 stop one
        frame short; those are menu transitions. The other 300 play part of
        their clip, as a menu loop does."""
        return (item.start, item.end) == self.clips[str(item.source)].span


def playlists(root: Path) -> tuple[Playlist, ...]:
    """Read every playlist of a raw Blu-ray copy, given the directory holding BDMV/."""
    folder = root / "BDMV" / "PLAYLIST"
    if not folder.is_dir():
        raise AnalysisError(f"{root} has no BDMV/PLAYLIST directory")
    return tuple(
        parse_mpls(path.name, path.read_bytes())
        for path in sorted(folder.iterdir())
        if path.suffix.lower() == ".mpls"
    )


def parse_mpls(name: str, data: bytes) -> Playlist:
    """Read one playlist's play items and chapter marks.

    Only the first angle of a multi-angle item is read, the one a player starts
    on. Sub-paths, which carry secondary audio and video, are not.
    """
    if data[:4] != b"MPLS":
        raise AnalysisError(f"{name} is not a playlist")
    try:
        items_at, marks_at = struct.unpack_from(">II", data, 8)
        (count,) = struct.unpack_from(">H", data, items_at + 6)
        offset = items_at + 10
        items = []
        for _ in range(count):
            (length,) = struct.unpack_from(">H", data, offset)
            clip = data[offset + 2 : offset + 7].decode("ascii")
            start, end = struct.unpack_from(">II", data, offset + 14)
            items.append(Segment(clip, start, end, (end - start) / TICKS))
            offset += 2 + length

        marks = []
        (count,) = struct.unpack_from(">H", data, marks_at + 4)
        for mark in range(count):
            kind, item, stamp = struct.unpack_from(
                ">xBHI", data, marks_at + 6 + 14 * mark
            )
            if kind == _ENTRY_MARK and item < len(items):
                marks.append((item, stamp))
    except (struct.error, UnicodeDecodeError) as error:
        raise AnalysisError(f"{name} is not a playlist this reads: {error}") from error
    return Playlist(name, tuple(items), tuple(marks))


def clips(root: Path) -> dict[str, Clip]:
    """Read every clip's information, given the directory holding BDMV/."""
    folder = root / "BDMV" / "CLIPINF"
    if not folder.is_dir():
        raise AnalysisError(f"{root} has no BDMV/CLIPINF directory")
    clips = (
        parse_clpi(path.stem, path.read_bytes())
        for path in sorted(folder.iterdir())
        if path.suffix.lower() == ".clpi"
    )
    return {clip.name: clip for clip in clips}


def short(root: Path, clips: Iterable[Clip]) -> list[str]:
    """Each clip whose `.m2ts` is absent, or shorter than its `.clpi` records,
    given the directory holding BDMV/: what a backup stopped part way lacks.
    Every such backup on the share has all its `.clpi`s."""
    folder = root / "BDMV" / "STREAM"
    sizes = (
        {path.name.lower(): path.stat().st_size for path in folder.iterdir()}
        if folder.is_dir()
        else {}
    )
    return sorted(
        clip.name
        for clip in clips
        if sizes.get(f"{clip.name}.m2ts".lower(), 0) < PACKET * clip.packets
    )


def packets(data: bytes, name: str) -> int:
    """A clip's packet count, from as much of its `.clpi` as holds it: all
    a partial backup's content hash needs."""
    if len(data) < _PACKETS_AT + 4 or data[:4] != b"HDMV":
        raise AnalysisError(f"{name}.clpi is not clip information")
    (count,) = struct.unpack_from(">I", data, _PACKETS_AT)
    return count


def parse_clpi(name: str, data: bytes) -> Clip:
    """Read a clip's packet count, its span and its entry points.

    The span is its only STC sequence's presentation start and end: a clip of
    more than one time base is refused, as no one pair of times spans it,
    and none of our backups' 226 clips has one. The entry points are its EP
    map's: each entry splits an I-picture's time between a coarse table and
    a fine one, the bit they share kept in the fine, as libbluray
    reassembles them.
    """
    count = packets(data, name)
    try:
        sequences, _, cpi = struct.unpack_from(">III", data, 8)
        if data[sequences + 5] != 1 or data[sequences + 10] != 1:
            raise AnalysisError(f"{name}.clpi has more than one time base")
        span = struct.unpack_from(">II", data, sequences + 18)
        return Clip(name, count, span, _ep_map(data, cpi))
    except (struct.error, IndexError) as error:
        raise AnalysisError(
            f"{name}.clpi is not clip information this reads: {error}"
        ) from error


def _ep_map(data: bytes, cpi: int) -> tuple[int, ...]:
    (length,) = struct.unpack_from(">I", data, cpi)
    if length == 0:
        return ()
    ep_map = cpi + 6
    for stream in range(data[ep_map + 1]):
        entry = ep_map + 2 + 12 * stream
        packed = int.from_bytes(data[entry + 2 : entry + 8], "big")
        if (packed >> 34) & 0xF != _EP_VIDEO:
            continue
        coarse_count, fine_count = (packed >> 18) & 0xFFFF, packed & 0x3FFFF
        (table,) = struct.unpack_from(">I", data, entry + 8)
        return _entry_points(data, ep_map + table, coarse_count, fine_count)
    return ()


def _entry_points(
    data: bytes, table: int, coarse_count: int, fine_count: int
) -> tuple[int, ...]:
    (fine_at,) = struct.unpack_from(">I", data, table)
    coarse = [
        struct.unpack_from(">I", data, table + 4 + 8 * i)[0]
        for i in range(coarse_count)
    ]
    # Each coarse entry gives its first fine entry's index and the high bits.
    firsts = [word >> 14 for word in coarse] + [fine_count]
    points = []
    for i, word in enumerate(coarse):
        high = (word & 0x3FFF & ~1) << 18
        for f in range(firsts[i], firsts[i + 1]):
            (fine,) = struct.unpack_from(">I", data, table + fine_at + 4 * f)
            points.append(high + (((fine >> 17) & 0x7FF) << 8))
    return tuple(points)


# mkvmerge's names for a Blu-ray's subtitles, as ffprobe names them in a
# transcode: the two are compared.
_SUBTITLES = {"HDMV PGS": "hdmv_pgs_subtitle", "HDMV TextST": "hdmv_text_subtitle"}


@dataclass(frozen=True, slots=True)
class Track:
    # "audio" or "subtitles".
    kind: str
    codec: str
    language: str | None
    # An audio track's; None for a subtitle track.
    channels: int | None


def tracks(root: Path, playlist: str) -> list[Track]:
    """A playlist's audio and subtitle tracks, in the disc's order, by
    mkvmerge, which opens a playlist as it does a file: the languages are the
    playlist's, and the channels the clip's own, which the disc's structure
    gives only as "multichannel"."""
    path = root / "BDMV" / "PLAYLIST" / playlist
    return parse_tracks(run(["mkvmerge", "-J", str(path)]))


def parse_tracks(output: bytes) -> list[Track]:
    try:
        document = json.loads(output)
        if not document["container"]["properties"].get("playlist"):
            raise AnalysisError("mkvmerge doesn't read it as a playlist")
        found = [
            Track(
                kind=track["type"],
                codec=_SUBTITLES.get(track["codec"], track["codec"]),
                language=track["properties"].get("language"),
                channels=track["properties"].get("audio_channels"),
            )
            for track in document["tracks"]
            if track["type"] in ("audio", "subtitles")
        ]
    except (ValueError, KeyError, TypeError) as error:
        raise AnalysisError(f"mkvmerge output not understood: {error}") from error
    if any(t.kind == "audio" and t.channels is None for t in found):
        raise AnalysisError("mkvmerge gives an audio track no channels")
    return found
