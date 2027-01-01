import pytest

from reelbarrow.analysis import video
from reelbarrow.analysis.tools import AnalysisError
from reelbarrow.analysis.udf import SECTOR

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


def dvd_title(ffmpeg):
    """A DVD title's video and two audio tracks, as its cells hold them. By one
    thread: the encoder divides a picture among as many as there are CPUs, so the
    file would differ from one machine to another."""
    return ffmpeg(
        "title.vob",
        *("-f", "lavfi", "-i", "testsrc=d=3:s=720x480:r=30000/1001"),
        *("-f", "lavfi", "-i", "sine=d=3", "-f", "lavfi", "-i", "sine=f=880:d=3"),
        *(
            "-map",
            "0",
            "-map",
            "1",
            "-map",
            "2",
            "-target",
            "ntsc-dvd",
            "-threads",
            "1",
        ),
    )


def in_an_image(tmp_path, title):
    """An image holding the title in two runs of sectors, apart and in neither
    the order it plays nor at the start; and the runs, in play order."""
    data = title.read_bytes()
    assert len(data) % SECTOR == 0
    half = len(data) // SECTOR // 2
    first, last = data[: half * SECTOR], data[half * SECTOR :]
    gap = b"\xff" * (3 * SECTOR)
    image = tmp_path / "disc.iso"
    image.write_bytes(gap + last + gap + first + gap)
    later = len(last) // SECTOR
    return image, ((later + 6, later + 6 + half), (3, 3 + later))


def test_an_mkv_holds_the_streams_of_the_cells_it_was_made_from(ffmpeg, tmp_path):
    title = dvd_title(ffmpeg)
    streams = ("-map", "0:v", "-map", "0:a", "-c", "copy")
    # A packet can come with no timestamp, which Matroska requires.
    mkv = ffmpeg("title.mkv", "-fflags", "+genpts", "-i", str(title), *streams)
    image, sectors = in_an_image(tmp_path, title)
    cells = video.cell_streams(image, sectors)
    assert [kind for kind, _ in cells] == ["video", "audio", "audio"]
    assert sorted(cells) == sorted(video.title_streams(mkv))
    # And not those of a part of them.
    assert set(video.cell_streams(image, sectors[:1])).isdisjoint(cells)


def test_closed_captions_are_left_out_of_the_picture(ffmpeg):
    """They are in its user data, which a picture's first slice follows."""
    plain = ffmpeg(
        "plain.m2v", "-i", str(dvd_title(ffmpeg)), "-map", "0:v", "-c", "copy"
    )
    first_slice = b"\0\0\1\1"
    captions = b"\0\0\1\xb2" + b"CC\1\xf8captions"
    data = plain.read_bytes()
    assert data.count(first_slice) > 1
    captioned = plain.with_name("captioned.m2v")
    captioned.write_bytes(data.replace(first_slice, captions + first_slice))
    assert video.stream_packets(plain)[0][1] != video.stream_packets(captioned)[0][1]
    assert video.title_streams(plain) == video.title_streams(captioned)


def test_an_image_that_ends_inside_a_title_holds_nothing_for_sure(ffmpeg, tmp_path):
    image, sectors = in_an_image(tmp_path, dvd_title(ffmpeg))
    with image.open("r+b") as cut:
        cut.truncate((sectors[0][1] - 1) * SECTOR)
    with pytest.raises(AnalysisError, match="ends inside the title"):
        video.cell_streams(image, sectors)


def test_sectors_of_no_title_are_an_error(tmp_path):
    image = tmp_path / "disc.iso"
    image.write_bytes(bytes(64 * SECTOR))
    with pytest.raises(AnalysisError):
        video.cell_streams(image, ((0, 64),))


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
