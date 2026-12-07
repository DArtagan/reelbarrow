"""Gate: whether a plan files itself.

A plan is all or nothing: one failed check sends the whole plan to review
(*Confidence*, in the design). Hold comes with the needs nothing can meet
yet, which no stage returns so far.
"""

from collections.abc import Iterable

from reelbarrow.model import Check, Gate


def gate(checks: Iterable[Check]) -> Gate:
    return Gate.AUTOMATIC if all(check.passed for check in checks) else Gate.REVIEW
