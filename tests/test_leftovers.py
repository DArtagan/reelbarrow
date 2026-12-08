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

from reelbarrow.executor import Executor, Outcome, Result, Writer
from reelbarrow.fanart import Recorded as Fanart
from reelbarrow.library import ShareLibrary
from reelbarrow.manifest import State
from reelbarrow.model import DeleteFolder, Gate, Plan, Rule
from reelbarrow.plan import plan, render
from reelbarrow.sidecars import Sources
from reelbarrow.tmdb import TmdbError
from reelbarrow.tmdb.client import Recorded

EMPTY = "dvd-failed-rip-empty"
COMPLETED = (
    "import/automatic-ripping-machine/completed/movies/The-Hallelujah-Trail (1965)"
)


def planned(case: cases.Case, library: cases.Library | None = None) -> Plan:
    # No reply recorded: TMDB asked anything fails the plan.
    return plan(case.manifest, case.analysis, case.tmdb, library or cases.Library())


def test_every_case_in_the_docstring_has_a_fixture():
    named = re.findall(r"^- `([a-z0-9-]+)`:", __doc__, re.MULTILINE)
    for case in named:
        assert cases.load(case)


def test_a_failed_jobs_empty_folder_is_deleted_automatically():
    """Job 15, one of The Hallelujah Trail's three failed rips beside job
    18: its folder, empty, goes, and TMDB isn't asked."""
    case = cases.load(EMPTY)
    assert case.tmdb_replies == {}

    made = planned(case)

    assert made.gate is Gate.AUTOMATIC, render(made)
    assert made.operations == [
        DeleteFolder(path=COMPLETED, reason="the failed job's folder, empty")
    ]
    assert made.record is None
    assert [c.rule for c in made.checks] == [
        Rule.STATE,
        Rule.RECORDED_PATHS,
        Rule.LEFTOVERS,
    ]
    # The folder as it was, so one written into since isn't deleted.
    (state,) = made.basis.paths
    assert (state.path, state.present) == (COMPLETED, True)
    assert state.mtime == case.analysis.completed.mtime


def test_the_plan_reads_for_a_person():
    assert render(planned(cases.load(EMPTY))) == "\n".join(
        [
            "arm 15-178822337980: automatic",
            "  ok   state: the job failed, and left no file",
            "  ok   recorded paths: every path the manifest records is on the share",
            f"  ok   leftovers: empty: {COMPLETED}",
            f"  delete       {COMPLETED}",
            "               the failed job's folder, empty",
        ]
    )


def test_a_folder_under_an_empty_one_goes_first():
    case = cases.load(EMPTY)
    completed = case.analysis.completed
    extras = completed.model_copy(update={"path": f"{COMPLETED}/extras"})
    analysis = case.analysis.model_copy(
        update={"completed": completed.model_copy(update={"folders": [extras]})}
    )
    made = plan(case.manifest, analysis, case.tmdb, cases.Library())
    assert [op.path for op in made.operations] == [f"{COMPLETED}/extras", COMPLETED]
    assert made.gate is Gate.AUTOMATIC


def test_a_failed_job_whose_raw_mkv_survived_is_not_a_leftover():
    """Job 31, Field of Dreams: MakeMKV wrote its 6,336 s MKV before the job
    failed. It plans as a job with files does, for review on its state."""
    made = planned(cases.load("dvd-failed-rip-raw-kept"))
    assert made.gate is Gate.REVIEW
    assert not any(isinstance(op, DeleteFolder) for op in made.operations)
    assert Rule.LEFTOVERS not in [c.rule for c in made.checks]
    (state,) = [c for c in made.checks if c.rule is Rule.STATE]
    assert (state.passed, state.detail) == (False, "the job failed")


def test_a_failed_jobs_folder_a_later_job_filled_is_left_alone():
    """Job 38's folder holds job 50's six episodes, written after job 38
    failed. A file in it means the job isn't a leftover."""
    made = planned(cases.load("failed-rip-folder-reused"))
    assert made.gate is Gate.REVIEW
    assert not any(isinstance(op, DeleteFolder) for op in made.operations)


def test_a_job_that_failed_before_naming_a_folder_deletes_nothing():
    made = planned(cases.load("failed-before-any-folder"))
    assert made.gate is Gate.AUTOMATIC
    assert made.operations == []
    (leftovers,) = [c for c in made.checks if c.rule is Rule.LEFTOVERS]
    assert leftovers.detail == "no folder of the job's is on the share"


def test_a_recorded_folder_gone_from_the_share_is_reviewed():
    case = cases.load(EMPTY)
    analysis = case.analysis.model_copy(
        update={"completed": None, "missing": [COMPLETED]}
    )
    made = plan(case.manifest, analysis, case.tmdb, cases.Library())
    assert made.gate is Gate.REVIEW
    assert made.operations == []


@pytest.mark.parametrize("state", [State.SUCCEEDED, State.RUNNING])
def test_only_a_failed_job_is_a_leftover(state):
    """A job that succeeded and left nothing put its output where no
    manifest says; one running may yet fill its folders."""
    case = cases.load(EMPTY)
    manifest = case.manifest.model_copy(update={"state": state})
    with pytest.raises(TmdbError, match="no recorded reply"):
        plan(manifest, case.analysis, Recorded({}), cases.Library())


# Carried out, on a tree laid out as the share is.

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


class NoImages:
    """Nothing is rendered for a plan that only deletes."""

    def fetch(self, url: str) -> bytes:
        raise AssertionError(f"fetched {url}")


@pytest.fixture
def root(tmp_path, guarded) -> Path:
    root = tmp_path / "video"
    cases.load(EMPTY).build(root)
    guarded(root)
    return root


def carry_out(root: Path, *, dry_run: bool):
    case = cases.load(EMPTY)
    made = plan(case.manifest, case.analysis, case.tmdb, ShareLibrary(root, "movies"))
    executor = Executor(
        writer=Writer(root, dry_run=dry_run),
        libraries=["movies"],
        plex=None,
        clock=lambda: NOW,
    )
    sources = Sources(tmdb=Recorded({}), fanart=Fanart({}), images=NoImages())
    return executor.carry_out(made, case.manifest, case.analysis, sources)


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
