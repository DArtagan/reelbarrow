"""The planner's stages (*The planner's structure*, in the design), each a
module of its own: join, identify, classify, corroborate, name, lay out,
choose, and gate. Choose is a package, its rules for comparing two copies in
modules beside it.

Each takes what it reads and returns a `model.Step`: its value, the checks
it made, and the needs it has no answer to (`reelbarrow.needs`). Choose returns
a `choose.outcome.Outcome` instead, since a rule of its that finds nothing has
two reasons to: it isn't about the job, or it is and refuses. None asks
anything of the network or writes anything; `tests/test_planner_imports.py`
holds that.

A helper inside a stage returns its checks too, as a `Step`, or as the list
of them where it has no value. The stage gathers them; no helper is handed
another's checks to add to.
"""

from collections.abc import Iterable
from datetime import timedelta

from reelbarrow.analyse import Folder, Node
from reelbarrow.manifest import Manifest
from reelbarrow.model import Check, DeleteFolder, Rule, Step

# How long after a job's recorded finish its own last write can be. Of the
# share's failed rips, the last file is up to 0.6 s after it.
FINISH_MARGIN = timedelta(minutes=1)


class Checks:
    """One function's checks, as it makes them and gathers its helpers'."""

    def __init__(self) -> None:
        self.checks: list[Check] = []

    def __call__(
        self, rule: Rule, passed: bool, detail: str, path: str | None = None
    ) -> bool:
        """Makes one check and returns whether it passed, so a stage can
        make a check and branch on it at once: `if not check(...): return`.

        `rule` is what is judged, `passed` the verdict, and `detail` the
        sentence a person reads. `path` is the share path the verdict is
        about: a copy, a folder, or a raw file; None where it is about the
        job or the plan as a whole."""
        self.checks.append(Check(rule=rule, path=path, passed=passed, detail=detail))
        return passed

    def take[T](self, step: Step[T]) -> T:
        """A helper's value, its checks gathered here."""
        self.checks += step.checks
        return step.value

    def extend(self, checks: Iterable[Check]) -> None:
        """A helper's checks, where it has no value."""
        self.checks += checks


def emptied(folder: Folder, what: str) -> list[DeleteFolder]:
    """The deletion of a folder the plan empties, `what` it is, and of those
    under it, deepest first."""
    return [
        DeleteFolder(
            path=path,
            reason=f"{what}, emptied"
            if path == folder.path
            else f"inside {what}, emptied",
        )
        for path in folder.deepest_first
    ]


def since_finished(job: Manifest, nodes: Iterable[Node]) -> bool:
    """Whether any of what the job's folders hold was changed once the job had
    finished, and so may be a later job's: ARM can give a rip the folder name of
    one before it, once that folder is deleted. A folder's own name doesn't say
    whose it is; when it changed does. False where the manifest records no
    finish."""
    finished = job.finish_time
    return finished is not None and any(
        node.mtime > finished + FINISH_MARGIN for node in nodes
    )


def folders_of(folder: Folder) -> list[Node]:
    """A folder and every folder under it."""
    return [folder, *folder.folders]


def minutes(seconds: float) -> str:
    return f"{seconds / 60:.1f} min"
