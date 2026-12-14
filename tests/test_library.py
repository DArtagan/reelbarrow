"""The library's answer to the planner's one question of it: which of its
folders hold a film, by its name or by its TMDB id. Replay answers from what
a case recorded, so how the client matches is tested here, on its own."""

import pytest

from reelbarrow.library import ShareLibrary, film_folders, holds_film

NAME = "Monte Carlo or Bust! (1969)"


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
    assert holds_film(folder, NAME, 38792) is holds


def test_the_answer_is_each_matching_folder_as_a_share_path():
    answer = film_folders(
        "movies",
        ["Dredd (2012)", f"{NAME} {{tmdb-38792}}", NAME],
        NAME,
        38792,
    )
    assert answer.folders == [f"movies/{NAME}", f"movies/{NAME} {{tmdb-38792}}"]


def test_the_share_answers_from_its_film_library(tmp_path):
    (tmp_path / "movies" / f"{NAME} {{tmdb-38792}}").mkdir(parents=True)
    (tmp_path / "movies" / "Dredd (2012)").mkdir()
    # A file is no film's folder.
    (tmp_path / "movies" / NAME).write_bytes(b"")
    answer = ShareLibrary(tmp_path, "movies").film_folders(NAME, 38792)
    assert answer.folders == [f"movies/{NAME} {{tmdb-38792}}"]
