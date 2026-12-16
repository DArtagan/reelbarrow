"""The answerers (`reelbarrow.answerers`) a case's recording gives: its
services' replies and its plan's basis, each answering needs as the live
sources did, and a gap in the case never guessed."""

import cases
import pytest

from reelbarrow.answerers import BasisAnswers, RecordedReplies, Recording, Unanswerable
from reelbarrow.model import Basis, FilmFolders, LibraryAnswers, PathState
from reelbarrow.needs import DiscLabels, LibraryFolders, LibraryPath, TmdbFind


def answer(answerer, need):
    (answered,) = answerer.answer(frozenset({need}))
    return answered.value


def test_a_basis_answers_inside_a_folder_recorded_absent():
    basis = Basis(
        manifest_sha256="",
        paths=[PathState(path="movies/A (1)", present=False)],
        library=LibraryAnswers(
            films=[FilmFolders(name="A (1)", tmdb_id=1, folders=[])]
        ),
    )
    library = BasisAnswers(basis, "movies")
    assert answer(library, LibraryPath("movies/A (1)/raw/x")).present is False
    assert library.answered_by["movies/A (1)/raw/x"] == (
        "inside movies/A (1), recorded absent"
    )
    # A folder for the film, by its id, where the library answered none.
    assert answer(library, LibraryPath("movies/A (1) {tmdb-1}/x.mkv")).present is False
    with pytest.raises(Unanswerable, match="movies/B"):
        answer(library, LibraryPath("movies/B/x.mkv"))
    with pytest.raises(Unanswerable, match="TMDB 2"):
        answer(library, LibraryFolders("B (2)", 2))


def test_replies_answer_by_service_and_request_and_name_a_gap():
    replies = RecordedReplies(
        {"tmdb": {"find/tt1": {"movie_results": [{"id": 7}]}}, "thediscdb": {}}
    )
    assert answer(replies, TmdbFind("tt1")) == [7]
    with pytest.raises(Unanswerable, match="TMDB find/tt2") as gap:
        answer(replies, TmdbFind("tt2"))
    assert (gap.value.service, gap.value.request) == ("tmdb", "find/tt2")
    with pytest.raises(Unanswerable, match="TheDiscDB AB"):
        answer(replies, DiscLabels("ab"))


def test_a_recording_plans_its_case_again_and_takes_another_library():
    """The case's own recording plans its plan; another library in the
    basis's place plans against that library instead."""
    case = cases.load("dvd-film-raw-unrecorded")
    assert cases.plan(case, cases.Library()) == case.plan
    folder = "Monte Carlo or Bust! (1969)"
    held = cases.plan(case, cases.Library(folders=[folder]))
    assert held.gate.value == "review"
    recording = Recording(case)
    (answered,) = recording.answerer().answer(
        frozenset({LibraryFolders(folder, 38792)})
    )
    assert answered.value.folders == []
