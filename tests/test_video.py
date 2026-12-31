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
    (alone,) = video.stream_packets(plain)
    picture, sound = video.stream_packets(remuxed)
    assert alone == picture
    assert (picture[0], sound[0]) == ("video", "audio")


def test_every_stream_is_hashed_and_counted_in_the_files_order(ffmpeg):
    plain = ffmpeg("plain.mkv", *PATTERN)
    two = ffmpeg(
        "two.mkv",
        *("-i", str(plain), "-f", "lavfi", "-i", "sine=d=3"),
        *("-f", "lavfi", "-i", "sine=f=880:d=1"),
        *("-map", "0:v", "-map", "1:a", "-map", "2:a", "-c:v", "copy"),
        *("-c:a", "flac"),
    )
    found = video.stream_packets(two)
    assert [kind for kind, _, _ in found] == ["video", "audio", "audio"]
    assert found[1][1] != found[2][1]
    assert all(len(sha256) == 64 for _, sha256, _ in found)
    # Three seconds of ten frames each, a packet a frame; and each audio
    # stream its own count, the second a third as long.
    picture, longer, shorter = (count for _, _, count in found)
    assert picture == 30
    assert longer > 2 * shorter > 0


def test_streams_out_of_order_keep_their_own_counts(ffmpeg):
    """A file can list its audio before its video. The hashes come video
    first and the counts in the file's order, so each is matched by its kind,
    or the audio's count would be the video's."""
    path = ffmpeg(
        "audio-first.mkv",
        *("-f", "lavfi", "-i", "sine=d=3", *PATTERN[:4]),
        *("-map", "0:a", "-map", "1:v", "-c:a", "flac", "-c:v", "ffv1"),
    )
    (picture, sound) = video.stream_packets(path)
    assert (picture[0], picture[2]) == ("video", 30)
    assert (sound[0], sound[2] != 30) == ("audio", True)


def test_cover_art_changes_nothing(ffmpeg):
    plain = ffmpeg("plain.mkv", *PATTERN)
    cover = ffmpeg(
        "cover.png", "-f", "lavfi", "-i", "color=red:s=32x32", "-frames:v", "1"
    )
    covered = ffmpeg(
        "covered.mkv",
        *("-i", str(plain), "-c", "copy"),
        *("-attach", str(cover), "-metadata:s:t", "mimetype=image/png"),
    )
    assert video.stream_packets(plain) == video.stream_packets(covered)


def test_different_video_hashes_differ(ffmpeg):
    one = ffmpeg("one.mkv", *PATTERN)
    other = ffmpeg(
        "other.mkv", "-f", "lavfi", "-i", "testsrc2=d=3:s=64x48:r=10", "-c:v", "ffv1"
    )
    assert video.stream_packets(one) != video.stream_packets(other)


def test_a_file_without_video_fails(ffmpeg):
    audio = ffmpeg("audio.mka", "-f", "lavfi", "-i", "sine=d=3", "-c:a", "flac")
    with pytest.raises(AnalysisError):
        video.stream_packets(audio)
