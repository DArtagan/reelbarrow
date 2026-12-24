"""The library's answer to the planner's one question of it: what it holds
of a film, every folder holding it, listed. Replay answers from what a
case recorded, so how a folder is found to hold the film (`FilmKey`) and
how the share lists it are tested here, on their own."""

from datetime import UTC, datetime

import pytest

from reelbarrow.analyse import File, Folder
from reelbarrow.library import ShareLibrary
from reelbarrow.model import FilmKey
from reelbarrow.needs import EntriesGiven, LibraryEntries

NAME = "Monte Carlo or Bust! (1969)"
KEY = FilmKey(NAME, 38792)
WHEN = datetime(2026, 12, 16, 3, tzinfo=UTC)


@pytest.mark.parametrize(
    ("folder", "holds"),
    [
        ("Monte Carlo or Bust! (1969)", True),
        ("Monte Carlo or Bust! (1969) {tmdb-38792}", True),
        ("Monte Carlo or Bust! (1969) {imdb-tt0064688}", True),
        # Another name, the same film by its id.
        ("Those Daring Young Men (1969) {tmdb-38792}", True),
        # Another film whose name begins as this one's does.
        ("Monte Carlo or Bust! (1969) 2", False),
        ("Monte Carlo (2011) {tmdb-38792}x", False),
        ("Monte Carlo (2011) {tmdb-38793}", False),
    ],
)
def test_a_folder_holds_the_film_by_its_name_or_its_tmdb_id(folder, holds):
    assert KEY.matches(folder) is holds


def test_the_film_is_filed_into_a_folder_named_for_it_and_its_id():
    assert KEY.folder("movies") == f"movies/{NAME} {{tmdb-38792}}"
    assert KEY.matches(KEY.folder_name)


def test_the_share_lists_each_folder_holding_the_film(tmp_path):
    film = tmp_path / "movies" / f"{NAME} {{tmdb-38792}}"
    (film / "raw").mkdir(parents=True)
    (film / f"{NAME}.mkv").write_bytes(b"x" * 3)
    (tmp_path / "movies" / "Dredd (2012)").mkdir()
    # A file is no film's folder.
    (tmp_path / "movies" / NAME).write_bytes(b"")
    (found,) = ShareLibrary(tmp_path, "movies").entries(KEY)
    assert found.path == f"movies/{NAME} {{tmdb-38792}}"
    assert [f.path for f in found.folders] == [f"{found.path}/raw"]
    assert [(f.path, f.size) for f in found.files] == [(f"{found.path}/{NAME}.mkv", 3)]


def test_a_film_the_library_holds_none_of_is_no_folders(tmp_path):
    (tmp_path / "movies" / "Dredd (2012)").mkdir(parents=True)
    assert ShareLibrary(tmp_path, "movies").entries(KEY) == []


def _folder(path: str, *files: str) -> Folder:
    return Folder(
        path=path,
        mtime=WHEN,
        folders=[],
        files=[File(path=f, mtime=WHEN, size=1) for f in files],
    )


def test_a_path_is_there_where_a_folder_holding_the_film_lists_it():
    """A path in no folder holding the film isn't there: a folder named for
    it, as the plan's would be, is among them where it exists."""
    filed = KEY.folder("movies")
    entry = LibraryEntries.of(KEY).read([_folder(filed, f"{filed}/poster.jpg")])
    assert entry.held
    assert entry.holds(filed)
    assert entry.holds(f"{filed}/poster.jpg")
    assert entry.file(f"{filed}/poster.jpg") is not None
    assert not entry.holds(f"{filed}/fanart.jpg")
    assert not LibraryEntries.of(KEY).read([]).held


def test_the_answer_is_recorded_as_each_folder_listed_in_order():
    """Each fact once, and the same answer however the client ordered it."""
    need = LibraryEntries.of(KEY)
    one, other = _folder(f"movies/{NAME}"), _folder(KEY.folder("movies"))
    answered = need.answered([other, one])
    recorded = EntriesGiven.model_validate(answered.given)
    assert [f.path for f in recorded.folders] == [one.path, other.path]
    assert need.answered([one, other]).given == answered.given
    assert answered.value.folders == (one, other)
