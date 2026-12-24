"""The answerers (`reelbarrow.answerers`): a service's replies by request,
from a client or a case; the library, the share's or a case's; and a gap
in a case named, never guessed."""

import json
from datetime import UTC, datetime

import cases
import pytest

from reelbarrow.analyse import File, Folder
from reelbarrow.answerers import (
    RecordedAnswers,
    Recording,
    Unanswerable,
)
from reelbarrow.case import Recorded
from reelbarrow.needs import (
    Answers,
    DiscLabels,
    LibraryEntries,
    TmdbFind,
    TmdbMovie,
)


def answer(answerer, need):
    (answered,) = answerer.answer(frozenset({need}))
    return answered


def test_a_case_names_the_library_entries_it_holds_no_answer_to():
    """Never inferred: a rule asking of a film the case didn't record is
    a gap, which replay reports."""
    with pytest.raises(Unanswerable, match="TMDB 2") as gap:
        answer(RecordedAnswers(Answers()), LibraryEntries("B (2)", 2))
    assert gap.value.service == "library"


WHEN = datetime(2026, 12, 16, 3, tzinfo=UTC)
FILED = Folder(
    path="movies/A (1) {tmdb-1}",
    mtime=WHEN,
    folders=[],
    files=[File(path="movies/A (1) {tmdb-1}/A (1).mkv", mtime=WHEN, size=9)],
)
UNKNOWN = {"data": {"mediaItems": {"nodes": []}}}


@pytest.mark.parametrize(
    ("need", "said"),
    [
        (TmdbFind("tt1"), {"movie_results": [{"id": 7}]}),
        (TmdbMovie(7), {"id": 7, "title": "A", "release_date": "1969-04-28"}),
        (DiscLabels("ab"), UNKNOWN),
        (LibraryEntries("A (1)", 1), [FILED]),
        (LibraryEntries("B (2)", 2), []),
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
    held = cases.plan(case, cases.Library.with_folders(folder))
    assert held.gate.value == "review"
    recorded = answer(Recording(case).answerer(), LibraryEntries(folder, 38792))
    assert not recorded.value.held
