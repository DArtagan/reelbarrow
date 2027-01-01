import json
import re
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Literal

from reelbarrow.analysis.tools import AnalysisError, feed, run
from reelbarrow.analysis.udf import SECTOR

type Kind = Literal["video", "audio", "subtitle"]

# One line of ffmpeg's `streamhash` muxer: the stream's index among those
# mapped, its kind's letter, and its packets' hash.
_LINE = re.compile(r"^(\d+),(v|a|s),SHA256=([0-9a-f]{64})$")
_KINDS: dict[str, Kind] = {"v": "video", "a": "audio", "s": "subtitle"}


def stream_packets(path: Path) -> list[tuple[Kind, str, int]]:
    """Each video, audio, and subtitle stream's packets, the video's first and
    then each kind in the file's order: the stream's kind, their SHA-256, with
    no decoding, and how many there are. The measurement records them
    (`analyse.StreamPackets`); this gives only what the tools printed.

    Two passes, each reading the whole file: ffmpeg's to hash, and ffprobe's
    to count, from the cache the first filled.

    A stream's hash is its own: two files whose video streams hash equal
    hold the same picture, whatever their audio, subtitles, or tags, and two
    whose every stream does are interchangeable. reelbarrow's edit writes
    tags and flags, never packets, so a filed copy hashes as it did before
    filing. The encoder ARM runs is deterministic for identical input, so
    a re-rip of a disc hashes as the filing of it does (E69, in the design)."""
    hashes = _hashed(path)
    counts = _counted(path)
    for kind in _KINDS.values():
        hashed = sum(kind == found for found, _ in hashes)
        if hashed != len(counts[kind]):
            raise AnalysisError(
                f"{hashed} {kind} streams hashed, but {len(counts[kind])} counted"
            )
    counted = {kind: iter(found) for kind, found in counts.items()}
    return [(kind, sha256, next(counted[kind])) for kind, sha256 in hashes]


# Leaves out MPEG-2's user data, where a DVD's picture carries its closed
# captions. MakeMKV moves them into a text track of their own, so a title's MKV
# lacks them.
_NO_CAPTIONS = "filter_units=remove_types=178"
# How much of a stretch of an image ffmpeg reads to find its streams: a subtitle
# track's first line can come minutes into a film. It holds what it reads, so
# this bounds its memory too. A track it doesn't find is missing from its
# answer, so what holds that track is never found held.
_PROBED = 200_000_000
# An image is read a piece at a time.
_SECTORS = 2048


def title_streams(path: Path) -> list[tuple[Kind, str]]:
    """Each stream of a DVD title's MKV, its kind and hash, the closed captions
    left out of its picture: as `cell_streams` gives the title's in an image.
    Reads the whole file."""
    output = run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:V",
            "-map",
            "0:a?",
            "-map",
            "0:s?",
            "-c",
            "copy",
            "-bsf:v",
            _NO_CAPTIONS,
            "-f",
            "streamhash",
            "-hash",
            "sha256",
            "-",
        ]
    )
    return _parsed(output, path)


def cell_streams(
    path: Path, sectors: Sequence[tuple[int, int]]
) -> list[tuple[Kind, str]]:
    """Each stream of a stretch of a DVD image, its kind and hash: `sectors` are
    the image's that its cells play, each run's first and the one after its
    last, in play order.

    What a stream holds hashes the same however it is packed, so a title's MKV
    hashes as its cells do, but for the order of its streams and for any the
    disc's menus don't list, which MakeMKV leaves out (E78, in the design)."""

    def read() -> Iterator[bytes]:
        with path.open("rb") as image:
            for start, end in sectors:
                image.seek(start * SECTOR)
                for at in range(start, end, _SECTORS):
                    wanted = min(_SECTORS, end - at) * SECTOR
                    piece = image.read(wanted)
                    if len(piece) < wanted:
                        raise AnalysisError(f"{path.name} ends inside the title")
                    yield piece

    try:
        output = feed(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "mpeg",
                "-analyzeduration",
                "1000M",
                "-probesize",
                str(_PROBED),
                "-i",
                "-",
                "-map",
                "0:V",
                "-map",
                "0:a?",
                "-map",
                "0:s?",
                "-c",
                "copy",
                "-bsf:v",
                _NO_CAPTIONS,
                "-f",
                "streamhash",
                "-hash",
                "sha256",
                "-",
            ],
            read(),
        )
    except OSError as error:
        raise AnalysisError(f"{path.name} couldn't be read: {error}") from error
    return _parsed(output, path)


def _hashed(path: Path) -> list[tuple[Kind, str]]:
    """Each stream's kind and hash.

    `0:V` rather than `0:v` leaves out cover art, which ffmpeg presents as
    a video stream; `?` takes a kind the file may have none of."""
    output = run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-i",
            str(path),
            "-map",
            "0:V",
            "-map",
            "0:a?",
            "-map",
            "0:s?",
            "-c",
            "copy",
            "-f",
            "streamhash",
            "-hash",
            "sha256",
            "-",
        ]
    )
    return _parsed(output, path)


def _parsed(output: bytes, path: Path) -> list[tuple[Kind, str]]:
    """`streamhash`'s lines. A file with no video stream fails, as it isn't a
    video."""
    hashes = []
    for number, line in enumerate(output.decode().split()):
        found = _LINE.match(line)
        if found is None or int(found[1]) != number:
            raise AnalysisError(f"ffmpeg streamhash output not understood: {line!r}")
        hashes.append((_KINDS[found[2]], found[3]))
    if not hashes or hashes[0][0] != "video":
        raise AnalysisError(f"no video stream in {path.name}")
    return hashes


def _counted(path: Path) -> dict[Kind, list[int]]:
    """How many packets each stream has, by its kind, in the file's order.
    Cover art is left out, as `_hashed` leaves it."""
    output = run(
        [
            "ffprobe",
            "-v",
            "error",
            "-count_packets",
            "-show_entries",
            "stream=codec_type,nb_read_packets:stream_disposition=attached_pic",
            "-of",
            "json",
            str(path),
        ]
    )
    counts: dict[Kind, list[int]] = {kind: [] for kind in _KINDS.values()}
    for stream in json.loads(output).get("streams", ()):
        kind = stream.get("codec_type")
        if kind not in counts or stream.get("disposition", {}).get("attached_pic"):
            continue
        # A stream with no packets at all has no count: ffprobe leaves it out
        # of JSON, as it does on three of The Polar Express's extras.
        counts[kind].append(int(stream.get("nb_read_packets", 0)))
    return counts
