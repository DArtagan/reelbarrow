"""Nothing left: a manifest none of whose files is on the share plans
nothing to do, and its one check says why (`stages.nothing_left`).

Each test takes job 34's case, `dvd-film-raw-unrecorded`, as filed: its
files gone from `import/`, and, where it says so, a case in the case folder
recording the filing.
"""

from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow import case_dir, replay
from reelbarrow.case import Case, Result, SidecarReplies
from reelbarrow.manifest import State
from reelbarrow.model import Gate, Rule
from reelbarrow.needs import CarriedOut, FilingEvidence

FILM = "dvd-film-raw-unrecorded"
FINISHED = datetime(2026, 12, 16, 10, 4, tzinfo=UTC)


def emptied(case: Case) -> Case:
    """`case` as a run plans it once its files have gone: no folder of the
    job's on the share, the one the manifest records missing."""
    recorded = case.manifest.completed
    assert recorded is not None
    analysis = case.analysis.model_copy(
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
def folder(tmp_path) -> Path:
    return tmp_path / "cases"


def kept(folder: Path, case: Case) -> Case:
    """`case` kept in the case folder as filing keeps it, and read back."""
    case_dir.keep(folder, Case.read(case.to_bytes()))
    return Case.read(case_dir.path(folder, case).read_bytes())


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
    # and the filing's outcome is recorded inline: a hash can't vouch for
    # it, since a case's outcome isn't hashed.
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
    assert made.references == frozenset()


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
    case_dir.keep(folder, cases.made(cases.load(FILM)))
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


def test_a_manifest_changed_since_that_would_file_the_same_is_filed(folder):
    """A field the filing doesn't rest on, changed since: the filing's
    evidence planned with today's manifest gives the same plan, `disc.json`'s
    record of the manifest's hash aside, so nothing left, filed."""
    filed = kept(folder, carried_out(cases.load(FILM)))
    today = cases.load(FILM).manifest.model_copy(update={"errors": "a later note"})
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    assert made.plan.gate is Gate.AUTOMATIC, check(made).detail
    assert made.left == "filed"
    assert check(made).detail.endswith(
        "the manifest has changed since, and would have filed the same"
    )
    # The filing's evidence is recorded by its case's hash, which verifies
    # its contents.
    assert made.references == {FilingEvidence("arm", "34-178993082181", filed.hash)}


def test_a_manifest_changed_since_that_would_file_otherwise_is_reviewed(folder):
    """The disc's label corrected since: the filing would have named its
    raw folder otherwise, so the filing may have been wrong."""
    filed = kept(folder, carried_out(cases.load(FILM)))
    disc = cases.load(FILM).manifest.disc
    assert disc is not None
    today = cases.load(FILM).manifest.model_copy(
        update={"disc": disc.model_copy(update={"label": "ANOTHER_LABEL"})}
    )
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    assert made.plan.gate is Gate.REVIEW
    assert made.left is None
    assert check(made).detail.startswith(
        f"case reelbarrow-{filed.hash} filed it 2026-12-16 10:04 UTC, and the "
        "manifest has changed since: evidence the filing was wrong."
    )


def test_a_manifest_changed_to_plan_another_gate_says_so(folder):
    kept(folder, carried_out(cases.load(FILM)))
    today = cases.load(FILM).manifest.model_copy(update={"state": State.FAILED})
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    assert made.plan.gate is Gate.REVIEW
    assert "would plan review, not automatic" in check(made).detail


def test_some_files_left_is_planned_as_any_job(folder):
    """Nothing left is all or nothing: a unit with any file still on the
    share is planned in full, and asks the case folder nothing."""
    kept(folder, carried_out(cases.load(FILM)))
    made = cases.made(cases.load(FILM), case_folder=folder)
    assert Rule.NOTHING_LEFT not in [c.rule for c in made.plan.checks]
    assert not any(
        isinstance(answer.need, CarriedOut) for answer in made.evidence.answers
    )


def test_a_path_the_share_wont_tell_of_is_never_nothing_left():
    """It may hold files: planned as any job, for review on it."""
    case = emptied(cases.load(FILM))
    analysis = case.analysis.model_copy(update={"unreadable": ["somewhere"]})
    made = cases.made(cases.with_(case, analysis=analysis))
    assert not made.plan.nothing_left


def test_a_case_folder_file_not_named_for_its_contents_stops_the_plan(folder):
    filed = carried_out(cases.load(FILM))
    unit = case_dir.unit(folder, filed.source, filed.id)
    unit.mkdir(parents=True)
    (unit / "reelbarrow-aaaaaaaaaaaa.json").write_bytes(filed.to_bytes())
    with pytest.raises(case_dir.Unreadable, match="holds the case"):
        cases.made(emptied(cases.load(FILM)), case_folder=folder)


# Replayed, and exported as a fixture.


def test_a_changed_manifests_case_replays_from_the_filings_case_beside_it(folder):
    """Its evidence names the filing's case by hash; replay reads it from the
    folder the case's file is in, as the case folder keeps them."""
    kept(folder, carried_out(cases.load(FILM)))
    today = cases.load(FILM).manifest.model_copy(update={"errors": "a later note"})
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    case_dir.keep(folder, made)
    entry = replay.replay_one(case_dir.path(folder, made))
    assert entry["verdict"] == "same", entry["error"]


def test_without_the_filings_case_beside_it_replay_says_what_is_missing(
    folder, tmp_path
):
    filed = kept(folder, carried_out(cases.load(FILM)))
    today = cases.load(FILM).manifest.model_copy(update={"errors": "a later note"})
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    alone = tmp_path / "alone" / case_dir.path(folder, made).name
    alone.parent.mkdir()
    alone.write_bytes(made.to_bytes())
    entry = replay.replay_one(alone)
    assert entry["verdict"] == "failed"
    assert entry["error"]["kind"] == "unanswerable"
    assert entry["error"]["asked"] == {
        "service": "case folder",
        "request": f"filing reelbarrow-{filed.hash}",
    }


def test_export_copies_the_filings_case_beside_the_fixture(folder, tmp_path):
    filed = kept(folder, carried_out(cases.load(FILM)))
    today = cases.load(FILM).manifest.model_copy(update={"errors": "a later note"})
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    fixture = tmp_path / "fixture"
    beside = case_dir.unit(folder, made.source, made.id)
    written = replay.export(made, fixture, tmp_path / "video", beside)
    assert (fixture / f"reelbarrow-{filed.hash}.json") in written
    assert replay.replay_one(fixture / replay.FIXTURE_FILE)["verdict"] == "same"


def test_export_refuses_a_case_whose_filings_case_isnt_beside_it(folder, tmp_path):
    kept(folder, carried_out(cases.load(FILM)))
    today = cases.load(FILM).manifest.model_copy(update={"errors": "a later note"})
    made = cases.made(
        emptied(cases.with_(cases.load(FILM), manifest=today)), case_folder=folder
    )
    with pytest.raises(replay.Refused, match="isn't beside"):
        replay.export(made, tmp_path / "fixture", tmp_path / "video", tmp_path)
    assert not (tmp_path / "fixture").exists()
