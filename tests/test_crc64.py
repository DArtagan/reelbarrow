"""pydvdid's CRC64 recomputed from an unmounted image, and what else its
directory says. On the share's 45 readable images with one recorded by ARM,
each gives ARM's (E74, in the design); here, the synthetic disc's is
pydvdid's own of its files, their times given as the image has them."""

import pytest

from reelbarrow.analyse.measure import _directory
from reelbarrow.analysis import crc64, udf
from reelbarrow.analysis.tools import AnalysisError

SYNTHETIC_CRC64 = "a4471ead70c9465d"


@pytest.fixture
def image(fixtures):
    return fixtures / "dvd/synthetic.iso"


def test_an_image_gives_its_discs_crc64(image):
    assert crc64.image(image, udf.video_ts_files(image)) == SYNTHETIC_CRC64


def test_each_file_is_found_where_it_lies(fixtures, image):
    files = udf.video_ts_files(image)
    assert {f.name for f in files} == {
        p.name for p in (fixtures / "dvd/VIDEO_TS").iterdir()
    }
    for file in files:
        whole = (fixtures / "dvd/VIDEO_TS" / file.name).read_bytes()
        assert udf.read_start(image, file, file.size) == whole
        assert udf.read_start(image, file, 100) == whole[:100]


def test_an_image_cut_short_says_by_how_much(image, tmp_path):
    """Its directory, at its start, reads the same however much is gone, so
    neither its CRC64 nor its content hash can say."""
    data = image.read_bytes()
    files = udf.video_ts_files(image)
    end = max(f.extents[-1][1] for f in files) * udf.SECTOR
    whole, _ = _directory(image)
    assert whole == {"crc64": SYNTHETIC_CRC64, "bytes_missing": 0}
    cut = tmp_path / "cut.iso"
    for missing in (0, 1, 5000):
        cut.write_bytes(data[: end - missing])
        found, _ = _directory(cut)
        assert found == {"crc64": SYNTHETIC_CRC64, "bytes_missing": missing}


def test_a_file_an_image_ends_inside_isnt_read(image, tmp_path):
    last = max(udf.video_ts_files(image), key=lambda f: f.extents[-1][1])
    cut = tmp_path / "cut.iso"
    cut.write_bytes(image.read_bytes()[: (last.extents[-1][1] - 1) * udf.SECTOR])
    with pytest.raises(AnalysisError, match="ends inside"):
        udf.read_start(cut, last, last.size)


def test_a_directory_not_read_says_why(tmp_path):
    path = tmp_path / "blank.iso"
    path.write_bytes(bytes(300 * udf.SECTOR))
    found, starts = _directory(path)
    assert list(found) == ["directory_unread"]
    assert starts == {}


def test_a_disc_dated_before_1601_has_no_crc64(image, monkeypatch):
    """*Von Ryan's Express*'s files are dated in the year 21, which the
    FILETIME it hashes can't say: pydvdid refuses it, so ARM has none. The
    rest of what its directory says is kept, and nothing stops the run."""
    files = udf.video_ts_files(image)
    year_21 = -61_499_602_111
    old = [udf.DvdFile(f.name, f.size, year_21, f.extents) for f in files]
    monkeypatch.setattr(udf, "video_ts_files", lambda _: old)
    found, _ = _directory(image)
    assert found == {
        "bytes_missing": 0,
        "directory_unread": "VIDEO_TS.BUP is dated before 1601, so the disc has "
        "no CRC64",
    }
    # 1601 itself is a FILETIME of 0.
    first = [udf.DvdFile(f.name, f.size, -11_644_473_600, f.extents) for f in files]
    assert len(crc64.image(image, first)) == 16


def test_a_disc_restamped_is_another(image):
    """The 2009 images' case: one timestamp changed, another CRC64."""
    files = udf.video_ts_files(image)
    changed = [
        f if f.name != "VIDEO_TS.IFO" else udf.DvdFile(f.name, f.size, 0, f.extents)
        for f in files
    ]
    assert crc64.image(image, changed) != SYNTHETIC_CRC64


def test_a_disc_without_its_first_ifos_has_none(image):
    files = [f for f in udf.video_ts_files(image) if f.name != "VTS_01_0.IFO"]
    with pytest.raises(AnalysisError, match=r"has no VTS_01_0\.IFO"):
        crc64.image(image, files)


@pytest.mark.parametrize(
    ("zone", "offset"),
    [
        # Type 1, local time, minutes from UTC in twelve signed bits.
        (0x1000 | (-480 & 0xFFF), 8 * 3600),
        (0x1000 | 540, -9 * 3600),
        # -2047: none given; and a type that isn't local time.
        (0x1000 | (-2047 & 0xFFF), 0),
        (0x0000 | 540, 0),
    ],
)
def test_a_timestamp_is_read_in_its_zone(zone, offset):
    import struct

    stamp = struct.pack("<HhBBBBBBBB", zone, 1999, 7, 30, 12, 0, 1, 50, 0, 0)
    assert udf._unix(stamp) == 933_336_001 + offset


def test_an_image_without_udf_says_so(tmp_path):
    path = tmp_path / "blank.iso"
    path.write_bytes(bytes(300 * udf.SECTOR))
    with pytest.raises(AnalysisError, match="no UDF"):
        udf.video_ts_files(path)
