"""The gatherer's loop: plan, answer what the plan needs, and plan again,
until a plan needs nothing (*Needs*, in the design).

`Gatherer(answerer).settle(evidence)` gives the plan, and the evidence it
was made from with every need answered. The planner is pure and asks
nothing; an answerer (`reelbarrow.answerers`) meets its needs, live or
from a case's recording.

Its business is evidence to a plan, and no more. Recording the two as a
case, with the reelbarrow that made it and when, is the caller's
(`Case.made`): the command line records every plan it makes, and replay
none.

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
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from reelbarrow.answerers import Answerer
from reelbarrow.model import Need, Plan
from reelbarrow.needs import Evidence
from reelbarrow.plan import Needed, plan

# More passes than any real plan takes: today's deepest asks its
# measurements, TheDiscDB, TMDB twice, and the library once, five passes in
# all.
MAX_PASSES = 32

# What the planner gives each pass: a plan, or the needs it is waiting on.
type Outcome = Plan | Needed
type Planner = Callable[[Evidence], Outcome]


class Unsettled(Exception):
    """The loop stopped before the planner settled on a plan: a bug in the
    planner, since evidence only grows. `passes` is each pass's outcome."""

    def __init__(self, reason: str, passes: Iterable[Outcome]) -> None:
        self.passes = list(passes)
        trail = "; ".join(_described(outcome) for outcome in self.passes)
        super().__init__(f"{reason}, after {len(self.passes)} passes: {trail}")


@dataclass(frozen=True)
class Gatherer:
    answerer: Answerer
    movies: str = "movies"
    max_passes: int = MAX_PASSES
    # The planner, for a test to give a misbehaving one.
    planner: Planner | None = None

    def settle(self, evidence: Evidence) -> tuple[Plan, Evidence]:
        """Plan `evidence`, answering what it needs until it needs nothing:
        the plan, and the evidence with every need answered. Raises
        `Unsettled` where the planner doesn't settle, and passes on what
        the answerer raises."""
        passes: list[Outcome] = []
        seen: set[str] = set()
        while True:
            outcome = self._planner(evidence)
            passes.append(outcome)
            key = _key(outcome)
            if key in seen:
                raise Unsettled("a pass repeated an earlier one", passes)
            seen.add(key)
            match outcome:
                case Plan():
                    return outcome, evidence
                case Needed(needs=needs):
                    again = [need for need in needs if need in evidence.answers]
                    if again:
                        raise Unsettled(
                            f"asked again, answered already: {_named(again)}", passes
                        )
                    if len(passes) >= self.max_passes:
                        raise Unsettled(f"{self.max_passes} passes", passes)
                    evidence = evidence.answered(self.answerer.answer(needs))

    def _planner(self, evidence: Evidence) -> Outcome:
        if self.planner is not None:
            return self.planner(evidence)
        return plan(evidence, self.movies)


def _key(outcome: Outcome) -> str:
    """A pass's outcome, as a value two passes can be compared by."""
    match outcome:
        case Plan():
            document: object = {"plan": outcome.to_json()}
        case Needed(needs=needs):
            document = {"needs": sorted(repr(need) for need in needs)}
    canonical = json.dumps(document, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def _named(needs: Iterable[Need]) -> str:
    return ", ".join(sorted(repr(need) for need in needs))


def _described(outcome: Outcome) -> str:
    match outcome:
        case Plan():
            return f"a plan, {outcome.gate}"
        case Needed(needs=needs):
            return f"needs {_named(needs)}"
