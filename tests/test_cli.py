"""`reelbarrow analyse`, `plan` and `file`, run as the pod runs them, on a
tree laid out as the share is."""

import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from reelbarrow import cli, fanart, intake, plex, run_cache, sidecars
from reelbarrow.analysis.probe import probe
from reelbarrow.case import Case, case_name
from reelbarrow.thediscdb import client as thediscdb
from reelbarrow.tmdb import client as tmdb

ARM = "import/automatic-ripping-machine"
START = datetime(2026, 9, 20, 19, 0, 21, tzinfo=UTC)
FINISH = datetime(2026, 9, 20, 21, 48, 45, tzinfo=UTC)
COMPLETED = f"{ARM}/completed/movies/A-Film (1969)"
MANIFEST = {
    "schema": 1,
    "source": "arm",
    "id": "34-178993082181",
    "state": "succeeded",
    "start_time": START.isoformat(),
    "finish_time": FINISH.isoformat(),
    "errors": None,
    "disc": {"type": "dvd", "label": "A_FILM", "crc64": "ef68a3c769a42a4f"},
    "identity": {
        field: {"value": value, "reason": "lookup"}
        for field, value in [
            ("title", "A-Film"),
            ("year", "1969"),
            ("imdb_id", "tt0064688"),
            ("kind", "movie"),
        ]
    },
    "completed": {"folder": {"path": COMPLETED}},
}
REPLIES = {
    "find/tt0064688": {"movie_results": [{"id": 38792}]},
    "movie/38792": {
        "id": 38792,
        "title": "A Film",
        "release_date": "1969-04-28",
        "runtime": 1,
        "imdb_id": "tt0064688",
    },
    "movie/38792/credits": {"cast": [], "crew": []},
    "movie/38792/images": {
        "posters": [{"file_path": "/poster.jpg", "iso_639_1": "en"}],
        "backdrops": [],
        "logos": [],
    },
}
FILM = "movies/A Film (1969) {tmdb-38792}"


class Images:
    def fetch(self, url: str) -> bytes:
        return sidecars.MAGIC[".jpg"] + url.encode()


# A line every 5 s, 12 a minute, and one line: a full subtitle track and a
# forced-only one.
FULL = "".join(
    f"{n + 1}\n00:00:{n * 5:02},000 --> 00:00:{n * 5 + 2:02},000\nline {n}\n\n"
    for n in range(12)
)
FORCED_ONLY = "1\n00:00:30,000 --> 00:00:31,000\nforeign\n\n"


@pytest.fixture
def share(tmp_path, ffmpeg, monkeypatch, guarded):
    """A one-minute film, its subtitles flagged as HandBrake leaves a DVD's,
    its raw copy written while its job ran, and its manifest; the
    environment set as the deployment sets it."""
    root = tmp_path / "video"
    guarded(root)
    (tmp_path / "full.srt").write_text(FULL)
    (tmp_path / "forced.srt").write_text(FORCED_ONLY)
    film = ffmpeg(
        "film.mkv",
        *("-f", "lavfi", "-i", "testsrc=d=60:s=32x24:r=1"),
        *("-i", str(tmp_path / "full.srt"), "-i", str(tmp_path / "forced.srt")),
        *("-map", "0", "-map", "1", "-map", "2", "-c:v", "ffv1", "-c:s", "srt"),
        *("-disposition:s:0", "default+forced", "-disposition:s:1", "forced"),
    )
    (root / COMPLETED).mkdir(parents=True)
    (root / COMPLETED / "A-Film (1969).mkv").write_bytes(film.read_bytes())
    raw = root / ARM / "raw" / "A-Film"
    raw.mkdir(parents=True)
    (raw / "B1_t00.mkv").write_bytes(film.read_bytes())
    during = (START + timedelta(hours=1)).timestamp()
    os.utime(raw / "B1_t00.mkv", (during, during))
    (root / "movies").mkdir()
    manifests = root / ARM / "manifests"
    manifests.mkdir()
    (manifests / "manifest-arm-34-178993082181.json").write_text(json.dumps(MANIFEST))
    running = {**MANIFEST, "id": "35-1", "state": "running", "finish_time": None}
    (manifests / "manifest-arm-35-1.json").write_text(json.dumps(running))
    monkeypatch.setenv("REELBARROW_VIDEO_ROOT", str(root))
    monkeypatch.setenv("REELBARROW_MANIFEST_DIR", str(manifests))
    monkeypatch.setenv("REELBARROW_TMDB_TOKEN", "eyJ-not-a-real-token")
    monkeypatch.setenv("REELBARROW_FANART_KEY", "not-a-real-key")
    monkeypatch.delenv("REELBARROW_DRY_RUN", raising=False)
    monkeypatch.setattr(tmdb, "Client", lambda token: tmdb.Recorded(REPLIES))
    monkeypatch.setattr(
        fanart, "Client", lambda key: fanart.Recorded({"movies/38792": {}})
    )
    monkeypatch.setattr(sidecars, "HttpImages", Images)
    return root


