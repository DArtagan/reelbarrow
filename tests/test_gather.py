"""The gatherer's loop (`reelbarrow.gather`): it plans, answers what is
needed, and plans again until the plan needs nothing, and it stops on its
own when the planner misbehaves. Each guard is made to fire by a planner
written to misbehave in the way it catches."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import count

import cases
import pytest

from reelbarrow.answerers import Answerers, Unanswered
from reelbarrow.gather import Gatherer, Unsettled
from reelbarrow.model import Answer, Need, ServiceError
from reelbarrow.needs import (
    Evidence,
    LibraryFolders,
    LibraryPath,
    TmdbFind,
    TmdbMovie,
)
from reelbarrow.plan import Needed, Outcome


@pytest.fixture
def case() -> cases.Case:
    return cases.load("dvd-film-raw-unrecorded")


@pytest.fixture
def evidence(case) -> Evidence:
    return Evidence(case.manifest, case.analysis)


@dataclass
class Counting:
    """Answers every need with an answer no one reads, keeping what it was
    asked. Made directly, not by `Need.answered`, which would read it."""

    asked: list[frozenset[Need]] = field(default_factory=list)

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        self.asked.append(needs)
        return [Answer(need, None) for need in needs]


def test_it_answers_each_pass_until_the_plan_needs_nothing(case, evidence):
    """The real planner on a film: TMDB's films, then its record, then the
    library, each pass asking what the last left open."""
    recorded = case.gathered().evidence.answers

    @dataclass
    class FromCase:
        asked: list[frozenset[Need]] = field(default_factory=list)

        def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
            self.asked.append(needs)
            return [answer for answer in recorded if answer.need in needs]

    answerer = FromCase()
    gathered = Gatherer(answerer).plan(evidence)
    assert gathered.planned.plan == case.plan()
    first, second, third = answerer.asked
    assert first == frozenset({TmdbFind("tt0064688")})
    assert second == frozenset({TmdbMovie(38792)})
    assert all(isinstance(need, LibraryPath | LibraryFolders) for need in third)
    # Every answer is kept with the plan, for its case.
    assert {a.need for a in gathered.evidence.answers} == first | second | third


def test_two_passes_alike_stop_it(evidence):
    """The planner asks the same needs again, answered or not: the second
    pass is the first again."""
    same = Needed(frozenset({TmdbFind("tt1")}))
    with pytest.raises(Unsettled, match="repeated an earlier one") as error:
        Gatherer(Counting(), planner=lambda given: same).plan(evidence)
    assert len(error.value.passes) == 2


def test_a_cycle_of_any_length_is_caught_when_it_comes_round(evidence):
    """Three sets of needs in turn: every pass is kept, so the fourth is
    known for the first, not only for the pass before it."""
    cycle = [frozenset({TmdbMovie(n)}) for n in range(3)]
    passes = count()

    def planner(given: Evidence) -> Outcome:
        return Needed(cycle[next(passes) % len(cycle)])

    with pytest.raises(Unsettled, match="repeated an earlier one") as error:
        Gatherer(Counting(), planner=planner).plan(evidence)
    assert len(error.value.passes) == 4


def test_a_need_answered_and_asked_again_stops_it(evidence):
    """A new set of needs holding one answered already: its answer changed
    nothing, so answering it again can't either."""
    outcomes = iter(
        [
            Needed(frozenset({TmdbFind("tt1")})),
            Needed(frozenset({TmdbFind("tt1"), TmdbMovie(1)})),
        ]
    )
    with pytest.raises(Unsettled, match="asked again, answered already") as error:
        Gatherer(Counting(), planner=lambda given: next(outcomes)).plan(evidence)
    assert "tt1" in str(error.value)


def test_a_planner_asking_something_new_every_pass_stops_at_the_cap(evidence):
    fresh = count()

    def planner(given: Evidence) -> Outcome:
        return Needed(frozenset({TmdbMovie(next(fresh))}))

    answerer = Counting()
    gatherer = Gatherer(answerer, planner=planner, max_passes=5)
    with pytest.raises(Unsettled, match="5 passes") as error:
        gatherer.plan(evidence)
    assert len(error.value.passes) == 5
    # The cap stops it before answering a fifth time.
    assert len(answerer.asked) == 4


def test_a_service_that_doesnt_answer_is_passed_on(evidence):
    class Down:
        def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
            raise ServiceError("TMDB's find/tt0064688: HTTP 503")

    with pytest.raises(ServiceError, match="503"):
        Gatherer(Down()).plan(evidence)


def test_a_need_no_answerer_takes_is_a_programming_error():
    with pytest.raises(Unanswered, match="TmdbFind"):
        Answerers({}).answer(frozenset({TmdbFind("tt1")}))


def test_answerers_ask_each_answerer_once_for_all_its_needs():
    shared = Counting()
    routed = Answerers({TmdbFind: shared, TmdbMovie: shared})
    needs = frozenset({TmdbFind("tt1"), TmdbMovie(1), TmdbMovie(2)})
    assert {answer.need for answer in routed.answer(needs)} == needs
    assert shared.asked == [needs]
