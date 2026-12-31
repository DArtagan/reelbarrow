"""The listing and the measurements, on a tree laid out as the share is:
what `reelbarrow analyse` prints, each measurement made by the measurer."""

import os
from datetime import UTC, datetime, timedelta

import pytest
from pydantic import TypeAdapter

from reelbarrow.analyse import (
    Analysis,
    DvdDisc,
    Measured,
    MeasuredFile,
    RawDisc,
    StreamHash,
    Streams,
    Unmeasured,
    UnreadDisc,
    Video,
)
from reelbarrow.analyse.measure import listing
from reelbarrow.answerers import Measurer, ShareChanged
from reelbarrow.intake import FoundBy, RawIndex
from reelbarrow.manifest import Manifest
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    StreamHashes,
    SubtitleEvents,
    VideoProbe,
    measurements,
)
from reelbarrow.stages.measure import measure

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


def analyse(job: Manifest, root, index: RawIndex) -> Measured:
    """The job's folders listed, every measurement of them made, and the
    two joined: what `reelbarrow analyse` prints."""
    listed = listing(job, root, index)
    answers = Answers(Measurer(root).answer(measurements(listed)))
    measured = measure(listed, answers).value
    assert measured is not None
    return measured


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
    assert film.subtitle_events == []
    assert (
        files["Film (1969).mkv"].size
        == (share / COMPLETED / "Film (1969).mkv").stat().st_size
    )
    assert files["notes.txt"].video is None
    # A video that can't be measured says so, rather than stopping the job.
    broken = files["extras/title_2.mkv"].video
    assert isinstance(broken, Unmeasured)
    assert "ffprobe" in broken.error


def _hash(kind: str, digit: str) -> StreamHash:
    return StreamHash.model_validate({"kind": kind, "sha256": digit * 64})


def test_a_videos_streams_name_its_video_by_its_kind():
    """Found by its kind, not its place, and equal in two files only where
    every stream is."""
    picture = _hash("video", "1")
    streams = Streams(streams=[_hash("audio", "2"), picture])
    assert streams.video == picture
    same_picture = Streams(streams=[picture, _hash("audio", "3")])
    assert same_picture.video == streams.video
    assert same_picture != Streams(streams=[picture, _hash("audio", "2")])
    assert Streams(streams=[picture, _hash("audio", "2")]) == Streams(
        streams=[picture, _hash("audio", "2")]
    )


@pytest.mark.parametrize("videos", [0, 2])
def test_a_videos_streams_hold_one_video_stream(videos):
    with pytest.raises(ValueError, match="video streams, not one"):
        Streams(
            streams=[_hash("video", str(n)) for n in range(videos)]
            + [_hash("audio", "9")]
        )


def test_a_completed_videos_streams_are_hashed_and_a_raw_copys_arent(share):
    """Classify reads the video's to rule out one title twice; the raw copy
    is never classified, and hashing it would read every byte of a disc's
    backup."""
    from reelbarrow.analysis import video

    document = analyse(job(), share, RawIndex(share, f"{ARM}/raw"))

    film = next(f for f in document.completed.files if f.name == "Film (1969).mkv")
    assert isinstance(film.video, Video)
    assert film.video.streams is not None
    expected = video.stream_hashes(share / film.path)
    assert [(s.kind, s.sha256) for s in film.video.streams.streams] == expected
    (copy,) = document.raw[0].files
    assert isinstance(copy.video, Video)
    assert copy.video.streams is None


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
    assert copy.video.subtitle_events is None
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
    assert isinstance(raw.disc, DvdDisc)
    assert raw.disc.content_hash == "5D5FFEDB6C9BD3BFFA71032EA077FE0D"


