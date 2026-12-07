"""The sizes of a DVD image's `VIDEO_TS` files, read from its own directory.

A DVD-Video image carries two file systems over the same files: UDF 1.02 and
ISO 9660 (ECMA-167 and ECMA-119). UDF is the one a player and libdvdread
read, and its sizes are the files' own: on four of the library's images
ISO 9660 lists IFOs and BUPs a few sectors longer than UDF does, and UDF's
equal what each IFO records of its own length (measured 2026-12-03). So UDF
is read first, and ISO 9660 only for an image without it. Neither is
mounted: the image is opened for reading and only its directory sectors are
read, which sit at its start, so a partial image still gives the whole
disc's sizes.

A Blu-ray image's UDF 2.50 keeps its directory in a metadata partition,
which isn't read here.
"""

import struct
from collections.abc import Callable
from pathlib import Path
from typing import BinaryIO

from reelbarrow.analysis.tools import AnalysisError

SECTOR = 2048
# ECMA-167's descriptor tags.
_ANCHOR, _PARTITION, _LOGICAL_VOLUME, _TERMINATOR = 2, 5, 6, 8
_FILE_SET, _FILE_ID, _FILE_ENTRY, _EXTENDED_FILE_ENTRY = 256, 257, 261, 266
# A file identifier's characteristics.
_DIRECTORY, _DELETED, _PARENT = 0x02, 0x04, 0x08


def video_ts_sizes(path: Path) -> dict[str, int]:
    """Each file in the image's `VIDEO_TS/`, by name, with its size."""
    with open(path, "rb") as image:
        try:
            sizes = _udf(image)
        except (AnalysisError, struct.error, IndexError, UnicodeDecodeError) as error:
            raise AnalysisError(f"{path.name}'s UDF not read: {error}") from error
        if sizes is not None:
            return sizes
        return _iso9660(image, path)


def _sector(image: BinaryIO, number: int, count: int = 1) -> bytes:
    image.seek(number * SECTOR)
    return image.read(count * SECTOR)


def _tag(data: bytes) -> int:
    return struct.unpack_from("<H", data, 0)[0] if len(data) >= 16 else -1


