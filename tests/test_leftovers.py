"""Nothing to file: a failed job that left no file, whose folders are
leftovers (the fixtures table's empty rows, in the design).

Cases are loaded by `cases.load`; each is named for what it holds:

- `dvd-failed-rip-empty`: a DVD whose rip failed, its completed folder
  empty and no raw folder written while it ran
- `dvd-failed-rip-raw-kept`: a DVD whose rip failed after MakeMKV wrote its
  raw MKV, so a file survives and the job is not a leftover
- `failed-rip-folder-reused`: a failed job whose completed folder a later
  job of the same name filled, holding that job's transcodes
- `failed-before-any-folder`: a job that failed before it named a folder
"""

import re
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow.analyse import Subfolder
from reelbarrow.case import Outcome, Result
from reelbarrow.executor import Executor, Writer, film_folder
from reelbarrow.library import ShareLibrary
from reelbarrow.manifest import State
from reelbarrow.model import DeleteFolder, Gate, Rule
from reelbarrow.needs import TmdbFind
from reelbarrow.plan import Needed, plan, render

EMPTY = "dvd-failed-rip-empty"
COMPLETED = (
    "import/automatic-ripping-machine/completed/movies/The-Hallelujah-Trail (1965)"
)


def test_every_case_in_the_docstring_has_a_fixture():
    named = re.findall(r"^- `([a-z0-9-]+)`:", __doc__, re.MULTILINE)
    for case in named:
        assert cases.load(case)


def test_a_failed_jobs_empty_folder_is_deleted_automatically():
    """A failed rip whose folder is empty: the folder goes, and TMDB isn't
    asked."""
    case = cases.load(EMPTY)
    assert case.answers == []

    made = cases.plan(case)

    assert made.gate is Gate.AUTOMATIC, render(made)
    assert made.operations == [
        DeleteFolder(path=COMPLETED, reason="the failed job's folder, empty")
    ]
    assert film_folder(made, ["movies"]) is None
    assert [c.rule for c in made.checks] == [
        Rule.STATE,
        Rule.RECORDED_PATHS,
        Rule.LEFTOVERS,
    ]
    # The folder as it was, which the executor compares before deleting it,
    # so one written into since isn't deleted.
    assert case.analysis.listing == {COMPLETED: (None, case.analysis.completed.mtime)}


def test_the_plan_reads_for_a_person():
    assert render(cases.plan(cases.load(EMPTY))) == "\n".join(
        [
            "arm 15-178822337980: automatic",
            "  ok   state           the job failed, and left no file",
            "  ok   recorded paths  every path the manifest records is on the share",
            f"  ok   leftovers       empty: {COMPLETED}",
            f"  delete       {COMPLETED}",
            "               the failed job's folder, empty",
        ]
    )


def test_a_folder_under_an_empty_one_goes_first():
    case = cases.load(EMPTY)
    completed = case.analysis.completed
    extras = Subfolder(path=f"{COMPLETED}/extras", mtime=completed.mtime)
    analysis = case.analysis.model_copy(
        update={"completed": completed.model_copy(update={"folders": [extras]})}
    )
    made = cases.plan(cases.with_(case, analysis=analysis))
    assert [op.path for op in made.operations] == [f"{COMPLETED}/extras", COMPLETED]
    assert made.gate is Gate.AUTOMATIC


def test_a_failed_job_whose_raw_mkv_survived_is_not_a_leftover():
    """MakeMKV wrote the raw MKV before the job failed. It plans as a job
    with files does, for review on its state."""
    made = cases.plan(cases.load("dvd-failed-rip-raw-kept"))
    assert made.gate is Gate.REVIEW
    assert not any(isinstance(op, DeleteFolder) for op in made.operations)
    assert Rule.LEFTOVERS not in [c.rule for c in made.checks]
    (state,) = [c for c in made.checks if c.rule is Rule.STATE]
    assert (state.passed, state.detail) == (False, "the job failed")


def test_a_failed_jobs_folder_a_later_job_filled_is_left_alone():
    """The failed job's folder holds a later job's transcodes, written
    after it failed. A file in it means the job isn't a leftover."""
    made = cases.plan(cases.load("failed-rip-folder-reused"))
    assert made.gate is Gate.REVIEW
    assert not any(isinstance(op, DeleteFolder) for op in made.operations)


def test_a_job_that_failed_before_naming_a_folder_has_nothing_left():
    """No folder to delete, and nothing of the job's on the share: nothing
    left, gone, since no case records carrying it out."""
    made = cases.made(cases.load("failed-before-any-folder"))
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.plan.operations == []
    assert made.plan.nothing_left
    assert made.left == "gone"
    (left,) = made.plan.checks
    assert left.rule is Rule.NOTHING_LEFT
    assert left.detail == (
        "gone: no file of the job's is on the share, and no case records "
        "carrying it out"
    )


