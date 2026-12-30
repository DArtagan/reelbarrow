"""*Any order*, in the design: the table's manifests filed in any order end in
the same library.

Every case the planner has is laid out on one synthetic share, and filed as
`reelbarrow file` would: each manifest planned against the library as the
ones before it left it, each automatic plan carried out, and the run
repeated until it changes nothing, since a run plans every manifest afresh.
The share each order ends in is the same: every path, each file filing
wrote by its bytes, and each media file, sparse here, by its size.

One disc is filed by another's manifest: a disc filed
(`dvd-image-film-filed-first`) and ripped again
(`dvd-image-film-rerip-identical`), every copy the same file. ARM gave the
re-rip the raw folder name the first filing had freed, so its files reach
the share only once the first job's folders are gone (`LATER`): it is
laid out then, in whatever order the run comes to it. Whichever order the
two are planned in, the library ends holding the first filing alone, and
the re-rip's copies are deleted.

Another was ripped before the job that filed it, to MKVs and an older preset
(`dvd-film-rerip-bettered`, of `dvd-image-film-cells-trimmed`'s disc). It is on
the share from the start, and waits in review until the better rip has filed:
planned first, it deletes itself in the next run.

Apart from those pairs the cases share no folder, so it catches a plan that
depends on what an unrelated one did, such as a folder listed or a name
taken.
"""

import hashlib
import random
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow.analyse import Analysis, Folder
from reelbarrow.case import Case, Result
from reelbarrow.executor import Executor, Writer
from reelbarrow.intake import FoundBy
from reelbarrow.model import Answer, Gate, Need, Rename
from reelbarrow.needs import Measurement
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
    "dvd-image-film-filed-first",
}
# A re-rip whose folders took the names of one filed before it, and so
# reach the share only once that one's are gone: each with the case whose
# filing frees them. Each deletes itself in a later run.
LATER = {"dvd-image-film-rerip-identical": "dvd-image-film-filed-first"}
# A rip on the share from the start, each with the case whose filing betters
# its every copy. Each deletes itself once that one has filed.
BETTERED = {"dvd-film-rerip-bettered": "dvd-image-film-cells-trimmed"}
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
    for name, case in loaded.items():
        if name not in LATER:
            cases.build(case, root)
    (root / "movies").mkdir()
    return loaded


def arrived(root: Path, loaded: dict[str, Case], laid: set[str]) -> None:
    """Each later case whose folders the earlier's filing has freed, laid
    out now, as ARM writes the re-rip once the names are free."""
    for name, before in LATER.items():
        if name in laid:
            continue
        folders = _folders(loaded[before])
        if not any((root / path).exists() for path in folders):
            cases.build(loaded[name], root)
            laid.add(name)


def _folders(case: Case) -> list[str]:
    analysis = case.analysis
    return [f.path for f in [analysis.completed, *analysis.raw] if f is not None]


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


@dataclass(frozen=True)
class AsOnTheShare:
    """Each measurement as the cases recorded it. The test's share holds
    sparse files, and filing moves and edits them, so a library file's
    size and time aren't what the real share's were. A file the case
    recorded is answered as it was; one at a path some case measured, as
    that case found the file there, which on the real share was the same
    file filing moved in."""

    loaded: dict[str, Case]

    def answer(self, needs: frozenset[Need]) -> list[Answer]:
        answers = []
        for need in needs:
            assert isinstance(need, Measurement)
            found = [
                answer
                for case in self.loaded.values()
                for answer in case.evidence.answers
                if answer.need == need
                or (
                    isinstance(answer.need, Measurement)
                    and answer.need.kind == need.kind
                    and answer.need.at == need.at
                )
            ]
            assert found, need
            answers.append(need.answered(found[0].given))
        return answers


def run(
    root: Path, loaded: dict[str, Case], order: list[str], laid: set[str]
) -> list[str]:
    """One run of `reelbarrow file` over the manifests in this order: the
    names of those whose plan changed the share. A failed job that named no
    folder plans automatic with nothing to do, every run. A later case not
    yet on the share isn't planned: ARM hasn't written it. Each plan is
    made from what the executor asks again, as `reelbarrow file` routes
    both."""
    filed = []
    for name in order:
        arrived(root, loaded, laid)
        if name in LATER and name not in laid:
            continue
        case = loaded[name]
        now = cases.with_(case, analysis=seen(root, case.analysis))
        answerer = cases.checked(case, root, AsOnTheShare(loaded))
        given = cases.made_by(now, answerer)
        if given.plan.gate is not Gate.AUTOMATIC or not given.plan.operations:
            continue
        executor = Executor(
            writer=Writer(root, dry_run=False),
            libraries=["movies"],
            plex=None,
            answerer=answerer,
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
    laid: set[str] = set()
    runs = []
    while filed := run(root, loaded, order, laid):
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
    # Everything that files does so in the first run, and the re-rip
    # deletes itself in the run it is first planned in.
    assert set(runs[0]) >= FILED
    assert set().union(*runs) == FILED | set(LATER) | set(BETTERED)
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
        "Von Ryan's Express (1965) {tmdb-21876}",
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


@pytest.mark.parametrize("name", [*LATER, *BETTERED])
def test_a_rerip_leaves_nothing_of_its_own(name, reference):
    """The re-rip's copies deleted, the library's staying, whichever order:
    nothing of its folders is left on the share."""
    rerip = cases.load(name)
    for folder in _folders(rerip):
        assert not [p for p in reference if p == folder or p.startswith(f"{folder}/")]


@pytest.mark.parametrize("name", [*LATER.values(), *BETTERED.values()])
def test_the_filing_a_rerip_lost_to_is_whole(name, reference):
    """Every file its plan moved in is still there."""
    moved = [
        op.target for op in cases.load(name).plan.operations if isinstance(op, Rename)
    ]
    assert moved
    assert set(moved) <= set(reference)
