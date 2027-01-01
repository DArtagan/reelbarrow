"""Nothing left: a manifest none of whose files is on the share plans
nothing to do, and its one check says why (`stages.nothing_left`).

Each test takes job 34's case, `dvd-film-raw-unrecorded`, as filed: its
files gone from `import/`, and, where it says so, a case in the case folder
recording the filing.
"""

from datetime import UTC, datetime

import cases
import pytest

from reelbarrow import replay
from reelbarrow.case import Case, Result, SidecarReplies
from reelbarrow.case_folder import CaseFolder, Unreadable
from reelbarrow.manifest import State
from reelbarrow.model import Gate, Rule
from reelbarrow.needs import CarriedOut

FILM = "dvd-film-raw-unrecorded"
FINISHED = datetime(2026, 12, 16, 10, 4, tzinfo=UTC)


def emptied(case: Case) -> Case:
    """`case` as a run plans it once its files have gone: no folder of the
    job's on the share, the one the manifest records missing."""
    recorded = case.manifest.completed
    assert recorded is not None
    analysis = case.measured.model_copy(
        update={"completed": None, "raw": [], "missing": [recorded.folder.path]}
    )
    return cases.with_(case, analysis=analysis)


def carried_out(case: Case, result: Result = Result.FILED) -> Case:
    """`case`'s plan as carried out, its outcome recorded."""
    return cases.made(case).model_copy(
        update={
            "result": result,
            "started": FINISHED,
            "finished": FINISHED,
            "steps": [],
            "sidecar_replies": SidecarReplies(),
        }
    )


@pytest.fixture
def folder(tmp_path) -> CaseFolder:
    return CaseFolder(tmp_path / "cases")


def kept(folder: CaseFolder, case: Case) -> Case:
    """`case` kept in the case folder as filing keeps it, and read back."""
    folder.keep(Case.read(case.to_bytes()))
    return Case.read(folder.path(case).read_bytes())


def check(made: Case):
    (left,) = [c for c in made.plan.checks if c.rule is Rule.NOTHING_LEFT]
    return left


def test_a_filed_unit_plans_nothing_left_filed(folder):
    filed = kept(folder, carried_out(cases.load(FILM)))
    made = cases.made(emptied(cases.load(FILM)), case_folder=folder)
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.plan.operations == []
    assert made.plan.checks == [check(made)]
    assert made.left == "filed"
    assert check(made).detail == (
        f"filed: case reelbarrow-{filed.hash} carried this manifest out, "
        "filed 2026-12-16 10:04 UTC"
    )
    # What the case folder answered is the case's evidence, by the need,
    # recorded inline, so the case replays from its own file alone.
    (answered,) = made.evidence.answers
    assert answered.need == CarriedOut("arm", "34-178993082181")
    assert answered.given == [
        {
            "hash": filed.hash,
            "result": "filed",
            "finished": "2026-12-16T10:04:00Z",
            "manifest_sha256": filed.manifest.sha256,
        }
    ]


def test_with_no_case_folder_a_filed_unit_plans_gone():
    """Without the case folder there is no record of the filing, and no
    fallback to the library's copy: gone, which is still nothing left."""
    made = cases.made(emptied(cases.load(FILM)))
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.left == "gone"
    assert check(made).detail == (
        "gone: no file of the job's is on the share, and no case records "
        "carrying it out"
    )


def test_a_filing_carried_out_incomplete_is_reviewed(folder):
    filed = kept(folder, carried_out(cases.load(FILM), Result.INCOMPLETE))
    made = cases.made(emptied(cases.load(FILM)), case_folder=folder)
    assert made.plan.gate is Gate.REVIEW
    assert not made.plan.nothing_left
    assert made.left is None
    assert check(made).detail == (
        f"case reelbarrow-{filed.hash} was carried out incomplete, 2026-12-16 10:04 UTC"
    )


def test_a_plan_never_carried_out_isnt_a_filing(folder):
    """The case folder keeps every plan made; only one carried out records
    where the files went."""
    folder.keep(cases.made(cases.load(FILM)))
    made = cases.made(emptied(cases.load(FILM)), case_folder=folder)
    assert made.left == "gone"


def test_the_latest_filing_decides(folder):
    """An incomplete filing, then a later run's, planned from what the
    first left, that finished it: filed, by the second."""
    kept(folder, carried_out(cases.load(FILM), Result.INCOMPLETE))
    manifest = cases.load(FILM).manifest
    later = cases.with_(
        cases.load(FILM), manifest=manifest.model_copy(update={"errors": "rerun"})
    )
    second = kept(
        folder,
        carried_out(later).model_copy(update={"finished": FINISHED.replace(hour=11)}),
    )
    made = cases.made(emptied(later), case_folder=folder)
    assert made.left == "filed"
    assert f"reelbarrow-{second.hash}" in check(made).detail


