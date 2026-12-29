"""*Any order*, in the design: the table's manifests filed in any order end in
the same library.

Every case the planner has is laid out on one synthetic share, and filed as
`reelbarrow file` would: each manifest planned against the library as the
ones before it left it, each automatic plan carried out, and the run
repeated until it changes nothing, since a run plans every manifest afresh.
The share each order ends in is the same: every path, each file filing
wrote by its bytes, and each media file, sparse here, by its size.

The cases share no folder, so nothing here yet makes one plan depend on
another's outcome: no manifest's disc is filed by another, since related
copies wait for their first case (hard-movie-cases). It holds the property as cases
that do are added, and catches a plan that depends on what an unrelated one
did, such as a folder listed or a name taken.
"""

import hashlib
import random
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow.analyse import Analysis, Folder
from reelbarrow.case import Case, Result
from reelbarrow.executor import Executor, Writer
from reelbarrow.intake import FoundBy
from reelbarrow.library import ShareLibrary
from reelbarrow.model import Gate
from reelbarrow.sidecars import MAGIC

# Every case whose job intake would find on the share: each fixture with a
# `reelbarrow.json`. Each case's own tests say what its plan is.
CASES = cases.names()
# The fixtures table's films that file, and the failed job whose folder goes.
FILED = {
    "dvd-film-raw-unrecorded",
    "dvd-film-extra-raw-unrecorded",
    "bluray-film-extras-labelled",
    "bluray-film-backup-recorded-afterwards",
    "dvd-failed-rip-empty",
    "dvd-image-film-cells-trimmed",
    "bluray-film-long-extra-labelled",
    "dvd-image-film-labelled",
}
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
# Shuffles, each from its own seed, so a failing order can be run again.
ORDERS = range(6)


class Images:
    def fetch(self, url: str) -> bytes:
        return MAGIC[Path(url).suffix] + url.encode()


@pytest.fixture(autouse=True)
def edited(monkeypatch):
    """The writer's edit, as `test_executor` stands it in: the case's files
    are sparse, with nothing for mkvpropedit to edit."""

    def edit(self, path, title, tags, subtitles=()):
        self._refuse_in_dry_run()
        return "read back"

    monkeypatch.setattr(Writer, "edit", edit)


def build(root: Path) -> dict[str, Case]:
    loaded = {name: cases.load(name) for name in CASES}
    for case in loaded.values():
        cases.build(case, root)
    (root / "movies").mkdir()
    return loaded


def seen(root: Path, analysis: Analysis) -> Analysis:
    """A case's analysis as a run would measure the share now: what filing
    moved or deleted is gone from it, as `reelbarrow analyse` would no
    longer find it, and a recorded folder that went is missing."""

    def present(folder: Folder) -> dict:
        return {
            "folders": [f for f in folder.folders if (root / f.path).is_dir()],
            "files": [f for f in folder.files if (root / f.path).is_file()],
        }

    missing = list(analysis.missing)
    completed = analysis.completed
    if completed is not None:
        if (root / completed.path).is_dir():
            completed = completed.model_copy(update=present(completed))
        else:
            missing.append(completed.path)
            completed = None
    raw = []
    for folder in analysis.raw:
        if (root / folder.path).is_dir():
            raw.append(folder.model_copy(update=present(folder)))
        elif folder.found is FoundBy.RECORDED:
            missing.append(folder.path)
    return analysis.model_copy(
        update={"completed": completed, "raw": raw, "missing": missing}
    )


def run(root: Path, loaded: dict[str, Case], order: list[str]) -> list[str]:
    """One run of `reelbarrow file` over the manifests in this order: the
    names of those whose plan changed the share. A failed job that named no
    folder plans automatic with nothing to do, every run."""
    library = ShareLibrary(root, "movies")
    filed = []
    for name in order:
        case = loaded[name]
        now = cases.with_(case, analysis=seen(root, case.analysis))
        given = cases.made(now, library)
        if given.plan.gate is not Gate.AUTOMATIC or not given.plan.operations:
            continue
        executor = Executor(
            writer=Writer(root, dry_run=False),
            libraries=["movies"],
            plex=None,
            answerer=cases.checked(case, root),
            clock=lambda: NOW,
        )
        report = executor.carry_out(given, cases.sidecars(case, Images()))
        # Plex isn't configured here, so its scan alone fails.
        assert report.result is Result.FILED, (name, report.result)
        filed.append(name)
    return filed


