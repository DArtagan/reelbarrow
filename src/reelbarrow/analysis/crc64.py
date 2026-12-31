"""pydvdid's CRC64 of a DVD, recomputed from its image unmounted.

ARM identifies a DVD by it, taken with the disc mounted, and it is the one
id a DVD ripped to MKVs alone has (*Disc identity*, in the design). An image
of the same disc gives the same: MakeMKV's keeps the disc's directory, so
the times, sizes, and names it hashes are the disc's own. On the share's 45
readable images with one recorded by ARM, each gives ARM's exactly (E74, in
the design). An image re-stamped when it was made gives another, so equal
says one disc, and unequal says nothing.

It is the CRC of Windows' `IDvdInfo2::GetDiscID`: of every `VIDEO_TS/` file
in name order, its time as a FILETIME in whole seconds, its size in 32 bits,
and its name ending in a NUL; then the first 64 KiB of `VIDEO_TS.IFO` and of
`VTS_01_0.IFO`.

A disc whose files are dated before 1601 has none, since a FILETIME can't
say so: pydvdid refuses it, and ARM records null. *Von Ryan's Express*'s are
dated in the year 21.
"""

import struct
from collections.abc import Sequence
from pathlib import Path

from reelbarrow.analysis.tools import AnalysisError
from reelbarrow.analysis.udf import DvdFile, read_start

_POLYNOMIAL = 0x92C64265D32139A4
_INITIAL = 0xFFFFFFFFFFFFFFFF
# From FILETIME's epoch, 1601, to Unix's, in seconds; it counts 100 ns.
_FILETIME_EPOCH = 11_644_473_600
_FILETIME_SECOND = 10**7
_HASHED = 64 << 10


def _table() -> tuple[int, ...]:
    table = []
    for value in range(256):
        for _ in range(8):
            value = (value >> 1) ^ (_POLYNOMIAL if value & 1 else 0)  # noqa: PLW2901
        table.append(value)
    return tuple(table)


_TABLE = _table()


def image(path: Path, files: Sequence[DvdFile]) -> str:
    """The CRC64 of the DVD in the image at `path`, whose `VIDEO_TS/` holds
    `files`: 16 lowercase hex digits, as ARM records it."""
    crc = _INITIAL
    for file in sorted(files, key=lambda file: file.name):
        if file.changed < -_FILETIME_EPOCH:
            raise AnalysisError(
                f"{file.name} is dated before 1601, so the disc has no CRC64"
            )
        when = (file.changed + _FILETIME_EPOCH) * _FILETIME_SECOND
        crc = _update(crc, struct.pack("<QI", when, file.size & 0xFFFFFFFF))
        crc = _update(crc, file.name.encode() + b"\0")
    by_name = {file.name.upper(): file for file in files}
    for name in ("VIDEO_TS.IFO", "VTS_01_0.IFO"):
        if name not in by_name:
            raise AnalysisError(f"{path.name} has no {name}")
        crc = _update(crc, read_start(path, by_name[name], _HASHED))
    return f"{crc:016x}"


def _update(crc: int, data: bytes) -> int:
    for byte in data:
        crc = (crc >> 8) ^ _TABLE[(crc ^ byte) & 0xFF]
    return crc
