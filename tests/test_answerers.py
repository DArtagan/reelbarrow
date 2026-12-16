"""The answerers (`reelbarrow.answerers`): a service's replies by request,
from a client or a case; the library, the share's or a case's; and a gap
in a case named, never guessed."""

import json
from datetime import UTC, datetime

import cases
import pytest

from reelbarrow.answerers import (
    RecordedAnswers,
    Recording,
    Unanswerable,
)
from reelbarrow.case import Recorded
from reelbarrow.model import FilmFolders, PathState
from reelbarrow.needs import (
    Answers,
    DiscLabels,
    LibraryFolders,
    LibraryPath,
    TmdbFind,
    TmdbMovie,
)


def answer(answerer, need):
    (answered,) = answerer.answer(frozenset({need}))
    return answered


def library(*answered) -> RecordedAnswers:
    """A case's answers about the library alone."""
    return RecordedAnswers(Answers(answered), "movies")


def test_a_path_inside_a_folder_recorded_absent_is_inferred_absent():
    recorded = library(
        LibraryPath("movies/A (1)").answered(
            PathState(path="movies/A (1)", present=False)
        ),
        LibraryFolders("A (1)", 1).answered(
            FilmFolders(name="A (1)", tmdb_id=1, folders=[])
        ),
    )
    inside = answer(recorded, LibraryPath("movies/A (1)/raw/x"))
    assert inside.value.present is False
    assert (
        recorded.inferred("movies/A (1)/raw/x")
        == "inside movies/A (1), recorded absent"
    )
    # One the case recorded isn't inferred.
    assert recorded.inferred("movies/A (1)") is None
    # A folder for the film, by its id, where the library answered none.
    by_id = answer(recorded, LibraryPath("movies/A (1) {tmdb-1}/x.mkv"))
    assert by_id.value.present is False
    assert recorded.inferred("movies/A (1) {tmdb-1}/x.mkv") == (
        "a folder for A (1), of which the library answered none"
    )
    with pytest.raises(Unanswerable, match="movies/B"):
        answer(recorded, LibraryPath("movies/B/x.mkv"))
    with pytest.raises(Unanswerable, match="TMDB 2"):
        answer(recorded, LibraryFolders("B (2)", 2))


def test_a_library_answer_is_recorded_without_what_its_need_says():
    """Each fact once: a path's answer holds whether it is there, and its
    size and time, not the path; the folders' answer, not the film."""
    path = LibraryPath("movies/A (1)")
    given = path.answered(PathState(path="movies/A (1)", present=False)).given
    assert given == {"present": False}
    folders = LibraryFolders("A (1)", 1)
    answered = folders.answered(FilmFolders(name="A (1)", tmdb_id=1, folders=["x"]))
    assert answered.given == {"folders": ["x"]}
    assert answered.value == FilmFolders(name="A (1)", tmdb_id=1, folders=["x"])


WHEN = datetime(2026, 12, 16, 3, tzinfo=UTC)
UNKNOWN = {"data": {"mediaItems": {"nodes": []}}}


@pytest.mark.parametrize(
    ("need", "said"),
    [
        (TmdbFind("tt1"), {"movie_results": [{"id": 7}]}),
        (TmdbMovie(7), {"id": 7, "title": "A", "release_date": "1969-04-28"}),
        (DiscLabels("ab"), UNKNOWN),
        (
            LibraryPath("movies/A (1)/A (1).mkv"),
            PathState(path="movies/A (1)/A (1).mkv", present=True, size=9, mtime=WHEN),
        ),
        (LibraryPath("movies/B (2)"), PathState(path="movies/B (2)", present=False)),
        (
            LibraryFolders("A (1)", 1),
            FilmFolders(name="A (1)", tmdb_id=1, folders=["movies/A (1)"]),
        ),
    ],
    ids=lambda given: getattr(given, "kind", None),
)
def test_every_kind_of_answer_reads_back_from_a_case_file_as_its_source_said(
    need, said
):
    """What a source said, recorded in a case's file and read back, is
    what the planner read from the source: nothing lost in recording,
    whatever the recording leaves out as its need's to say."""
    written = json.dumps(Recorded.of(need.answered(said)).model_dump(mode="json"))
    read = Recorded.model_validate_json(written).answer
    assert read.need == need
    assert read.value == need.read(said)


def test_a_case_names_a_service_it_holds_no_answer_from():
    empty = RecordedAnswers(Answers())
    with pytest.raises(Unanswerable, match="TMDB find/tt2") as gap:
        answer(empty, TmdbFind("tt2"))
    assert (gap.value.service, gap.value.request) == ("tmdb", "find/tt2")
    with pytest.raises(Unanswerable, match="TheDiscDB AB"):
        answer(empty, DiscLabels("ab"))


def test_a_recording_plans_its_case_again_and_takes_another_library():
    """The case's own answers plan its plan; another library in the case's
    place plans against that library instead."""
    case = cases.load("dvd-film-raw-unrecorded")
    assert cases.plan(case) == case.plan
    folder = "Monte Carlo or Bust! (1969)"
    held = cases.plan(case, cases.Library(folders=[folder]))
    assert held.gate.value == "review"
    recorded = answer(Recording(case).answerer(), LibraryFolders(folder, 38792))
    assert recorded.value.folders == []
