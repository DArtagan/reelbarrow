"""The writer's edit, on real MKVs made by ffmpeg: a film's identity set in
its own metadata, its subtitles' flags corrected, what was there kept, and
its streams untouched.

The executor's tests file onto `cases.Case.build`'s sparse placeholders,
which hold nothing for mkvpropedit to edit; these, and `test_cli`'s, are
where an edit is made for real.
"""

import subprocess
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

import pytest

from reelbarrow import executor
from reelbarrow.analysis.probe import probe
from reelbarrow.executor import Refused, Writer, WriterError, merged_tags
from reelbarrow.model import SubtitleFlags, TargetTags

TAGS = {
    "TITLE": "Monte Carlo or Bust!",
    "DATE_RELEASED": "1969-04-28",
    "IMDB": "tt0064688",
    "TMDB": "movie/38792",
}
FILM = [TargetTags(level=50, type="MOVIE", simple=TAGS)]
CHAPTERS = """;FFMETADATA1
[CHAPTER]
TIMEBASE=1/1000
START=0
END=2000
[CHAPTER]
TIMEBASE=1/1000
START=2000
END=4000
"""
# A line every 0.4 s, and one line: a full track and a forced-only one.
FULL = "".join(
    f"{n + 1}\n00:00:0{n * 4 // 10},{n * 4 % 10}00 --> 00:00:0{n * 4 // 10},"
    f"{n * 4 % 10}90\nline {n}\n\n"
    for n in range(10)
)
FORCED_ONLY = "1\n00:00:02,000 --> 00:00:03,000\nforeign\n\n"


@pytest.fixture
def root(tmp_path, ffmpeg, guarded) -> Path:
    """A share holding one film as HandBrake leaves one: chapters, a global
    tag of its own and one per track, no title, and two subtitle tracks, a
    full one default and forced and a forced-only one."""
    root = tmp_path / "video"
    (root / "import").mkdir(parents=True)
    (tmp_path / "chapters.txt").write_text(CHAPTERS)
    (tmp_path / "full.srt").write_text(FULL)
    (tmp_path / "forced.srt").write_text(FORCED_ONLY)
    ffmpeg(
        "video/import/film.mkv",
        *("-f", "lavfi", "-i", "testsrc=d=4:s=32x24:r=5"),
        *("-f", "lavfi", "-i", "sine=d=4"),
        *("-i", str(tmp_path / "chapters.txt")),
        *("-i", str(tmp_path / "full.srt"), "-i", str(tmp_path / "forced.srt")),
        *("-map_chapters", "2", "-map", "0", "-map", "1", "-map", "3", "-map", "4"),
        *("-c:v", "ffv1", "-c:a", "flac", "-c:s", "srt"),
        *("-disposition:s:0", "default+forced", "-disposition:s:1", "forced"),
        # Global tags already there: one kept, one reelbarrow's replaces.
        *("-metadata", "COMMENT=ripped by ARM", "-metadata", "IMDB=tt0000001"),
    )
    guarded(root)
    return root


def flags(file: Path) -> list[tuple[str, bool, bool]]:
    return [(s.codec_type, s.default, s.forced) for s in probe(file).streams]


def streams(file: Path) -> bytes:
    return subprocess.run(
        [
            *("ffmpeg", "-v", "error", "-i", str(file), "-map", "0", "-c", "copy"),
            *("-f", "streamhash", "-hash", "sha256", "-"),
        ],
        capture_output=True,
        check=True,
    ).stdout


def tags(file: Path) -> ET.Element:
    out = subprocess.run(
        ["mkvextract", str(file), "tags", "-"], capture_output=True, check=True
    ).stdout
    return ET.fromstring(out.removeprefix(b"\xef\xbb\xbf"))


def track_tags(file: Path) -> list[tuple[str, list[tuple[str | None, str | None]]]]:
    return [
        (
            tag.findtext("Targets/TrackUID") or "",
            [(s.findtext("Name"), s.findtext("String")) for s in tag.iter("Simple")],
        )
        for tag in tags(file)
        if tag.find("Targets/TrackUID") is not None
    ]


