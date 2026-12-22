"""`reelbarrow replay`: cases planned again from their recorded inputs, and
compared with the plan each recorded or with a baseline's.

The fixtures are cases, so replaying `tests/fixtures/` is the planner's
regression test: every case `same`, and each `plan.txt` byte for byte. A
rule changed on purpose here (join's `BLURAY_PAIRING_TOLERANCE`, narrowed
to 0.05 s) shows the report a real change makes.
"""

import json
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow import cli, gather, replay
from reelbarrow.case import Case, case_name
from reelbarrow.needs import TmdbFind, TmdbMovie
from reelbarrow.plan import render
from reelbarrow.stages import classify, join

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
def narrowed(monkeypatch):
    """Join's Blu-ray pairing narrowed from 0.15 s to 0.05 s: Downton
    Abbey's feature and seven of its extras, 0.052 to 0.079 s from their
    predicted lengths, are no longer paired."""
    monkeypatch.setattr(join, "BLURAY_PAIRING_TOLERANCE", 0.05)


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
    plan = cases.load(name).plan
    assert render(plan) + "\n" == (cases.FIXTURES / name / "plan.txt").read_text()


def test_the_whole_folder_replays_the_same_and_passes():
    document = replay.replay(replay.case_files([cases.FIXTURES]), CODE)
    assert document["counts"]["same"] == len(cases.names())
    assert not replay.failed(document)


def test_a_fixture_exports_byte_for_byte_as_it_is(tmp_path):
    """`--export` is how a fixture is made, so exporting one gives it back."""
    name = DOWNTON
    case = cases.load(name)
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
    given = cases.load(MONTE_CARLO)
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


def test_narrowed_pairing_takes_a_film_from_automatic(narrowed):
    document = run(DOWNTON, GREAT_RACE, MONTE_CARLO)
    verdicts = {case["id"]: case["verdict"] for case in document["cases"]}
    assert verdicts == {
        "79-179276153586": "from_automatic",
        "29-178977980949": "same",
        "34-178993082181": "same",
    }
    assert not replay.failed(document)
    downton = document["cases"][0]
    removed = [op for op in downton["operations"] if op["change"] == "removed"]
    assert (len(removed), len(downton["plans"]["old"]["operations"])) == (30, 40)


def test_the_report_says_what_the_experiment_changed(narrowed):
    """The format agreed with Will (*The report*, in the replay spec): a
    check that turned, copies changed alike named on one line, and the
    operations no longer planned counted by kind."""
    text = replay.render(run(DOWNTON))
    written = cases.load(DOWNTON)
    when = replay._time(written.planned)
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
        f"  written by    {written.version}, planned {when}, not carried out\n"
        "\n"
        "  checks\n"
        f"    {C}/title_57.mkv\n"
        "    - labels            the feature: MainMovie 'Downton Abbey (2019)' for "
        "00612.mpls, which plays as 00800.mpls does\n"
        "      pairing           ok → FAIL\n"
        "                        00800.mpls's transcode: its video 7302.128 s "
        "against 7302.207 s predicted, 0.079 s apart\n"
        f"    {C}/extras/title_76.mkv\n"
        "    - labels            the extra: Featurette 'Upstairs Cast' for "
        "01227.mpls\n"
        "      pairing           ok → FAIL\n"
    )
    assert (
        "    (6 more copies' checks changed alike: title_77.mkv, title_78.mkv, "
        "title_79.mkv, title_80.mkv, title_81.mkv, title_82.mkv)\n"
    ) in text
    assert (
        "  operations            30 of 40 no longer planned: 8 edits, 11 renames, "
        "4 make folders, 3 writes, 4 deletes\n"
        f"    - edit              {C}/extras/title_76.mkv\n"
    ) in text


def test_brief_keeps_only_the_count(narrowed):
    text = replay.render(run(DOWNTON), brief=True)
    assert "30 of 40 no longer planned" in text
    assert "    - edit" not in text


def test_a_gate_to_automatic_fails_the_run(monkeypatch):
    """Replayed the other way: a plan recorded under the experiment, and the
    code as it is, puts the film back to automatic, which a person
    checks."""
    monkeypatch.setattr(join, "BLURAY_PAIRING_TOLERANCE", 0.05)
    experiment = run(DOWNTON, GREAT_RACE, MONTE_CARLO)
    monkeypatch.undo()
    document = run(DOWNTON, GREAT_RACE, MONTE_CARLO, baseline=experiment)
    assert document["counts"]["to_automatic"] == 1
    assert replay.failed(document)
    assert "  gate to automatic      1\n" in replay.render(document)