def test_a_raw_images_titles_are_read_with_their_cells(share, fixtures):
    # tests/fixtures/dvd/make.sh authors three titles: 20 s in four cells,
    # 45 s in five, and 8 s in one of a second title set.
    folder = f"{ARM}/raw/Imaged"
    (share / folder).mkdir(parents=True)
    (share / folder / "Imaged.iso").write_bytes(
        (fixtures / "dvd/synthetic.iso").read_bytes()
    )
    document = analyse(recorded(folder), share, RawIndex(share, f"{ARM}/raw"))
    (raw,) = document.raw
    assert isinstance(raw.disc, DvdDisc)
    titles = raw.disc.titles
    assert titles is not None
    assert [t.disc_title for t in titles] == [1, 2, 3]
    assert [len(t.cells) for t in titles] == [4, 5, 1]
    assert [t.cells[0].vts for t in titles] == [1, 1, 2]
    assert titles[0].duration == pytest.approx(20.02, abs=0.01)
    assert titles[0].chapters[0] == 0
    # The second title's cells follow the first's in their title set.
    assert titles[1].cells[0].start == titles[0].cells[-1].end


def test_a_raw_image_lsdvd_cant_read_keeps_its_identity(share, fixtures, monkeypatch):
    from reelbarrow.analysis import dvd
    from reelbarrow.analysis.tools import AnalysisError

    def refuse(path):
        raise AnalysisError("lsdvd exited 1")

    monkeypatch.setattr(dvd, "structure", refuse)
    folder = f"{ARM}/raw/Imaged"
    (share / folder).mkdir(parents=True)
    (share / folder / "Imaged.iso").write_bytes(
        (fixtures / "dvd/synthetic.iso").read_bytes()
    )
    document = analyse(recorded(folder), share, RawIndex(share, f"{ARM}/raw"))
    (raw,) = document.raw
    assert raw.disc == DvdDisc(
        content_hash="5D5FFEDB6C9BD3BFFA71032EA077FE0D",
        titles_unread="lsdvd exited 1",
        crc64="a4471ead70c9465d",
        bytes_missing=0,
    )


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
        MeasuredFile(
            path="a/notes.txt", mtime=when, size=1, video=Unmeasured(error="x")
        )
    with pytest.raises(ValueError, match="only a video"):
        MeasuredFile(path="a/film.mkv", mtime=when, size=1)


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


def test_a_raw_copys_video_length_is_probed_and_not_read(share):
    """Every video's probe is one need, whoever reads it, so a raw MKV's
    video stream's length is taken as a transcode's is. Pairing an MKV
    reads its length and chapters alone, so one that can't be read doesn't
    fail it."""
    listed = listing(job(), share, RawIndex(share, f"{ARM}/raw"))
    (copy,) = listed.raw[0].files
    (probed,) = Measurer(share).answer(
        frozenset({VideoProbe(copy.path, copy.size, copy.mtime)})
    )
    assert probed.value.video_duration == pytest.approx(10, abs=0.11)
    assert Video.of(probed.value).model_dump() == {
        **probed.value.model_dump(),
        "subtitle_events": None,
        "streams": None,
    }
    document = analyse(job(), share, RawIndex(share, f"{ARM}/raw"))
    (raw,) = document.raw[0].files
    assert raw.video == Video.of(probed.value)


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
        },
        {
            "codec": "subrip",
            "language": "eng",
            "default": False,
            "forced": True,
        },
    ]
    assert film.video.subtitle_events == [9, 1]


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
    assert film.video.subtitle_events == [0]


def test_the_listing_reads_back_as_written(share):
    document = listing(job(), share, RawIndex(share, f"{ARM}/raw"))
    assert Analysis.model_validate(document.to_json()) == document
    assert document.to_json()["schema"] == 2


def test_a_missing_completed_folder_is_reported_not_raised(tmp_path):
    document = listing(job(), tmp_path, RawIndex(tmp_path, f"{ARM}/raw"))
    assert document.completed is None
    assert document.missing == [COMPLETED]


# The listing reads no media; each measurement is a need of what it lists.


def test_the_listing_reads_no_media(share, monkeypatch):
    """Listing a job's folders starts no tool: every measurement is a need, which
    only the measurer reads."""
    from reelbarrow.analysis import tools

    def refused(*args, **kwargs):
        raise AssertionError("the listing started a tool")

    monkeypatch.setattr(tools, "run", refused)
    monkeypatch.setattr(tools, "pipe", refused)
    listed = listing(job(), share, RawIndex(share, f"{ARM}/raw"))
    # The completed folder, its extras/, its three files, the raw folder,
    # and its MKV.
    assert len(listed.listing) == 7