def test_a_film_is_tagged_with_its_identity_and_nothing_else_changes(root):
    film = root / "import" / "film.mkv"
    before, hashed = probe(film), streams(film)
    flags_before = flags(film)

    detail = Writer(root, dry_run=False).edit("import/film.mkv", TAGS["TITLE"], FILM)

    after = probe(film)
    assert after.tags["title"] == "Monte Carlo or Bust!"
    for name, value in TAGS.items():
        assert after.tags[f"MOVIE/{name}"] == value
    # What was there is kept, but for the tag reelbarrow sets.
    assert after.tags["COMMENT"] == "ripped by ARM"
    assert "tt0000001" not in after.tags.values()
    assert streams(film) == hashed
    assert after.duration == before.duration
    assert [c.start for c in after.chapters] == [0.0, 2.0]
    assert detail.startswith("kept ")
    assert "COMMENT" in detail
    assert "2 chapters as before" in detail
    # No track is named, so every track's flags are as they were.
    assert flags(film) == flags_before


def test_a_full_subtitle_track_is_forced_no_longer_and_nothing_else_changes(root):
    """The subtitle-flags spec's: a full track forced and a forced-only one,
    and only the full one's flag changes; its default flag stays."""
    film = root / "import" / "film.mkv"
    hashed, before = streams(film), flags(film)
    assert before[2:] == [("subtitle", True, True), ("subtitle", False, True)]

    Writer(root, dry_run=False).edit(
        "import/film.mkv",
        TAGS["TITLE"],
        FILM,
        [SubtitleFlags(track=1, forced=False, reason="a full track, forced")],
    )

    assert flags(film) == [
        *before[:2],
        ("subtitle", True, False),
        ("subtitle", False, True),
    ]
    assert probe(film).tags["MOVIE/TMDB"] == "movie/38792"
    assert streams(film) == hashed


def test_a_subtitle_track_the_file_lacks_is_refused_before_any_edit(root):
    film = root / "import" / "film.mkv"
    before = film.read_bytes()
    with pytest.raises(WriterError, match="has 2 subtitle tracks"):
        Writer(root, dry_run=False).edit(
            "import/film.mkv",
            TAGS["TITLE"],
            FILM,
            [SubtitleFlags(track=3, forced=False, reason="")],
        )
    assert film.read_bytes() == before


def test_a_file_is_tagged_at_each_level_it_is_given(root):
    """As an episode will be: its own title at 50, its show's at 70."""
    film = root / "import" / "film.mkv"
    levels = [
        TargetTags(level=70, type="COLLECTION", simple={"TITLE": "A Show"}),
        TargetTags(level=50, type="EPISODE", simple={"TITLE": "An Episode"}),
    ]

    Writer(root, dry_run=False).edit("import/film.mkv", "An Episode", levels)

    after = probe(film)
    assert after.tags["COLLECTION/TITLE"] == "A Show"
    assert after.tags["EPISODE/TITLE"] == "An Episode"
    # mkvextract leaves out a level of 50, the default.
    written = [
        (
            t.findtext("Targets/TargetTypeValue", "50"),
            t.findtext("Targets/TargetType"),
            t.findtext("Simple/String"),
        )
        for t in tags(film)
        if t.find("Targets/TargetType") is not None
    ]
    assert written == [("70", "COLLECTION", "A Show"), ("50", "EPISODE", "An Episode")]


def test_each_tracks_tags_are_left_alone(root):
    film = root / "import" / "film.mkv"
    before = track_tags(film)
    assert before

    Writer(root, dry_run=False).edit("import/film.mkv", TAGS["TITLE"], FILM)

    assert track_tags(film) == before


def test_editing_again_changes_no_tag_or_flag(root):
    film = root / "import" / "film.mkv"
    writer = Writer(root, dry_run=False)
    full = [SubtitleFlags(track=1, forced=False, reason="")]
    writer.edit("import/film.mkv", TAGS["TITLE"], FILM, full)
    once = ET.tostring(tags(film)), flags(film)
    writer.edit("import/film.mkv", TAGS["TITLE"], FILM, full)
    assert (ET.tostring(tags(film)), flags(film)) == once


def test_dry_run_refuses_an_edit_and_the_file_is_unchanged(root):
    film = root / "import" / "film.mkv"
    before = (film.read_bytes(), film.stat().st_mtime_ns)
    with pytest.raises(Refused):
        Writer(root).edit("import/film.mkv", TAGS["TITLE"], FILM)
    assert (film.read_bytes(), film.stat().st_mtime_ns) == before


