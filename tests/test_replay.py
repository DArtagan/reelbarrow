"""`reelbarrow replay`: cases planned again from their recorded inputs, and
compared with the plan each recorded or with a baseline's.

The fixtures are cases, so replaying `tests/fixtures/` is the planner's
regression test: every case `same`, and each `plan.txt` byte for byte. A
rule changed on purpose here (classify's `FEATURE_LENGTH`, as the 5-minute
experiment changed it) shows the report a real change makes.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow import cli, gather, replay
from reelbarrow.executor import Case, case_name
from reelbarrow.model import Basis, FilmFolders, LibraryAnswers, PathState
from reelbarrow.plan import render
from reelbarrow.stages import classify

CODE = replay.Code("0.10.0", "4f1c2ab")
DOWNTON = "bluray-film-extras-labelled"
GREAT_RACE = "dvd-film-extra-raw-unrecorded"
MONTE_CARLO = "dvd-film-raw-unrecorded"
EMPTY = "dvd-failed-rip-empty"
C = "import/automatic-ripping-machine/completed/movies/Downton-Abbey (2019)"


def fixture(name: str) -> Path:
    return cases.FIXTURES / name / replay.FIXTURE_FILE


def run(*names: str, baseline: dict | None = None) -> dict:
    return replay.replay([fixture(name) for name in names], CODE, baseline=baseline)


@pytest.fixture
def five_minutes(monkeypatch):
    """Classify's line between a film and an extra lowered from 40 minutes
    to 5: Downton Abbey's and The Great Race's longer extras become films."""
    monkeypatch.setattr(classify, "FEATURE_LENGTH", 5 * 60)


# --- The fixtures, through replay ---------------------------------------


@pytest.mark.parametrize("name", cases.names())
def test_every_fixture_replays_the_same(name):
    """The planner's regression test: each fixture's case plans again to
    the plan it holds. A change to that plan is a change to what is filed,
    made by exporting the fixture again in the change that means it."""
    document = run(name)
    (case,) = document["cases"]
    assert case["error"] is None
    assert case["verdict"] == "same", replay.render(document)


@pytest.mark.parametrize("name", cases.names())
def test_every_fixtures_plan_txt_is_its_plan_as_rendered(name):
    """`plan.txt` holds nothing the case doesn't: a person's view of the
    plan, held byte for byte, so a rule's change reads as sentences."""
    plan = cases.recorded(name).plan
    assert render(plan) + "\n" == (cases.FIXTURES / name / "plan.txt").read_text()


def test_the_whole_folder_replays_the_same_and_passes():
    document = replay.replay(replay.case_files([cases.FIXTURES]), CODE)
    assert document["counts"]["same"] == len(cases.names())
    assert not replay.failed(document)


def test_a_fixture_exports_byte_for_byte_as_it_is(tmp_path):
    """`--export` is how a fixture is made, so exporting one gives it back."""
    name = DOWNTON
    case = cases.recorded(name)
    written = replay.export(case, tmp_path / name, tmp_path / "video")
    assert [p.name for p in written] == ["reelbarrow.json", "plan.txt"]
    for path in written:
        assert path.read_bytes() == (cases.FIXTURES / name / path.name).read_bytes()


# --- Monte Carlo's case -------------------------------------------------


def test_a_case_carried_out_replays_with_its_outcome_said(tmp_path, root_case):
    document = replay.replay([root_case], CODE)
    (case,) = document["cases"]
    assert case["verdict"] == "same"
    assert case["written"]["carried_out"]["result"] == "filed"
    assert case["hash"] == root_case.name.removeprefix("reelbarrow-")[:12]


@pytest.fixture
def root_case(tmp_path) -> Path:
    """Monte Carlo's fixture, carried out as the executor writes it, under
    its hash's name."""
    given = cases.recorded(MONTE_CARLO)
    done = given.model_copy(
        update={
            "result": "filed",
            "started": datetime(2026, 12, 1, 1, 57, 46, tzinfo=UTC),
            "finished": datetime(2026, 12, 1, 1, 57, 47, tzinfo=UTC),
            "steps": [],
        }
    )
    path = tmp_path / case_name(given.hash)
    path.write_bytes(Case.model_validate(done.model_dump()).to_bytes())
    return path


# --- A rule changed on purpose ------------------------------------------