def settle(root: Path, order: list[str]) -> list[list[str]]:
    """Runs until one files nothing: what each run filed."""
    loaded = build(root)
    runs = []
    while filed := run(root, loaded, order):
        runs.append(filed)
        assert len(runs) <= len(order), "a run never ended filing something"
    return runs


# Larger than any file filing writes: a media file the cases lay out sparse,
# holding nothing, which is compared by size rather than read.
WRITTEN = 1 << 20


def snapshot(root: Path) -> dict[str, str | None]:
    """Every path under the share: a folder as None, a file filing wrote as
    its bytes' hash, and a media file as its size. Modification times are
    left out: filing sets them as it goes."""

    def content(path: Path) -> str | None:
        if not path.is_file():
            return None
        size = path.stat().st_size
        if size > WRITTEN:
            return f"{size} bytes"
        return hashlib.sha256(path.read_bytes()).hexdigest()

    return {
        path.relative_to(root).as_posix(): content(path)
        for path in sorted(root.rglob("*"))
    }


@pytest.fixture
def reference(tmp_path_factory) -> dict[str, str | None]:
    root = tmp_path_factory.mktemp("reference") / "video"
    runs = settle(root, CASES)
    # Everything that files does so in the first run.
    assert [set(r) for r in runs] == [FILED]
    return snapshot(root)


@pytest.mark.parametrize("seed", ORDERS)
def test_every_order_ends_in_the_same_library(seed, reference, tmp_path, guarded):
    order = list(CASES)
    random.Random(seed).shuffle(order)  # noqa: S311 - an order to test, no secret
    root = tmp_path / "video"
    root.mkdir()
    guarded(root)
    settle(root, order)
    assert snapshot(root) == reference, order


def test_the_library_holds_each_film_and_nothing_of_the_jobs_filed(reference):
    films = sorted(
        path.removeprefix("movies/")
        for path in reference
        if path.startswith("movies/") and path.count("/") == 1
    )
    assert films == [
        "Downton Abbey (2019) {tmdb-535544}",
        "Everything Everywhere All at Once (2022) {tmdb-545611}",
        "Monte Carlo or Bust! (1969) {tmdb-38792}",
        "The Great Race (1965) {tmdb-11575}",
        "The Polar Express (2004) {tmdb-5255}",
        "The Princess Bride (1987) {tmdb-2493}",
        "The Shack (2017) {tmdb-345938}",
    ]
    # What stays in import/ is the review cases' folders alone.
    leftovers = sorted(
        path
        for path in reference
        if path.startswith("import/")
        and path.count("/") == (4 if "/completed/" in path else 3)
    )
    assert leftovers == [
        "import/automatic-ripping-machine/completed/movies/Duel (1971)_179772201342",
        "import/automatic-ripping-machine/completed/movies/Field-of-Dreams (1989)_178986306879",
        "import/automatic-ripping-machine/completed/movies/Field-of-Dreams (1989)_179710138949",
        "import/automatic-ripping-machine/completed/movies/Robin-Hood (2010)_179332820300",
        "import/automatic-ripping-machine/completed/movies/Willy-Wonka-and-the-Chocolate-Factory (1971)",
        "import/automatic-ripping-machine/completed/tv/Pinky-and-the-Brain (1995-1998)_179261218992",
        "import/automatic-ripping-machine/completed/tv/Sherlock Holmes in the 22nd Century (1999-2001)",
        "import/automatic-ripping-machine/raw/Duel_179772201342",
        "import/automatic-ripping-machine/raw/Field-of-Dreams_178986306879",
        "import/automatic-ripping-machine/raw/Field-of-Dreams_179710138949",
        "import/automatic-ripping-machine/raw/Pinky-and-the-Brain_179261218992",
        "import/automatic-ripping-machine/raw/Robin-Hood_179332820300",
        "import/automatic-ripping-machine/raw/Willy-Wonka-and-the-Chocolate-Factory",
    ]