def test_every_video_is_probed_and_every_transcode_hashed_and_counted(share):
    """What each kind of measurement is asked of: every video's probe, a
    transcode's MD5 and subtitles, and every raw folder's disc. A file that
    isn't a video is asked nothing."""
    listed = listing(job(), share, RawIndex(share, f"{ARM}/raw"))
    asked = {(type(need).__name__, need.at) for need in measurements(listed)}
    film, broken = f"{COMPLETED}/Film (1969).mkv", f"{COMPLETED}/extras/title_2.mkv"
    raw = f"{ARM}/raw/Film"
    assert asked == {
        *(
            (kind, path)
            for kind in ("VideoProbe", "StreamHashes", "SubtitleEvents")
            for path in (film, broken)
        ),
        ("VideoProbe", f"{raw}/B1_t00.mkv"),
        ("DiscStructure", raw),
    }


def test_a_measurement_is_keyed_by_its_files_size_and_time(share):
    """The same file, unchanged, is the same need; rewritten, another."""
    index = RawIndex(share, f"{ARM}/raw")
    before = measurements(listing(job(), share, index))
    assert measurements(listing(job(), share, index)) == before
    film = share / COMPLETED / "Film (1969).mkv"
    os.utime(film, (0, 0))
    after = measurements(listing(job(), share, index))
    changed = {need.at for need in after - before}
    assert changed == {f"{COMPLETED}/Film (1969).mkv"}


def test_a_raw_folder_gaining_a_file_is_another_disc_need(share):
    index = RawIndex(share, f"{ARM}/raw")
    (before,) = [
        n
        for n in measurements(listing(job(), share, index))
        if isinstance(n, DiscStructure)
    ]
    copy = share / ARM / "raw" / "Film" / "B1_t00.mkv"
    second = copy.with_name("B1_t01.mkv")
    second.write_bytes(b"")
    os.utime(second, (copy.stat().st_mtime,) * 2)
    (after,) = [
        n
        for n in measurements(listing(job(), share, index))
        if isinstance(n, DiscStructure)
    ]
    assert after.path == before.path
    assert after != before


def test_the_measurer_refuses_a_file_changed_since_it_was_listed(share):
    """Measured under its old key, a file's new content would be reused as
    the old's by every later run."""
    listed = listing(job(), share, RawIndex(share, f"{ARM}/raw"))
    film = next(f for f in listed.completed.files if f.name == "Film (1969).mkv")
    (share / film.path).write_bytes(b"rewritten")
    with pytest.raises(ShareChanged, match="changed since it was listed"):
        Measurer(share).answer(
            frozenset({StreamHashes(film.path, film.size, film.mtime)})
        )


def test_the_measurer_measures_a_file_once_a_run(share, monkeypatch):
    """Kept for the run by its need, so the check before filing reads
    nothing this run has measured, however many measurers ask."""
    from reelbarrow.analysis import video

    listed = listing(job(), share, RawIndex(share, f"{ARM}/raw"))
    film = next(f for f in listed.completed.files if f.name == "Film (1969).mkv")
    need = StreamHashes(film.path, film.size, film.mtime)
    taken = []
    real = video.stream_hashes
    monkeypatch.setattr(
        video, "stream_hashes", lambda path: taken.append(path) or real(path)
    )
    first, second = Measurer(share), Measurer(share)
    assert first.answer(frozenset({need})) == second.answer(frozenset({need}))
    assert len(taken) == 1
    assert (first.read, second.read) == ([need], [])


def test_a_measurement_records_how_it_was_measured(share):
    listed = listing(job(), share, RawIndex(share, f"{ARM}/raw"))
    film = next(f for f in listed.completed.files if f.name == "Film (1969).mkv")
    (counted,) = Measurer(share).answer(
        frozenset({SubtitleEvents(film.path, film.size, film.mtime)})
    )
    from reelbarrow.analyse import MEASURE_VERSION

    assert counted.given == {
        "measure_version": MEASURE_VERSION,
        "measured": {"events": []},
    }
