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

A third was filed, and then ripped again better (`bluray-film-rerip-better`, of
`bluray-film-backup-recorded-afterwards`'s disc), both on the share from the
start. Whichever files first, the better rip's transcodes end in the library:
they replace the older's, or the older deletes itself. What differs is the
history: the older's case is there only where it was filed (`snapshot`).

A fourth was filed as MKVs, and then ripped again to an image, better
(`dvd-image-film-rerip-over-mkvs`, of `dvd-film-extra-raw-unrecorded`'s disc).
It too took the folder names the first filing had freed, so it always comes
after: the image and its transcodes end in the library, and no MKV.

A fifth failed part way, and its disc was then ripped whole
(`bluray-failed-rip-incomplete`, of `bluray-film-long-extra-labelled`'s disc),
both on the share from the start. It waits in review until the whole rip has
filed, and then deletes itself.

A sixth is an older rip of the first's disc, to one MKV, and that disc has no id
(`dvd-film-rerip-unidentified`): it waits as the second does, and deletes itself
once the filed image is found to hold its MKV.

Apart from those pairs the cases share no folder, so it catches a plan that
depends on what an unrelated one did, such as a folder listed or a name
taken.
"""

import hashlib
import random
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import cached_property
from pathlib import Path

import cases
import pytest

from reelbarrow.analyse import Analysis, Folder
from reelbarrow.case import Case, Result
from reelbarrow.executor import Executor, Writer
from reelbarrow.intake import FoundBy
from reelbarrow.model import Answer, Gate, Need, Plan, Rename, Sidecar, Write
from reelbarrow.needs import Measurement, PlaylistTracks, VideoPackets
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
# filing frees them. In a later run, one deletes itself, and the other
# replaces what was filed.
IDENTICAL = "dvd-image-film-rerip-identical"
OVER_MKVS = "dvd-image-film-rerip-over-mkvs"
LATER = {
    IDENTICAL: "dvd-image-film-filed-first",
    OVER_MKVS: "dvd-film-extra-raw-unrecorded",
}
# A rip on the share from the start, each with the case whose filing betters
# its every copy, or has the disc it failed to rip. Each deletes itself once
# that one has filed.
BETTERED = {
    "dvd-film-rerip-bettered": "dvd-image-film-cells-trimmed",
    "dvd-film-rerip-unidentified": "dvd-image-film-filed-first",
    "bluray-failed-rip-incomplete": "bluray-film-long-extra-labelled",
}
# A rip on the share from the start, with an older of its disc that files too:
# whichever is first, the library ends with this one's transcodes.
REPLACES = {"bluray-film-rerip-better": "bluray-film-backup-recorded-afterwards"}
NOW = datetime(2026, 12, 11, 12, 0, tzinfo=UTC)
# Shuffles, each from its own seed, so a failing order can be run again.
ORDERS = range(6)


class Images:
    def fetch(self, url: str) -> bytes:
        return MAGIC[Path(url).suffix] + url.encode()


@pytest.fixture(scope="module", autouse=True)
def edited():
    """The writer's edit, as `test_executor` stands it in: the case's files
    are sparse, with nothing for mkvpropedit to edit. For the module, as
    `reference` files before any one test's own fixtures are made."""

    def edit(self, path, title, tags, subtitles=()):
        self._refuse_in_dry_run()
        return "read back"

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Writer, "edit", edit)
        yield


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
class Origin:
    """Where a filing here moved a path from: the case it was of, by its
    fixture's name, and its path then. Two cases can share a path, since ARM
    gives a re-rip the folder name an earlier filing freed, so the path alone
    doesn't say whose the file is."""

    case: str
    path: str


def moved_by(name: str, plan: Plan) -> dict[str, Origin]:
    """Each path the case `name`'s plan files at, once carried out, and its
    origin."""
    return {
        op.target: Origin(name, op.source)
        for op in plan.operations
        if isinstance(op, Rename)
    }


@dataclass(frozen=True)
class AsOnTheShare:
    """Each measurement as the cases recorded it. The test's share holds
    sparse files, and filing moves and edits them, so a library file's
    size and time aren't what the real share's were. In order, one is
    answered:

    - as the case that recorded this very need has it;
    - as some case found the file at that path, which on the real share was
      the same file filing moved in: but not the case that filed the one there
      now, which found the one it replaced;
    - as the case that filed the one there now measured it, where it was moved
      from (`moved`);
    - as it was found where its own case's plan files it, for a raw folder
      measured only once it was in the library.

    A playlist's tracks are the disc's, whichever backup of it they are read
    from.

    What the cases recorded is read once for each of these, since a case
    validates its every answer each time its evidence is asked for. So `loaded`
    doesn't change once one is made; `moved` does, as the test files."""

    loaded: dict[str, Case]
    # Each path filed at here, and its origin.
    moved: dict[str, Origin]

    @cached_property
    def recorded(self) -> dict[str, list[tuple[Measurement, Answer, str]]]:
        """Each measurement recorded, by its kind: its need, its answer, and
        the case that recorded it."""
        found: dict[str, list[tuple[Measurement, Answer, str]]] = {}
        for name, case in self.loaded.items():
            for answer in case.evidence.answers:
                if isinstance(answer.need, Measurement):
                    of_kind = found.setdefault(answer.need.kind, [])
                    of_kind.append((answer.need, answer, name))
        return found

    @cached_property
    def planned(self) -> dict[str, str]:
        """Each path some case's plan moves, and where to."""
        return {
            op.source: op.target
            for case in self.loaded.values()
            for op in case.plan.operations
            if isinstance(op, Rename)
        }

    def answer(self, needs: frozenset[Need]) -> list[Answer]:
        answers = []
        for need in needs:
            assert isinstance(need, Measurement)
            found = self._found(need)
            assert found is not None, need
            answers.append(need.answered(found.given))
        return answers

    def _found(self, need: Measurement) -> Answer | None:
        origin = self.moved.get(need.at)
        recorded = self.recorded.get(need.kind, [])
        if isinstance(need, PlaylistTracks):
            # One disc's playlists alone are compared here.
            return next(
                a
                for n, a, _ in recorded
                if isinstance(n, PlaylistTracks) and n.playlist == need.playlist
            )
        exact = [a for n, a, _ in recorded if n == need]
        there = [
            a
            for n, a, name in recorded
            if n.at == need.at and (origin is None or name != origin.case)
        ]
        before = [a for n, a, name in recorded if Origin(name, n.at) == origin]
        after = [a for n, a, _ in recorded if n.at == self.planned.get(need.at)]
        return next(iter([*exact, *there, *before, *after]), None)


def run(
    root: Path,
    loaded: dict[str, Case],
    order: list[str],
    laid: set[str],
    measured: AsOnTheShare,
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
        answerer = cases.checked(case, root, measured)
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
        assert report.result is Result.FILED, (name, report.result, report.steps[-1])
        measured.moved.update(moved_by(name, given.plan))
        filed.append(name)
    return filed


def settle(root: Path, order: list[str]) -> list[list[str]]:
    """Runs until one files nothing: what each run filed."""
    loaded = build(root)
    laid: set[str] = set()
    measured = AsOnTheShare(loaded, {})
    runs = []
    while filed := run(root, loaded, order, laid, measured):
        runs.append(filed)
        assert len(runs) <= len(order), "a run never ended filing something"
    return runs


# Larger than any file filing writes: a media file the cases lay out sparse,
# holding nothing, which is compared by size rather than read.
WRITTEN = 1 << 20


def snapshot(root: Path) -> dict[str, str | None]:
    """Every path under the share: a folder as None, a file filing wrote as
    its bytes' hash, and a media file as its size. Modification times are
    left out: filing sets them as it goes. So are the cases of a film
    replaced (`REPLACES`, `OVER_MKVS`): they are its history, the order's, and
    the later records when the files it replaced were put there."""
    history = {
        (root / op.path).parent
        for name in (*REPLACES, OVER_MKVS)
        for op in cases.load(name).plan.operations
        if isinstance(op, Write) and op.sidecar is Sidecar.MOVIE_NFO
    }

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
        if not (path.parent in history and path.match("reelbarrow-*.json"))
    }


@pytest.fixture(scope="module")
def reference(tmp_path_factory) -> dict[str, str | None]:
    """The library the cases end in, filed in their own order: made once, and
    only read."""
    root = tmp_path_factory.mktemp("reference") / "video"
    runs = settle(root, CASES)
    # Everything that files does so in the first run, and each re-rip is done
    # with in the run it is first planned in.
    assert set(runs[0]) >= FILED
    assert set().union(*runs) == FILED | set(LATER) | set(BETTERED) | set(REPLACES)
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


@pytest.mark.parametrize(
    "order", [("older", "better"), ("better", "older")], ids=lambda o: f"{o[0]}-first"
)
def test_a_better_rip_ends_filed_whichever_is_first(order, reference, tmp_path):
    """The older filed is replaced; planned after the better, it deletes
    itself. Either way the library has the better's every transcode, by its
    size, and nothing of either is left in `import/`."""
    ((better, older),) = REPLACES.items()
    named = {"better": better, "older": older}
    root = tmp_path / "video"
    runs = settle(root, [named[which] for which in order])
    assert runs == [[named[which] for which in order]]
    case = cases.load(better)
    sizes = {f.path: f.size for f in case.analysis.completed.files}
    filed = [
        op
        for op in case.plan.operations
        if isinstance(op, Rename) and op.source in sizes
    ]
    assert len(filed) == 10
    for op in filed:
        assert (root / op.target).stat().st_size == sizes[op.source]
    for name in named.values():
        assert not [f for f in _folders(cases.load(name)) if (root / f).exists()]


@pytest.mark.parametrize("name", [*LATER, *BETTERED])
def test_a_rerip_leaves_nothing_of_its_own(name, reference):
    """The re-rip's copies deleted, or filed over the library's, whichever
    order: nothing of its folders is left on the share."""
    rerip = cases.load(name)
    for folder in _folders(rerip):
        assert not [p for p in reference if p == folder or p.startswith(f"{folder}/")]


@pytest.mark.parametrize("name", [LATER[IDENTICAL], *BETTERED.values()])
def test_the_filing_a_rerip_lost_to_is_whole(name, reference):
    """Every file its plan moved in is still there."""
    moved = [
        op.target for op in cases.load(name).plan.operations if isinstance(op, Rename)
    ]
    assert moved
    assert set(moved) <= set(reference)


def test_a_filed_file_is_never_taken_for_another_jobs_of_its_old_path():
    """The two jobs of *The Great Race* each had an `extras/title_2.mkv`, in a
    folder of one name. Asked of the one filed, the stand-in must never answer
    with the other's, even at that one's size: the job would find its own file
    in the library, and delete itself for it."""
    first, rerip = LATER[OVER_MKVS], OVER_MKVS
    loaded = {name: cases.load(name) for name in (first, rerip)}
    moved = moved_by(first, loaded[first].plan)
    ((target, origin),) = [
        (target, origin)
        for target, origin in moved.items()
        if origin.path.endswith("extras/title_2.mkv")
    ]

    def recorded(name: str, path: str) -> Answer:
        (answer,) = [
            a
            for a in loaded[name].evidence.answers
            if isinstance(a.need, VideoPackets) and a.need.path == path
        ]
        return answer

    own = recorded(rerip, origin.path)
    filed = recorded(rerip, target)
    assert own.given != filed.given
    assert isinstance(own.need, VideoPackets)
    asked = VideoPackets(target, own.need.size, NOW)

    # As the re-rip's case found it in the library.
    (answer,) = AsOnTheShare(loaded, moved).answer(frozenset({asked}))
    assert answer.given == filed.given
    # Without that, as the job that filed it measured it.
    loaded[rerip] = cases.with_(loaded[rerip], without=[filed.need])
    (answer,) = AsOnTheShare(loaded, moved).answer(frozenset({asked}))
    assert answer.given == recorded(first, origin.path).given


def test_an_image_ends_filed_in_place_of_the_mkvs_it_holds(reference):
    """The library has the image and the re-rip's every transcode, by its size,
    and nothing of the first filing's."""
    rerip, first = cases.load(OVER_MKVS), cases.load(LATER[OVER_MKVS])
    sizes = {f.path: f.size for f in rerip.analysis.completed.files}
    sizes |= {f.path: f.size for raw in rerip.analysis.raw for f in raw.files}
    moved = {
        op.target: f"{sizes[op.source]} bytes"
        for op in rerip.plan.operations
        if isinstance(op, Rename)
    }
    film = "movies/The Great Race (1965) {tmdb-11575}/"
    media = {
        path: content
        for path, content in reference.items()
        if path.startswith(film) and path.endswith((".mkv", ".iso"))
    }
    assert media == moved
    assert len(moved) == 5
    filed_first = {op.target for op in first.plan.operations if isinstance(op, Rename)}
    # The feature's name alone is both's.
    assert filed_first & set(reference) == {f"{film}The Great Race (1965).mkv"}
