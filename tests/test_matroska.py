"""How a video is encoded, read from a real file (`Properties.encoding`)."""

import subprocess

import pytest

from reelbarrow.analyse import Encoding
from reelbarrow.analyse.measure import _properties
from reelbarrow.analysis import matroska
from reelbarrow.analysis.tools import AnalysisError


def _encoding(path) -> Encoding:
    found = _properties(path).encoding
    assert found is not None
    return found


@pytest.fixture
def video(ffmpeg):
    return ffmpeg(
        "encoded.mkv",
        *("-f", "lavfi", "-i", "testsrc=d=1:s=64x48:r=10"),
        *("-f", "lavfi", "-i", "sine=d=1"),
        *("-map", "0", "-map", "1", "-map", "1"),
        *("-c:v", "ffv1", "-pix_fmt", "yuv420p10le", "-c:a", "flac"),
        *("-ac:a:1", "2", "-metadata:s:a:0", "language=eng"),
        *("-disposition:a:0", "0", "-disposition:a:1", "default"),
    )


def test_a_videos_encoding(video):
    found = _encoding(video)
    assert (found.matroska, found.width, found.height) == (True, 64, 48)
    assert (found.frame_rate, found.bits) == ("10/1", 10)
    assert [(t.language, t.channels, t.default) for t in found.audio] == [
        ("eng", 1, False),
        (None, 2, True),
    ]
    assert _properties(video).subtitles == []


def test_editing_a_files_tags_changes_neither_writer_nor_date(video):
    """Filing edits each transcode, so the library's copy must still say what
    encoded it, and when."""
    subprocess.run(
        ["mkvpropedit", video, "--edit", "info", "--set", "date=2026-10-12T07:05:56Z"],
        check=True,
        capture_output=True,
    )
    before = _encoding(video)
    assert before.encoded == "2026-10-12T07:05:56Z"
    assert before.application
    subprocess.run(
        ["mkvpropedit", video, "--edit", "info", "--set", "title=The Shack (2017)"],
        check=True,
        capture_output=True,
    )
    assert _encoding(video) == before


def test_a_container_that_isnt_matroska(ffmpeg):
    path = ffmpeg(
        "old.m4v",
        *("-f", "lavfi", "-i", "testsrc=d=1:s=64x48:r=10"),
        *("-c:v", "mpeg4", "-f", "mp4"),
    )
    found = _encoding(path)
    assert (found.matroska, found.application, found.encoded) == (False, None, None)
    assert (found.bits, found.audio) == (8, [])


def test_what_mkvmerge_says_of_a_handbrake_transcode():
    found = matroska.parse(
        b'{"container": {"properties": {"date_utc": "2026-12-17T05:43:23Z",'
        b' "writing_application": "HandBrake 1.11.2 2026070600"}}}'
    )
    assert found == matroska.Written(
        "HandBrake 1.11.2 2026070600", "2026-12-17T05:43:23Z"
    )


@pytest.mark.parametrize("output", [b"", b"[]", b'{"container": {}}'])
def test_output_not_understood_is_an_error(output):
    with pytest.raises(AnalysisError, match="not understood"):
        matroska.parse(output)