def listing(root):
    return sorted(
        (str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in root.rglob("*")
    )


def run(monkeypatch, capsys, *args: str) -> tuple[int | str | None, str, str]:
    monkeypatch.setattr(sys, "argv", ["reelbarrow", *args])
    with pytest.raises(SystemExit) as exited:
        cli.main()
    captured = capsys.readouterr()
    return exited.value.code, captured.out, captured.err


def test_analyse_prints_the_document(share, monkeypatch, capsys):
    manifest = share / ARM / "manifests" / "manifest-arm-34-178993082181.json"
    code, out, _ = run(monkeypatch, capsys, "analyse", str(manifest))
    document = json.loads(out)
    assert code == 0
    assert document["completed"]["path"] == COMPLETED
    assert [f["found"] for f in document["raw"]] == ["written_during_run"]


def test_plan_with_no_path_plans_every_manifest_but_the_running(
    share, monkeypatch, capsys
):
    code, out, _ = run(monkeypatch, capsys, "plan", "--json")
    (plan,) = json.loads(out)
    assert code == 0
    assert plan["id"] == "34-178993082181"
    assert plan["gate"] == "automatic", plan["checks"]
    edit, folder = plan["operations"][:2]
    assert edit == {
        "op": "edit",
        "path": f"{COMPLETED}/A-Film (1969).mkv",
        "reason": "the feature's identity and its subtitles' flags, inside the file",
        "title": "A Film",
        "tags": [
            {
                "level": 50,
                "type": "MOVIE",
                "simple": {
                    "TITLE": "A Film",
                    "DATE_RELEASED": "1969-04-28",
                    "IMDB": "tt0064688",
                    "TMDB": "movie/38792",
                },
            }
        ],
        "subtitles": [
            {
                "track": 1,
                "forced": False,
                "reason": "a full track, forced: 12 events, 12.0 a minute",
            }
        ],
    }
    assert folder["path"] == "movies/A Film (1969) {tmdb-38792}"


def test_plan_prints_each_plan_for_a_person(share, monkeypatch, capsys):
    code, out, _ = run(monkeypatch, capsys, "plan")
    assert code == 0
    assert "arm 34-178993082181: automatic" in out
    assert "arm 35-1: running, not planned yet" in out


# A content hash recorded as ripped: the gatherer asks TheDiscDB about it.
HASH = "5D5FFEDB6C9BD3BFFA71032EA077FE0D"
UNKNOWN = {"data": {"mediaItems": {"nodes": []}}}


def hashed(share: Path) -> None:
    path = share / ARM / "manifests" / "manifest-arm-34-178993082181.json"
    manifest = json.loads(json.dumps(MANIFEST))
    manifest["disc"]["thediscdb_content_hash"] = HASH
    path.write_text(json.dumps(manifest))


def test_plan_asks_theDiscDB_and_plans_from_its_reply(share, monkeypatch, capsys):
    """Its reply is among the case's answers, which the plan reads."""
    hashed(share)
    monkeypatch.setattr(
        thediscdb, "Client", lambda: thediscdb.Recorded({HASH: UNKNOWN})
    )
    code, out, _ = run(monkeypatch, capsys, "plan", "--json")
    (plan,) = json.loads(out)
    assert code == 0
    (asked,) = [check for check in plan["checks"] if check["rule"] == "thediscdb"]
    assert asked["passed"], asked


def disc_recorded_as(tmdb_id: str) -> dict:
    """TheDiscDB's reply for the share's disc, its release recorded as
    TMDB `tmdb_id`'s film."""
    disc = {"slug": "disc", "contentHash": HASH, "titles": []}
    item = {
        "title": "A Film",
        "year": 1969,
        "externalids": {"tmdb": tmdb_id},
        "releases": [{"slug": "release", "discs": [disc]}],
    }
    return {"data": {"mediaItems": {"nodes": [item]}}}


def test_theDiscDB_corrected_files_a_review_on_the_next_run(
    share, tmp_path, monkeypatch, capsys
):
    """A review TheDiscDB's data held, corrected there: the next run asks
    it again, as a new process with nothing cached, and files. Nothing
    from one run carries a reply into the next. Each run asks TheDiscDB
    once, the check before filing answered from the run's cache."""
    hashed(share)
    cases = tmp_path / "cases"
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(cases))
    replies = [disc_recorded_as("1"), disc_recorded_as("38792")]
    asked = []

    def reply(request: httpx.Request) -> httpx.Response:
        asked.append(request)
        return httpx.Response(200, json=replies[0])

    # A subclass, so the live client, its trimming, and its run cache are
    # the ones asked.
    class FakeTheDiscDb(thediscdb.Client):
        def __init__(self):
            super().__init__(transport=httpx.MockTransport(reply))

    monkeypatch.setattr(thediscdb, "Client", FakeTheDiscDb)
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0
    assert "arm 34-178993082181: review" in out
    assert "TheDiscDB's release records are of TMDB 1, not 38792" in out

    replies.pop(0)
    run_cache.clear()  # the next run, a new process
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0
    assert "arm 34-178993082181: dry_run" in out
    assert len(asked) == 2
    held, filed = (Case.read(p.read_bytes()) for p in kept(cases))
    assert {held.plan.gate, filed.plan.gate} == {"review", "automatic"}


