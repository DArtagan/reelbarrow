"""The case folder, `REELBARROW_CASE_DIR` (`reelbarrow.case_dir`): a case for
every plan made, rewritten once when carried out, and a shared name never
silent."""

import json
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow.case_dir import TEMP_PREFIX, CaseDir, SharedName
from reelbarrow.executor import Case, Executor, Outcome, Result, Writer, case_name
from reelbarrow.fanart import Recorded as Fanart
from reelbarrow.library import ShareLibrary
from reelbarrow.plan import plan
from reelbarrow.sidecars import Sources
from reelbarrow.tmdb.client import Recorded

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
    cases.load(EMPTY).build(root)
    guarded(root)
    return root


def planned(root: Path) -> Case:
    case = cases.load(EMPTY)
    made = plan(case.manifest, case.analysis, case.tmdb, ShareLibrary(root, "movies"))
    return case.planned(made)


def carry_out(root: Path, given: Case, *, dry_run: bool):
    executor = Executor(
        writer=Writer(root, dry_run=dry_run),
        libraries=["movies"],
        plex=None,
        clock=lambda: NOW,
    )
    sources = Sources(tmdb=Recorded({}), fanart=Fanart({}), images=NoImages())
    return executor.carry_out(given, sources)


def test_a_plan_made_is_kept_under_its_unit_and_its_hash(root, tmp_path):
    given = planned(root)
    kept = CaseDir(tmp_path / "cases")
    assert kept.planned(given)
    path = tmp_path / "cases" / f"arm-{given.id}" / case_name(given.hash)
    assert path.read_bytes() == given.to_bytes()
    assert Case.read(path.read_bytes()).result is None


def test_the_same_evidence_planned_again_writes_nothing(root, tmp_path):
    kept = CaseDir(tmp_path / "cases")
    first = planned(root)
    kept.planned(first)
    path = kept.path(first)
    before = path.stat().st_mtime_ns, path.read_bytes()
    # Planned later, by another version: neither is evidence.
    again = first.model_copy(update={"planned": NOW, "version": "99.0.0"})
    assert not kept.planned(again)
    assert (path.stat().st_mtime_ns, path.read_bytes()) == before


def test_other_evidence_under_the_same_name_is_never_written_over(root, tmp_path):
    """Two cases sharing 60 bits of hash: the run says so, and the first is
    kept as it was."""
    kept = CaseDir(tmp_path / "cases")
    given = planned(root)
    path = kept.path(given)
    other = given.model_copy(
        update={"replies": given.replies.model_copy(update={"tmdb": {"movie/1": {}}})}
    )
    path.parent.mkdir(parents=True)
    path.write_bytes(other.to_bytes())
    with pytest.raises(SharedName, match="other evidence under the same name"):
        kept.planned(given)
    with pytest.raises(SharedName):
        kept.carried_out(given)
    assert path.read_bytes() == other.to_bytes()


def test_a_file_that_isnt_a_case_is_never_written_over(root, tmp_path):
    kept = CaseDir(tmp_path / "cases")
    given = planned(root)
    path = kept.path(given)
    path.parent.mkdir(parents=True)
    path.write_text("{}")
    with pytest.raises(SharedName, match="can't be read as a case"):
        kept.planned(given)
    assert path.read_text() == "{}"


def test_a_deletion_carried_out_rewrites_its_case_once(root, tmp_path):
    """A failed job's folders, deleted: nothing in the library, and the case
    folder's file says what was done."""
    kept = CaseDir(tmp_path / "cases")
    given = planned(root)
    kept.planned(given)
    report = carry_out(root, given, dry_run=False)
    assert report.result is Result.FILED
    assert report.case is not None
    path = kept.carried_out(report.case)

    assert path == kept.path(given)
    record = Case.read(path.read_bytes())
    assert record.result is Result.FILED
    assert record.steps is not None
    assert [(s.step, s.outcome) for s in record.steps] == [
        ("delete_folder", Outcome.DONE)
    ]
    assert record.hash == given.hash
    # Nothing new on the share, and no temporary file left beside the case.
    assert list(root.rglob("reelbarrow-*.json")) == []
    assert [p.name for p in path.parent.iterdir()] == [path.name]
    # Rewritten once: a case carried out is never rewritten.
    with pytest.raises(SharedName, match="carried out already"):
        kept.carried_out(report.case)


def test_a_deletion_refused_in_dry_run_has_no_case_to_rewrite(root):
    report = carry_out(root, planned(root), dry_run=True)
    assert report.result is Result.DRY_RUN
    assert report.case is None


def test_a_basis_changed_has_no_case_to_rewrite(root):
    (root / COMPLETED / "new.mkv").write_bytes(b"")
    report = carry_out(root, planned(root), dry_run=False)
    assert report.result is Result.BASIS_CHANGED
    assert report.case is None


def test_an_interrupted_rewrite_leaves_the_plan_as_it_was(root, tmp_path, monkeypatch):
    kept = CaseDir(tmp_path / "cases")
    given = planned(root)
    kept.planned(given)
    path = kept.path(given)
    before = path.read_bytes()
    report = carry_out(root, given, dry_run=False)
    assert report.case is not None

    def interrupted(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr("reelbarrow.case_dir.os.replace", interrupted)
    with pytest.raises(KeyboardInterrupt):
        kept.carried_out(report.case)
    assert path.read_bytes() == before
    assert not any(p.name.startswith(TEMP_PREFIX) for p in path.parent.iterdir())


def test_a_case_folder_file_is_json_a_reader_loads(root, tmp_path):
    kept = CaseDir(tmp_path / "cases")
    given = planned(root)
    kept.planned(given)
    document = json.loads(kept.path(given).read_text())
    assert document["schema"] == 1
    assert "result" not in document