def test_the_5_minute_experiment_takes_two_films_from_automatic(five_minutes):
    document = run(DOWNTON, GREAT_RACE, MONTE_CARLO)
    verdicts = {case["id"]: case["verdict"] for case in document["cases"]}
    assert verdicts == {
        "79-179276153586": "from_automatic",
        "29-178977980949": "from_automatic",
        "34-178993082181": "same",
    }
    assert not replay.failed(document)
    downton = document["cases"][0]
    removed = [op for op in downton["operations"] if op["change"] == "removed"]
    assert (len(removed), len(downton["plans"]["old"]["operations"])) == (30, 40)


def test_the_report_says_what_the_experiment_changed(five_minutes):
    """The format agreed with Will (*The report*, in the replay spec): a
    check that turned, copies changed alike named on one line, and the
    operations no longer planned counted by kind."""
    text = replay.render(run(DOWNTON))
    assert text.startswith(
        "replay: 1 case on reelbarrow 0.10.0 (checkout 4f1c2ab), against each "
        "case's recorded plan\n"
        "  gate to automatic      0\n"
        "  gate from automatic    1\n"
        "  plan changed           0\n"
        "  same                   0\n"
        "  failed                 0\n"
        "\n"
        "arm 79-179276153586  automatic → review\n"
        f"  from          {fixture(DOWNTON)}\n"
        "  written by    0.9.0, planned 2026-11-10T11:59:00Z, not carried out\n"
        "\n"
        "  checks\n"
        f"    {C}/extras/title_76.mkv\n"
        "      extra             ok → FAIL\n"
        "                        7.4 min: its video unlike any other title's, and "
        "shorter than a film's 40 min\n"
        "                     →  7.4 min: as long as a film, so perhaps another cut "
        "or another work\n"
    )
    assert (
        "    (3 more copies' checks changed alike: title_77.mkv, title_80.mkv, "
        "title_83.mkv)\n"
    ) in text
    assert (
        "  operations            30 of 40 no longer planned: 8 edits, 11 renames, "
        "4 make folders, 3 writes, 4 deletes\n"
        f"    - edit              {C}/extras/title_76.mkv\n"
    ) in text


def test_brief_keeps_only_the_count(five_minutes):
    text = replay.render(run(DOWNTON), brief=True)
    assert "30 of 40 no longer planned" in text
    assert "    - edit" not in text


def test_a_gate_to_automatic_fails_the_run(monkeypatch):
    """Replayed the other way: a plan recorded under the experiment, and the
    code as it is, puts the two films back to automatic, which a person
    checks."""
    monkeypatch.setattr(classify, "FEATURE_LENGTH", 5 * 60)
    experiment = run(DOWNTON, GREAT_RACE, MONTE_CARLO)
    monkeypatch.undo()
    document = run(DOWNTON, GREAT_RACE, MONTE_CARLO, baseline=experiment)
    assert document["counts"]["to_automatic"] == 2
    assert replay.failed(document)
    assert "  gate to automatic      2\n" in replay.render(document)


# --- Against a baseline --------------------------------------------------


def test_a_baseline_shows_only_what_changed_since_it(five_minutes, monkeypatch):
    """Main's change (the 5-minute line) in the baseline, and the branch's
    (a 10-minute line) on top: compared with the baseline, only what the
    branch changes shows, and as main's detail → the branch's."""
    main = run(DOWNTON, GREAT_RACE, MONTE_CARLO)
    monkeypatch.setattr(classify, "FEATURE_LENGTH", 10 * 60)
    document = run(DOWNTON, GREAT_RACE, MONTE_CARLO, baseline=main)
    verdicts = {case["id"]: case["verdict"] for case in document["cases"]}
    # The Great Race's 15.5-minute extra is a film at 5 and at 10 alike.
    assert verdicts["29-178977980949"] == "same"
    assert verdicts["34-178993082181"] == "same"
    assert verdicts["79-179276153586"] == "changed"
    (turned,) = [
        check
        for check in document["cases"][0]["checks"]
        if check["new"]["path"] == f"{C}/extras/title_78.mkv"
        and check["new"]["rule"] == "extra"
    ]
    assert turned["old"]["detail"].endswith("a film's 5 min")
    assert turned["new"]["detail"].endswith("a film's 10 min")


def test_a_baseline_matches_by_hash_and_a_case_it_lacks_is_new():
    main = run(DOWNTON)
    document = run(DOWNTON, MONTE_CARLO, baseline=main)
    assert [case["verdict"] for case in document["cases"]] == ["same", "new"]
    assert document["against"] == {
        "baseline": "None",
        "version": "0.10.0",
        "commit": "4f1c2ab",
    }