def test_a_file_mkvinfo_finds_fault_with_is_not_edited(root):
    """As an interrupted edit can leave one: its segment information's ID
    overwritten, which ffprobe complains of and still exits 0 on."""
    content = (root / "import" / "film.mkv").read_bytes()
    # The ID's first appearance is the seek head's entry for it.
    info = b"\x15\x49\xa9\x66"
    at = content.index(info, content.index(info) + 1)
    broken = content[:at] + bytes(4) + content[at + 4 :]
    (root / "import" / "broken.mkv").write_bytes(broken)
    with pytest.raises(WriterError, match="mkvinfo finds fault"):
        Writer(root, dry_run=False).edit("import/broken.mkv", "x", FILM)
    assert (root / "import" / "broken.mkv").read_bytes() == broken


def test_a_tag_that_doesnt_read_back_as_set_fails(root, monkeypatch):
    # ffprobe reads the file as it was, before and after.
    first = probe(root / "import" / "film.mkv")
    monkeypatch.setattr(executor, "probe", lambda file: first)
    with pytest.raises(WriterError, match="was edited, but ffprobe doesn't read"):
        Writer(root, dry_run=False).edit("import/film.mkv", TAGS["TITLE"], FILM)


def test_a_flag_that_doesnt_read_back_as_set_fails(root, monkeypatch):
    """ffprobe reading the tags as set, but the subtitle still forced."""
    first = probe(root / "import" / "film.mkv")
    monkeypatch.setattr(
        executor, "probe", lambda file: replace(probe(file), streams=first.streams)
    )
    full = [SubtitleFlags(track=1, forced=False, reason="")]
    with pytest.raises(WriterError, match="doesn't read back subtitle s1's flags"):
        Writer(root, dry_run=False).edit("import/film.mkv", TAGS["TITLE"], FILM, full)


def test_an_edit_needs_a_file(root):
    with pytest.raises(WriterError, match="isn't a file"):
        Writer(root, dry_run=False).edit("import", "x", FILM)


# The tags written: what was there, merged with what reelbarrow sets.


def test_merged_tags_keep_globals_and_replace_by_name():
    existing = b"""<?xml version="1.0"?><Tags>
      <Tag><Targets/>
        <Simple><Name>ENCODER</Name><String>Lavf</String></Simple>
        <Simple><Name>title</Name><String>old</String></Simple>
      </Tag>
      <Tag><Targets><TargetTypeValue>50</TargetTypeValue></Targets>
        <Simple><Name>TMDB</Name><String>movie/1</String></Simple>
      </Tag>
      <Tag><Targets><TrackUID>7</TrackUID></Targets>
        <Simple><Name>DURATION</Name><String>00:00:04</String></Simple>
      </Tag>
    </Tags>"""

    kept, document = merged_tags(
        existing,
        [
            TargetTags(
                level=50, type="MOVIE", simple={"TITLE": "New", "TMDB": "movie/2"}
            )
        ],
    )

    assert kept == ["ENCODER"]
    found = ET.fromstring(document)
    # A track's tag isn't global, and is left where it is; a tag emptied by
    # the replacing goes.
    assert [t.findtext("Targets/TrackUID") for t in found] == [None, None]
    first, ours = found
    assert [s.findtext("Name") for s in first.findall("Simple")] == ["ENCODER"]
    assert ours.findtext("Targets/TargetTypeValue") == "50"
    assert ours.findtext("Targets/TargetType") == "MOVIE"
    assert {
        s.findtext("Name"): s.findtext("String") for s in ours.findall("Simple")
    } == {"TITLE": "New", "TMDB": "movie/2"}


def test_merged_tags_replace_a_name_only_at_its_own_level():
    existing = b"""<?xml version="1.0"?><Tags>
      <Tag><Targets><TargetTypeValue>70</TargetTypeValue></Targets>
        <Simple><Name>TITLE</Name><String>A Show</String></Simple>
      </Tag>
    </Tags>"""

    kept, document = merged_tags(
        existing, [TargetTags(level=50, type="EPISODE", simple={"TITLE": "An Ep"})]
    )

    assert kept == ["TITLE"]
    show, episode = ET.fromstring(document)
    assert show.findtext("Simple/String") == "A Show"
    assert episode.findtext("Simple/String") == "An Ep"


def test_merged_tags_of_a_file_with_none():
    kept, document = merged_tags(
        b"", [TargetTags(level=50, type="MOVIE", simple={"TITLE": "Ünïcode"})]
    )
    assert kept == []
    (ours,) = ET.fromstring(document)
    assert ours.findtext("Simple/String") == "Ünïcode"
