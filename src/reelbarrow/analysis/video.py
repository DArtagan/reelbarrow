import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from reelbarrow.analysis.tools import AnalysisError, run

type Kind = Literal["video", "audio", "subtitle"]

# One line of ffmpeg's `streamhash` muxer: the stream's index among those
# mapped, its kind's letter, and its packets' hash.
_LINE = re.compile(r"^(\d+),(v|a|s),SHA256=([0-9a-f]{64})$")
_KINDS: dict[str, Kind] = {"v": "video", "a": "audio", "s": "subtitle"}


@dataclass(frozen=True)
class StreamHash:
    """One stream's packets, hashed."""

    kind: Kind
    sha256: str


def stream_hashes(path: Path) -> list[StreamHash]:
    """The SHA-256 of each video, audio, and subtitle stream's packets, in
    the file's order, with no decoding. One pass reads the whole file.

    A stream's hash is its own: two files whose video streams hash equal
    hold the same picture, whatever their audio, subtitles, or tags, and two
    whose every stream does are interchangeable. reelbarrow's edit writes
    tags and flags, never packets, so a filed copy hashes as it did before
    filing. The encoder ARM runs is deterministic for identical input, so
    a re-rip of a disc hashes as the filing of it does (E69, in the design).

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
        hashes.append(StreamHash(kind=_KINDS[found[2]], sha256=found[3]))
    if not hashes or hashes[0].kind != "video":
        raise AnalysisError(f"no video stream in {path.name}")
    return hashes
