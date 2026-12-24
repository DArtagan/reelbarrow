"""Measurements answered from earlier cases (*Plans and their evidence*,
in the design): each case a run meets, run as the pod runs `plan` and
`file`, on a share whose media is real, so what is read is what a run
would read.

What a run reads is counted by the tools it starts: `analysis.tools` is
the one place a measurement starts one (`test_write_guard.py`), so every
probe, stream hashes, and subtitle count passes through its `subprocess`, and
nothing else does.
"""

import json
import os
import shutil

import pytest
from test_cli import ARM, COMPLETED, live, run

from reelbarrow import plex, run_cache
from reelbarrow.analysis import tools
from reelbarrow.case import Case

# `test_cli`'s `share`: a one-minute film, its raw MKV, and its manifest.
pytest_plugins = ["test_cli"]

FILM = f"{COMPLETED}/A-Film (1969).mkv"
RAW = f"{ARM}/raw/A-Film"
MKV = f"{RAW}/B1_t00.mkv"


@pytest.fixture
def reads(monkeypatch) -> list[tuple[str, str]]:
    """Each tool the run starts, as (tool, the share path it reads): the
    path is the argument after `-i`, or else the last."""
    started: list[tuple[str, str]] = []
    real = tools.subprocess.run

    def counted(command, *args, **kwargs):
        given = list(command)
        path = given[given.index("-i") + 1] if "-i" in given else given[-1]
        started.append((given[0], path))
        return real(command, *args, **kwargs)

    monkeypatch.setattr(tools.subprocess, "run", counted)
    return started


@pytest.fixture
def cases(tmp_path, monkeypatch):
    folder = tmp_path / "cases"
    monkeypatch.setenv("REELBARROW_CASE_DIR", str(folder))
    return folder


def next_run(reads: list) -> None:
    """A new process: the run's measurements forgotten, its reads counted
    afresh."""
    run_cache.clear()
    reads.clear()


def read_files(reads: list, root) -> set[str]:
    """The share paths the run's tools read, relative to `root`."""
    return {
        os.path.relpath(path, root) for _, path in reads if path.startswith(str(root))
    }


def last_line(out: str) -> str:
    return out.rstrip().splitlines()[-1]


def test_nothing_changed_measures_nothing(share, cases, reads, monkeypatch, capsys):
    """A run straight after another measures no video and no disc, plans
    alike, and says nothing of measuring: a run that read nothing ends
    with its plans."""
    code, out, _ = run(monkeypatch, capsys, "plan")
    assert code == 0, out
    assert read_files(reads, share) == {FILM, MKV}
    assert "measured  2 of 2 videos and 1 of 1 disc: 3 new" in out
    assert last_line(out) == "Measured 2 of 2 videos and 1 of 1 disc."
    (first,) = sorted(cases.rglob("reelbarrow-*.json"))

    next_run(reads)
    code, again, _ = run(monkeypatch, capsys, "plan")
    assert code == 0, again
    assert reads == []
    assert "measured" not in again.lower()
    # The same evidence, so the same case, kept once.
    assert sorted(cases.rglob("reelbarrow-*.json")) == [first]


def test_no_case_folder_measures_every_run(share, reads, monkeypatch, capsys):
    """Unset, nothing is kept between runs, so each measures its unit."""
    monkeypatch.delenv("REELBARROW_CASE_DIR", raising=False)
    run(monkeypatch, capsys, "plan")
    next_run(reads)
    code, out, _ = run(monkeypatch, capsys, "plan")
    assert code == 0, out
    assert read_files(reads, share) == {FILM, MKV}
    assert last_line(out) == "Measured 2 of 2 videos and 1 of 1 disc."


def test_a_rewritten_manifest_measures_nothing(
    share, cases, reads, monkeypatch, capsys
):
    """The exporter rewriting a manifest, its files unchanged: the plan
    reads the new manifest, and nothing is measured."""
    run(monkeypatch, capsys, "plan")
    path = share / ARM / "manifests" / "manifest-arm-34-178993082181.json"
    manifest = json.loads(path.read_text())
    manifest["errors"] = "a note added since"
    path.write_text(json.dumps(manifest))

    next_run(reads)
    code, out, _ = run(monkeypatch, capsys, "plan")
    assert code == 0, out
    assert reads == []
    newest = max(cases.rglob("reelbarrow-*.json"), key=lambda p: p.stat().st_mtime)
    assert Case.read(newest.read_bytes()).manifest.errors == "a note added since"


def test_a_replaced_transcode_is_measured_alone(
    share, cases, reads, monkeypatch, capsys, ffmpeg
):
    """Only that transcode is measured, as job 78's re-encode would have
    been, and its plan is the plan of the unit measured whole."""
    run(monkeypatch, capsys, "plan")
    film = share / FILM
    replaced = ffmpeg(
        "replaced.mkv",
        *("-f", "lavfi", "-i", "testsrc=d=60:s=32x24:r=2"),
        *("-c:v", "ffv1"),
    )
    shutil.copyfile(replaced, film)

    next_run(reads)
    code, out, _ = run(monkeypatch, capsys, "plan", "--json")
    assert code == 0, out
    assert read_files(reads, share) == {FILM}
    (cached,) = [p for p in json.loads(out) if p["id"] == "34-178993082181"]
    assert cached["measured"] == {FILM: "changed"}

    # Measured whole, with no earlier case to answer from.
    monkeypatch.delenv("REELBARROW_CASE_DIR")
    next_run(reads)
    code, out, _ = run(monkeypatch, capsys, "plan", "--json")
    (whole,) = [p for p in json.loads(out) if p["id"] == "34-178993082181"]
    assert {**whole, "measured": None} == {**cached, "measured": None}


