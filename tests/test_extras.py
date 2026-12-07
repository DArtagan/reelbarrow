"""Naming a film's extras, against TheDiscDB's recorded replies.

Each reply is in `tests/fixtures/thediscdb/`, trimmed to its labelled entries,
and named for the case it holds:

- `dredd-bluray`: a Blu-ray TheDiscDB knows, listed by playlist.
- `pacific-rim-two-releases`: one content hash held by two releases' records.
- `princess-bride-dvd`: a DVD it knows, listed by disc title number.
- `unknown`: a hash it doesn't know.
"""

import json
from pathlib import Path

import pytest

from reelbarrow.analysis.dvd import Title
from reelbarrow.analysis.segments import Segment
from reelbarrow.extras import Extra, dvd_seconds, extra_tags, name_extras
from reelbarrow.thediscdb import Entry, Label, ReleaseRecord, agreed
from reelbarrow.thediscdb import client as thediscdb
from reelbarrow.tmdb import Movie

FIXTURES = Path(__file__).parent / "fixtures" / "thediscdb"
DREDD = "6DB57584AE61EF31C06C76232A619B7D"
PACIFIC_RIM = "539095A0250A5C62C19BFE4FB904606B"
PRINCESS_BRIDE = "94EDDB33072489939EC479567207637B"
UNKNOWN = "99A2FE4CD098CF02A7368BB007F882B1"

FILM = Movie(id=49049, title="Dredd", release_date="2012-09-07", imdb_id="tt1343727")


def replies(*names: str) -> thediscdb.Recorded:
    recorded = {}
    for name in names:
        recorded |= json.loads((FIXTURES / f"{name}.json").read_text())
    return thediscdb.Recorded(recorded)


def labels(name: str, content_hash: str) -> dict[str, Label]:
    return agreed(replies(name).disc(content_hash))


def stems(naming) -> list[tuple[str, str]]:
    return [(n.folder, n.stem) for n in naming.named]


# --- TheDiscDB's replies ----------------------------------------------------


def test_a_reply_gives_each_release_records_entries():
    (record,) = replies("dredd-bluray").disc(DREDD)
    assert (record.film, record.year, record.tmdb, record.imdb) == (
        "Dredd",
        2012,
        "49049",
        "tt1343727",
    )
    assert record.release == "2013-blu-ray"
    first = record.entries[0]
    assert (first.source, first.seconds, first.type) == ("00452.mpls", 867, "Extra")
    assert first.name == "Mega-City Master - 35 Years of Judge Dredd"


def test_a_hash_is_asked_for_in_uppercase():
    assert replies("dredd-bluray").disc(DREDD.lower())


def test_an_unknown_disc_has_no_records():
    client = replies("unknown")
    assert client.disc(UNKNOWN) == []
    # The reply is kept, for the plan's basis.
    assert UNKNOWN in client.recorded


def test_a_hash_held_by_two_releases_gives_both_records():
    found = replies("pacific-rim-two-releases").disc(PACIFIC_RIM)
    assert sorted(r.release for r in found) == ["2013-3d-blu-ray-mx", "2014-blu-ray"]


def record(
    release: str, *entries: tuple[str, int, str | None, str | None]
) -> ReleaseRecord:
    return ReleaseRecord(
        release=release,
        disc="blu-ray",
        film="F",
        year=2000,
        tmdb=None,
        imdb=None,
        entries=[
            Entry(source=s, seconds=n, name=name, type=type_)
            for s, n, name, type_ in entries
        ],
    )


def test_only_entries_the_records_do_not_disagree_on_are_labelled():
    one = record(
        "a",
        ("00100.mpls", 100, "Film", "MainMovie"),
        ("00214.mpls", 3746, "All Featurettes", "Featurette"),
        ("00003.m2ts", 154, "Seventh Son", "Trailer"),
    )
    other = record(
        "b",
        ("00100.mpls", 100, "Film", "MainMovie"),
        ("00214.mpls", 3746, "Focus Points", "Extra"),
        ("00003.m2ts", 154, None, None),
    )
    assert agreed([one, other]) == {
        "00100.mpls": Label(name="Film", type="MainMovie", seconds=100),
        # Labelled by one record only: it stands.
        "00003.m2ts": Label(name="Seventh Son", type="Trailer", seconds=154),
    }