def test_a_recorded_folder_gone_from_the_share_leaves_nothing():
    """The folder the failed job named was deleted, by a filing of its
    leftovers or by hand: nothing of the job's is left, and nothing to do."""
    case = cases.load(EMPTY)
    analysis = case.analysis.model_copy(
        update={"completed": None, "missing": [COMPLETED]}
    )
    made = cases.made(cases.with_(case, analysis=analysis))
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.plan.operations == []
    assert made.left == "gone"


def test_a_failed_jobs_folder_never_made_leaves_the_rest_its_leftovers():
    """Job 119's shape: ARM recorded a raw folder whose `mkdir` failed on
    its name, so it never was, and made the completed folder, empty. The
    folder not there has nothing to delete, and the one there is deleted."""
    case = cases.load(EMPTY)
    never = "import/automatic-ripping-machine/raw/The-Hallelujah-Trail "
    analysis = case.analysis.model_copy(update={"missing": [never]})
    made = cases.made(cases.with_(case, analysis=analysis))
    assert made.plan.gate is Gate.AUTOMATIC
    assert made.plan.operations == [
        DeleteFolder(path=COMPLETED, reason="the failed job's folder, empty")
    ]
    (recorded,) = [c for c in made.plan.checks if c.rule is Rule.RECORDED_PATHS]
    assert recorded.passed
    assert recorded.detail == (
        f"the failed job's folders not on the share have nothing to delete: {never}"
    )


def test_a_failed_jobs_folder_the_share_wont_tell_of_is_reviewed():
    """One the share won't say the state of may hold files: the plan waits
    on it, and nothing of the job's is deleted until it is settled."""
    case = cases.load(EMPTY)
    unknown = "import/automatic-ripping-machine/raw/The-Hallelujah-Trail "
    analysis = case.analysis.model_copy(update={"unreadable": [unknown]})
    made = cases.made(cases.with_(case, analysis=analysis))
    assert made.plan.gate is Gate.REVIEW
    assert [c.rule for c in made.plan.checks if not c.passed] == [Rule.RECORDED_PATHS]


def test_a_succeeded_jobs_empty_folders_are_kept_and_nothing_is_left():
    """As job 5's are, *The Rescuers*', its completed folder holding only an
    empty `extras/`. Only a failed job's folders are leftovers to delete:
    deleting a succeeded job's is a rule nothing has asked for yet. Nothing
    of it is on the share, so it has nothing left."""
    case = cases.load(EMPTY)
    manifest = case.manifest.model_copy(update={"state": State.SUCCEEDED})
    made = cases.made(cases.with_(case, manifest=manifest))
    assert made.plan.operations == []
    assert made.left == "gone"


def test_a_running_jobs_empty_folders_are_planned_as_any_job():
    """It may yet fill them, so it is neither a leftover nor nothing left."""
    case = cases.load(EMPTY)
    manifest = case.manifest.model_copy(update={"state": State.RUNNING})
    needed = plan(cases.with_(case, manifest=manifest).evidence)
    assert needed == Needed(frozenset({TmdbFind("tt0059250")}))


def test_a_job_still_running_never_has_nothing_left():
    """Its folders may yet be made: it is planned as any job is."""
    case = cases.load("failed-before-any-folder")
    manifest = case.manifest.model_copy(update={"state": State.RUNNING})
    made = cases.plan(cases.with_(case, manifest=manifest))
    assert not made.nothing_left


# Carried out, on a tree laid out as the share is.

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


class NoImages:
    """Nothing is rendered for a plan that only deletes."""

    def fetch(self, url: str) -> bytes:
        raise AssertionError(f"fetched {url}")


@pytest.fixture
def root(tmp_path, guarded) -> Path:
    root = tmp_path / "video"
    cases.build(cases.load(EMPTY), root)
    guarded(root)
    return root


def carry_out(root: Path, *, dry_run: bool):
    case = cases.load(EMPTY)
    executor = Executor(
        answerer=cases.checked(case, root),
        writer=Writer(root, dry_run=dry_run),
        libraries=["movies"],
        plex=None,
        clock=lambda: NOW,
    )
    return executor.carry_out(
        cases.made(case, ShareLibrary(root, "movies")),
        cases.sidecars(case, NoImages()),
    )


def test_the_empty_folder_is_deleted_and_the_report_is_the_account(root):
    report = carry_out(root, dry_run=False)
    assert report.result is Result.FILED
    assert [(s.step, s.outcome) for s in report.steps] == [
        ("basis", Outcome.DONE),
        ("delete_folder", Outcome.DONE),
    ]
    assert not (root / COMPLETED).exists()
    # Its parent, ARM's, stays.
    assert (root / COMPLETED).parent.is_dir()


def test_in_dry_run_the_deletion_is_refused(root):
    report = carry_out(root, dry_run=True)
    assert report.result is Result.DRY_RUN
    assert report.steps[-1].outcome is Outcome.REFUSED
    assert (root / COMPLETED).is_dir()


def test_a_file_put_in_it_since_planning_stops_it(root):
    (root / COMPLETED / "title_1.mkv").write_bytes(b"")
    report = carry_out(root, dry_run=False)
    assert report.result is Result.BASIS_CHANGED
    assert (root / COMPLETED / "title_1.mkv").exists()