def test_a_raw_folder_gaining_a_file_reads_its_disc_again(
    share, cases, reads, monkeypatch, capsys
):
    run(monkeypatch, capsys, "plan")
    (share / RAW / "notes.txt").write_text("a file the raw folder gained")

    next_run(reads)
    code, out, _ = run(monkeypatch, capsys, "plan", "--json")
    assert code == 0, out
    (planned,) = [p for p in json.loads(out) if p["id"] == "34-178993082181"]
    # Its disc read again, which reads no media here; its MKV unchanged.
    assert planned["measured"] == {RAW: "changed"}
    assert read_files(reads, share) == set()


def test_a_failed_measurement_is_measured_again(
    share, cases, reads, monkeypatch, capsys
):
    """A file that couldn't be measured is measured on the next run, as a
    service that didn't answer is asked again."""
    (share / COMPLETED / "title_2.mkv").write_bytes(b"not matroska")
    run(monkeypatch, capsys, "plan")

    next_run(reads)
    _, out, _ = run(monkeypatch, capsys, "plan")
    assert read_files(reads, share) == {f"{COMPLETED}/title_2.mkv"}
    assert "measured  1 of 3 videos: 1 failed last time" in out


def test_a_measurement_by_older_code_is_measured_again(
    share, cases, reads, monkeypatch, capsys
):
    """Raising `MEASURE_VERSION` measures every file afresh, once."""
    from reelbarrow import analyse, needs

    run(monkeypatch, capsys, "plan")
    monkeypatch.setattr(analyse, "MEASURE_VERSION", analyse.MEASURE_VERSION + 1)
    monkeypatch.setattr(needs, "MEASURE_VERSION", analyse.MEASURE_VERSION)
    from reelbarrow import answerers

    monkeypatch.setattr(answerers, "MEASURE_VERSION", analyse.MEASURE_VERSION)

    next_run(reads)
    _, out, _ = run(monkeypatch, capsys, "plan")
    assert read_files(reads, share) == {FILM, MKV}
    assert "3 measured by older code" in out


# The check before filing: what came from an earlier case is measured
# afresh, in dry run too; what this run measured isn't measured twice.


def test_a_plan_from_earlier_cases_is_measured_afresh_before_filing(
    share, cases, reads, monkeypatch, capsys
):
    run(monkeypatch, capsys, "plan")

    next_run(reads)
    code, out, _ = run(monkeypatch, capsys, "file", "--json")
    assert code == 0, out
    (document,) = [d for d in json.loads(out) if d["plan"]["id"] == "34-178993082181"]
    assert document["measured"] == {}
    assert document["measured_again"] == sorted([RAW, FILM, MKV])
    assert read_files(reads, share) == {FILM, MKV}
    (basis,) = [s for s in document["report"]["steps"] if s["step"] == "basis"]
    assert basis["outcome"] == "done"
    assert basis["detail"].endswith(
        "; measured again: 2 videos and 1 disc from earlier cases"
    )


def test_a_plan_measured_this_run_is_not_measured_again(
    share, cases, reads, monkeypatch, capsys
):
    code, out, _ = run(monkeypatch, capsys, "file", "--json")
    assert code == 0, out
    (document,) = [d for d in json.loads(out) if d["plan"]["id"] == "34-178993082181"]
    assert document["measured_again"] == []
    (basis,) = [s for s in document["report"]["steps"] if s["step"] == "basis"]
    assert "measured again" not in basis["detail"]
    # The run read no more than planning alone reads: nothing again before
    # filing.
    filing = sorted(reads)
    monkeypatch.delenv("REELBARROW_CASE_DIR")
    next_run(reads)
    run(monkeypatch, capsys, "plan")
    assert filing == sorted(reads)


def test_the_text_report_counts_what_was_measured_again(
    share, cases, reads, monkeypatch, capsys
):
    run(monkeypatch, capsys, "plan")
    next_run(reads)
    code, out, _ = run(monkeypatch, capsys, "file")
    assert code == 0, out
    assert last_line(out) == (
        "Measured 0 of 2 videos and 0 of 1 disc, and 3 again before filing; "
        "the rest from earlier cases."
    )


def test_a_measurement_that_differs_at_the_check_stops_the_filing(
    share, cases, reads, monkeypatch, capsys
):
    """A file whose content changed without its size or time changing: the
    earlier case's stream hashes differ from today's, so the filing stops as
    `basis_changed`, naming it, and nothing moves."""
    run(monkeypatch, capsys, "plan")
    (path,) = cases.rglob("reelbarrow-*.json")
    document = json.loads(path.read_text())
    for answer in document["answers"]:
        if answer["need"]["kind"] == "stream_hashes":
            answer["given"]["measured"]["streams"][0]["sha256"] = "0" * 64
    tampered = Case.read(json.dumps(document))
    path.unlink()
    path.with_name(f"reelbarrow-{tampered.hash}.json").write_bytes(tampered.to_bytes())

    live(monkeypatch)
    monkeypatch.setattr(plex.Plex, "scan", lambda self, folder: "scanned")
    next_run(reads)
    _, out, _ = run(monkeypatch, capsys, "file", "--json")
    (document,) = [d for d in json.loads(out) if d["plan"]["id"] == "34-178993082181"]
    assert document["report"]["result"] == "basis_changed"
    (basis,) = document["report"]["steps"]
    assert f"{FILM}'s stream hashes, measured again" in basis["detail"]
    assert (share / FILM).exists()
