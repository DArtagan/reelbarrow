"""Nothing left: a manifest none of whose files is on the share.

Every run plans every manifest, so once a unit is filed, or its files are
otherwise gone, its manifest is planned again every run. Left to the other
stages, it would fail the checks that look for its files and join the
review plans, burying the hard cases among the finished. So a manifest
with nothing left plans **nothing left**: no operations, and one check,
`nothing left`, saying why (*Nothing left*, in the design). A plan with no
operations can't change the library, so it is safe to pass: a share that
only seemed empty is planned again, in full, by the next run that sees the
files.

What decides how it reads is the case folder's record of the unit
(`CarriedOut`):

- no case carried it out: **gone**, with no record of where;
- the latest case carried it out with this very manifest: **filed**;
- that case was carried out incomplete: review, naming it;
- the manifest has changed since: the filed case's evidence is planned
  again (`FiledCase`), with its own manifest and with today's in its place,
  both on today's code. Equal: **filed**. Different, or today's can't be
  planned from what the case recorded: review, since the filing may have
  been wrong.

Three jobs with no file on the share aren't one:

- a failed job whose folders are there and empty: its folders are
  leftovers to delete (`join.nothing_to_file`);
- a job whose recorded path the share won't say the state of, which may
  hold files;
- a job still running, whose folders may yet fill. The command line never
  plans one, and this doesn't either.
"""

from collections.abc import Callable
from datetime import UTC

from reelbarrow.analyse import Analysis
from reelbarrow.disc_record import FILENAME as DISC_JSON
from reelbarrow.manifest import Manifest, State
from reelbarrow.model import (
    NothingLeft,
    Operation,
    Plan,
    Rule,
    Sidecar,
    Step,
    Write,
)
from reelbarrow.needs import Answers, CarriedOut, CarriedOutCase, Evidence, FiledCase
from reelbarrow.stages import Checks

# The planner, as this stage plans a filed case again with it: a plan, or,
# where the evidence doesn't answer what it asks, anything else.
type Planner = Callable[[Evidence], object]


def nothing_left(
    job: Manifest, analysis: Analysis, answers: Answers, planner: Planner
) -> Step[None] | None:
    """The unit's one check where nothing of its is on the share; None where
    something is, or may be. Needs the case folder's record of the unit,
    and, where its manifest has changed since it was filed, the filed
    case's evidence. `planner` plans that evidence again: `plan.plan`."""
    folders = [analysis.completed] if analysis.completed else []
    folders += analysis.raw
    if analysis.unreadable or any(folder.files for folder in folders):
        return None
    if job.state is State.RUNNING or (job.state is State.FAILED and folders):
        return None
    asked = CarriedOut(job.source, job.id)
    if asked not in answers:
        return Step(None, needs=frozenset({asked}))
    check = Checks()
    carried_out = answers[asked]
    if not carried_out:
        check(
            Rule.NOTHING_LEFT,
            True,
            f"{NothingLeft.GONE}: no file of the job's is on the share, and no "
            "case records carrying it out",
        )
        return Step(None, check.checks)
    last = max(carried_out, key=lambda case: (case.finished, case.hash))
    named, when = f"case reelbarrow-{last.hash}", _when(last)
    if last.result == "incomplete":
        check(Rule.NOTHING_LEFT, False, f"{named} was carried out incomplete, {when}")
        return Step(None, check.checks)
    filed = f"{NothingLeft.FILED}: {named} carried this manifest out, filed {when}"
    if last.manifest_sha256 == job.sha256:
        check(Rule.NOTHING_LEFT, True, filed)
        return Step(None, check.checks)
    asked_filed = FiledCase(job.source, job.id, last.hash)
    if asked_filed not in answers:
        return Step(None, needs=frozenset({asked_filed}))
    differs = _refiled(answers[asked_filed], job, planner)
    if differs is None:
        check(
            Rule.NOTHING_LEFT,
            True,
            f"{filed}; the manifest has changed since, and would have filed the same",
        )
    else:
        check(
            Rule.NOTHING_LEFT,
            False,
            f"{named} filed it {when}, and the manifest has changed since: "
            f"evidence the filing was wrong. Today's manifest {differs}",
        )
    return Step(None, check.checks)


def _when(case: CarriedOutCase) -> str:
    return case.finished.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")


def _refiled(filed: Evidence, today: Manifest, planner: Planner) -> str | None:
    """How planning the filed case's evidence with today's manifest differs
    from planning it with its own, both on today's code, in words; None
    where the two plans are the same. A plan of today's code is compared,
    never the plan the case recorded, so a release's new rule alone never
    sends a filed unit to review."""
    then = planner(filed)
    now = planner(Evidence(today, filed.analysis, filed.answers))
    if not isinstance(then, Plan) or not isinstance(now, Plan):
        # Today's code asks something the filed case never recorded, so
        # whether the change matters can't be known: a person looks.
        return "can't be planned from what the filed case recorded"
    if then.gate != now.gate:
        return f"would plan {now.gate}, not {then.gate}"
    checks = sorted(
        {
            check.rule.value
            for check in [*then.checks, *now.checks]
            if (check in then.checks) != (check in now.checks)
        }
    )
    if checks:
        return f"would change its {', '.join(checks)} checks"
    if _operations(then) != _operations(now):
        return "would change what is filed"
    return None


def _operations(made: Plan) -> list[dict]:
    """A plan's operations as compared: each as JSON, with `disc.json`'s
    record of the manifest's hash left out, which differs by the change
    being asked about and decides nothing."""
    return [_unhashed(op) for op in made.operations]


def _unhashed(op: Operation) -> dict:
    document = op.model_dump(mode="json")
    if (
        isinstance(op, Write)
        and op.sidecar is Sidecar.DISC_JSON
        and op.path.endswith(f"/{DISC_JSON}")
        and isinstance(op.content, dict)
    ):
        document["content"] = {
            **op.content,
            "from": {
                key: value
                for key, value in op.content.get("from", {}).items()
                if key != "manifest_sha256"
            },
        }
    return document
