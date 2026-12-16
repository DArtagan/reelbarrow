"""The answerers (`reelbarrow.answerers`): a service's replies, asked or
recorded, behind one answerer; a case's plan's basis for the library; and
each answer saying how it was come by, a gap in a case never guessed."""

import cases
import pytest

from reelbarrow.answerers import (
    BasisAnswers,
    RecordedReplies,
    Recording,
    ReplyAnswers,
    Unanswerable,
)
from reelbarrow.model import (
    ASKED,
    RECORDED,
    Basis,
    FilmFolders,
    LibraryAnswers,
    PathState,
)
from reelbarrow.needs import DiscLabels, LibraryFolders, LibraryPath, TmdbFind
from reelbarrow.tmdb.client import Recorded as RecordedTmdb


def answer(answerer, need):
    (answered,) = answerer.answer(frozenset({need}))
    return answered


def test_a_basis_answers_inside_a_folder_recorded_absent_and_says_so():
    basis = Basis(
        manifest_sha256="",
        paths=[PathState(path="movies/A (1)", present=False)],
        library=LibraryAnswers(
            films=[FilmFolders(name="A (1)", tmdb_id=1, folders=[])]
        ),
    )
    library = BasisAnswers(basis, "movies")
    inside = answer(library, LibraryPath("movies/A (1)/raw/x"))
    assert inside.value.present is False
    assert inside.how == "inside movies/A (1), recorded absent"
    assert answer(library, LibraryPath("movies/A (1)")).how == RECORDED
    # A folder for the film, by its id, where the library answered none.
    by_id = answer(library, LibraryPath("movies/A (1) {tmdb-1}/x.mkv"))
    assert by_id.value.present is False
    assert by_id.how == "a folder for A (1), of which the library answered none"
    with pytest.raises(Unanswerable, match="movies/B"):
        answer(library, LibraryPath("movies/B/x.mkv"))
    with pytest.raises(Unanswerable, match="TMDB 2"):
        answer(library, LibraryFolders("B (2)", 2))


def test_a_reply_answers_alike_asked_or_recorded():
    """One answerer for a service's replies: TMDB's client, asked, and a
    case's replies, read, give the same answer, each saying how."""
    replies = {"find/tt1": {"movie_results": [{"id": 7}]}}
    asked = answer(ReplyAnswers(RecordedTmdb(replies)), TmdbFind("tt1"))
    recorded = answer(
        ReplyAnswers(RecordedReplies("tmdb", replies), RECORDED), TmdbFind("tt1")
    )
    assert asked.value == recorded.value == [7]
    assert asked.given == recorded.given
    assert (asked.how, recorded.how) == (ASKED, RECORDED)


def test_recorded_replies_name_a_gap():
    tmdb = ReplyAnswers(RecordedReplies("tmdb", {}), RECORDED)
    with pytest.raises(Unanswerable, match="TMDB find/tt2") as gap:
        answer(tmdb, TmdbFind("tt2"))
    assert (gap.value.service, gap.value.request) == ("tmdb", "find/tt2")
    thediscdb = ReplyAnswers(RecordedReplies("thediscdb", {}), RECORDED)
    with pytest.raises(Unanswerable, match="TheDiscDB AB"):
        answer(thediscdb, DiscLabels("ab"))


def test_a_recording_plans_its_case_again_and_takes_another_library():
    """The case's own recording plans its plan; another library in the
    basis's place plans against that library instead."""
    case = cases.load("dvd-film-raw-unrecorded")
    assert cases.plan(case, cases.Library()) == case.plan
    folder = "Monte Carlo or Bust! (1969)"
    held = cases.plan(case, cases.Library(folders=[folder]))
    assert held.gate.value == "review"
    recorded = answer(Recording(case).answerer(), LibraryFolders(folder, 38792))
    assert recorded.value.folders == []
    assert recorded.how == RECORDED