def test_theDiscDB_failing_leaves_its_unit_unplanned_and_says_why(
    share, monkeypatch, capsys
):
    """Not an answer, so nothing is planned from it; the other manifests
    are planned, and the run fails."""
    hashed(share)
    monkeypatch.setattr(thediscdb, "Client", lambda: thediscdb.Recorded({}))
    code, out, err = run(monkeypatch, capsys, "plan")
    assert code == 1
    assert f"arm 34-178993082181: no recorded reply for {HASH}" in err
    assert "arm 35-1: running, not planned yet" in out


def test_a_provider_down_fails_that_run_and_the_next_plans_it_again(
    share, tmp_path, monkeypatch, capsys
):
    """The error policy: a service that doesn't answer is no answer, so
    the unit is left unplanned and the night's run fails, which alerts.
    Nothing of it is kept, so the next run, the retry, plans it afresh."""
    cases = tmp_path / "cases"
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(cases))
    monkeypatch.setattr(tmdb, "Client", lambda token: tmdb.Recorded({}))
    code, _, err = run(monkeypatch, capsys, "file")
    assert code == 1
    assert "arm 34-178993082181: no recorded reply to find/tt0064688" in err
    assert kept(cases) == []

    run_cache.clear()  # the next run, a new process
    monkeypatch.setattr(tmdb, "Client", lambda token: tmdb.Recorded(REPLIES))
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0, out
    assert "arm 34-178993082181: dry_run" in out


def test_a_planner_that_never_settles_fails_the_run(share, monkeypatch, capsys):
    """A planner bug, its loop stopped by a guard: the unit is left
    unplanned, the rest planned, and the run fails, so it alerts."""
    from reelbarrow import gather

    def unsettled(self, evidence):
        raise gather.Unsettled("a need answered and asked again", [])

    monkeypatch.setattr(gather.Gatherer, "settle", unsettled)
    code, out, err = run(monkeypatch, capsys, "file")
    assert code == 1
    assert "arm 34-178993082181: the planner: a need answered and asked again" in err
    assert "arm 35-1: running, not planned yet" in out


