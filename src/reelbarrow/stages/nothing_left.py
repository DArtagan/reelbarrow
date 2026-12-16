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

What decides how it reads is the unit's filings, the cases of its that
were carried out, as the case folder holds them (`CarriedOut`):

- none: **gone**, with no record of where;
- the latest filed: **filed**;
- the latest carried out incomplete: review, naming it.

A filing is of the unit, `(source, id)`, not of one version of its
manifest: a disc ripped and filed stays filed, however its manifest is
rewritten since. So a manifest changed since the latest filing is still
filed, and the check says it changed. Whether today's manifest would have
filed otherwise is library-conformance's to ask of the filed film, beside
the case in its folder, not every run's.

Three jobs with no file on the share aren't one:

- a failed job whose folders are there and empty: its folders are
  leftovers to delete (`join.nothing_to_file`);
- a job whose recorded path the share won't say the state of, which may
  hold files;
- a job still running, whose folders may yet fill. The command line never
  plans one, and this doesn't either.
"""

from datetime import UTC

from reelbarrow.analyse import Analysis
from reelbarrow.manifest import Manifest, State
from reelbarrow.model import NothingLeft, Rule, Step
from reelbarrow.needs import Answers, CarriedOut, Filing
from reelbarrow.stages import Checks


def nothing_left(
    job: Manifest, analysis: Analysis, answers: Answers
) -> Step[None] | None:
    """The unit's one check where nothing of its is on the share; None where
    something is, or may be. Needs the unit's filings, from the case
    folder."""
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
    filings = answers[asked]
    if not filings:
        check(
            Rule.NOTHING_LEFT,
            True,
            f"{NothingLeft.GONE}: no file of the job's is on the share, and no "
            "case records carrying it out",
        )
        return Step(None, check.checks)
    last = max(filings, key=lambda filing: (filing.finished, filing.hash))
    named, when = f"case reelbarrow-{last.hash}", _when(last)
    if last.result == "incomplete":
        check(Rule.NOTHING_LEFT, False, f"{named} was carried out incomplete, {when}")
        return Step(None, check.checks)
    changed = (
        "" if last.manifest_sha256 == job.sha256 else "; the manifest has changed since"
    )
    check(
        Rule.NOTHING_LEFT,
        True,
        f"{NothingLeft.FILED}: {named} carried this manifest out, filed {when}"
        + changed,
    )
    return Step(None, check.checks)


def _when(filing: Filing) -> str:
    return filing.finished.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
