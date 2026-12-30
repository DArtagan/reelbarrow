"""The executor, carrying out a DVD film's plan on a synthetic share built
from its fixture, `dvd-film-raw-unrecorded` (`cases.build`), live and in
dry run.

The fixtures table's row: *Monte Carlo or Bust! (1969) {tmdb-38792}*, film
only, its sidecars, `raw/` holding the disc's folder with `disc.json` and the
case, and nothing left behind of the job in `completed/` or `raw/`.

The case's files are sparse placeholders, with nothing for mkvpropedit to
edit, so the writer's edit is a stand-in here (`edited`); `test_edit` and
`test_cli` edit real MKVs.
"""

import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import cases
import httpx
import pytest

from reelbarrow import replay
from reelbarrow.analyse import File, Folder, Subfolder
from reelbarrow.case import (
    CASE_SCHEMA_FILE,
    Case,
    Outcome,
    Result,
    case_name,
    case_schema,
)
from reelbarrow.disc_record import DiscRecord
from reelbarrow.executor import (
    Executor,
    Refused,
    Writer,
    WriterError,
    _entries_changed,
    film_folder,
    render_report,
)
from reelbarrow.library import ShareLibrary
from reelbarrow.model import (
    FilmKey,
    Gate,
    MakeFolder,
    Plan,
    Rename,
    ServiceError,
    SubtitleFlags,
    TargetTags,
)
from reelbarrow.needs import LibraryEntry, TmdbMovie
from reelbarrow.plex import Plex
from reelbarrow.sidecars import MAGIC, Sources
from reelbarrow.stages.lay_out import ARTWORK

ARM = "import/automatic-ripping-machine"
COMPLETED = (
    f"{ARM}/completed/movies/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969)"
)
RAW = f"{ARM}/raw/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies"
FOLDER = "movies/Monte Carlo or Bust! (1969) {tmdb-38792}"
DISC = f"{FOLDER}/raw/THOSE_DARING_YOUNG_MEN {{dvd-ef68a3c769a42a4f}}"
FILM = f"{FOLDER}/Monte Carlo or Bust! (1969).mkv"
NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)


class Images:
    """Artwork by its URL: the format its name says, and nothing else."""

    def __init__(self) -> None:
        self.fetched: list[str] = []

    def fetch(self, url: str) -> bytes:
        self.fetched.append(url)
        return MAGIC[PurePosixPath(url).suffix] + url.encode()


class PlexServer:
    """Plex's two requests: its sections, and a partial scan.

    Its locations are paths inside Plex's own container, not on the share:
    the deployment's Plex mounts the share's `movies` at `/data/movies`. The
    executor is told that mapping (`REELBARROW_PLEX_PATHS`), and these are
    this test's copy of it.
    """

    def __init__(self) -> None:
        self.scanned: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/library/sections":
            directories = [
                {"key": "1", "Location": [{"path": "/data/movies"}]},
                {"key": "2", "Location": [{"path": "/data/shows"}]},
            ]
            return httpx.Response(
                200, json={"MediaContainer": {"Directory": directories}}
            )
        if request.url.path == "/library/sections/1/refresh":
            self.scanned.append(request)
            return httpx.Response(200)
        return httpx.Response(404)


FEATURE = f"{COMPLETED}/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969).mkv"
TAGS = [
    TargetTags(
        level=50,
        type="MOVIE",
        simple={
            "TITLE": "Monte Carlo or Bust!",
            "DATE_RELEASED": "1969-04-28",
            "IMDB": "tt0064688",
            "TMDB": "movie/38792",
        },
    )
]


@pytest.fixture(autouse=True)
def edited(
    monkeypatch,
) -> list[tuple[str, str, list[TargetTags], list[SubtitleFlags]]]:
    """The writer's edit, refused in dry run as the writer's own is, and
    otherwise only recorded."""
    calls = []

    def edit(self, path, title, tags, subtitles=()):
        self._refuse_in_dry_run()
        calls.append((path, title, list(tags), list(subtitles)))
        return "read back"

    monkeypatch.setattr(Writer, "edit", edit)
    return calls


