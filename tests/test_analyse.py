"""`reelbarrow analyse` on a tree laid out as the share is."""

import os
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import TypeAdapter

from reelbarrow.analyse import (
    Analysis,
    DvdDisc,
    File,
    RawDisc,
    Unmeasured,
    UnreadDisc,
    Video,
)
from reelbarrow.analyse.measure import analyse
from reelbarrow.intake import FoundBy, RawIndex
from reelbarrow.manifest import Manifest

ARM = "import/automatic-ripping-machine"
START = datetime(2026, 9, 20, 19, 0, 21, tzinfo=UTC)
FINISH = datetime(2026, 9, 20, 21, 48, 45, tzinfo=UTC)
COMPLETED = f"{ARM}/completed/movies/Film (1969)"


@pytest.fixture
def chapters(tmp_path):
    path = tmp_path / "chapters.txt"
    path.write_text(
        ";FFMETADATA1\n"
        "[CHAPTER]\nTIMEBASE=1/1000\nSTART=0\nEND=4000\n"
        "[CHAPTER]\nTIMEBASE=1/1000\nSTART=4000\nEND=10000\n"
    )
    return path


@pytest.fixture
def share(tmp_path, ffmpeg, chapters):
    root = tmp_path / "video"
    film = ffmpeg(
        "film.mkv",
        *("-f", "lavfi", "-i", "testsrc=d=10:s=64x48:r=10"),
        *("-i", str(chapters), "-map", "0", "-map_chapters", "1", "-c:v", "ffv1"),
    )
    (root / COMPLETED / "extras").mkdir(parents=True)
    film.rename(root / COMPLETED / "Film (1969).mkv")
    (root / COMPLETED / "notes.txt").write_text("not a video")
    (root / COMPLETED / "extras" / "title_2.mkv").write_bytes(b"not matroska")
    raw = root / ARM / "raw" / "Film"
    raw.mkdir(parents=True)
    copy = raw / "B1_t00.mkv"
    copy.write_bytes((root / COMPLETED / "Film (1969).mkv").read_bytes())
    during = (START + timedelta(hours=1)).timestamp()
    os.utime(copy, (during, during))
    return root


def job() -> Manifest:
    return Manifest.model_validate(
        {
            "schema": 1,
            "source": "arm",
            "id": "34-178993082181",
            "state": "succeeded",
            "start_time": START.isoformat(),
            "finish_time": FINISH.isoformat(),
            "completed": {"folder": {"path": COMPLETED}},
        }
    )


def test_every_file_is_listed_and_every_video_measured(share):
    document = analyse(job(), share, RawIndex(share, f"{ARM}/raw"))

    completed = document.completed
    assert completed.path == COMPLETED
    assert [f.path for f in completed.folders] == [f"{COMPLETED}/extras"]
    files = {f.path.removeprefix(f"{COMPLETED}/"): f for f in completed.files}
    assert sorted(files) == ["Film (1969).mkv", "extras/title_2.mkv", "notes.txt"]
    film = files["Film (1969).mkv"].video
    assert isinstance(film, Video)
    assert film.duration == pytest.approx(10, abs=0.1)
    assert film.chapters == [0.0, 4.0]
    assert film.subtitles == []
    assert (
        files["Film (1969).mkv"].size
        == (share / COMPLETED / "Film (1969).mkv").stat().st_size
    )
    assert files["notes.txt"].video is None
    # A video that can't be measured says so, rather than stopping the job.
    broken = files["extras/title_2.mkv"].video
    assert isinstance(broken, Unmeasured)
    assert "ffprobe" in broken.error


def test_a_completed_videos_md5_is_taken_and_a_raw_copys_isnt(share):
    """Classify reads it to rule out one title twice; the raw copy is never
    classified, and hashing it would read every byte of a disc's backup."""
    from reelbarrow.analysis import video

    document = analyse(job(), share, RawIndex(share, f"{ARM}/raw"))

    film = next(f for f in document.completed.files if f.name == "Film (1969).mkv")
    assert isinstance(film.video, Video)
    assert film.video.md5 == video.md5(share / film.path)
    (copy,) = document.raw[0].files
    assert isinstance(copy.video, Video)
    assert copy.video.md5 is None


def test_the_raw_copy_found_is_measured_and_says_how_it_was_found(share):
    document = analyse(job(), share, RawIndex(share, f"{ARM}/raw"))

    (raw,) = document.raw
    assert raw.path == f"{ARM}/raw/Film"
    assert raw.found is FoundBy.WRITTEN_DURING_RUN
    (copy,) = raw.files
    assert copy.mtime == START + timedelta(hours=1)
    assert isinstance(copy.video, Video)
    assert copy.video.chapters == [0.0, 4.0]
    # A raw copy is never edited, so its subtitles aren't counted.
    assert copy.video.subtitles is None
    # MKVs alone hold no disc structure, so no disc is identified.
    assert raw.disc is None


def recorded(raw_folder: str) -> Manifest:
    """The job, with a raw copy recorded at `raw_folder`."""
    return Manifest.model_validate(
        {
            **job().to_json(),
            "raw": {
                "form": "dvd-image",
                "folder": {"path": raw_folder},
                "check": {"sizes": "passed", "hashes": "passed"},
                "problems": [],
            },
        }
    )


def test_a_raw_images_disc_is_identified_by_its_content_hash(share, fixtures):
    folder = f"{ARM}/raw/Imaged"
    (share / folder).mkdir(parents=True)
    (share / folder / "Imaged.iso").write_bytes(
        (fixtures / "dvd/synthetic.iso").read_bytes()
    )
    document = analyse(recorded(folder), share, RawIndex(share, f"{ARM}/raw"))
    (raw,) = document.raw
    assert raw.disc == DvdDisc(content_hash="5D5FFEDB6C9BD3BFFA71032EA077FE0D")