def trailing_space_job(share, monkeypatch, *, listed: bool) -> None:
    """Job 119's shape: a failed job whose manifest records a raw folder
    named with a trailing space, which SMB answers with EIO whether or not
    it is there. `listed`: its parent lists the name, as Samba would one
    made on the fileserver, under a mangled name."""
    failed = {
        **MANIFEST,
        "id": "33-1",
        "state": "failed",
        "completed": None,
        "raw": {
            "form": "mkv-titles",
            "folder": {"path": f"{ARM}/raw/A-Film "},
            "check": {"sizes": "passed", "hashes": "passed"},
            "problems": [],
        },
    }
    path = share / ARM / "manifests" / "manifest-arm-33-1.json"
    path.write_text(json.dumps(failed))
    real = Path.is_dir

    def is_dir(self, **kwargs):
        if self.name.endswith(" "):
            raise OSError(5, "Input/output error", str(self))
        return real(self, **kwargs)

    monkeypatch.setattr(Path, "is_dir", is_dir)
    if listed:
        real_listdir = intake.os.listdir
        monkeypatch.setattr(
            intake.os, "listdir", lambda path: [*real_listdir(path), "A-Film "]
        )


def test_a_recorded_folder_the_share_wont_tell_of_goes_to_review(
    share, monkeypatch, capsys
):
    """Its parent lists it, so it may hold files: not a leftover to delete,
    and review."""
    trailing_space_job(share, monkeypatch, listed=True)
    code, out, _ = run(monkeypatch, capsys, "plan", "--json")
    plans = {plan["id"]: plan for plan in json.loads(out)}
    assert code == 0
    assert plans["33-1"]["gate"] == "review"
    assert plans["33-1"]["operations"] == []
    (recorded,) = [c for c in plans["33-1"]["checks"] if c["rule"] == "recorded paths"]
    assert recorded["detail"] == (
        f"the share won't say whether these are there: {ARM}/raw/A-Film "
    )
    assert plans["34-178993082181"]["gate"] == "automatic"


def test_a_recorded_folder_never_made_leaves_nothing(share, monkeypatch, capsys):
    """Its parent doesn't list it: ARM's `mkdir` failed on the name, so it
    never was, and the failed job left nothing."""
    trailing_space_job(share, monkeypatch, listed=False)
    code, out, _ = run(monkeypatch, capsys, "plan", "--json")
    plans = {plan["id"]: plan for plan in json.loads(out)}
    assert code == 0
    assert plans["33-1"]["gate"] == "automatic"
    assert plans["33-1"]["operations"] == []
    (left,) = plans["33-1"]["checks"]
    assert (left["rule"], left["passed"]) == ("nothing left", True)


def test_a_unit_the_share_refuses_to_measure_is_left_unplanned(
    share, monkeypatch, capsys
):
    """A refusal part way through measuring, which the analysis doesn't
    record: that unit says why, the others are planned, and the run
    fails."""
    from reelbarrow import intake

    refused = {**MANIFEST, "id": "33-1"}
    path = share / ARM / "manifests" / "manifest-arm-33-1.json"
    path.write_text(json.dumps(refused))
    real = intake.locate

    def locate(job, video_root, raw_index):
        if job.id == "33-1":
            raise OSError(5, "Input/output error", f"{video_root}/{ARM}/raw/A-Film ")
        return real(job, video_root, raw_index)

    monkeypatch.setattr(intake, "locate", locate)
    code, out, err = run(monkeypatch, capsys, "plan")
    assert code == 1
    assert "arm 33-1: unmeasured: [Errno 5] Input/output error" in err
    assert "arm 34-178993082181: automatic" in out


def test_plan_needs_tmdb(share, monkeypatch, capsys):
    monkeypatch.delenv("REELBARROW_TMDB_TOKEN")
    code, _, err = run(monkeypatch, capsys, "plan")
    assert code == 2
    assert "REELBARROW_TMDB_TOKEN" in err


def test_plan_changes_nothing_on_the_share(share, monkeypatch, capsys):
    before = listing(share)
    run(monkeypatch, capsys, "plan")
    assert listing(share) == before


# `reelbarrow file`: in dry run, as the deployed pod runs it, and live.


def test_file_in_dry_run_reports_every_change_refused(share, monkeypatch, capsys):
    before = listing(share)
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0
    assert out.startswith("Dry run: every change is refused.")
    assert "arm 34-178993082181: dry_run" in out
    assert f"refused  edit          {COMPLETED}/A-Film (1969).mkv" in out
    assert f"refused  make_folder   {FILM}" in out
    assert "refused  case" in out
    assert f"refused  plex_scan     {FILM}" in out
    assert "arm 35-1: running, not planned yet" in out
    assert listing(share) == before