def test_records_that_agree_label_every_entry():
    assert set(labels("pacific-rim-two-releases", PACIFIC_RIM)) == {
        "00100.mpls",
        "00214.mpls",
    }


# --- naming -------------------------------------------------------------------


def dredd(playlist: str, seconds: float, clip: str) -> Extra:
    return Extra(playlist=playlist, seconds=seconds, clips=(clip,))


def test_extras_theDiscDB_labels_take_their_names_and_extra_types():
    naming = name_extras(
        FILM,
        "DREDD",
        [
            dredd("00452.mpls", 867.909, "00458"),
            dredd("00454.mpls", 113.488, "00466"),
            dredd("00459.mpls", 150.525, "00471"),
        ],
        labels("dredd-bluray", DREDD),
    )
    assert naming.conflicts == []
    assert stems(naming) == [
        ("Featurettes", "Mega-City Master - 35 Years of Judge Dredd"),
        # The extra type's word dropped: the folder says it.
        ("Featurettes", "Dredd"),
        ("Trailers", "Theatrical"),
    ]
    # The segment title is the TheDiscDB label's name as it stands.
    assert [n.segment_title for n in naming.named][1] == "Dredd Featurette"


def test_an_entry_listed_by_its_clip_is_found_through_its_playlist():
    by_clip = {"00086.m2ts": Label(name="You Look Familiar", type="Extra", seconds=250)}
    naming = name_extras(
        FILM,
        "X",
        [Extra(playlist="00120.mpls", seconds=250.4, clips=("00086",))],
        by_clip,
    )
    assert stems(naming) == [("Featurettes", "You Look Familiar")]
    # A playlist of several clips isn't that clip.
    naming = name_extras(
        FILM,
        "X",
        [Extra(playlist="00120.mpls", seconds=250.4, clips=("00086", "00087"))],
        by_clip,
    )
    assert stems(naming) == [("Other", "X_playlist_00120")]


def test_an_extra_whose_length_disagrees_falls_back():
    naming = name_extras(
        FILM,
        "DREDD",
        [dredd("00452.mpls", 901.8, "00458")],
        labels("dredd-bluray", DREDD),
    )
    assert stems(naming) == [("Other", "DREDD_playlist_00452")]
    assert naming.conflicts == []


def test_a_disc_theDiscDB_doesnt_know_falls_back():
    extra = dredd("00452.mpls", 867.909, "00458")
    for known in ({}, None):
        naming = name_extras(FILM, "LOGICAL_VOLUME_ID", [extra], known)
        assert stems(naming) == [("Other", "LOGICAL_VOLUME_ID_playlist_00452")]
        assert naming.conflicts == []


def test_an_extra_theDiscDB_calls_a_film_is_a_conflict():
    # Dredd's Blu-ray holds the film twice, 00801.mpls in 2D and 00800.mpls
    # in 3D, and TheDiscDB labels both `MainMovie`. A planner that took the
    # 2D one as the feature and the 3D one as an extra disagrees with
    # TheDiscDB: it is another version of the feature (case 5), or a second
    # film (case 6), never a featurette to file by TheDiscDB's name.
    naming = name_extras(
        FILM,
        "DREDD",
        [dredd("00800.mpls", 5751.788, "00201")],
        labels("dredd-bluray", DREDD),
    )
    expected = (
        "playlist_00800: TheDiscDB calls it MainMovie 'Dredd (3D)', and it was "
        "found to be an extra"
    )
    assert naming.conflicts == [expected]
    assert stems(naming) == [("Other", "DREDD_playlist_00800")]


def test_a_dvd_disc_title_by_its_number():
    naming = name_extras(
        FILM,
        "PRINCESS_BRIDE",
        [Extra(disc_title=2, seconds=235), Extra(disc_title=4, seconds=1635)],
        labels("princess-bride-dvd", PRINCESS_BRIDE),
    )
    assert stems(naming) == [
        ("Featurettes", "Cary Elwes Video Diary"),
        ("Featurettes", "'As You Wish' Documentary"),
    ]


