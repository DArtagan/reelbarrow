import json
import re
from pathlib import Path
from typing import Literal

from reelbarrow.analysis.tools import AnalysisError, run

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


def _hashed(path: Path) -> list[tuple[Kind, str]]:
    """Each stream's kind and hash.

    `0:V` rather than `0:v` leaves out cover art, which ffmpeg presents as
    a video stream; `?` takes a kind the file may have none of. A file with
    no video stream fails, as it isn't a video."""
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
    ).decode()
    hashes = []
    for number, line in enumerate(output.split()):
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
