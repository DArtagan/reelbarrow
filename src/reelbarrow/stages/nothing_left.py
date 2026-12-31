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

A file a later job wrote isn't the unit's either. A filed unit whose
folders now hold only files written since its filing, by a re-rip that
took the same folder name, is still nothing left, filed
(`_since_filed`). Nor is an empty folder a later job made, which a rip still
running may be about to fill (`_made_since`).

Three jobs with no file on the share aren't one:

- a failed job whose folders are there and empty, as it left them: its
  folders are leftovers to delete (`join.nothing_to_file`);
- a job whose recorded path the share won't say the state of, which may
  hold files;
- a job still running, whose folders may yet fill. The command line never
  plans one, and this doesn't either.
"""

from collections.abc import Sequence
from datetime import UTC

from reelbarrow.analyse import File, Folder, Measured
from reelbarrow.manifest import Manifest, State
from reelbarrow.model import NothingLeft, Rule, Step
from reelbarrow.needs import Answers, CarriedOut, Filing
from reelbarrow.stages import Checks, folders_of, since_finished


def nothing_left(
    job: Manifest, analysis: Measured, answers: Answers
) -> Step[None] | None:
    """The unit's one check where nothing of its is on the share; None where
    something is, or may be. Needs the unit's filings, from the case
    folder."""
    if analysis.unreadable or job.state is State.RUNNING:
        return None
    folders = [analysis.completed] if analysis.completed else []
    folders += analysis.raw
    files = [file for folder in folders for file in folder.files]
    if files:
        return _since_filed(job, files, answers)
    if job.state is State.FAILED and folders:
        return _made_since(job, folders, answers)
    asked = CarriedOut.of(job.unit)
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
    last = _latest(filings)
    if last.result == "incomplete":
        check(
            Rule.NOTHING_LEFT,
            False,
            f"{_named(last)} was carried out incomplete, {_when(last)}",
        )
        return Step(None, check.checks)
    check(Rule.NOTHING_LEFT, True, _filed(job, last))
    return Step(None, check.checks)


def _since_filed(
    job: Manifest, files: Sequence[File], answers: Answers
) -> Step[None] | None:
    """Files in the unit's folders, every one written since the unit was
    filed: a later job's, not this one's, so nothing of this job's is left.

    ARM names a completed folder by its title, and adds the job's stage only
    where the name is taken. Filing empties the job's folders and deletes
    them, so a re-rip of the same disc takes the same name, and the filed
    job's manifest, which records that path, finds the re-rip's files
    there. A folder's name is no evidence of whose its files are
    (`AGENTS.md`); when each was written is. Filing moved every file of the
    job's before it finished, so a file written after is another job's.

    The case folder is asked only where every file was written after the
    job finished, which a job's own files never are, unless replaced by
    hand, as job 78's transcode was re-encoded, or where its manifest records
    no finish. A unit with no filing on
    record, or a file older than its filing, is planned as any job is: a
    file restored with its original time counts as the job's."""
    finished = job.finish_time
    if finished is not None and any(file.mtime <= finished for file in files):
        return None
    asked = CarriedOut.of(job.unit)
    if asked not in answers:
        return Step(None, needs=frozenset({asked}))
    filings = answers[asked]
    if not filings:
        return None
    last = _latest(filings)
    if last.result != "filed" or any(file.mtime <= last.finished for file in files):
        return None
    check = Checks()
    check(
        Rule.NOTHING_LEFT,
        True,
        f"{_filed(job, last)}; its folders now hold only files written since, "
        f"a later job's: {len(files)} file{'' if len(files) == 1 else 's'}",
    )
    return Step(None, check.checks)


def _made_since(
    job: Manifest, folders: Sequence[Folder], answers: Answers
) -> Step[None] | None:
    """A failed job's folders, all empty, one made or changed since the job was
    done with them: a later job's, which took the name once a filing or a person
    had deleted the folder. ARM makes a job's folder before it fills it, so the
    rip may be running, and deleting its folder would fail it. None where they
    are the job's own, to delete.

    A folder changed after the job finished isn't as the job left it. Nor, for a
    job whose manifest records no finish, is one changed after its filing. A
    filing that stopped part way changes the folders it emptied, so after one
    they are the job's still."""
    made = [node for folder in folders for node in folders_of(folder)]
    since = since_finished(job, made)
    if not since and job.finish_time is not None:
        return None
    asked = CarriedOut.of(job.unit)
    if asked not in answers:
        return Step(None, needs=frozenset({asked}))
    filings = answers[asked]
    last = _latest(filings) if filings else None
    if last is not None:
        if last.result != "filed" or not any(n.mtime > last.finished for n in made):
            return None
        found = _filed(job, last)
    elif since:
        found = f"{NothingLeft.GONE}: no case records carrying it out"
    else:
        return None
    check = Checks()
    check(
        Rule.NOTHING_LEFT,
        True,
        f"{found}; its folders are empty, and changed since, so a later job's: "
        + ", ".join(folder.path for folder in folders),
    )
    return Step(None, check.checks)


def _latest(filings: list[Filing]) -> Filing:
    return max(filings, key=lambda filing: (filing.finished, filing.hash))


def _named(filing: Filing) -> str:
    return f"case reelbarrow-{filing.hash}"


def _filed(job: Manifest, filing: Filing) -> str:
    """The check's detail for a unit filed by `filing`."""
    changed = (
        ""
        if filing.manifest_sha256 == job.sha256
        else "; the manifest has changed since"
    )
    return (
        f"{NothingLeft.FILED}: {_named(filing)} carried this manifest out, "
        f"filed {_when(filing)}{changed}"
    )


def _when(filing: Filing) -> str:
    return filing.finished.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