def test_dvd_lengths_are_counted_as_theDiscDB_counts_them():
    # The Princess Bride's disc title 3: its IFO's cells, scaled to playback as
    # `dvd.structure` gives them, are 151 whole IFO seconds, TheDiscDB's 2:31,
    # where the disc title plays 153.45 s.
    cells = (36.2, 40.5, 38.9, 37.7)
    title = Title(
        disc_title=3,
        vts=1,
        fps=29.97,
        duration=sum(cells) * 1.001,
        chapters=tuple(c * 1.001 for c in cells),
        cells=tuple(Segment(1, 0, 1, c * 1.001) for c in cells),
    )
    assert dvd_seconds(title) == 36 + 40 + 38 + 37


def test_fallback_names_by_each_numbering():
    naming = name_extras(
        FILM,
        "THE_GREAT_RACE",
        [
            Extra(disc_title=4),
            Extra(playlist="00083.mpls"),
            Extra(extracted="THE GREAT RACE-B2_t01.mkv"),
        ],
        None,
    )
    assert stems(naming) == [
        ("Other", "THE_GREAT_RACE_disc_title_4"),
        ("Other", "THE_GREAT_RACE_playlist_00083"),
        ("Other", "THE_GREAT_RACE_B2_t01"),
    ]


def test_theDiscDBs_names_are_folded_and_type_words_dropped():
    found = {
        "00001.mpls": Label(
            name="Sneak Peek: Part 2 — Trailer", type="Trailer", seconds=9
        ),
        "00002.mpls": Label(name="Trailer", type="Trailer", seconds=9),
        "00003.mpls": Label(name="Making-of Featurette", type="Featurette", seconds=9),
    }
    naming = name_extras(
        FILM,
        "X",
        [Extra(playlist=f"0000{n}.mpls", seconds=9) for n in (1, 2, 3)],
        found,
    )
    assert stems(naming) == [
        ("Trailers", "Sneak Peek - Part 2"),
        # Nothing but the extra type's word: kept, so it has a name.
        ("Trailers", "Trailer"),
        ("Featurettes", "Making-of"),
    ]


def test_a_name_repeated_on_the_disc_takes_each_disc_titles_number():
    # The Shield's 2018 set: four playlists of one disc, one name.
    found = {
        f"000{n}.mpls": Label(name="Deleted Scene 01", type="DeletedScene", seconds=n)
        for n in (14, 15, 16, 17)
    }
    naming = name_extras(
        FILM,
        "SHIELD",
        [Extra(playlist=f"000{n}.mpls", seconds=n) for n in (14, 15, 16, 17)],
        found,
    )
    assert naming.conflicts == []
    assert stems(naming) == [
        ("Deleted Scenes", f"Deleted Scene 01 (playlist_000{n})")
        for n in (14, 15, 16, 17)
    ]


def test_fallback_names_that_meet_are_a_conflict():
    # Two discs of one volume label, each with a disc title 4, filed into one film.
    first = name_extras(FILM, "SET", [Extra(disc_title=4)], None)
    taken = frozenset(f"{n.folder}/{n.stem}" for n in first.named)
    second = name_extras(FILM, "SET", [Extra(disc_title=4)], None, taken)
    assert second.conflicts == ["Other/SET_disc_title_4: two extras by one name"]


def test_an_extras_tags_hold_its_film_above_itself():
    named = name_extras(
        FILM,
        "DREDD",
        [dredd("00454.mpls", 113.488, "00466")],
        labels("dredd-bluray", DREDD),
    ).named[0]
    assert [(t.level, t.type, t.simple) for t in named.tags] == [
        (
            70,
            "COLLECTION",
            {"TITLE": "Dredd", "IMDB": "tt1343727", "TMDB": "movie/49049"},
        ),
        (50, "MOVIE", {"TITLE": "Dredd Featurette", "CONTENT_TYPE": "Extra"}),
    ]


def test_a_fallbacks_tags_have_no_content_type():
    tags = extra_tags(FILM, "DREDD_playlist_00452", None)
    assert tags[1].simple == {"TITLE": "DREDD_playlist_00452"}


@pytest.mark.parametrize("type_", ["Music", "Extra", "Featurette"])
def test_extras_music_and_featurettes_file_as_featurettes(type_):
    found = {"00001.mpls": Label(name="A Song", type=type_, seconds=9)}
    naming = name_extras(FILM, "X", [Extra(playlist="00001.mpls", seconds=9)], found)
    assert naming.named[0].folder == "Featurettes"
