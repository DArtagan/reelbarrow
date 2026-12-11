"""The planner's stages (*The planner's structure*, in the design): join,
identify, classify, corroborate, name, lay out, and gate, each a module of
its own.

Each takes what it reads and returns a `model.Step`: its value and the
checks it made. None asks anything of the network or writes anything;
`tests/test_planner_imports.py` holds that, naming the two interfaces still
asked while planning.
"""

from reelbarrow.model import Check, Rule


class Checks:
    """A stage's checks, as it makes them."""

    def __init__(self) -> None:
        self.checks: list[Check] = []

    def __call__(self, rule: Rule, passed: bool, detail: str) -> bool:
        self.checks.append(Check(rule=rule, passed=passed, detail=detail))
        return passed


def minutes(seconds: float) -> str:
    return f"{seconds / 60:.1f} min"