def test_file_as_json_gives_each_plan_and_its_report(share, monkeypatch, capsys):
    code, out, _ = run(monkeypatch, capsys, "file", "--json")
    (filed,) = json.loads(out)
    assert code == 0
    assert filed["plan"]["gate"] == "automatic"
    assert filed["report"]["result"] == "dry_run"
    outcomes = {step["outcome"] for step in filed["report"]["steps"][1:]}
    assert outcomes <= {"refused", "skipped"}


def test_file_leaves_a_plan_for_review_alone(share, monkeypatch, capsys):
    longer = {**REPLIES, "movie/38792": {**REPLIES["movie/38792"], "runtime": 2}}
    monkeypatch.setattr(tmdb, "Client", lambda token: tmdb.Recorded(longer))
    monkeypatch.setenv("REELBARROW_DRY_RUN", "false")
    monkeypatch.setenv("REELBARROW_PLEX_URL", "http://plex:32400")
    monkeypatch.setenv("REELBARROW_PLEX_TOKEN", "not-a-real-token")
    monkeypatch.setenv("REELBARROW_PLEX_PATHS", '{"movies": "/data/movies"}')
    before = listing(share)
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0
    assert "arm 34-178993082181: review" in out
    assert "left for review" in out
    assert listing(share) == before


def test_file_needs_fanart_tv(share, monkeypatch, capsys):
    monkeypatch.delenv("REELBARROW_FANART_KEY")
    code, _, err = run(monkeypatch, capsys, "file")
    assert code == 2
    assert "REELBARROW_FANART_KEY" in err


def test_file_live_needs_plex(share, monkeypatch, capsys):
    monkeypatch.setenv("REELBARROW_DRY_RUN", "false")
    before = listing(share)
    code, _, err = run(monkeypatch, capsys, "file")
    assert code == 2
    for name in ("PLEX_URL", "PLEX_TOKEN", "PLEX_PATHS"):
        assert f"REELBARROW_{name} is not set" in err
    assert listing(share) == before


