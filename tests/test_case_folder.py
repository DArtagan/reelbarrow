"""The case folder, `REELBARROW_CASE_DIR` (`reelbarrow.case_folder`): a case for
every plan made, rewritten once when carried out, and a shared name never
silent."""

import json
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow.atomic import TEMP_PREFIX
from reelbarrow.case import Case, Outcome, Result, case_name
from reelbarrow.case_folder import CaseFolder, SharedName, UnitFolder
from reelbarrow.executor import Executor, Writer
from reelbarrow.library import ShareLibrary
from reelbarrow.model import Gate, Unit
from reelbarrow.needs import TmdbFind

EMPTY = "dvd-failed-rip-empty"
COMPLETED = (
    "import/automatic-ripping-machine/completed/movies/The-Hallelujah-Trail (1965)"
)
NOW = datetime(2026, 12, 14, 3, 12, 10, tzinfo=UTC)


class NoImages:
    def fetch(self, url: str) -> bytes:
        raise AssertionError(f"fetched {url}")


@pytest.fixture
def root(tmp_path, guarded) -> Path:
    root = tmp_path / "video"
    cases.build(cases.load(EMPTY), root)
    guarded(root)
    return root


@pytest.fixture
def folder(tmp_path) -> CaseFolder:
    return CaseFolder(tmp_path / "cases")


def planned(root: Path) -> Case:
    return cases.made(cases.load(EMPTY), ShareLibrary(root, "movies"))


def carry_out(root: Path, given: Case, *, dry_run: bool):
    executor = Executor(
        answerer=cases.checked(cases.load(EMPTY), root),
        writer=Writer(root, dry_run=dry_run),
        libraries=["movies"],
        plex=None,
        clock=lambda: NOW,
    )
    return executor.carry_out(given, cases.sidecars(cases.load(EMPTY), NoImages()))


def test_a_plan_made_is_kept_under_its_unit_and_its_hash(root, folder):
    given = planned(root)
    assert folder.keep(given)
    kept = folder.root / f"arm-{given.id}" / case_name(given.hash)
    assert folder.path(given) == kept
    assert kept.read_bytes() == given.to_bytes()
    assert Case.read(kept.read_bytes()).result is None


def test_the_same_evidence_planned_again_alike_writes_nothing(root, folder):
    first = planned(root)
    folder.keep(first)
    kept = folder.path(first)
    before = kept.stat().st_mtime_ns, kept.read_bytes()
    # Planned later, by another version, to the same plan: neither changes
    # what it decided.
    again = first.model_copy(update={"planned": NOW, "version": "99.0.0"})
    assert not folder.keep(again)
    assert (kept.stat().st_mtime_ns, kept.read_bytes()) == before


def test_the_same_evidence_planned_otherwise_by_new_code_is_written_again(root, folder):
    """A release that plans the same evidence otherwise, a review it now
    files: the case's file holds the new plan, and who made it, under the
    same name, so the case folder shows what today's code decides."""
    first = planned(root)
    held = first.model_copy(
        update={"plan": first.plan.model_copy(update={"gate": Gate.REVIEW})}
    )
    folder.keep(held)
    assert folder.keep(first.model_copy(update={"version": "99.0.0"}))
    kept = Case.read(folder.path(first).read_bytes())
    assert (kept.plan.gate, kept.version) == (Gate.AUTOMATIC, "99.0.0")
    assert folder.path(first) == folder.path(held)


def test_other_evidence_under_the_same_name_is_never_written_over(root, folder):
    """Two cases sharing 60 bits of hash: the run says so, and the first is
    kept as it was."""
    given = planned(root)
    kept = folder.path(given)
    other = cases.with_(
        given, answers=[TmdbFind("tt1").answered({"movie_results": []})]
    )
    kept.parent.mkdir(parents=True)
    kept.write_bytes(other.to_bytes())
    with pytest.raises(SharedName, match="other evidence under the same name"):
        folder.keep(given)
    report = carry_out(root, given, dry_run=False)
    assert report.case is not None
    with pytest.raises(SharedName, match="other evidence under the same name"):
        folder.keep(report.case)
    assert kept.read_bytes() == other.to_bytes()


