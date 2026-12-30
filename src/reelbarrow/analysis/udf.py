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

import calendar
import struct
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import BinaryIO

from reelbarrow.analysis.tools import AnalysisError

SECTOR = 2048
# ECMA-167's descriptor tags.
_ANCHOR, _PARTITION, _LOGICAL_VOLUME, _TERMINATOR = 2, 5, 6, 8
_FILE_SET, _FILE_ID, _FILE_ENTRY, _EXTENDED_FILE_ENTRY = 256, 257, 261, 266
# A file entry whose data is in the entry itself.
_EMBEDDED = 3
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


@dataclass(frozen=True, slots=True)
class DvdFile:
    """One file of an image's `VIDEO_TS/`, as its UDF records it."""

    # As the disc spells it.
    name: str
    size: int
    # When its attributes last changed, in Unix seconds: what Linux gives as
    # the file's ctime with the disc mounted, which pydvdid hashes.
    changed: int
    # Where it lies in the image, in sectors, each run by its first and the
    # one after its last, in the file's order.
    extents: tuple[tuple[int, int], ...]


def video_ts_files(path: Path) -> list[DvdFile]:
    """Each file in the image's `VIDEO_TS/`, by its UDF alone, which is what
    the disc's own mount reads. Only directory sectors are read."""
    with open(path, "rb") as image:
        try:
            found = _video_ts(image)
            if found is None:
                raise AnalysisError("no UDF")
            block, partition, icbs = found
            return [
                _dvd_file(name, block(icb), icb, partition)
                for name, icb in icbs.items()
            ]
        except (AnalysisError, struct.error, IndexError, ValueError) as error:
            raise AnalysisError(f"{path.name}'s UDF not read: {error}") from error


def read_start(path: Path, file: DvdFile, count: int) -> bytes:
    """The first `count` bytes of one of the image's files, or all of a
    shorter one."""
    data = b""
    with open(path, "rb") as image:
        for start, end in file.extents:
            if len(data) >= count:
                break
            wanted = min(end - start, (count - len(data) + SECTOR - 1) // SECTOR)
            data += _sector(image, start, wanted)
    wanted = min(count, file.size)
    if len(data) < wanted:
        raise AnalysisError(f"{path.name} ends inside {file.name}")
    return data[:wanted]


def _dvd_file(name: str, entry: bytes, lbn: int, partition: int) -> DvdFile:
    size = _size(entry, lbn)
    kind, ads = _descriptors(entry, lbn)
    # Data in the entry itself, as an empty file's can be, lies nowhere else.
    runs = () if kind == _EMBEDDED else _runs(kind, ads)
    # The attribute time, after a file entry's access and modification times,
    # and an extended one's creation time too.
    changed = 96 if _tag(entry) == _FILE_ENTRY else 116
    return DvdFile(
        name=name,
        size=size,
        changed=_unix(entry[changed : changed + 12]),
        extents=tuple(
            (
                partition + position,
                partition + position + (length + SECTOR - 1) // SECTOR,
            )
            for length, position in runs
        ),
    )


def _unix(stamp: bytes) -> int:
    """A UDF timestamp in Unix seconds, as Linux reads one: local time, with
    its offset from UTC in minutes, or -2047 for none given."""
    zone, year, month, day, hour, minute, second = struct.unpack_from(
        "<HhBBBBB", stamp, 0
    )
    offset = 0
    if zone >> 12 == 1:
        offset = zone & 0xFFF
        if offset & 0x800:
            offset -= 0x1000
        if offset == -2047:
            offset = 0
    return calendar.timegm((year, month, day, hour, minute, second)) - offset * 60


def _udf(image: BinaryIO) -> dict[str, int] | None:
    found = _video_ts(image)
    if found is None:
        return None
    block, _, icbs = found
    return {name.upper(): _size(block(icb), icb) for name, icb in icbs.items()}


def _video_ts(
    image: BinaryIO,
) -> tuple[Callable[[int], bytes], int, dict[str, int]] | None:
    """The image's UDF as far as its `VIDEO_TS/`: how to read a block of its
    partition, the partition's first sector, and the block of each file's
    entry by the file's name. None where the image has no UDF."""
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
            return (
                block,
                partition_start,
                {
                    entry: child
                    for entry, child, child_is_directory in _entries(block, icb)
                    if not child_is_directory
                },
            )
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
    size = _size(entry, lbn)
    kind, ads = _descriptors(entry, lbn)
    if kind == _EMBEDDED:
        return size, ads[:size]
    data = b""
    for extent, position in _runs(kind, ads):
        count = (extent + SECTOR - 1) // SECTOR
        data += b"".join(block(position + i) for i in range(count))[:extent]
    return size, data


def _descriptors(entry: bytes, lbn: int) -> tuple[int, bytes]:
    """A file entry's allocation descriptors, and which kind they are: where
    its data lies, or the data itself (`_EMBEDDED`)."""
    tag = _tag(entry)
    if tag == _FILE_ENTRY:
        ea_at, base = 168, 176
    elif tag == _EXTENDED_FILE_ENTRY:
        ea_at, base = 208, 216
    else:
        raise AnalysisError(f"file entry expected at block {lbn}, tag {tag}")
    (flags,) = struct.unpack_from("<H", entry, 34)
    ea_length, ad_length = struct.unpack_from("<II", entry, ea_at)
    ads = entry[base + ea_length : base + ea_length + ad_length]
    return flags & 0x7, ads


def _runs(kind: int, ads: bytes) -> Iterator[tuple[int, int]]:
    """Each run of blocks the descriptors give: its length in bytes, and its
    first block."""
    step = {0: 8, 1: 16}.get(kind)
    if step is None:
        raise AnalysisError(f"allocation descriptors of type {kind}")
    for at in range(0, len(ads) - step + 1, step):
        extent, position = struct.unpack_from("<II", ads, at)
        extent &= 0x3FFFFFFF
        if extent == 0:
            break
        yield extent, position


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