def test_file_live_files_the_film_and_scans_it(share, monkeypatch, capsys):
    scanned = []

    def reply(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/library/sections":
            directory = {"key": "1", "Location": [{"path": "/data/movies"}]}
            return httpx.Response(
                200, json={"MediaContainer": {"Directory": [directory]}}
            )
        scanned.append(request.url.params["path"])
        return httpx.Response(200)

    # A subclass, not a function: the CLI imports the executor lazily, and a
    # module first imported under this patch binds whatever `Plex` is then.
    class FakePlex(plex.Plex):
        def __init__(self, *args):
            super().__init__(*args, transport=httpx.MockTransport(reply))

    monkeypatch.setattr(plex, "Plex", FakePlex)
    monkeypatch.setenv("REELBARROW_DRY_RUN", "false")
    monkeypatch.setenv("REELBARROW_PLEX_URL", "http://plex:32400")
    monkeypatch.setenv("REELBARROW_PLEX_TOKEN", "not-a-real-token")
    monkeypatch.setenv("REELBARROW_PLEX_PATHS", '{"movies": "/data/movies"}')

    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0, out
    assert out.startswith("Filing is live.")
    assert "arm 34-178993082181: filed" in out
    # The film carries its identity, set before it moved.
    filed = probe(share / FILM / "A Film (1969).mkv")
    assert filed.tags["title"] == "A Film"
    assert {
        name: filed.tags.get(f"MOVIE/{name}")
        for name in ("TITLE", "DATE_RELEASED", "IMDB", "TMDB")
    } == {
        "TITLE": "A Film",
        "DATE_RELEASED": "1969-04-28",
        "IMDB": "tt0064688",
        "TMDB": "movie/38792",
    }
    assert "done     edit " in out
    # Its full subtitle track forced no longer, still default; the
    # forced-only one as it was.
    assert [(s.default, s.forced) for s in filed.of_type("subtitle")] == [
        (True, False),
        (False, True),
    ]
    assert (share / FILM / "poster.jpg").exists()
    assert not (share / COMPLETED).exists()
    assert scanned == [f"/data/{FILM}"]
    (record,) = share.rglob("reelbarrow-*.json")
    assert record.parent == share / FILM
    document = json.loads(record.read_text())
    assert document["result"] == "filed"
    # Planning's replies in the evidence and filing's in the outcome, from
    # the unit's one client.
    filed = Case.read(record.read_bytes())
    assert filed.tmdb_requests == {"find/tt0064688", "movie/38792"}
    assert {*filed.tmdb_requests, *document["sidecar_replies"]["tmdb"]} == set(REPLIES)
    assert document["analysis"]["id"] == "34-178993082181"
    # Named for what the plan was made from, which the file holds.
    assert record.name == case_name(Case.read(record.read_bytes()).hash)

    # A second run finds none of the manifest's files left on the share,
    # so it has nothing to do. No case folder is set, so nothing records
    # where they went: gone, which is still nothing left.
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0, out
    assert "arm 34-178993082181" not in out.split("Nothing left:")[0]
    assert out.rstrip().endswith("Nothing left: 1 gone (arm 34).")


# REELBARROW_CASE_DIR: a case for every plan made, in dry run too.

EMPTIED = f"{ARM}/completed/movies/A-Failure (1970)"


def failed(share: Path) -> None:
    """A failed job whose completed folder is empty: its plan deletes the
    folder and files nothing."""
    manifest = {
        **MANIFEST,
        "id": "36-1",
        "state": "failed",
        "errors": "MakeMKV failed",
        # Its own disc and day, so no raw copy of the share's is its.
        "start_time": (START + timedelta(days=1)).isoformat(),
        "finish_time": (FINISH + timedelta(days=1)).isoformat(),
        "disc": {"type": "dvd", "label": "A_FAILURE", "crc64": "0123456789abcdef"},
        "completed": {"folder": {"path": EMPTIED}},
    }
    (share / EMPTIED).mkdir(parents=True)
    # As the job left it: changed since, it would be a later job's.
    left = (START + timedelta(days=1)).timestamp()
    os.utime(share / EMPTIED, (left, left))
    path = share / ARM / "manifests" / "manifest-arm-36-1.json"
    path.write_text(json.dumps(manifest))


def kept(folder: Path) -> list[Path]:
    return sorted(folder.rglob("reelbarrow-*.json"))


def live(monkeypatch) -> None:
    monkeypatch.setenv("REELBARROW_DRY_RUN", "false")
    monkeypatch.setenv("REELBARROW_PLEX_URL", "http://plex:32400")
    monkeypatch.setenv("REELBARROW_PLEX_TOKEN", "not-a-real-token")
    monkeypatch.setenv("REELBARROW_PLEX_PATHS", '{"movies": "/data/movies"}')


def test_plan_keeps_a_case_for_each_plan_and_none_again(
    share, tmp_path, monkeypatch, capsys
):
    """In dry run, and a second run with nothing changed writes none."""
    failed(share)
    cases = tmp_path / "cases"
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(cases))
    before = listing(share)
    code, _, _ = run(monkeypatch, capsys, "plan")
    assert code == 0
    found = kept(cases)
    assert [p.parent.name for p in found] == ["arm-34-178993082181", "arm-36-1"]
    for path in found:
        case = Case.read(path.read_bytes())
        assert path.name == case_name(case.hash)
        assert case.result is None
    times = [p.stat().st_mtime_ns for p in found]

    code, _, _ = run(monkeypatch, capsys, "plan")
    assert code == 0
    assert kept(cases) == found
    assert [p.stat().st_mtime_ns for p in found] == times
    assert listing(share) == before


def test_the_case_folder_may_be_under_the_video_root(
    share, guarded, monkeypatch, capsys
):
    """Where it is set, it is written, in dry run too, by the case folder's
    module alone: the library isn't."""
    cases = share / "reelbarrow-cases"
    for made in guarded.guards:
        made.allow("case_folder.py", cases)
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(cases))
    code, _, _ = run(monkeypatch, capsys, "file")
    assert code == 0
    (path,) = kept(cases)
    assert Case.read(path.read_bytes()).result is None
    assert kept(share / "movies") == []


