"""The gatherer's loop: plan, answer what the plan needs, and plan again,
until a plan needs nothing (*Needs*, in the design).

`Gatherer(answerer).plan(evidence)` is the whole of it. The planner is
pure and asks nothing; an `Answerer` meets its needs. The answerers are
strategies, one for each source, behind one protocol:

- live ones, over TMDB, TheDiscDB, and the share's library
  (`reelbarrow.answerers`);
- recorded ones, over a case's recorded answers, for replay
  (`reelbarrow.replay`).

`Answerers` routes each need to the one that meets its kind.

The loop stops on its own. Evidence only grows, so a planner that behaves
never repeats itself; one that does is a bug, and the loop says so rather
than spinning:

- **A pass repeats an earlier one.** Every pass's outcome, the plan or the
  set of needs, is kept, so a cycle of any length is caught the first
  time round.
- **A need already answered is asked again.** The answer changed nothing,
  so asking again can't either; this is the same fault, caught a pass
  sooner.
- **The passes reach a cap**, set well above any real plan's depth, for a
  planner that asks something new every pass and never settles.

Each raises `Unsettled`, naming the passes, and the gatherer leaves the
manifest unplanned.
"""

import hashlib
import json
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import Protocol

from reelbarrow.model import Need
from reelbarrow.needs import Evidence
from reelbarrow.plan import Needed, Outcome, Planned, plan

# More passes than any real plan takes: today's deepest asks TheDiscDB,
# TMDB twice, and the library once, four passes in all.
MAX_PASSES = 32


class Answerer(Protocol):
    def answer(self, needs: frozenset[Need]) -> Mapping[Need, object]:
        """An answer to each of `needs`, in the form `Need.read` takes. A
        service that doesn't answer raises `ServiceError`; one that answers
        "no such thing" answers."""
        ...


class Unanswered(Exception):
    """A need no answerer takes: a kind of need the gatherer has no source
    for, which is a programming error, not a service down."""


class Answerers:
    """Routes each need to the answerer for its kind, asking each answerer
    once for all of its needs."""

    def __init__(self, routes: Mapping[type[Need], Answerer]) -> None:
        self._routes = dict(routes)

    def answer(self, needs: frozenset[Need]) -> Mapping[Need, object]:
        by_answerer: dict[int, tuple[Answerer, set[Need]]] = {}
        for need in needs:
            answerer = self._route(need)
            by_answerer.setdefault(id(answerer), (answerer, set()))[1].add(need)
        answers: dict[Need, object] = {}
        for answerer, asked in by_answerer.values():
            answers |= answerer.answer(frozenset(asked))
        return answers

    def _route(self, need: Need) -> Answerer:
        answerer = self._routes.get(type(need))
        if answerer is None:
            raise Unanswered(f"no answerer takes {type(need).__name__}")
        return answerer


class Unsettled(Exception):
    """The loop stopped before the planner settled on a plan: a bug in the
    planner, since evidence only grows. `passes` is each pass's outcome."""

    def __init__(self, reason: str, passes: Iterable[Outcome]) -> None:
        self.passes = list(passes)
        trail = "; ".join(_described(outcome) for outcome in self.passes)
        super().__init__(f"{reason}, after {len(self.passes)} passes: {trail}")


@dataclass(frozen=True)
class Gathered:
    """A plan, and the evidence it was made from: every need answered on
    the way, which the case records."""

    planned: Planned
    evidence: Evidence


type Planner = Callable[[Evidence], Outcome]


@dataclass(frozen=True)
class Gatherer:
    answerer: Answerer
    movies: str = "movies"
    max_passes: int = MAX_PASSES
    # The planner, for a test to give a misbehaving one.
    planner: Planner | None = None

    def plan(self, evidence: Evidence) -> Gathered:
        """Plan `evidence`, answering what it needs until it needs nothing.
        Raises `Unsettled` where the planner doesn't settle, and passes on
        what the answerer raises."""
        planner = self.planner or (lambda given: plan(given, self.movies))
        passes: list[Outcome] = []
        seen: set[str] = set()
        while True:
            outcome = planner(evidence)
            passes.append(outcome)
            key = _key(outcome)
            if key in seen:
                raise Unsettled("a pass repeated an earlier one", passes)
            seen.add(key)
            match outcome:
                case Planned():
                    return Gathered(outcome, evidence)
                case Needed(needs=needs):
                    again = [need for need in needs if need in evidence.answers]
                    if again:
                        raise Unsettled(
                            f"asked again, answered already: {_named(again)}", passes
                        )
                    if len(passes) >= self.max_passes:
                        raise Unsettled(f"{self.max_passes} passes", passes)
                    evidence = evidence.answered(self.answerer.answer(needs))


def _key(outcome: Outcome) -> str:
    """A pass's outcome, as a value two passes can be compared by."""
    match outcome:
        case Planned(plan=made):
            document: object = {"plan": made.to_json()}
        case Needed(needs=needs):
            document = {"needs": sorted(repr(need) for need in needs)}
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _named(needs: Iterable[Need]) -> str:
    return ", ".join(sorted(repr(need) for need in needs))


def _described(outcome: Outcome) -> str:
    match outcome:
        case Planned(plan=made):
            return f"a plan, {made.gate}"
        case Needed(needs=needs):
            return f"needs {_named(needs)}"