def test_a_disc_that_cant_be_identified_says_why(share):
    folder = f"{ARM}/raw/Broken"
    (share / folder).mkdir(parents=True)
    (share / folder / "Broken.iso").write_bytes(bytes(4096))
    document = analyse(recorded(folder), share, RawIndex(share, f"{ARM}/raw"))
    (raw,) = document.raw
    assert isinstance(raw.disc, UnreadDisc)
    assert "neither UDF nor ISO 9660" in raw.disc.error


@pytest.mark.parametrize(
    "fields",
    [
        {"kind": "dvd"},
        {"kind": "bluray", "content_hash": "5D5FFEDB6C9BD3BFFA71032EA077FE0D"},
        {"kind": "unread"},
        {"kind": "dvd", "error": "why"},
    ],
)
def test_a_raw_disc_is_one_kind_whole(fields):
    """Read, with what its kind reads, or unread with why: never a mix."""
    with pytest.raises(ValueError, match="validation error"):
        TypeAdapter(RawDisc).validate_python(fields)


def test_a_file_is_a_measured_video_an_unmeasured_one_or_no_video():
    when = START
    with pytest.raises(ValueError, match="only a video"):
        File(path="a/notes.txt", mtime=when, size=1, video=Unmeasured(error="x"))
    with pytest.raises(ValueError, match="only a video"):
        File(path="a/film.mkv", mtime=when, size=1)


def test_a_completed_videos_own_length_is_taken_apart_from_the_files(tmp_path, ffmpeg):
    """A Matroska file is as long as its longest stream: audio running past
    the video, as on job 25's `title_26.mkv`, makes the file longer than its
    video, and a Blu-ray transcode is paired by the video's."""
    root = tmp_path / "video"
    (root / COMPLETED).mkdir(parents=True)
    ffmpeg(
        f"video/{COMPLETED}/Film (1969).mkv",
        *("-f", "lavfi", "-i", "testsrc=d=5:s=64x48:r=10"),
        *("-f", "lavfi", "-i", "sine=d=6"),
        *("-map", "0", "-map", "1", "-c:v", "ffv1", "-c:a", "flac"),
    )

    document = analyse(job(), root, RawIndex(root, f"{ARM}/raw"))

    (film,) = document.completed.files
    assert isinstance(film.video, Video)
    assert film.video.duration == pytest.approx(6.0, abs=0.01)
    assert film.video.video_duration == pytest.approx(5.0, abs=0.11)


def test_a_raw_copys_video_length_isnt_taken(share):
    document = analyse(job(), share, RawIndex(share, f"{ARM}/raw"))
    (copy,) = document.raw[0].files
    assert isinstance(copy.video, Video)
    assert copy.video.video_duration is None


def test_a_completed_videos_subtitles_are_counted_with_their_flags(tmp_path, ffmpeg):
    (tmp_path / "full.srt").write_text(
        "".join(f"{n + 1}\n00:00:0{n},000 --> 00:00:0{n},500\nl\n\n" for n in range(9))
    )
    (tmp_path / "forced.srt").write_text("1\n00:00:01,000 --> 00:00:02,000\nf\n\n")
    root = tmp_path / "video"
    (root / COMPLETED).mkdir(parents=True)
    ffmpeg(
        f"video/{COMPLETED}/Film (1969).mkv",
        *("-f", "lavfi", "-i", "testsrc=d=10:s=64x48:r=10"),
        *("-i", str(tmp_path / "full.srt"), "-i", str(tmp_path / "forced.srt")),
        *("-map", "0", "-map", "1", "-map", "2", "-c:v", "ffv1", "-c:s", "srt"),
        *("-metadata:s:s:0", "language=eng", "-metadata:s:s:1", "language=eng"),
        *("-disposition:s:0", "default+forced", "-disposition:s:1", "forced"),
    )

    document = analyse(job(), root, RawIndex(root, f"{ARM}/raw"))

    (film,) = document.completed.files
    assert isinstance(film.video, Video)
    assert [s.model_dump() for s in film.video.subtitles or []] == [
        {
            "codec": "subrip",
            "language": "eng",
            "default": True,
            "forced": True,
            "events": 9,
        },
        {
            "codec": "subrip",
            "language": "eng",
            "default": False,
            "forced": True,
            "events": 1,
        },
    ]


def test_a_subtitle_track_with_no_events_counts_none(tmp_path, ffmpeg):
    """ffprobe gives no count for a track without packets, as three of The
    Polar Express's extras have."""
    (tmp_path / "empty.srt").write_text("")
    root = tmp_path / "video"
    (root / COMPLETED).mkdir(parents=True)
    ffmpeg(
        f"video/{COMPLETED}/Film (1969).mkv",
        *("-f", "lavfi", "-i", "testsrc=d=10:s=64x48:r=10"),
        *("-f", "srt", "-i", str(tmp_path / "empty.srt")),
        *("-map", "0", "-map", "1", "-c:v", "ffv1", "-c:s", "srt"),
    )

    document = analyse(job(), root, RawIndex(root, f"{ARM}/raw"))

    (film,) = document.completed.files
    assert isinstance(film.video, Video)
    assert [s.events for s in film.video.subtitles or []] == [0]


def test_the_document_reads_back_as_written(share):
    document = analyse(job(), share, RawIndex(share, f"{ARM}/raw"))
    assert Analysis.model_validate(document.to_json()) == document
    assert document.to_json()["schema"] == 1


def test_a_missing_completed_folder_is_reported_not_raised(tmp_path):
    document = analyse(job(), tmp_path, RawIndex(tmp_path, f"{ARM}/raw"))
    assert document.completed is None
    assert document.missing == [COMPLETED]
