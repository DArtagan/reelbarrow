"""TheDiscDB's content hash: a disc's identity, and its key there.

The *optical-disc-manifest* v1 specification, section 4.1
(<https://github.com/TheDiscDb/optical-disc-manifest>), defines it from the
sizes of a disc's media files: a Blu-ray's `BDMV/STREAM/*.m2ts`, or a DVD's
`VIDEO_TS/*.VOB`, `*.IFO` and `*.BUP`, keyed by bare file name, sorted by
byte value, each size an 8-byte little-endian integer, all hashed with MD5
and written as 32 uppercase hex digits.

It is computed here from what a raw copy keeps whether or not the copy is
whole, so a partial copy is known as its disc:

- **A Blu-ray backup** from its `BDMV/CLIPINF/*.clpi`: each records its
  clip's packet count, and a clip's `.m2ts` is 192 bytes a packet. On all 74
  of the share's whole backups every clip agreed with its file, and the 13
  partial ones gave their whole twins' hashes (measured 2026-12-03, in the
  extras spec).
- **A DVD image** from the sizes in its own directory, which MakeMKV writes
  first: ISO 9660 where the image has it, else UDF, as libdvdread reads it.
- **A `VIDEO_TS` folder** from its files' sizes.

An MKV-only rip keeps no sizes, and has no content hash.
"""

import hashlib
import struct
from collections.abc import Iterable, Mapping
from pathlib import Path

from reelbarrow.analysis import udf
from reelbarrow.analysis.bluray import PACKET, Clip
from reelbarrow.analysis.tools import AnalysisError

_DVD_SUFFIXES = (".VOB", ".IFO", ".BUP")


def from_sizes(sizes: Mapping[str, int]) -> str:
    """The hash of media files' sizes, keyed by bare file name."""
    if not sizes:
        raise AnalysisError("no media files to hash")
    # Ordinal order: the names' bytes, as the specification's .NET does.
    names = sorted(sizes, key=lambda name: name.encode())
    data = b"".join(struct.pack("<q", sizes[name]) for name in names)
    return hashlib.md5(data).hexdigest().upper()


def bluray(clips: Iterable[Clip]) -> str:
    """A Blu-ray backup's hash, from its clips' packet counts."""
    return from_sizes({f"{clip.name}.m2ts": PACKET * clip.packets for clip in clips})


def dvd_sizes(sizes: Mapping[str, int]) -> str:
    """A DVD's hash from its `VIDEO_TS` files' sizes, by file name."""
    return from_sizes(
        {
            name.upper(): size
            for name, size in sizes.items()
            if name.upper().endswith(_DVD_SUFFIXES)
        }
    )


def video_ts(root: Path) -> str:
    """A DVD's hash, given the directory holding its VIDEO_TS/."""
    folder = root / "VIDEO_TS"
    if not folder.is_dir():
        raise AnalysisError(f"{root} has no VIDEO_TS directory")
    return dvd_sizes({p.name: p.stat().st_size for p in folder.iterdir()})


def image(path: Path) -> str:
    """A DVD image's hash, from the sizes its own file system records."""
    return dvd_sizes(udf.video_ts_sizes(path))
