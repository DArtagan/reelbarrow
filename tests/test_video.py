import pytest

from reelbarrow.analysis import video
from reelbarrow.analysis.tools import AnalysisError

PATTERN = ("-f", "lavfi", "-i", "testsrc=d=3:s=64x48:r=10", "-c:v", "ffv1")


def test_same_video_in_different_files_hashes_equal(ffmpeg):
    """A stream's hash is its own: the same video stream beside other
    audio and another title hashes equal, and the audio adds a hash of its
    own."""
    plain = ffmpeg("plain.mkv", *PATTERN)
    remuxed = ffmpeg(
        "remuxed.mkv",
        *("-i", str(plain), "-f", "lavfi", "-i", "sine=d=3"),
        *("-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "flac"),
        *("-metadata", "title=Something else"),
    )
    (alone,) = video.stream_hashes(plain)
    picture, sound = video.stream_hashes(remuxed)
    assert alone == picture
    assert (picture.kind, sound.kind) == ("video", "audio")


def test_every_stream_is_hashed_in_the_files_order(ffmpeg):
    plain = ffmpeg("plain.mkv", *PATTERN)
    two = ffmpeg(
        "two.mkv",
        *("-i", str(plain), "-f", "lavfi", "-i", "sine=d=3"),
        *("-f", "lavfi", "-i", "sine=f=880:d=3"),
        *("-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:v", "copy"),
        *("-c:a", "flac"),
    )
    hashes = video.stream_hashes(two)
    assert [h.kind for h in hashes] == ["video", "audio", "audio"]
    assert hashes[1].sha256 != hashes[2].sha256
    assert all(len(h.sha256) == 64 for h in hashes)


def test_cover_art_does_not_change_the_hashes(ffmpeg):
    plain = ffmpeg("plain.mkv", *PATTERN)
    cover = ffmpeg(
        "cover.png", "-f", "lavfi", "-i", "color=red:s=32x32", "-frames:v", "1"
    )
    covered = ffmpeg(
        "covered.mkv",
        *("-i", str(plain), "-c", "copy"),
        *("-attach", str(cover), "-metadata:s:t", "mimetype=image/png"),
    )
    assert video.stream_hashes(plain) == video.stream_hashes(covered)


def test_different_video_hashes_differ(ffmpeg):
    one = ffmpeg("one.mkv", *PATTERN)
    other = ffmpeg(
        "other.mkv", "-f", "lavfi", "-i", "testsrc2=d=3:s=64x48:r=10", "-c:v", "ffv1"
    )
    assert video.stream_hashes(one) != video.stream_hashes(other)


def test_a_file_without_video_fails(ffmpeg):
    audio = ffmpeg("audio.mka", "-f", "lavfi", "-i", "sine=d=3", "-c:a", "flac")
    with pytest.raises(AnalysisError):
        video.stream_hashes(audio)