def test_a_rule_asking_a_measurement_never_recorded_fails_the_case(monkeypatch):
    """Classify's line between a film and an extra lowered from 40 minutes
    to 5: Downton Abbey's and The Great Race's extras would now be compared
    with their features by audio, which classify asks as it plans, and
    their cases never recorded. Replay says so rather than guess."""
    monkeypatch.setattr(classify, "FEATURE_LENGTH", 5 * 60)
    document = run(DOWNTON, GREAT_RACE, MONTE_CARLO)
    verdicts = {case["id"]: case["verdict"] for case in document["cases"]}
    assert verdicts == {
        "79-179276153586": "failed",
        "29-178977980949": "failed",
        "34-178993082181": "same",
    }
    great_race = document["cases"][1]["error"]
    assert great_race["kind"] == "unanswerable"
    assert great_race["asked"] == {
        "service": "share",
        "request": "audio overlap of import/automatic-ripping-machine/completed/"
        "movies/The-Great-Race (1965)/The-Great-Race (1965).mkv and "
        "import/automatic-ripping-machine/completed/movies/The-Great-Race (1965)/"
        "extras/title_2.mkv",
    }


# --- Against a baseline --------------------------------------------------


def test_a_baseline_shows_only_what_changed_since_it(monkeypatch):
    """Main's change (pairing within 0.06 s) in the baseline, and the
    branch's (0.04 s) on top: compared with the baseline, only what the
    branch changes shows. Downton Abbey's feature is 0.079 s from its
    prediction, unpaired at either, and `title_76.mkv` 0.052 s, paired by
    main and not by the branch."""
    monkeypatch.setattr(join, "BLURAY_PAIRING_TOLERANCE", 0.06)
    main = run(DOWNTON, GREAT_RACE, MONTE_CARLO)
    monkeypatch.setattr(join, "BLURAY_PAIRING_TOLERANCE", 0.04)
    document = run(DOWNTON, GREAT_RACE, MONTE_CARLO, baseline=main)
    verdicts = {case["id"]: case["verdict"] for case in document["cases"]}
    assert verdicts == {
        "79-179276153586": "changed",
        "29-178977980949": "same",
        "34-178993082181": "same",
    }
    pairings = [
        check
        for check in document["cases"][0]["checks"]
        if check["new"] is not None
        and check["new"]["rule"] == "pairing"
        and check["old"] is not None
        and check["old"]["passed"] != check["new"]["passed"]
    ]
    assert [check["new"]["path"] for check in pairings] == [f"{C}/extras/title_76.mkv"]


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
    case = cases.load(MONTE_CARLO)
    lacking = cases.with_(case, without=[TmdbFind("tt0064688"), TmdbMovie(38792)])
    path = tmp_path / "reelbarrow-aaaaaaaaaaaa.json"
    path.write_bytes(lacking.to_bytes())
    document = replay.replay([path], CODE)
    (failure,) = document["cases"]
    assert failure["verdict"] == "failed"
    assert failure["error"] == {
        "kind": "unanswerable",
        "asked": {"service": "tmdb", "request": "find/tt0064688"},
        "detail": "TMDB find/tt0064688 is not among the case's answers",
        "traceback": None,
    }
    assert replay.failed(document)
    assert replay.render(document).endswith(
        "failed\n"
        "  arm 34-178993082181   unanswerable: TMDB find/tt0064688 is not among "
        "the case's answers\n"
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
    plan = cases.load(MONTE_CARLO).plan.to_json()
    other = json.loads(json.dumps(plan))
    other["checks"][0]["detail"] += ", reworded"
    assert replay.verdict(plan, plan) is replay.Verdict.SAME
    assert replay.verdict(plan, other) is replay.Verdict.CHANGED


# --- The command line ---------------------------------------------------------


def test_with_no_path_it_reads_the_case_folder(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "cases" / "arm-34-178993082181"
    folder.mkdir(parents=True)
    given = cases.load(MONTE_CARLO)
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
    given = cases.load(GREAT_RACE)
    (folder / case_name(given.hash)).write_bytes(given.to_bytes())
    guarded(root)
    before = sorted(root.rglob("*"))
    monkeypatch.setenv("REELBARROW_VIDEO_ROOT", str(root))
    monkeypatch.setattr("sys.argv", ["reelbarrow", "replay", str(folder)])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    assert exited.value.code == 0
    assert sorted(root.rglob("*")) == before