@pytest.fixture
def case() -> Case:
    return cases.load("dvd-film-raw-unrecorded")


@pytest.fixture
def root(tmp_path, case, guarded) -> Path:
    root = tmp_path / "video"
    cases.build(case, root)
    (root / "movies").mkdir()
    guarded(root)
    return root


def tree(root: Path) -> dict[str, int | None]:
    """Every entry under the root: a file's size, a folder's None."""
    return {
        p.relative_to(root).as_posix(): None if p.is_dir() else p.stat().st_size
        for p in sorted(root.rglob("*"))
    }


@pytest.fixture
def plex_server() -> PlexServer:
    return PlexServer()


class Run:
    """The executor and one unit's case and sources, as `reelbarrow file`
    has them: the case planned on the test's share, and what carrying it
    out asks, as the case recorded it."""

    def __init__(self, executor: Executor, sources: Sources, root: Path, case):
        self.executor = executor
        self.sources = sources
        self.root = root
        self.case = case

    def planned(self) -> Case:
        """The case planned as `reelbarrow file` records it before carrying
        it out, against the library as `root` holds it before a test
        changes it: empty. So a share a test changes since is what the
        executor finds changed."""
        return cases.made(self.case, cases.Library())

    def plan(self) -> Plan:
        return self.planned().plan

    def given(self, made: Plan, manifest=None) -> Case:
        """The case planned, with `made` in place of its plan, and
        `manifest`, where given, of its manifest: a test hands in a plan or
        a manifest it has changed, to see the executor refuse it. The
        manifest changed is the one the executor is given today, so the
        case keeps the one planned from."""
        return self.planned().model_copy(update={"plan": made})

    def carry_out(self, made: Plan, manifest=None):
        given = self.given(made)
        if manifest is not None:
            return self.executor.carry_out(given, self.sources, manifest=manifest)
        return self.executor.carry_out(given, self.sources)


def executor(
    root: Path,
    case: Case,
    *,
    dry_run: bool,
    plex_server: PlexServer | None = None,
    fanart_replies: dict | None = None,
) -> Run:
    plex = Plex(
        "http://plex:32400",
        "plex-token",
        {"movies": "/data/movies"},
        transport=httpx.MockTransport(plex_server or PlexServer()),
    )
    run = Executor(
        writer=Writer(root, dry_run=dry_run),
        libraries=["movies"],
        plex=plex,
        answerer=cases.checked(case, root),
        clock=lambda: NOW,
    )
    sources = cases.sidecars(case, Images(), fanart_replies)
    return Run(run, sources, root, case)


def planned(root: Path, case: Case) -> Plan:
    made = cases.plan(case, ShareLibrary(root, "movies"))
    assert made == cases.plan(case), "the share's library is the empty one"
    assert made.gate is Gate.AUTOMATIC
    assert film_folder(made, ["movies"]) == FOLDER
    return made


def written(root: Path) -> Path:
    """The case the filing wrote in the film's folder: there is one, and
    none anywhere else."""
    (found,) = root.rglob("reelbarrow-*.json")
    assert found.parent == root / FOLDER
    return found


