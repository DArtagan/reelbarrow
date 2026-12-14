"""Naming a film's extras, against TheDiscDB's recorded replies.

Each reply is in `tests/fixtures/thediscdb/`, trimmed to its labelled entries,
and named for the case it holds:

- `dredd-bluray`: a Blu-ray TheDiscDB knows, listed by playlist.
- `pacific-rim-two-releases`: one content hash held by two releases' records.
- `princess-bride-dvd`: a DVD it knows, listed by disc title number.
- `unknown`: a hash it doesn't know.
"""

import json
from datetime import timedelta
from pathlib import Path

import pytest

from reelbarrow.extras import Conflict, Extra, extra_tags, name_extras
from reelbarrow.model import BlurayPlaylist, DvdTitle, ExtractedTitle
from reelbarrow.stages.join import label_for
from reelbarrow.thediscdb import (
    Entry,
    Label,
    ReleaseRecord,
    TheDiscDbError,
    agreed,
)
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


def found(name: str, content_hash: str) -> list[ReleaseRecord]:
    return replies(name).reply(content_hash).records()


def labels(name: str, content_hash: str) -> dict[str, Label]:
    return agreed(found(name, content_hash))


def label(name: str, type_: str, seconds: int) -> Label:
    return Label(name=name, type=type_, duration=timedelta(seconds=seconds))


def stems(naming) -> list[tuple[str, str]]:
    return [(n.folder, n.stem) for n in naming.named]


# --- TheDiscDB's replies ----------------------------------------------------


def test_a_reply_gives_each_release_records_entries():
    (record,) = found("dredd-bluray", DREDD)
    assert (record.film, record.year, record.tmdb, record.imdb) == (
        "Dredd",
        2012,
        "49049",
        "tt1343727",
    )
    assert record.release == "2013-blu-ray"
    first = record.entries[0]
    assert (first.source, first.duration, first.type) == (
        "00452.mpls",
        timedelta(minutes=14, seconds=27),
        "Extra",
    )
    assert first.name == "Mega-City Master - 35 Years of Judge Dredd"


def test_a_hash_is_asked_for_in_uppercase():
    assert replies("dredd-bluray").reply(DREDD.lower()).records()


def test_an_unknown_disc_has_no_records():
    assert found("unknown", UNKNOWN) == []


def test_a_reply_not_understood_is_theDiscDB_failing():
    """Not an answer: a disc it doesn't know is one, and gives no labels."""
    client = thediscdb.Recorded({UNKNOWN: {"data": {"mediaItems": None}}})
    with pytest.raises(TheDiscDbError, match="not understood"):
        client.reply(UNKNOWN)


def test_a_hash_held_by_two_releases_gives_both_records():
    releases = found("pacific-rim-two-releases", PACIFIC_RIM)
    assert sorted(r.release for r in releases) == ["2013-3d-blu-ray-mx", "2014-blu-ray"]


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
            Entry(source=s, duration=timedelta(seconds=n), name=name, type=type_)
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
        "00100.mpls": label("Film", "MainMovie", 100),
        # Labelled by one record only: it stands.
        "00003.m2ts": label("Seventh Son", "Trailer", 154),
    }


def test_records_that_agree_label_every_entry():
    assert set(labels("pacific-rim-two-releases", PACIFIC_RIM)) == {
        "00100.mpls",
        "00214.mpls",
    }


# --- naming -------------------------------------------------------------------


def named(volume_label, titles, labels=None, taken=frozenset()):
    """Each disc title's label as join finds it, then the disc's extras
    named."""
    extras = []
    for title in titles:
        found = label_for(title, labels or {})
        extras.append(Extra(title, found[1] if found else None))
    return name_extras(FILM, volume_label, extras, taken)


def dredd(playlist: str, seconds: float, clip: str) -> BlurayPlaylist:
    return BlurayPlaylist(playlist, seconds, whole_clip=clip)


def test_extras_theDiscDB_labels_take_their_names_and_extra_types():
    naming = named(
        "DREDD",
        [
            dredd("00452.mpls", 867.909, "00458"),
            dredd("00454.mpls", 113.488, "00466"),
            dredd("00459.mpls", 150.525, "00471"),
        ],
        labels("dredd-bluray", DREDD),
    )
    assert naming.conflicts == {}
    assert stems(naming) == [
        ("Featurettes", "Mega-City Master - 35 Years of Judge Dredd"),
        # The extra type's word dropped: the folder says it.
        ("Featurettes", "Dredd"),
        ("Trailers", "Theatrical"),
    ]
    # The segment title is the TheDiscDB label's name as it stands.
    assert [n.segment_title for n in naming.named][1] == "Dredd Featurette"


def test_an_entry_listed_by_its_clip_is_found_through_its_playlist():
    by_clip = {"00086.m2ts": label("You Look Familiar", "Extra", 250)}
    naming = named(
        "X",
        [BlurayPlaylist("00120.mpls", 250.4, whole_clip="00086")],
        by_clip,
    )
    assert stems(naming) == [("Featurettes", "You Look Familiar")]
    # A playlist that plays several clips, or part of one, isn't that clip.
    naming = named(
        "X",
        [BlurayPlaylist("00120.mpls", 250.4)],
        by_clip,
    )
    assert stems(naming) == [("Other", "X_playlist_00120")]


