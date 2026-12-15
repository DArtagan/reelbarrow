"""The planner's cases: a job as intake sees it on the share, from its fixture.

A case is a folder in `fixtures/`, named for the situation it holds, with
two files (*Testing*, layer 1, in the design):

- `reelbarrow.json`, the job's case (`reelbarrow.executor.Case`) as
  `reelbarrow replay --export` writes it: the manifest, `reelbarrow
  analyse`'s document of the job, the replies the planner was given, and
  the plan it made against an empty library. What the sidecars ask is in
  its `sidecar_replies`, so a test can carry the plan out. A case whose
  plan needs no identity, a failed job's empty folders, has no TMDB
  replies, so any question put to TMDB fails it;
- `plan.txt`, that plan as `plan.render` gives it.

`test_replay.py` plans each case again through replay, which must make the
same plan, and checks `plan.txt` byte for byte.

The library is given by each test, since a case is planned against more than
one state of it. `Case.build` lays the job's files out on a synthetic share
for the executor to carry its plan out on.
"""

import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from reelbarrow import answerers, executor, replay
from reelbarrow.analyse import Analysis, Entry
from reelbarrow.gather import Gathered, Gatherer
from reelbarrow.interfaces import Library as LibraryInterface
from reelbarrow.interfaces import TmdbRecording
from reelbarrow.library import film_folders
from reelbarrow.manifest import Manifest
from reelbarrow.model import FilmFolders, PathState, Plan
from reelbarrow.needs import Evidence
from reelbarrow.replay import FIXTURE_FILE
from reelbarrow.thediscdb import Reply
from reelbarrow.thediscdb.client import Recorded as RecordedTheDiscDb
from reelbarrow.tmdb.client import Recorded

FIXTURES = Path(__file__).parent / "fixtures"
PLANNED = datetime(2026, 11, 10, 11, 59, tzinfo=UTC)


@dataclass(frozen=True)
class Case:
    manifest: Manifest
    analysis: Analysis
    tmdb_replies: dict[str, dict]
    fanart_replies: dict[str, dict]
    thediscdb_replies: dict[str, dict] = field(default_factory=dict)

    @property
    def tmdb(self) -> Recorded:
        return Recorded(self.tmdb_replies)

    def gathered(
        self,
        library: "LibraryInterface | None" = None,
        *,
        tmdb: TmdbRecording | None = None,
        thediscdb: dict[str, dict] | None = None,
        manifest: Manifest | None = None,
        analysis: Analysis | None = None,
    ) -> Gathered:
        """This case planned by the gatherer's loop, as `reelbarrow plan`
        plans it, its needs answered from the case's replies and `library`
        (by default, an empty one). Each of the rest replaces the case's
        own: `tmdb` a client to answer TMDB, `thediscdb` TheDiscDB's
        replies, and `manifest` and `analysis` the evidence."""
        sources = answerers.sources(
            tmdb if tmdb is not None else self.tmdb,
            RecordedTheDiscDb(
                self.thediscdb_replies if thediscdb is None else thediscdb
            ),
            library if library is not None else Library(),
        )
        evidence = Evidence(manifest or self.manifest, analysis or self.analysis)
        return Gatherer(sources).plan(evidence)

    def plan(self, library: "LibraryInterface | None" = None, **given) -> Plan:
        """This case's plan, as `gathered` makes it."""
        return self.gathered(library, **given).planned.plan

    def planned(
        self, gathered: Gathered, plan: Plan | None = None, when: datetime = PLANNED
    ) -> executor.Case:
        """A plan of this case, as the gatherer gives it to the executor:
        `plan` in place of the one gathered, for a test that changes it."""
        return executor.planned_case(
            plan or gathered.planned.plan, gathered.evidence, planned=when
        )

    @property
    def thediscdb(self) -> Reply | None:
        """TheDiscDB's reply, as the gatherer gives it; None where the case
        has none, its disc having no content hash."""
        if not self.thediscdb_replies:
            return None
        ((content_hash, body),) = self.thediscdb_replies.items()
        return Reply(content_hash, body)

    def build(self, root: Path) -> None:
        """The job's folders and files under a share's root, as the analysis
        measured them: each file sparse, at its size, and every entry at its
        modification time, so the plan's basis matches the tree exactly. The
        files hold no media; nothing here reads them."""
        folders = [self.analysis.completed] if self.analysis.completed else []
        folders += self.analysis.raw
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


def names() -> list[str]:
    """The name of every fixture folder holding a case file, sorted: the
    names `recorded` and `load` take, and a test parametrizes by."""
    return sorted(
        folder.name
        for folder in FIXTURES.iterdir()
        if (folder / FIXTURE_FILE).is_file()
    )


def recorded(name: str, fixtures: Path = FIXTURES) -> executor.Case:
    """The case file of the fixture `name`, as `replay --export` wrote it:
    the manifest, analysis, replies, and plan, for a test that needs the
    recorded plan. `fixtures` is the folder the fixture is in."""
    return executor.Case.read((fixtures / name / FIXTURE_FILE).read_bytes())


def load(name: str, fixtures: Path = FIXTURES) -> Case:
    """The fixture `name` as a test plans and carries it out: the job's
    inputs, with the library left to the test.

    TMDB's replies are the planner's and the sidecars' together, since one
    client answers both. fanart.tv's are the sidecars'. `fixtures` is the
    folder the fixture is in.
    """
    given = recorded(name, fixtures)
    sidecars = given.sidecar_replies
    return Case(
        manifest=given.manifest,
        analysis=given.analysis,
        tmdb_replies=given.replies.tmdb | (sidecars.tmdb if sidecars else {}),
        fanart_replies=sidecars.fanart if sidecars else {},
        thediscdb_replies=given.replies.thediscdb,
    )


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


def replanned(case: executor.Case) -> Plan:
    """`case` planned again from its recorded inputs alone, by
    `replay.replan`. A question the case can't answer raises
    `replay.Unanswerable`."""
    made, _ = replay.replan(case)
    return made