def test_job_34_files_into_its_rows_layout(root, case, plex_server, edited):
    """The executor spec's first done-when, with dry run off."""
    film_inode = (
        (root / COMPLETED / f"{COMPLETED.rsplit('/', 1)[-1]}.mkv").stat().st_ino
    )
    made = planned(root, case)
    run = executor(root, case, dry_run=False, plex_server=plex_server)

    report = run.carry_out(made)

    assert report.result is Result.FILED, render_report(report)
    # Edited where ARM left it, before anything moved.
    (edit,) = edited
    assert edit[:3] == (FEATURE, "Monte Carlo or Bust!", TAGS)
    assert [(s.track, s.forced) for s in edit[3]] == [(1, False)]
    assert report.steps[1].step == "edit"
    assert report.steps[1].outcome is Outcome.DONE
    artwork = {
        PurePosixPath(step.path or "").name
        for step in report.steps
        if step.step == "write" and step.outcome is Outcome.DONE
    } & set(ARTWORK)
    # TMDB has a poster and a textless backdrop, and no logo. fanart.tv has
    # only a German clear art, and art in another language is never used.
    assert artwork == {"poster.jpg", "fanart.jpg"}
    skipped = {
        PurePosixPath(step.path or "").name
        for step in report.steps
        if step.outcome is Outcome.SKIPPED
    }
    assert skipped == {"clearlogo.png", "clearart.png", "landscape.jpg", "disc.png"}
    expected_files = {
        FILM: 1821842964,
        f"{FOLDER}/movie.nfo": None,
        **{f"{FOLDER}/{name}": None for name in artwork},
        f"{FOLDER}/raw/.ignore": 0,
        f"{FOLDER}/raw/.nomedia": 0,
        f"{DISC}/B1_t00.mkv": 4331224636,
        f"{DISC}/disc.json": None,
        f"{FOLDER}/{case_name(run.given(made).hash)}": None,
    }
    expected_folders = {
        "import",
        ARM,
        f"{ARM}/completed",
        f"{ARM}/completed/movies",
        f"{ARM}/raw",
        "movies",
        FOLDER,
        f"{FOLDER}/raw",
        DISC,
    }
    found = tree(root)
    assert set(found) == set(expected_files) | expected_folders
    for path, size in expected_files.items():
        if size is not None:
            assert found[path] == size, path
    # Renamed, not copied.
    assert (root / FILM).stat().st_ino == film_inode
    # disc.json's paths are where the files are now, from the disc's folder.
    disc = DiscRecord.model_validate_json((root / DISC / "disc.json").read_bytes())
    (title,) = disc.titles
    assert (root / DISC / title.extracted.path).resolve() == root / DISC / "B1_t00.mkv"
    assert (root / DISC / title.transcode.path).resolve() == (root / FILM).resolve()
    assert disc.films[0].tmdb_id == 38792
    nfo = ET.parse(root / FOLDER / "movie.nfo").getroot()
    assert nfo.findtext("title") == "Monte Carlo or Bust!"
    assert nfo.find("uniqueid[@type='tmdb']").text == "38792"
    assert nfo.find("uniqueid[@type='imdb']").text == "tt0064688"
    # Plex scans the film's folder, by its own path to it.
    (scan,) = plex_server.scanned
    assert scan.url.params["path"] == f"/data/{FOLDER}"
    assert scan.headers["x-plex-token"] == "plex-token"
    assert "plex-token" not in str(scan.url)


def test_the_case_says_what_was_filed_from_what(root, case):
    run = executor(root, case, dry_run=False)
    made = run.plan()
    given = run.given(made)
    report = run.carry_out(made)

    path = written(root)
    record = Case.read(path.read_bytes())
    assert record.result is Result.FILED
    assert (record.planned, record.started, record.finished) == (
        cases.PLANNED,
        NOW,
        NOW,
    )
    # The manifest as it was, which disc.json doesn't keep, and the plan with
    # the evidence its checks passed on.
    assert record.manifest.to_json() == case.manifest.to_json()
    assert record.plan == made
    assert record.steps is not None
    assert len(record.steps) == len(made.operations)
    assert {s.outcome for s in record.steps} <= {Outcome.DONE, Outcome.SKIPPED}
    # Named for the evidence the plan was made from: 60 bits of its SHA-256,
    # in lowercase base32, so a share that ignores case keeps names apart.
    assert path.name == case_name(given.hash)
    assert re.fullmatch(r"reelbarrow-[a-z2-7]{12}\.json", path.name)
    step = next(s for s in report.steps if s.step == "case")
    assert (step.outcome, step.path) == (Outcome.DONE, f"{FOLDER}/{path.name}")