# --- Failures --------------------------------------------------------------


def test_a_question_the_case_cant_answer_fails_it_naming_what(tmp_path):
    case = cases.recorded(MONTE_CARLO)
    lacking = case.model_copy(
        update={"replies": case.replies.model_copy(update={"tmdb": {}})}
    )
    path = tmp_path / "reelbarrow-aaaaaaaaaaaa.json"
    path.write_bytes(lacking.to_bytes())
    document = replay.replay([path], CODE)
    (failure,) = document["cases"]
    assert failure["verdict"] == "failed"
    assert failure["error"] == {
        "kind": "unanswerable",
        "asked": {"service": "tmdb", "request": "find/tt0064688"},
        "detail": "TMDB find/tt0064688 is not among the case's replies",
        "traceback": None,
    }
    assert replay.failed(document)
    assert replay.render(document).endswith(
        "failed\n"
        "  arm 34-178993082181   unanswerable: TMDB find/tt0064688 is not among "
        "the case's replies\n"
        f"                        {path}"
    )


def test_an_unreadable_file_and_a_planner_error_are_failures(tmp_path, monkeypatch):
    broken = tmp_path / "reelbarrow-bbbbbbbbbbbb.json"
    broken.write_text('{"schema": 1}')

    def raises(*args, **kwargs):
        raise RuntimeError("a rule's bug")

    document = replay.replay([broken], CODE)
    assert document["cases"][0]["error"]["kind"] == "unreadable"
    monkeypatch.setattr(gather, "plan", raises)
    document = replay.replay([fixture(EMPTY)], CODE)
    error = document["cases"][0]["error"]
    assert error["kind"] == "planner_error"
    assert error["detail"] == "RuntimeError: a rule's bug"
    assert "Traceback" in error["traceback"]


# --- The recorded library ---------------------------------------------------


def test_the_library_answers_inside_a_folder_recorded_absent():
    basis = Basis(
        manifest_sha256="",
        paths=[PathState(path="movies/A (1)", present=False)],
        library=LibraryAnswers(
            films=[FilmFolders(name="A (1)", tmdb_id=1, folders=[])]
        ),
    )
    library = replay.RecordedLibrary(basis, "movies")
    assert library.stat("movies/A (1)/raw/x").present is False
    assert library.answered_by["movies/A (1)/raw/x"] == (
        "inside movies/A (1), recorded absent"
    )
    # A folder for the film, by its id, where the library answered none.
    assert library.stat("movies/A (1) {tmdb-1}/x.mkv").present is False
    with pytest.raises(replay.Unanswerable, match="movies/B"):
        library.stat("movies/B/x.mkv")
    with pytest.raises(replay.Unanswerable, match="TMDB 2"):
        library.film_folders("B (2)", 2)


# --- Matching ------------------------------------------------------------------


def op(kind: str, path: str, **fields) -> dict:
    if kind == "rename":
        return {"op": kind, "source": path, "reason": "", **fields}
    return {"op": kind, "path": path, "reason": "", **fields}


def test_operations_match_by_what_they_act_on_and_moves_are_named():
    old = [
        op("make_folder", "a"),
        op("write", "a/x", sidecar="s"),
        op("rename", "r", target="t"),
    ]
    new = [
        op("write", "a/x", sidecar="s"),
        op("make_folder", "a"),
        op("rename", "r", target="u"),
    ]
    entries = replay.compare_operations(old, new)
    by_new = {e["position"]["new"]: e for e in entries}
    # One of the first two moved: of the two longest runs kept in order, the
    # one of the earliest pairs, so the same two plans report the same move.
    assert [by_new[n]["moved"] for n in (1, 2, 3)] == [True, False, False]
    assert by_new[3]["fields"] == ["target"]
    assert by_new[3]["matched_by"] == "source"


def test_one_left_of_a_kind_on_each_side_is_one_changed():
    entries = replay.compare_operations(
        [op("make_folder", "[a]")], [op("make_folder", "{a}")]
    )
    (entry,) = entries
    assert (entry["change"], entry["matched_by"], entry["fields"]) == (
        "changed",
        "only one left of its kind",
        ["path"],
    )


def test_two_left_of_a_kind_are_removed_and_added():
    old = [op("make_folder", "a"), op("make_folder", "b")]
    new = [op("make_folder", "c"), op("make_folder", "d")]
    changes = [e["change"] for e in replay.compare_operations(old, new)]
    assert changes == ["added", "added", "removed", "removed"]