def test_a_file_that_isnt_a_case_is_never_written_over(root, folder):
    given = planned(root)
    kept = folder.path(given)
    kept.parent.mkdir(parents=True)
    kept.write_text("{}")
    with pytest.raises(SharedName, match="can't be read as a case"):
        folder.keep(given)
    assert kept.read_text() == "{}"


def test_a_deletion_carried_out_rewrites_its_case_once(root, folder):
    """A failed job's folders, deleted: nothing in the library, and the case
    folder's file says what was done."""
    given = planned(root)
    folder.keep(given)
    report = carry_out(root, given, dry_run=False)
    assert report.result is Result.FILED
    assert report.case is not None
    assert folder.keep(report.case)

    kept = folder.path(given)
    record = Case.read(kept.read_bytes())
    assert record.result is Result.FILED
    assert record.steps is not None
    assert [(s.step, s.outcome) for s in record.steps] == [
        ("delete_folder", Outcome.DONE)
    ]
    assert record.hash == given.hash
    # Nothing new on the share, and no temporary file left beside the case.
    assert list(root.rglob("reelbarrow-*.json")) == []
    assert [p.name for p in kept.parent.iterdir()] == [kept.name]
    # Rewritten once: a case carried out is never rewritten, nor replaced by
    # its plan made again.
    with pytest.raises(SharedName, match="carried out already"):
        folder.keep(report.case)
    with pytest.raises(SharedName, match="carried out already"):
        folder.keep(given)


def test_a_deletion_refused_in_dry_run_has_no_case_to_rewrite(root):
    report = carry_out(root, planned(root), dry_run=True)
    assert report.result is Result.DRY_RUN
    assert report.case is None


def test_a_basis_changed_has_no_case_to_rewrite(root):
    (root / COMPLETED / "new.mkv").write_bytes(b"")
    report = carry_out(root, planned(root), dry_run=False)
    assert report.result is Result.BASIS_CHANGED
    assert report.case is None


def test_an_interrupted_rewrite_leaves_the_plan_as_it_was(root, folder, monkeypatch):
    given = planned(root)
    folder.keep(given)
    kept = folder.path(given)
    before = kept.read_bytes()
    report = carry_out(root, given, dry_run=False)
    assert report.case is not None

    def interrupted(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr("reelbarrow.atomic.os.replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        folder.keep(report.case)
    assert kept.read_bytes() == before
    assert not any(p.name.startswith(TEMP_PREFIX) for p in kept.parent.iterdir())


def test_a_case_folder_file_is_json_a_reader_loads(root, folder):
    given = planned(root)
    folder.keep(given)
    document = json.loads(folder.path(given).read_text())
    assert document["schema"] == 4
    assert "result" not in document


# A unit, and its folder in the case folder.


def test_a_unit_is_its_source_and_id_and_names_its_folder():
    unit = Unit("arm", "34-178993082181")
    assert unit.name == "arm-34-178993082181"
    assert str(unit) == "arm 34-178993082181"
    # Every version of a manifest is the same unit.
    case = cases.load(EMPTY)
    later = case.manifest.model_copy(update={"errors": "a later note"})
    assert later.unit == case.manifest.unit == case.unit


def test_a_units_folder_holds_its_cases_and_those_carried_out(root, folder):
    given = planned(root)
    unit = folder.unit_folder(given.unit)
    assert unit == UnitFolder(folder.root / f"arm-{given.id}", given.unit)
    # Not there yet: it holds nothing.
    assert (unit.cases, unit.carried_out) == ([], [])
    folder.keep(given)
    assert [case.hash for case in unit.cases] == [given.hash]
    assert unit.carried_out == []
    report = carry_out(root, given, dry_run=False)
    assert report.case is not None
    folder.keep(report.case)
    # Read afresh each time asked: the run writes the folder as it files.
    assert [case.result for case in unit.carried_out] == [Result.FILED]