def test_the_case_is_a_regression_fixture(root, case, tmp_path):
    """Everything the plan was made from, as it was: exported as a
    fixture, it loads and plans again to the plan that was carried out."""
    run = executor(root, case, dry_run=False)
    made = run.plan()
    run.carry_out(made)
    record = Case.read(written(root).read_bytes())

    # Exactly the case's own files: TMDB's four replies, planning's two in
    # the evidence and the sidecars' two in the outcome, and fanart.tv's one.
    assert record.analysis == case.analysis
    assert record.sidecar_replies is not None
    assert record.tmdb_requests == {"find/tt0064688", "movie/38792"}
    assert cases.tmdb_replies(record) == cases.tmdb_replies(case)
    assert record.sidecar_replies == case.sidecar_replies

    rebuilt = tmp_path / "fixtures" / "from-the-record"
    replay.export(record, rebuilt, root)
    replayed = cases.load(rebuilt.name, fixtures=rebuilt.parent)
    assert replayed.answers == case.answers
    assert replayed.sidecar_replies == case.sidecar_replies
    assert cases.plan(replayed) == record.plan


def test_the_case_keeps_the_manifest_in_its_own_form(root, case):
    run = executor(root, case, dry_run=False)
    run.carry_out(run.plan())
    document = json.loads(written(root).read_bytes())
    # Exactly as the manifest's own JSON: fields never recorded stay absent.
    assert document["manifest"] == case.manifest.to_json()
    assert "raw" not in document["manifest"]
    # Each fact once: every answer among the answers, and the plan holds
    # its decision alone.
    assert set(document["plan"]) == {
        "schema",
        "source",
        "id",
        "gate",
        "checks",
        "operations",
    }
    (entries,) = [
        a for a in document["answers"] if a["need"]["kind"] == "library_entries"
    ]
    assert entries == {
        "need": {
            "kind": "library_entries",
            "name": "Monte Carlo or Bust! (1969)",
            "tmdb_id": 38792,
        },
        "given": {"folders": []},
    }


def test_a_case_from_a_newer_reelbarrow_loads(root, case):
    """A reader ignores fields it doesn't know, at any depth, so a case a
    newer reelbarrow wrote loads here. The schema stays strict about what
    this one writes."""
    run = executor(root, case, dry_run=False)
    made = run.plan()
    run.carry_out(made)
    document = json.loads(written(root).read_bytes())
    document["later"] = 1
    document["plan"]["later"] = 1
    document["plan"]["checks"][0]["later"] = 1
    document["answers"][0]["later"] = 1
    document["steps"][0]["later"] = 1
    assert Case.read(json.dumps(document)).plan == made
    assert case_schema()["additionalProperties"] is False


def test_a_reply_is_the_evidences_or_the_outcomes_never_both(root, case):
    run = executor(root, case, dry_run=False)
    run.carry_out(run.plan())
    document = json.loads(written(root).read_bytes())
    document["sidecar_replies"]["tmdb"]["movie/38792"] = {}
    with pytest.raises(ValueError, match="the plan's evidence"):
        Case.read(json.dumps(document))