def test_artwork_matches_by_its_kind():
    old = [
        op(
            "write",
            "f/poster.jpg",
            sidecar="artwork",
            content={"tmdb_id": 1, "kind": "poster"},
        )
    ]
    new = [
        op(
            "write",
            "g/poster.jpg",
            sidecar="artwork",
            content={"tmdb_id": 1, "kind": "poster"},
        )
    ]
    (entry,) = replay.compare_operations(old, new)
    assert entry["matched_by"] == "sidecar and kind"


def test_same_is_only_the_two_plans_equal():
    plan = cases.recorded(MONTE_CARLO).plan.to_json()
    other = json.loads(json.dumps(plan))
    other["basis"]["paths"][0]["mtime"] = "2000-01-01T00:00:00Z"
    assert replay.verdict(plan, plan) is replay.Verdict.SAME
    assert replay.verdict(plan, other) is replay.Verdict.CHANGED


# --- The command line ---------------------------------------------------------


def test_with_no_path_it_reads_the_case_folder(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "cases" / "arm-34-178993082181"
    folder.mkdir(parents=True)
    given = cases.recorded(MONTE_CARLO)
    (folder / case_name(given.hash)).write_bytes(given.to_bytes())
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(tmp_path / "cases"))
    monkeypatch.setattr("sys.argv", ["reelbarrow", "replay", "--json"])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    assert exited.value.code == 0
    document = json.loads(capsys.readouterr().out)
    assert document["counts"]["same"] == 1
    assert document["cases"][0]["hash"] == given.hash


def test_with_no_path_and_no_case_folder_it_fails(monkeypatch, capsys):
    monkeypatch.delenv("REELBARROW_CASE_DIR", raising=False)
    monkeypatch.setattr("sys.argv", ["reelbarrow", "replay"])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    assert exited.value.code == 2
    assert "REELBARROW_CASE_DIR is not set" in capsys.readouterr().err


def test_export_is_refused_inside_the_video_root(
    tmp_path, monkeypatch, capsys, guarded
):
    root = tmp_path / "video"
    root.mkdir()
    guarded(root)
    monkeypatch.setenv("REELBARROW_VIDEO_ROOT", str(root))
    monkeypatch.setattr(
        "sys.argv",
        ["reelbarrow", "replay", str(fixture(EMPTY)), "--export", str(root / "x")],
    )
    with pytest.raises(SystemExit) as exited:
        cli.main()
    assert exited.value.code == 1
    assert "inside the video root" in capsys.readouterr().err
    assert not (root / "x").exists()


def test_replay_writes_nothing_under_the_video_root(tmp_path, monkeypatch, guarded):
    """Replay reads cases, never the share: a case folder inside a guarded
    root is read and nothing there changes."""
    root = tmp_path / "video"
    folder = root / "cases"
    folder.mkdir(parents=True)
    given = cases.recorded(GREAT_RACE)
    (folder / case_name(given.hash)).write_bytes(given.to_bytes())
    guarded(root)
    before = sorted(root.rglob("*"))
    monkeypatch.setenv("REELBARROW_VIDEO_ROOT", str(root))
    monkeypatch.setattr("sys.argv", ["reelbarrow", "replay", str(folder)])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    assert exited.value.code == 0
    assert sorted(root.rglob("*")) == before


def test_the_commit_is_read_from_a_checkout_without_git(tmp_path):
    git = tmp_path / ".git"
    (git / "refs" / "heads").mkdir(parents=True)
    (git / "HEAD").write_text("ref: refs/heads/main\n")
    (git / "refs" / "heads" / "main").write_text("4f1c2abdeadbeef\n")
    assert replay.checkout_commit(tmp_path) == "4f1c2ab"
    (git / "refs" / "heads" / "main").unlink()
    (git / "packed-refs").write_text("# pack\n0123456789ab refs/heads/main\n")
    assert replay.checkout_commit(tmp_path) == "0123456"
    worktree = tmp_path / "worktree"
    worktree.mkdir()
    (git / "worktrees" / "w").mkdir(parents=True)
    (git / "worktrees" / "w" / "HEAD").write_text("ref: refs/heads/main\n")
    (git / "worktrees" / "w" / "commondir").write_text("../..\n")
    (worktree / ".git").write_text(f"gitdir: {git / 'worktrees' / 'w'}\n")
    assert replay.checkout_commit(worktree) == "0123456"
    assert replay.checkout_commit(tmp_path / "nowhere") is None