def _udf(image: BinaryIO) -> dict[str, int] | None:
    anchor = _sector(image, 256)
    if _tag(anchor) != _ANCHOR:
        return None
    length, location = struct.unpack_from("<II", anchor, 16)
    partition_start = None
    file_set = None
    for number in range(location, location + max(1, length // SECTOR)):
        descriptor = _sector(image, number)
        tag = _tag(descriptor)
        if tag == _PARTITION:
            (partition_start,) = struct.unpack_from("<I", descriptor, 188)
        elif tag == _LOGICAL_VOLUME:
            (block,) = struct.unpack_from("<I", descriptor, 212)
            if block != SECTOR:
                raise AnalysisError(f"UDF logical blocks of {block} bytes")
            (file_set,) = struct.unpack_from("<I", descriptor, 252)
        elif tag == _TERMINATOR:
            break
    if partition_start is None or file_set is None:
        raise AnalysisError("no partition or file set")

    def block(lbn: int) -> bytes:
        return _sector(image, partition_start + lbn)

    fsd = block(file_set)
    if _tag(fsd) != _FILE_SET:
        # UDF 2.50, a Blu-ray's, puts it in a metadata partition.
        raise AnalysisError("no file set descriptor in the partition")
    (root,) = struct.unpack_from("<I", fsd, 404)
    for name, icb, is_directory in _entries(block, root):
        if is_directory and name.upper() == "VIDEO_TS":
            return {
                entry.upper(): _size(block(child), child)
                for entry, child, child_is_directory in _entries(block, icb)
                if not child_is_directory
            }
    raise AnalysisError("no VIDEO_TS")


def _size(entry: bytes, lbn: int) -> int:
    """A file entry's information length: the file's size, read without
    its data, a VOB being a gigabyte."""
    if _tag(entry) not in (_FILE_ENTRY, _EXTENDED_FILE_ENTRY):
        raise AnalysisError(f"file entry expected at block {lbn}")
    return struct.unpack_from("<Q", entry, 56)[0]


def _entry(block: Callable[[int], bytes], lbn: int) -> tuple[int, bytes]:
    """A directory's file entry: its length and the data it describes."""
    entry = block(lbn)
    tag = _tag(entry)
    if tag == _FILE_ENTRY:
        ea_at, base = 168, 176
    elif tag == _EXTENDED_FILE_ENTRY:
        ea_at, base = 208, 216
    else:
        raise AnalysisError(f"file entry expected at block {lbn}, tag {tag}")
    (flags,) = struct.unpack_from("<H", entry, 34)
    size = _size(entry, lbn)
    ea_length, ad_length = struct.unpack_from("<II", entry, ea_at)
    ads = entry[base + ea_length : base + ea_length + ad_length]
    kind = flags & 0x7
    if kind == 3:  # embedded in the entry
        return size, ads[:size]
    step = {0: 8, 1: 16}.get(kind)
    if step is None:
        raise AnalysisError(f"allocation descriptors of type {kind}")
    data = b""
    for at in range(0, len(ads) - step + 1, step):
        extent, position = struct.unpack_from("<II", ads, at)
        extent &= 0x3FFFFFFF
        if extent == 0:
            break
        count = (extent + SECTOR - 1) // SECTOR
        data += b"".join(block(position + i) for i in range(count))[:extent]
    return size, data


def _entries(block: Callable[[int], bytes], lbn: int):
    """A directory's entries: name, file entry's block, whether a folder."""
    size, data = _entry(block, lbn)
    data = data[:size]
    at = 0
    while at + 38 <= len(data):
        if _tag(data[at:]) != _FILE_ID:
            raise AnalysisError("file identifier expected")
        characteristics = data[at + 18]
        name_length = data[at + 19]
        (icb,) = struct.unpack_from("<I", data, at + 24)
        (use_length,) = struct.unpack_from("<H", data, at + 36)
        start = at + 38 + use_length
        raw = data[start : start + name_length]
        at += (38 + use_length + name_length + 3) & ~3
        if characteristics & (_DELETED | _PARENT) or not raw:
            continue
        name = (
            raw[1:].decode("utf-16-be") if raw[0] == 16 else raw[1:].decode("latin-1")
        )
        yield name, icb, bool(characteristics & _DIRECTORY)


def _iso9660(image: BinaryIO, path: Path) -> dict[str, int]:
    volume = _sector(image, 16)
    if volume[1:6] != b"CD001":
        raise AnalysisError(f"{path.name} has neither UDF nor ISO 9660")

    def records(extent: int, size: int):
        data = _sector(image, extent, (size + SECTOR - 1) // SECTOR)[:size]
        at = 0
        while at < len(data):
            length = data[at]
            if length == 0:
                at = (at // SECTOR + 1) * SECTOR
                continue
            record = data[at : at + length]
            location, extent_size = (
                struct.unpack_from("<I", record, 2)[0],
                (struct.unpack_from("<I", record, 10)[0]),
            )
            name = record[33 : 33 + record[32]]
            at += length
            if name in (b"\x00", b"\x01"):
                continue
            yield (
                name.decode("ascii", "replace").split(";")[0].upper(),
                location,
                extent_size,
                bool(record[25] & 0x02),
            )

    root = volume[156:190]
    root_extent = struct.unpack_from("<I", root, 2)[0]
    root_size = struct.unpack_from("<I", root, 10)[0]
    for name, location, size, is_directory in records(root_extent, root_size):
        if is_directory and name == "VIDEO_TS":
            sizes: dict[str, int] = {}
            # A file of 4 GiB or more is several records of one name.
            for entry, _, extent, entry_is_directory in records(location, size):
                if not entry_is_directory:
                    sizes[entry] = sizes.get(entry, 0) + extent
            return sizes
    raise AnalysisError(f"{path.name} has no VIDEO_TS")