def test_an_extra_whose_length_disagrees_falls_back():
    naming = named(
        "DREDD",
        [dredd("00452.mpls", 901.8, "00458")],
        labels("dredd-bluray", DREDD),
    )
    assert stems(naming) == [("Other", "DREDD_playlist_00452")]
    assert naming.conflicts == {}


def test_a_disc_theDiscDB_doesnt_know_falls_back():
    extra = dredd("00452.mpls", 867.909, "00458")
    for known in ({}, None):
        naming = named("LOGICAL_VOLUME_ID", [extra], known)
        assert stems(naming) == [("Other", "LOGICAL_VOLUME_ID_playlist_00452")]
        assert naming.conflicts == {}


def test_a_dvd_disc_title_by_its_number():
    naming = named(
        "PRINCESS_BRIDE",
        [DvdTitle(2, 235), DvdTitle(4, 1635)],
        labels("princess-bride-dvd", PRINCESS_BRIDE),
    )
    assert stems(naming) == [
        ("Featurettes", "Cary Elwes Video Diary"),
        ("Featurettes", "'As You Wish' Documentary"),
    ]


def test_fallback_names_by_each_numbering():
    naming = named(
        "THE_GREAT_RACE",
        [
            DvdTitle(4),
            BlurayPlaylist("00083.mpls", 100.0),
            ExtractedTitle("THE GREAT RACE-B2_t01.mkv"),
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
        "00001.mpls": label("Sneak Peek: Part 2 — Trailer", "Trailer", 9),
        "00002.mpls": label("Trailer", "Trailer", 9),
        "00003.mpls": label("Making-of Featurette", "Featurette", 9),
        # A label that is its type alone, of two words: the whole name.
        "00004.mpls": label("Deleted Scenes", "DeletedScene", 9),
    }
    naming = named(
        "X",
        [BlurayPlaylist(f"0000{n}.mpls", 9) for n in (1, 2, 3, 4)],
        found,
    )
    assert stems(naming) == [
        ("Trailers", "Sneak Peek - Part 2"),
        # Nothing but the extra type's word: kept, so it has a name.
        ("Trailers", "Trailer"),
        ("Featurettes", "Making-of"),
        ("Deleted Scenes", "Deleted Scenes"),
    ]


def test_a_name_repeated_on_the_disc_takes_each_disc_titles_number():
    # The Shield's 2018 set: four playlists of one disc, one name.
    found = {
        f"000{n}.mpls": label("Deleted Scene 01", "DeletedScene", n)
        for n in (14, 15, 16, 17)
    }
    naming = named(
        "SHIELD",
        [BlurayPlaylist(f"000{n}.mpls", n) for n in (14, 15, 16, 17)],
        found,
    )
    assert naming.conflicts == {}
    assert stems(naming) == [
        ("Deleted Scenes", f"Deleted Scene 01 (playlist_000{n})")
        for n in (14, 15, 16, 17)
    ]


def test_fallback_names_that_meet_are_a_conflict():
    # Two discs of one volume label, each with a disc title 4, filed into one film.
    first = named("SET", [DvdTitle(4)], None)
    taken = frozenset(f"{n.folder}/{n.stem}" for n in first.named)
    second = named("SET", [DvdTitle(4)], None, taken)
    assert second.conflicts == {0: Conflict(others=(), filed=True)}


def test_names_that_meet_on_one_disc_are_each_a_conflict():
    """A label's name that is another extra's fallback name. Each extra is in
    conflict with the other, so each copy's check can name it."""
    naming = named(
        "X",
        [BlurayPlaylist(f"0000{n}.mpls", 9) for n in (1, 2, 3)],
        {
            "00001.mpls": label("X_playlist_00002", "Unknown", 9),
            "00003.mpls": label("Cast", "Featurette", 9),
        },
    )
    assert naming.conflicts == {
        0: Conflict(others=(1,), filed=False),
        1: Conflict(others=(0,), filed=False),
    }


def test_an_extras_tags_hold_its_film_above_itself():
    extra = named(
        "DREDD",
        [dredd("00454.mpls", 113.488, "00466")],
        labels("dredd-bluray", DREDD),
    ).named[0]
    assert [(t.level, t.type, t.simple) for t in extra.tags] == [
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
    found = {"00001.mpls": label("A Song", type_, 9)}
    naming = named("X", [BlurayPlaylist("00001.mpls", 9)], found)
    assert naming.named[0].folder == "Featurettes"


def test_a_name_nothing_of_which_can_be_written_is_that_extras_alone():
    naming = named(
        "X",
        [BlurayPlaylist("00001.mpls", 9), BlurayPlaylist("00002.mpls", 9)],
        {"00002.mpls": label("???", "Featurette", 9)},
    )
    assert naming.named == []
    assert list(naming.unwritable) == [1]
    assert "can be written to the share" in naming.unwritable[1]