@pytest.mark.parametrize(
    "change",
    [
        pytest.param({"errors": "a later note"}, id="a field the filing ignores"),
        pytest.param({"state": State.FAILED}, id="its state"),
        pytest.param("label", id="the disc's label, which named its raw folder"),
    ],
)
def test_a_manifest_changed_since_its_unit_was_filed_is_still_filed(folder, change):
    """A filing is of the unit, not of one version of its manifest: however
    the manifest is rewritten since, the unit is filed. The check says the
    manifest changed, and nothing goes to review; whether today's manifest
    would have filed otherwise is library-conformance's to ask."""
    filed = kept(folder, carried_out(cases.load(FILM)))
    manifest = cases.load(FILM).manifest
    if change == "label":
        assert manifest.disc is not None
        label = manifest.disc.model_copy(update={"label": "ANOTHER_LABEL"})
        change = {"disc": label}
    today = manifest.model_copy(update=change)
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.left == "filed"
    assert check(made).detail == (
        f"filed: case reelbarrow-{filed.hash} carried this manifest out, "
        "filed 2026-12-16 10:04 UTC; the manifest has changed since"
    )
    # Asked of the case folder and nothing more: the filing's evidence
    # isn't read.
    assert [answer.need for answer in made.evidence.answers] == [
        CarriedOut("arm", "34-178993082181")
    ]


def test_some_files_left_is_planned_as_any_job(folder):
    """Nothing left is all or nothing: a unit with any file still on the
    share is planned in full, and asks the case folder nothing."""
    kept(folder, carried_out(cases.load(FILM)))
    made = cases.made(cases.load(FILM), case_folder=folder)
    assert Rule.NOTHING_LEFT not in [c.rule for c in made.plan.checks]
    assert not any(
        isinstance(answer.need, CarriedOut) for answer in made.evidence.answers
    )


REFILLED = datetime(2026, 12, 17, 4, 34, tzinfo=UTC)


def refilled(case: Case, *times: datetime) -> Case:
    """`case` with its completed folder there again, and nothing else of
    its: a later job's re-rip took the folder's name, as job 126 took job
    29's, its files written at `times`."""
    emptied_case = emptied(case)
    completed = case.measured.completed
    assert completed is not None
    (template,) = completed.files
    files = [
        template.model_copy(
            update={"path": f"{completed.path}/title_{n}.mkv", "mtime": when}
        )
        for n, when in enumerate(times, 1)
    ]
    analysis = emptied_case.measured.model_copy(
        update={
            "completed": completed.model_copy(
                update={"files": files, "mtime": times[0]}
            ),
            "missing": [],
        }
    )
    return cases.with_(case, analysis=analysis)


def test_a_later_jobs_files_in_a_filed_units_folder_leave_it_filed(folder):
    """A re-rip of the same disc, after the filing emptied and deleted the
    folder, takes its name. Every file there was written since the filing,
    so none is the filed job's: still nothing left, filed."""
    filed = kept(folder, carried_out(cases.load(FILM)))
    made = cases.made(
        refilled(cases.load(FILM), REFILLED, REFILLED.replace(minute=46)),
        case_folder=folder,
    )
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.plan.operations == []
    assert made.left == "filed"
    assert check(made).detail == (
        f"filed: case reelbarrow-{filed.hash} carried this manifest out, "
        "filed 2026-12-16 10:04 UTC; its folders now hold only files written "
        "since, a later job's: 2 files"
    )


def test_a_file_older_than_the_filing_is_the_jobs_and_is_planned_as_any_job(
    folder,
):
    """One file written before the filing finished, among later ones: it
    may be the job's, restored with its own time, so the unit is planned in
    full."""
    kept(folder, carried_out(cases.load(FILM)))
    before = FINISHED.replace(hour=9)
    made = cases.made(refilled(cases.load(FILM), REFILLED, before), case_folder=folder)
    assert not made.plan.nothing_left


def test_later_files_in_a_unit_never_filed_are_planned_as_any_job(folder):
    """No filing on record says where the job's files went, so files in
    its folder, however late, are planned as the job's."""
    made = cases.made(refilled(cases.load(FILM), REFILLED), case_folder=folder)
    assert not made.plan.nothing_left
    assert Rule.NOTHING_LEFT not in [c.rule for c in made.plan.checks]


def test_a_jobs_own_files_never_ask_the_case_folder(folder):
    """Files written while it ran are the job's: the case folder isn't
    asked, as for any job with files left."""
    kept(folder, carried_out(cases.load(FILM)))
    made = cases.made(cases.load(FILM), case_folder=folder)
    assert not any(isinstance(a.need, CarriedOut) for a in made.evidence.answers)


def test_files_since_the_filing_of_a_job_with_no_finish_leave_it_filed(folder):
    """*The Rescuers*' first rips record no finish, so their filing alone says
    what was written since."""
    case = cases.load(FILM)
    endless = cases.with_(
        case, manifest=case.manifest.model_copy(update={"finish_time": None})
    )
    kept(folder, carried_out(endless))
    assert cases.made(refilled(endless, REFILLED), case_folder=folder).left == "filed"
    # Before it is filed, its own files are planned as any job's.
    assert not cases.made(endless).plan.nothing_left


