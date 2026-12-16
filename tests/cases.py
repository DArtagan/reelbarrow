"""The planner's cases, as a test plans and carries them out: each fixture
is a case (`reelbarrow.executor.Case`), planned as the application plans
one.

A fixture is a folder in `fixtures/`, named for the situation it holds,
with two files (*Testing*, layer 1, in the design):

- `reelbarrow.json`, the job's case as `reelbarrow replay --export` writes
  it: the manifest, `reelbarrow analyse`'s document of the job, the replies
  the planner was given, and the plan it made against an empty library.
  What the sidecars ask is in its `sidecar_replies`, so a test can carry
  the plan out. A case whose plan needs no identity, a failed job's empty
  folders, has no TMDB replies, so any question put to TMDB fails it;
- `plan.txt`, that plan as `plan.render` gives it.

`test_replay.py` plans each case again through replay, which must make the
same plan, and checks `plan.txt` byte for byte.

A test plans a case as replay does: its evidence, by the gatherer's loop,
answered from the case's own recording (`answerers.Recording`). Two
things differ from replay, each the test's to give:

- **the library**, since a case is planned against more than one state of
  it: by default an empty one (`Library`), or the share a test builds
  (`build`);
- **the case itself**, varied as another input would arrive: a test
  changes its manifest, analysis, or replies with `model_copy`, and plans
  that.

`plan` gives the plan, and `planned` the case `reelbarrow plan` would
write, for a test that carries it out with `sidecars`.
"""

import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from reelbarrow import fanart, replay
from reelbarrow.analyse import Analysis, Entry
from reelbarrow.answerers import Recording
from reelbarrow.executor import Case
from reelbarrow.gather import Gathered, Gatherer
from reelbarrow.interfaces import Library as LibraryInterface
from reelbarrow.library import film_folders
from reelbarrow.manifest import Manifest
from reelbarrow.model import FilmFolders, PathState, Plan
from reelbarrow.replay import FIXTURE_FILE
from reelbarrow.sidecars import ImageFetcher, Sources
from reelbarrow.tmdb.client import Recorded as RecordedTmdb

FIXTURES = Path(__file__).parent / "fixtures"
PLANNED = datetime(2026, 11, 10, 11, 59, tzinfo=UTC)


def names() -> list[str]:
    """The name of every fixture folder holding a case file, sorted: the
    names `load` takes, and a test parametrizes by."""
    return sorted(
        folder.name
        for folder in FIXTURES.iterdir()
        if (folder / FIXTURE_FILE).is_file()
    )


def load(name: str, fixtures: Path = FIXTURES) -> Case:
    """The fixture `name`'s case, as `replay --export` wrote it. `fixtures`
    is the folder the fixture is in."""
    return Case.read((fixtures / name / FIXTURE_FILE).read_bytes())


@dataclass
class Library:
    """A film library: the folders it holds, and the paths present in it."""

    folders: list[str] = field(default_factory=list)
    present: dict[str, datetime] = field(default_factory=dict)

    @classmethod
    def holding(cls, *paths: str, when: datetime) -> "Library":
        return cls(present=dict.fromkeys(paths, when))

    def film_folders(self, name: str, tmdb_id: int) -> FilmFolders:
        return film_folders("movies", self.folders, name, tmdb_id)

    def stat(self, path: str) -> PathState:
        if path in self.present:
            return PathState(path=path, present=True, mtime=self.present[path])
        return PathState(path=path, present=False)


def gathered(case: Case, library: LibraryInterface | None = None) -> Gathered:
    """`case` planned as `reelbarrow plan` plans it, its needs answered
    from its recording, the library from `library` (by default, an empty
    one)."""
    answerer = Recording(case).answerer(library or Library())
    return Gatherer(answerer).plan(case.evidence)


def plan(case: Case, library: LibraryInterface | None = None) -> Plan:
    """`case`'s plan, as `gathered` makes it."""
    return gathered(case, library).plan


def planned(case: Case, library: LibraryInterface | None = None) -> Case:
    """`case` planned afresh, as the case `reelbarrow plan` would write: what
    the executor carries out."""
    return gathered(case, library).case(PLANNED)


def with_(
    case: Case,
    *,
    manifest: Manifest | None = None,
    analysis: Analysis | None = None,
    tmdb: dict[str, dict] | None = None,
    thediscdb: dict[str, dict] | None = None,
) -> Case:
    """`case` with another input in place of its own, as it would arrive:
    the manifest, the analysis, or the replies TMDB or TheDiscDB give."""
    replies = case.replies.model_copy(
        update={
            key: value
            for key, value in (("tmdb", tmdb), ("thediscdb", thediscdb))
            if value is not None
        }
    )
    update: dict = {"replies": replies}
    if manifest is not None:
        update["manifest"] = manifest
    if analysis is not None:
        update["analysis"] = analysis
    return case.model_copy(update=update)


def tmdb_replies(case: Case) -> dict[str, dict]:
    """Every TMDB reply the case recorded, the planner's and the
    sidecars' together: what the unit's one client was asked."""
    sidecar = case.sidecar_replies.tmdb if case.sidecar_replies else {}
    return case.replies.tmdb | sidecar


def tmdb(case: Case) -> RecordedTmdb:
    """TMDB as the case recorded it (`tmdb_replies`)."""
    return RecordedTmdb(tmdb_replies(case))


def sidecars(
    case: Case, images: ImageFetcher, fanart_replies: dict[str, dict] | None = None
) -> Sources:
    """What carrying `case`'s plan out asks, as the case recorded it: TMDB,
    fanart.tv (or `fanart_replies` in its place), and `images`."""
    recorded = case.sidecar_replies.fanart if case.sidecar_replies else {}
    return Sources(
        tmdb=tmdb(case),
        fanart=fanart.Recorded(recorded if fanart_replies is None else fanart_replies),
        images=images,
    )


def build(case: Case, root: Path) -> None:
    """The job's folders and files under a share's root, as the analysis
    measured them: each file sparse, at its size, and every entry at its
    modification time, so the plan's basis matches the tree exactly. The
    files hold no media; nothing here reads them."""
    analysis = case.analysis
    folders = [analysis.completed] if analysis.completed else []
    folders += analysis.raw
    entries: list[Entry] = []
    for folder in folders:
        (root / folder.path).mkdir(parents=True)
        entries.append(folder)
        for under in folder.folders:
            (root / under.path).mkdir(parents=True, exist_ok=True)
            entries.append(under)
        for file in folder.files:
            with open(root / file.path, "wb") as made:
                made.truncate(file.size)
            entries.append(file)
    # Deepest first, so a folder's time is set after what is made in it.
    for entry in sorted(entries, key=lambda e: -len(PurePosixPath(e.path).parts)):
        ns = _ns(entry.mtime)
        os.utime(root / entry.path, ns=(ns, ns))


def _ns(when: datetime) -> int:
    # Exact, where a float timestamp would round the microseconds.
    delta = when - datetime.fromtimestamp(0, when.tzinfo)
    return (delta.days * 86_400 + delta.seconds) * 10**9 + delta.microseconds * 1000


def replanned(case: Case) -> Plan:
    """`case` planned again from its recorded inputs alone, by
    `replay.replan`, its library answered from its plan's basis. A
    question the case can't answer raises `answerers.Unanswerable`."""
    made, _ = replay.replan(case)
    return made
