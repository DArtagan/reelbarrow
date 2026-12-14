"""The planner's stages (*The planner's structure*, in the design), each a
module of its own: join, identify, classify, corroborate, name, lay out, and
gate.

Each takes what it reads and returns a `model.Step`: its value and the
checks it made. None asks anything of the network or writes anything;
`tests/test_planner_imports.py` holds that, naming the two interfaces still
asked while planning.

A helper inside a stage returns its checks too, as a `Step`, or as the list
of them where it has no value. The stage gathers them; no helper is handed
another's checks to add to.
"""

from collections.abc import Iterable

from reelbarrow.model import Check, Rule, Step


class Checks:
    """One function's checks, as it makes them and gathers its helpers'."""

    def __init__(self) -> None:
        self.checks: list[Check] = []

    def __call__(
        self, rule: Rule, passed: bool, detail: str, path: str | None = None
    ) -> bool:
        """`path` is the share path the verdict is about; None: the job or
        the plan as a whole."""
        self.checks.append(Check(rule=rule, path=path, passed=passed, detail=detail))
        return passed

    def take[T](self, step: Step[T]) -> T:
        """A helper's value, its checks gathered here."""
        self.checks += step.checks
        return step.value

    def extend(self, checks: Iterable[Check]) -> None:
        """A helper's checks, where it has no value."""
        self.checks += checks


def minutes(seconds: float) -> str:
    return f"{seconds / 60:.1f} min"