def test_a_case_hash_is_the_first_60_bits_of_its_sha256():
    """Each character is 5 bits of the digest, in order: the name is the
    digest's prefix, so two names agree only as far as two digests do."""
    given = cases.made(cases.load("dvd-film-raw-unrecorded"))
    hashed = {
        "manifest_sha256": given.manifest.sha256,
        "analysis": given.analysis.to_json(),
        "answers": [answer.model_dump(mode="json") for answer in given.answers],
    }
    assert given.hashed == hashed
    canonical = json.dumps(
        hashed, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    digest = int.from_bytes(hashlib.sha256(canonical.encode()).digest())
    alphabet = "abcdefghijklmnopqrstuvwxyz234567"
    first_60 = digest >> (256 - 60)
    expected = "".join(
        alphabet[(first_60 >> (5 * (11 - place))) & 0b11111] for place in range(12)
    )
    assert given.hash == expected


def test_the_case_schema_file_is_current():
    committed = json.loads(CASE_SCHEMA_FILE.read_text())
    assert committed == case_schema(), "run: python -m reelbarrow.case"


def test_a_unit_filed_is_not_filed_again(root, case):
    made = planned(root, case)
    run = executor(root, case, dry_run=False)
    run.carry_out(made)

    again = run.carry_out(made)
    assert again.result is Result.BASIS_CHANGED
    assert f"{FOLDER} appeared" in again.steps[0].detail
    assert f"{COMPLETED} went" in again.steps[0].detail


def test_dry_run_refuses_every_change_and_the_share_is_unchanged(
    root, case, plex_server
):
    before = {
        p.relative_to(root).as_posix(): (p.stat().st_mtime_ns, p.stat().st_size)
        for p in root.rglob("*")
    }
    made = planned(root, case)

    report = executor(root, case, dry_run=True, plex_server=plex_server).carry_out(made)

    assert report.result is Result.DRY_RUN, render_report(report)
    after = {
        p.relative_to(root).as_posix(): (p.stat().st_mtime_ns, p.stat().st_size)
        for p in root.rglob("*")
    }
    assert after == before
    steps = {step.step: [] for step in report.steps}
    for step in report.steps:
        steps[step.step].append(step.outcome)
    assert steps.pop("basis") == [Outcome.DONE]
    # Every operation refused, but an artwork neither provider has.
    for name, seen in steps.items():
        allowed = (
            {Outcome.REFUSED, Outcome.SKIPPED} if name == "write" else {Outcome.REFUSED}
        )
        assert set(seen) <= allowed, name
    assert steps["edit"] == [Outcome.REFUSED]
    assert len(steps["case"]) == 1
    assert len(steps["plex_scan"]) == 1
    assert plex_server.scanned == []


def test_a_basis_that_changed_does_nothing(root, case):
    made = planned(root, case)
    raw = root / RAW / "B1_t00.mkv"
    os.utime(raw, ns=(0, 0))

    report = executor(root, case, dry_run=False).carry_out(made)
    assert report.result is Result.BASIS_CHANGED
    assert f"{RAW}/B1_t00.mkv changed" in report.steps[0].detail
    assert not (root / FOLDER).exists()


def test_a_target_that_appeared_since_planning_does_nothing(root, case):
    made = planned(root, case)
    (root / FOLDER).mkdir()

    report = executor(root, case, dry_run=False).carry_out(made)
    assert report.result is Result.BASIS_CHANGED
    assert f"{FOLDER} appeared" in report.steps[0].detail


def _held(*files: str, folders: tuple[str, ...] = ()) -> LibraryEntry:
    """What the library holds of the film: its folder, holding `files`
    and `folders`, each at NOW."""
    return LibraryEntry(
        FilmKey("Monte Carlo or Bust! (1969)", 38792),
        (
            Folder(
                path=FOLDER,
                mtime=NOW,
                folders=[Subfolder(path=f, mtime=NOW) for f in folders],
                files=[File(path=f, mtime=NOW, size=1) for f in files],
            ),
        ),
    )


def test_a_library_changed_since_planning_names_the_plans_paths_and_counts_the_rest():
    """Every path the plan acts on or writes is named, since one of them
    stopped the filing; the others in the folder, however many, are
    counted."""
    poster = f"{FOLDER}/poster.jpg"
    artwork = [f"{FOLDER}/extrafanart/{n}.jpg" for n in range(200)]
    before = _held()
    after = _held(poster, *artwork, folders=(f"{FOLDER}/extrafanart",))
    said = _entries_changed(before, after, frozenset({poster, FILM}))
    assert said == f"{poster} and 201 other paths appeared"
    # Nothing of the plan's among them: counted alone.
    said = _entries_changed(before, after, frozenset({FILM}))
    assert said == "202 other paths in the folder appeared"


def test_a_film_folder_that_appeared_or_went_is_named_whole():
    folder = _held()
    empty = LibraryEntry(folder.key, ())
    assert _entries_changed(empty, folder, frozenset()) == f"{FOLDER} appeared"
    assert _entries_changed(folder, empty, frozenset()) == f"{FOLDER} went"


def test_a_folder_of_the_film_under_another_name_since_planning_does_nothing(
    root, case
):
    """The library is asked again what it holds of the film: a folder
    under another name holds none of the plan's paths, so only the question
    sees it."""
    made = planned(root, case)
    (root / "movies" / "Those Daring Young Men (1969) {tmdb-38792}").mkdir()

    report = executor(root, case, dry_run=False).carry_out(made)
    assert report.result is Result.BASIS_CHANGED
    assert report.steps[0].detail == (
        "changed since planned: the library's entries for Monte Carlo or Bust! "
        "(1969): movies/Those Daring Young Men (1969) {tmdb-38792} appeared"
    )
    assert not (root / FOLDER).exists()


def test_each_step_names_the_path_its_operation_acted_on(root, case, edited):
    made = planned(root, case)
    report = executor(root, case, dry_run=False).carry_out(made)
    assert report.result is Result.FILED, render_report(report)
    basis, *operations, record, scan = report.steps
    assert (basis.step, basis.path) == ("basis", None)
    assert [step.path for step in operations] == [
        op.source if isinstance(op, Rename) else op.path for op in made.operations
    ]
    assert (record.step, record.path) == ("case", f"{FOLDER}/{written(root).name}")
    assert (scan.step, scan.path) == ("plex_scan", FOLDER)


def test_a_changed_manifest_does_nothing(root, case):
    made = planned(root, case)
    changed = case.manifest.model_copy(update={"errors": "later"})
    report = executor(root, case, dry_run=False).carry_out(made, changed)
    assert report.result is Result.BASIS_CHANGED
    assert "the manifest" in report.steps[0].detail


def test_a_service_that_answers_otherwise_since_planning_does_nothing(root, case):
    """Every recorded need is asked again, a service's too: TMDB's film
    corrected since planning stops the filing, as a library path does."""
    run = executor(root, case, dry_run=False)
    made = run.plan()
    movie = cases.reply(case, TmdbMovie(38792)) | {"runtime": 200}
    run.executor.answerer = cases.checked(
        cases.with_(case, answers=[TmdbMovie(38792).answered(movie)]), root
    )
    report = run.carry_out(made)
    assert report.result is Result.BASIS_CHANGED
    assert report.steps[0].detail == "changed since planned: tmdb's movie/38792"
    assert not (root / FOLDER).exists()


def test_a_source_that_cant_be_asked_again_does_nothing(root, case):
    """What can't be compared isn't taken as unchanged: nothing is done,
    and the next run plans it again."""

    class Down:
        def answer(self, needs):
            raise ServiceError("TMDB's movie/38792: HTTP 503")

    run = executor(root, case, dry_run=False)
    made = run.plan()
    run.executor.answerer = Down()
    report = run.carry_out(made)
    assert report.result is Result.NOT_CHECKED
    assert "503" in report.steps[0].detail
    assert not (root / FOLDER).exists()


def test_a_provider_that_cant_be_reached_stops_the_filing_before_anything_moves(
    root, case
):
    made = planned(root, case)
    before = tree(root)
    report = executor(
        root, case, dry_run=False, fanart_replies={"movies/1": {}}
    ).carry_out(made)

    assert report.result is Result.NOT_RENDERED
    assert "no recorded reply" in report.steps[-1].detail
    assert tree(root) == before


def test_every_folder_is_made_before_anything_moves(root, case):
    kinds = [op.op for op in planned(root, case).operations]
    assert kinds.index("rename") > max(
        i for i, kind in enumerate(kinds) if kind == "make_folder"
    )


def test_an_operation_that_fails_stops_the_rest_and_the_record_says_so(
    root, case, monkeypatch, plex_server
):
    made = planned(root, case)
    renames = []
    original = Writer.rename

    def rename(self, source, target):
        renames.append(source)
        if len(renames) == 2:
            raise PermissionError(13, "Permission denied", target)
        original(self, source, target)

    monkeypatch.setattr(Writer, "rename", rename)
    report = executor(root, case, dry_run=False, plex_server=plex_server).carry_out(
        made
    )

    assert report.result is Result.INCOMPLETE
    operations = [step for step in report.steps if step.step not in ("basis", "case")]
    seen = [step.outcome for step in operations]
    failed = seen.index(Outcome.FAILED)
    assert set(seen[:failed]) == {Outcome.DONE}
    assert set(seen[failed + 1 :]) == {Outcome.NOT_RUN}
    assert "Permission denied" in operations[failed].detail
    # The film moved; its raw copy and everything after didn't.
    assert (root / FILM).exists()
    assert (root / RAW / "B1_t00.mkv").exists()
    assert not (root / FOLDER / "movie.nfo").exists()
    assert plex_server.scanned == []
    # The case, in the disc's folder made before anything moved, says the
    # same.
    assert report.steps[-1].step == "case"
    assert report.steps[-1].outcome is Outcome.DONE
    record = Case.read(written(root).read_bytes())
    assert record.result is Result.INCOMPLETE
    assert record.steps == operations


def test_a_filing_that_stops_before_its_folders_are_made_says_so(
    root, case, monkeypatch
):
    made = planned(root, case)

    def make_folder(self, path):
        raise PermissionError(13, "Permission denied", path)

    monkeypatch.setattr(Writer, "make_folder", make_folder)
    report = executor(root, case, dry_run=False).carry_out(made)

    assert report.result is Result.INCOMPLETE
    # The film was edited, nothing was filed, and the report says both.
    outcomes = [step.outcome for step in report.steps[1:-1]]
    assert outcomes[:2] == [Outcome.DONE, Outcome.FAILED]
    assert set(outcomes[2:]) == {Outcome.NOT_RUN}
    assert report.steps[-1].step == "case"
    assert report.steps[-1].outcome is Outcome.NOT_RUN
    assert "nothing was filed" in report.steps[-1].detail
    assert not (root / FOLDER).exists()


def test_an_edit_that_fails_stops_the_filing_with_nothing_moved(
    root, case, monkeypatch, plex_server
):
    made = planned(root, case)
    before = tree(root)

    def edit(self, path, title, tags, subtitles=()):
        raise WriterError(f"{path} was edited, but mkvinfo finds fault with it")

    monkeypatch.setattr(Writer, "edit", edit)
    report = executor(root, case, dry_run=False, plex_server=plex_server).carry_out(
        made
    )

    assert report.result is Result.INCOMPLETE
    basis, first, *rest, record = report.steps
    assert basis.outcome is Outcome.DONE
    assert (first.step, first.outcome) == ("edit", Outcome.FAILED)
    assert "mkvinfo finds fault" in first.detail
    assert {step.outcome for step in rest} == {Outcome.NOT_RUN}
    # The library is untouched, so there is no case there: the report is
    # the account.
    assert (record.step, record.outcome) == ("case", Outcome.NOT_RUN)
    assert tree(root) == before
    assert plex_server.scanned == []


def test_only_an_automatic_plan_is_carried_out(root, case):
    made = planned(root, case).model_copy(update={"gate": Gate.REVIEW})
    with pytest.raises(ValueError, match="review"):
        executor(root, case, dry_run=False).carry_out(made)


def test_a_plan_that_writes_into_no_film_folder_only_deletes(root, case):
    """A plan with nowhere to keep its case is a failed job's deletions;
    one that moves files out of the library's sight isn't carried out."""
    made = planned(root, case)
    elsewhere = made.model_copy(
        update={
            "operations": [
                op.model_copy(update={"target": f"{ARM}/elsewhere.mkv"})
                for op in made.operations
                if isinstance(op, Rename)
            ][:1]
        }
    )
    with pytest.raises(ValueError, match="no place for its case"):
        executor(root, case, dry_run=False).carry_out(elsewhere)


def test_a_plan_that_writes_into_two_film_folders_is_refused(root, case):
    """Until two films on one disc are planned, there is no rule for which
    folder keeps the case."""
    made = planned(root, case)
    other = MakeFolder(path="movies/Another (1970) {tmdb-1}", reason="")
    two = made.model_copy(update={"operations": [*made.operations, other]})
    with pytest.raises(ValueError, match="2 film folders"):
        executor(root, case, dry_run=False).carry_out(two)


def test_the_report_reads_for_a_person(root, case):
    report = executor(root, case, dry_run=True).carry_out(planned(root, case))
    text = render_report(report)
    assert text.startswith("arm 34-178993082181: dry_run")
    assert f"refused  rename        {COMPLETED}" in text


# The writer, the share's one choke point, on its own.


@pytest.fixture
def root_a(tmp_path, guarded) -> Path:
    root = tmp_path / "video"
    (root / "a").mkdir(parents=True)
    (root / "a" / "file.mkv").write_bytes(b"film")
    guarded(root)
    return root


@pytest.mark.parametrize(
    ("method", "args"),
    [
        ("make_folder", ("b",)),
        ("rename", ("a/file.mkv", "a/moved.mkv")),
        ("write", ("a/new.nfo", b"x")),
        ("delete_folder", ("a",)),
        # Refused before the path is even looked at.
        ("write", ("../outside", b"x")),
    ],
)
def test_dry_run_refuses_each_change_before_touching_the_share(root_a, method, args):
    before = tree(root_a)
    with pytest.raises(Refused):
        getattr(Writer(root_a), method)(*args)
    assert tree(root_a) == before


def test_dry_run_is_the_default():
    assert Writer(Path("/video")).dry_run is True


def test_a_rename_never_lands_on_something(root_a):
    (root_a / "a" / "other.mkv").write_bytes(b"other")
    with pytest.raises(WriterError, match="already there"):
        Writer(root_a, dry_run=False).rename("a/file.mkv", "a/other.mkv")
    assert (root_a / "a" / "other.mkv").read_bytes() == b"other"


def test_a_write_never_replaces_a_file(root_a):
    with pytest.raises(WriterError, match="already there"):
        Writer(root_a, dry_run=False).write("a/file.mkv", b"nfo")
    assert (root_a / "a" / "file.mkv").read_bytes() == b"film"


def test_a_folder_holding_anything_is_not_deleted(root_a):
    with pytest.raises(OSError, match="not empty"):
        Writer(root_a, dry_run=False).delete_folder("a")
    assert (root_a / "a" / "file.mkv").exists()


def test_a_path_out_of_the_share_is_refused(root_a, tmp_path):
    with pytest.raises(ValueError, match=r"\.\. component"):
        Writer(root_a, dry_run=False).write("../outside", b"x")
    assert not (tmp_path / "outside").exists()


def test_a_path_through_a_link_is_refused(root_a, tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (root_a / "link").symlink_to(tmp_path / "elsewhere")
    with pytest.raises(WriterError, match="link"):
        Writer(root_a, dry_run=False).write("link/new.nfo", b"x")
    assert list((tmp_path / "elsewhere").iterdir()) == []


def test_a_link_is_never_renamed(root_a):
    (root_a / "a" / "link.mkv").symlink_to(root_a / "a" / "file.mkv")
    with pytest.raises(WriterError, match="neither"):
        Writer(root_a, dry_run=False).rename("a/link.mkv", "a/moved.mkv")