FAILED = "dvd-failed-rip-empty"


def made_again(when: datetime, **changed) -> Case:
    """A failed job's case, its one empty folder last changed at `when`."""
    case = cases.load(FAILED)
    completed = case.analysis.completed
    assert completed is not None
    analysis = case.analysis.model_copy(
        update={"completed": completed.model_copy(update={"mtime": when})}
    )
    manifest = case.manifest.model_copy(update=changed)
    return cases.with_(case, manifest=manifest, analysis=analysis)


def test_an_empty_folder_a_later_job_made_isnt_the_failed_jobs_to_delete(folder):
    """The failed job's own was deleted, and a rip of the same title, perhaps
    still running, has made one of its name and put nothing in it yet."""
    filed = kept(folder, carried_out(cases.load(FAILED)))
    made = cases.made(made_again(REFILLED), case_folder=folder)
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.plan.operations == []
    assert made.left == "filed"
    assert f"reelbarrow-{filed.hash}" in check(made).detail
    assert "empty, and changed since, so a later job's" in check(made).detail


def test_nor_is_one_changed_since_a_failed_job_no_case_records_deleting():
    made = cases.made(made_again(REFILLED))
    assert made.plan.operations == []
    assert made.left == "gone"


def test_a_failed_jobs_folder_a_filing_stopped_in_is_still_its_own(folder):
    """Deleting its files changed the folder, after the job had finished."""
    kept(folder, carried_out(cases.load(FAILED), Result.INCOMPLETE))
    made = cases.made(made_again(FINISHED), case_folder=folder)
    assert not made.plan.nothing_left
    assert len(made.plan.operations) == 1


def test_a_failed_job_with_no_finish_has_its_filing_say_whose_the_folder_is(folder):
    before = made_again(FINISHED.replace(hour=9), finish_time=None)
    assert len(cases.made(before, case_folder=folder).plan.operations) == 1
    kept(folder, carried_out(before))
    assert len(cases.made(before, case_folder=folder).plan.operations) == 1
    after = made_again(REFILLED, finish_time=None)
    assert cases.made(after, case_folder=folder).left == "filed"


def test_a_path_the_share_wont_tell_of_is_never_nothing_left():
    """It may hold files: planned as any job, for review on it."""
    case = emptied(cases.load(FILM))
    analysis = case.measured.model_copy(update={"unreadable": ["somewhere"]})
    made = cases.made(cases.with_(case, analysis=analysis))
    assert not made.plan.nothing_left


def test_a_case_folder_file_not_named_for_its_contents_stops_the_plan(folder):
    filed = carried_out(cases.load(FILM))
    unit = folder.unit_folder(filed.unit).path
    unit.mkdir(parents=True)
    (unit / "reelbarrow-aaaaaaaaaaaa.json").write_bytes(filed.to_bytes())
    with pytest.raises(Unreadable, match="holds the case"):
        cases.made(emptied(cases.load(FILM)), case_folder=folder)


# Replayed.


def test_a_filed_units_case_replays_from_its_own_file_alone(folder, tmp_path):
    """Every answer it was given is in it: copied anywhere on its own, away
    from the filing's case, it replays the same."""
    kept(folder, carried_out(cases.load(FILM)))
    today = cases.load(FILM).manifest.model_copy(update={"errors": "a later note"})
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    alone = tmp_path / "alone" / folder.path(made).name
    alone.parent.mkdir()
    alone.write_bytes(made.to_bytes())
    entry = replay.replay_one(alone)
    assert entry["verdict"] == "same", entry["error"]


SCHEMA_1 = cases.FIXTURES / "case-schema-1" / "dvd-film-raw-unrecorded-filed.json"


def test_a_filing_recorded_at_schema_1_leaves_its_unit_filed(folder):
    """Job 34 was filed before the case folder kept filings, and its case,
    written at schema 1, is in the library alone. Copied into the case
    folder under its own name, it is read through its upgrade, and the
    unit, its folder taken since by job 133's re-rip, plans nothing left,
    filed."""
    unit = folder.root / "arm-34-178993082181"
    unit.mkdir(parents=True)
    (unit / "reelbarrow-aiunsasalzap.json").write_bytes(SCHEMA_1.read_bytes())
    made = cases.made(
        refilled(cases.load(FILM), REFILLED, REFILLED.replace(minute=46)),
        case_folder=folder,
    )
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.plan.operations == []
    assert made.left == "filed"
    assert check(made).detail == (
        "filed: case reelbarrow-aiunsasalzap carried this manifest out, "
        "filed 2026-12-01 01:57 UTC; its folders now hold only files written "
        "since, a later job's: 2 files"
    )