def test_a_name_shared_with_other_evidence_fails_the_run(
    share, tmp_path, monkeypatch, capsys
):
    """The first case kept as it was, the unit unplanned, and the file and
    the case it holds named. Planning reads the unit's earlier cases for
    their measurements, so it is found there, before the plan's case is
    kept. The other manifests are planned and kept regardless, and the run
    fails."""
    cases = tmp_path / "cases"
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(cases))
    run(monkeypatch, capsys, "plan")
    (path,) = kept(cases)
    failed(share)
    other = json.loads(path.read_text())
    other["answers"].append(
        {
            "need": {"kind": "tmdb_find", "imdb_id": "tt1"},
            "given": {"movie_results": []},
        }
    )
    path.write_text(json.dumps(other))

    before = listing(share)
    code, out, err = run(monkeypatch, capsys, "file")
    assert code == 1
    assert f"arm 34-178993082181: {path} holds the case" in err
    assert json.loads(path.read_text()) == other
    # The failed job's plan, refused in dry run, and its case kept.
    assert "arm 36-1: dry_run" in out
    assert [p.parent.name for p in kept(cases)] == [
        "arm-34-178993082181",
        "arm-36-1",
    ]
    assert listing(share) == before


def test_a_deletion_with_the_case_folder_set_keeps_its_case_there(
    share, tmp_path, monkeypatch, capsys
):
    """A failed job's empty folder, deleted live: its case, rewritten with
    what was done, and nothing new on the share."""
    failed(share)
    cases = tmp_path / "cases"
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(cases))
    live(monkeypatch)
    monkeypatch.setattr(tmdb, "Client", lambda token: tmdb.Recorded({}))
    run(
        monkeypatch,
        capsys,
        "file",
        str(share / ARM / "manifests" / "manifest-arm-36-1.json"),
    )
    (path,) = kept(cases)
    case = Case.read(path.read_bytes())
    assert case.result == "filed"
    assert case.steps is not None
    assert [(s.step, s.outcome) for s in case.steps] == [("delete_folder", "done")]
    assert not (share / EMPTIED).exists()
    assert kept(share) == []


def test_a_deletion_with_no_case_folder_says_no_case_was_kept(
    share, monkeypatch, capsys
):
    failed(share)
    monkeypatch.delenv("REELBARROW_CASE_DIR", raising=False)
    manifest = str(share / ARM / "manifests" / "manifest-arm-36-1.json")
    code, out, _ = run(monkeypatch, capsys, "file", manifest)
    assert code == 0
    assert (
        "would delete 1 folder; no case would be kept (REELBARROW_CASE_DIR unset)"
        in out
    )

    live(monkeypatch)
    code, out, _ = run(monkeypatch, capsys, "file", manifest)
    assert code == 0
    assert "deleted 1 folder; no case kept (REELBARROW_CASE_DIR unset)" in out
    assert not (share / EMPTIED).exists()
    assert kept(share) == []


def test_a_filing_keeps_the_same_bytes_in_the_library_and_the_case_folder(
    share, tmp_path, monkeypatch, capsys
):
    cases = tmp_path / "cases"
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(cases))
    live(monkeypatch)
    monkeypatch.setattr(plex.Plex, "scan", lambda self, folder: "scanned")
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0, out
    (library,) = kept(share)
    (folder,) = kept(cases)
    assert library.name == folder.name
    assert library.read_bytes() == folder.read_bytes()
    assert Case.read(folder.read_bytes()).result == "filed"


def test_a_filed_unit_plans_nothing_left_filed_on_the_next_run(
    share, tmp_path, monkeypatch, capsys
):
    """Filed, its files gone from `import/`: the next run finds the case
    that filed it, lists it apart as nothing left, and carries nothing out.
    `--json` gives its plan in full."""
    cases = tmp_path / "cases"
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(cases))
    live(monkeypatch)
    monkeypatch.setattr(plex.Plex, "scan", lambda self, folder: "scanned")
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0, out
    (filed,) = kept(cases)

    before = listing(share)
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0, out
    assert "arm 34-178993082181" not in out.split("Nothing left:")[0]
    assert out.rstrip().endswith("Nothing left: 1 filed (arm 34).")
    assert listing(share) == before
    again = [p for p in kept(cases) if p != filed]
    (case,) = [Case.read(p.read_bytes()) for p in again]
    assert case.plan.nothing_left
    assert f"case {filed.stem} carried this manifest out" in case.plan.checks[0].detail

    code, out, _ = run(monkeypatch, capsys, "file", "--json")
    (document,) = json.loads(out)
    assert document["plan"]["checks"][0]["rule"] == "nothing left"
    assert document["report"] is None

    code, out, _ = run(monkeypatch, capsys, "plan")
    assert code == 0
    assert "Nothing left: 1 filed (arm 34).\n" in out
