"""The executor, replacing a filed set for a better one: *The Polar Express*
filed on a synthetic share, and its better rip carried out over it.

Files in the library are deleted here, so what is held is when they aren't:
in dry run, where one changed since it was listed, and outside the film's
folder. The share is `test_any_order`'s, sparse files at the sizes the cases
recorded, with its stand-in for the edit.
"""

import os
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest
from test_any_order import NOW, AsOnTheShare, Images

from reelbarrow.case import Case, Outcome, Result
from reelbarrow.executor import Executor, Report, Writer, WriterError
from reelbarrow.model import DeleteFile, Gate

OLDER, BETTER = "bluray-film-backup-recorded-afterwards", "bluray-film-rerip-better"
FILM = "movies/The Polar Express (2004) {tmdb-5255}"
FEATURE = f"{FILM}/The Polar Express (2004).mkv"


@pytest.fixture(autouse=True)
def edited(monkeypatch):
    def edit(self, path, title, tags, subtitles=()):
        self._refuse_in_dry_run()
        return "read back"

    monkeypatch.setattr(Writer, "edit", edit)


class Share:
    """The older rip filed, and the better planned against it."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.loaded = {name: cases.load(name) for name in (OLDER, BETTER)}
        for case in self.loaded.values():
            cases.build(case, root)
        (root / "movies").mkdir()
        self.moved: dict[str, str] = {}
        filed = self.carry_out(self.plan(OLDER), OLDER)
        assert filed.result is Result.FILED
        for op in self.loaded[OLDER].plan.operations:
            if op.op == "rename":
                self.moved[op.target] = op.source

    def answerer(self, name: str):
        measured = AsOnTheShare(self.loaded, self.moved)
        return cases.checked(self.loaded[name], self.root, measured)

    def plan(self, name: str = BETTER) -> Case:
        made = cases.made_by(self.loaded[name], self.answerer(name))
        assert made.plan.gate is Gate.AUTOMATIC
        return made

    def carry_out(
        self, made: Case, name: str = BETTER, *, dry_run: bool = False, images=None
    ) -> Report:
        executor = Executor(
            writer=Writer(self.root, dry_run=dry_run),
            libraries=["movies"],
            plex=None,
            answerer=self.answerer(name),
            clock=lambda: NOW,
        )
        sources = cases.sidecars(self.loaded[name], images or Images())
        return executor.carry_out(made, sources)

    def tree(self) -> dict[str, tuple[int, int]]:
        return {
            str(p.relative_to(self.root)): (p.stat().st_size, p.stat().st_mtime_ns)
            for p in sorted(self.root.rglob("*"))
        }


@pytest.fixture
def share(tmp_path, guarded) -> Share:
    root = tmp_path / "video"
    root.mkdir()
    guarded(root)
    return Share(root)


def test_the_better_set_is_filed_over_the_older(share):
    before = share.tree()
    report = share.carry_out(share.plan())
    assert report.result is Result.FILED
    assert {s.outcome for s in report.steps if s.step != "plex_scan"} == {Outcome.DONE}
    after = share.tree()
    assert after[FEATURE][0] == 1813062338
    # The filed backup, untouched, file for file.
    raw = [p for p in before if "/raw/" in p and "/BDMV/" in p and p.startswith(FILM)]
    assert raw
    assert all(after[p] == before[p] for p in raw)
    # Each filing's history is there.
    assert len([p for p in after if p.startswith(f"{FILM}/reelbarrow-")]) == 2


def test_dry_run_changes_nothing(share):
    made, before = share.plan(), share.tree()
    report = share.carry_out(made, dry_run=True)
    assert report.result is Result.DRY_RUN
    assert share.tree() == before


def test_a_library_file_changed_since_planning_stops_it_before_anything(share):
    made = share.plan()
    os.utime(share.root / FEATURE, (1, 1))
    before = share.tree()
    report = share.carry_out(made)
    assert report.result is Result.BASIS_CHANGED
    assert f"{FEATURE} changed" in report.steps[0].detail
    assert share.tree() == before


def test_a_library_file_changed_as_it_goes_isnt_deleted(share, monkeypatch):
    """Between the evidence checked and the file's turn, minutes on the real
    share: it is looked at again as it is deleted."""
    made = share.plan()
    edit = Writer.edit

    def changing(self, *args, **more):
        os.utime(share.root / FEATURE, (1, 1))
        return edit(self, *args, **more)

    monkeypatch.setattr(Writer, "edit", changing)
    report = share.carry_out(made)
    assert report.result is Result.INCOMPLETE
    (failed,) = [s for s in report.steps if s.outcome is Outcome.FAILED]
    assert (failed.step, failed.path) == ("delete_file", FEATURE)
    assert "changed since it was listed" in failed.detail
    assert (share.root / FEATURE).stat().st_mtime == 1


def test_a_filing_stopped_with_the_old_feature_gone_is_finished_by_the_next_run(
    share, monkeypatch
):
    """Stopped between the filed feature's deletion and its replacement's move,
    as where the share goes away. The library has no feature, and the job still
    has its own in `import/`, so the next run adds it, with no person needed."""
    rename = Writer.rename

    def failing(self, source, target):
        if target == FEATURE:
            raise OSError("Host is down")
        rename(self, source, target)

    with monkeypatch.context() as patched:
        patched.setattr(Writer, "rename", failing)
        assert share.carry_out(share.plan()).result is Result.INCOMPLETE
    assert not (share.root / FEATURE).exists()

    report = share.carry_out(share.plan())
    assert report.result is Result.FILED
    assert (share.root / FEATURE).stat().st_size == 1813062338
    for folder in share.loaded[BETTER].analysis.raw:
        assert not (share.root / folder.path).exists()


def test_artwork_no_provider_has_any_more_stays(share):
    made = share.plan()
    before = share.tree()

    class Gone:
        def fetch(self, url: str) -> bytes | None:
            return None

    report = share.carry_out(made, images=Gone())
    assert report.result is Result.FILED
    skipped = {s.path: s.detail for s in report.steps if s.outcome is Outcome.SKIPPED}
    assert f"{FILM}/poster.jpg" in skipped
    assert "the one there stays" in skipped[f"{FILM}/poster.jpg"]
    after = share.tree()
    assert after[f"{FILM}/poster.jpg"] == before[f"{FILM}/poster.jpg"]


@pytest.mark.parametrize(
    ("path", "why"),
    [
        ("movies/Another (1970) {tmdb-1}/Another (1970).mkv", "never listed"),
        (f"{FILM}/unlisted.mkv", "never listed"),
    ],
)
def test_a_plan_that_deletes_what_it_never_listed_is_refused(share, path, why):
    made = share.plan()
    extra = DeleteFile(path=path, reason="")
    plan = made.plan.model_copy(update={"operations": [*made.plan.operations, extra]})
    before = share.tree()
    with pytest.raises(ValueError, match=why):
        share.carry_out(made.model_copy(update={"plan": plan}))
    assert share.tree() == before


def test_a_plan_that_deletes_from_a_library_and_files_nothing_is_refused(share):
    made = share.plan()
    only = [
        op
        for op in made.plan.operations
        if isinstance(op, DeleteFile) and op.path == FEATURE
    ]
    plan = made.plan.model_copy(update={"operations": only})
    with pytest.raises(ValueError, match="no place for its case"):
        share.carry_out(made.model_copy(update={"plan": plan}))
    assert (share.root / FEATURE).exists()


def test_the_writer_deletes_only_what_was_listed(tmp_path, guarded):
    root = tmp_path / "video"
    root.mkdir()
    (root / "film.mkv").write_bytes(b"film")
    guarded(root)
    when = datetime.fromtimestamp((root / "film.mkv").stat().st_mtime, UTC)
    writer = Writer(root, dry_run=False)
    for listed in ((5, when), (4, when.replace(year=2000)), (None, when)):
        with pytest.raises(WriterError, match="changed since it was listed"):
            writer.delete_file("film.mkv", listed)
    writer.delete_file("film.mkv", (4, when))
    assert not (root / "film.mkv").exists()
