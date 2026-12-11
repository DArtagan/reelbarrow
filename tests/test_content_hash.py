import hashlib
import struct

import pytest

from reelbarrow.analysis import bluray, content_hash, udf
from reelbarrow.analysis.tools import AnalysisError

# The synthetic image's VIDEO_TS (tests/fixtures/dvd/make.sh): its IFOs and
# BUPs only, as both its file systems list them.
SYNTHETIC = {
    "VIDEO_TS.BUP": 6144,
    "VIDEO_TS.IFO": 6144,
    "VTS_01_0.BUP": 12288,
    "VTS_01_0.IFO": 12288,
    "VTS_02_0.BUP": 12288,
    "VTS_02_0.IFO": 12288,
}
SYNTHETIC_HASH = "5D5FFEDB6C9BD3BFFA71032EA077FE0D"


def test_the_specifications_examples():
    # optical-disc-manifest v1's own examples, examples/v1/{dvd,blu-ray}/basic.json,
    # with the hashes they declare.
    dvd = {"VIDEO_TS.IFO": 16384, "VTS_01_0.IFO": 65536, "VTS_01_1.VOB": 1073709056}
    assert content_hash.dvd_sizes(dvd) == "6EA135E733DB603765376D13F02A2D9D"
    bluray = {"01000.m2ts": 27027738624}
    assert content_hash.from_sizes(bluray) == "0633802636ACA37258C27FBDAEB527A6"


def test_sizes_are_hashed_in_the_names_byte_order():
    sizes = {"b.VOB": 2, "a.VOB": 1, "B.VOB": 3}
    # Ordinal: "B" (0x42) before "a" (0x61) before "b".
    data = struct.pack("<qqq", 3, 1, 2)
    assert content_hash.from_sizes(sizes) == hashlib.md5(data).hexdigest().upper()


def test_a_dvd_hashes_only_its_vobs_ifos_and_bups():
    with_others = {**SYNTHETIC, "VIDEO_TS.NFO": 99, "Thumbs.db": 4}
    assert content_hash.dvd_sizes(with_others) == SYNTHETIC_HASH


def test_nothing_to_hash_is_an_error():
    with pytest.raises(AnalysisError):
        content_hash.from_sizes({})


def test_a_video_ts_folder(fixtures):
    assert content_hash.video_ts(fixtures / "dvd") == SYNTHETIC_HASH


def test_an_image_by_either_file_system(fixtures):
    path = fixtures / "dvd/synthetic.iso"
    assert udf.video_ts_sizes(path) == SYNTHETIC
    assert content_hash.image(path) == SYNTHETIC_HASH


def _without(fixtures, tmp_path, sector: int, name: str):
    """The synthetic image with one sector blanked, so one file system goes."""
    data = bytearray((fixtures / "dvd/synthetic.iso").read_bytes())
    data[sector * udf.SECTOR : (sector + 1) * udf.SECTOR] = bytes(udf.SECTOR)
    path = tmp_path / name
    path.write_bytes(data)
    return path


def test_an_image_with_udf_alone(fixtures, tmp_path):
    # Its ISO 9660 primary volume descriptor, in sector 16, blanked.
    path = _without(fixtures, tmp_path, 16, "udf-only.iso")
    assert content_hash.image(path) == SYNTHETIC_HASH


def test_an_image_with_iso9660_alone(fixtures, tmp_path):
    # Its UDF anchor, in sector 256, blanked.
    path = _without(fixtures, tmp_path, 256, "iso-only.iso")
    assert content_hash.image(path) == SYNTHETIC_HASH


def test_a_partial_image_gives_the_whole_discs_hash(fixtures, tmp_path):
    # Both file systems' directories end by sector 268, before the files'
    # data: an image cut short after them still lists every file whole.
    data = (fixtures / "dvd/synthetic.iso").read_bytes()
    cut = tmp_path / "partial.iso"
    cut.write_bytes(data[: 270 * udf.SECTOR])
    assert len(data) > 270 * udf.SECTOR
    assert content_hash.image(cut) == SYNTHETIC_HASH


def test_udf_is_read_before_iso9660(fixtures, tmp_path, monkeypatch):
    # Where the two disagree, UDF's are the files' own sizes (measured on
    # four of the library's images), so UDF's are taken.
    monkeypatch.setattr(udf, "_iso9660", lambda image, path: {"VIDEO_TS.IFO": 1})
    assert udf.video_ts_sizes(fixtures / "dvd/synthetic.iso") == SYNTHETIC


def test_a_udf_that_isnt_read_is_an_error_saying_so(fixtures, tmp_path):
    # The file set descriptor blanked: UDF is there but unreadable, as a
    # Blu-ray image's UDF 2.50 is here.
    path = _without(fixtures, tmp_path, 257, "broken-udf.iso")
    with pytest.raises(AnalysisError, match="UDF not read: no file set"):
        content_hash.image(path)


def test_an_image_without_a_dvd_is_an_error(tmp_path):
    path = tmp_path / "blank.iso"
    path.write_bytes(bytes(300 * udf.SECTOR))
    with pytest.raises(AnalysisError, match="neither UDF nor ISO 9660"):
        content_hash.image(path)


def _clpi(packets: int) -> bytes:
    """Clip information as far as a backup is read, its EP map empty."""
    header = bytearray(b"HDMV0200" + bytes(88))
    struct.pack_into(">III", header, 8, 64, 0, 96)
    struct.pack_into(">I", header, 56, packets)
    # One ATC sequence, of one STC sequence: one time base.
    header[64 + 5] = header[64 + 10] = 1
    return bytes(header) + bytes(4)


def _clips(root, clips: dict[str, int]):
    (root / "BDMV/CLIPINF").mkdir(parents=True)
    for clip, packets in clips.items():
        (root / f"BDMV/CLIPINF/{clip}.clpi").write_bytes(_clpi(packets))
    return bluray.clips(root).values()


def test_a_bluray_from_its_clip_information(tmp_path):
    """Each clip's `.m2ts` from its packet count, so a partial backup, its
    streams missing or cut short, is known as its whole disc."""
    clips = {"00000": 32, "00001": 8, "00010": 1}
    from_files = content_hash.from_sizes(
        {f"{k}.m2ts": 192 * v for k, v in clips.items()}
    )
    assert content_hash.bluray(_clips(tmp_path, clips)) == from_files


def test_a_bluray_with_no_clips_is_an_error():
    with pytest.raises(AnalysisError, match="no media files"):
        content_hash.bluray([])
