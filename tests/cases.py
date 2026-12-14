"""The planner's cases: a job as intake sees it on the share, from its fixture.

A case is a folder in `fixtures/`, named for the case, holding what the
planner reads of one job (*Testing*, layer 1, in the design):

- `analysis.json`, `reelbarrow analyse`'s document of the job, captured in the
  pod and checked against a fresh listing there;
- `tmdb.json`, TMDB's replies to what identify and the sidecars ask, as
  `python -m reelbarrow.tmdb.client <imdb_id>` records them. A case whose
  plan needs no identity, a failed job's empty folders, has none, so any
  question put to TMDB fails it;
- `fanart.json`, fanart.tv's replies for the artwork, as `python -m
  reelbarrow.fanart <tmdb_id>` records them;
- `thediscdb.json`, TheDiscDB's reply for the disc's content hash, as
  `python -m reelbarrow.thediscdb.client <content hash>` records it, where
  the disc has one;
- `manifest.json`, the job's manifest, unless `fixtures/manifests/` holds it
  already for the exporter's tests, which is then the one copy;
- `plan.json` and `plan.txt`, where a case has them, its whole plan against
  an empty library, as JSON and as `plan.render` gives it, which the planner
  must make byte for byte.

The library is given by each test, since a case is planned against more than
one state of it. `Case.build` lays the job's files out on a synthetic share
for the executor to carry its plan out on.
"""

import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from reelbarrow import executor
from reelbarrow.analyse import Analysis, Entry
from reelbarrow.library import film_folders
from reelbarrow.manifest import Manifest
from reelbarrow.model import Basis, FilmFolders, PathState, Plan
from reelbarrow.plan import plan
from reelbarrow.thediscdb import Reply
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

    def planned(
        self,
        made: Plan,
        tmdb: dict[str, dict] | None = None,
        when: datetime = PLANNED,
    ) -> executor.Case:
        """A plan of this case, as the gatherer gives it to the executor:
        `tmdb` is what the plan's TMDB client recorded (by default all the
        case's replies), and TheDiscDB's reply is the case's."""
        return executor.planned_case(
            made,
            self.manifest,
            self.analysis,
            tmdb=self.tmdb_replies if tmdb is None else tmdb,
            thediscdb=self.thediscdb_replies,
            planned=when,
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


def _manifest(folder: Path, source: str, id: str) -> Manifest:
    own = folder / "manifest.json"
    if own.exists():
        return Manifest.model_validate_json(own.read_bytes())
    for frozen in sorted((FIXTURES / "manifests").glob("*/manifest.json")):
        manifest = Manifest.model_validate_json(frozen.read_bytes())
        if (manifest.source, manifest.id) == (source, id):
            return manifest
    raise LookupError(f"no manifest for {source} {id}")


def _ns(when: datetime) -> int:
    # Exact, where a float timestamp would round the microseconds.
    delta = when - datetime.fromtimestamp(0, when.tzinfo)
    return (delta.days * 86_400 + delta.seconds) * 10**9 + delta.microseconds * 1000


def load(name: str, fixtures: Path = FIXTURES) -> Case:
    folder = fixtures / name
    analysis = Analysis.model_validate_json((folder / "analysis.json").read_bytes())
    replies = {
        name: json.loads(path.read_text()) if path.exists() else {}
        for name in ("tmdb", "fanart", "thediscdb")
        for path in [folder / f"{name}.json"]
    }
    return Case(
        manifest=_manifest(folder, analysis.source, analysis.id),
        analysis=analysis,
        tmdb_replies=replies["tmdb"],
        fanart_replies=replies["fanart"],
        thediscdb_replies=replies["thediscdb"],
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


@dataclass
class Answered:
    """A library answering as a plan's basis recorded: its folders for the
    film, and each path's state. A question the basis doesn't hold is a
    test's mistake."""

    basis: Basis

    def film_folders(self, name: str, tmdb_id: int) -> FilmFolders:
        answers = self.basis.library.films if self.basis.library else []
        (answer,) = [a for a in answers if (a.name, a.tmdb_id) == (name, tmdb_id)]
        return answer

    def stat(self, path: str) -> PathState:
        (state,) = [state for state in self.basis.paths if state.path == path]
        return state


def replanned(case: executor.Case) -> Plan:
    """A case planned again from its evidence alone."""
    replies = case.replies.thediscdb
    return plan(
        case.manifest,
        case.analysis,
        Recorded(case.replies.tmdb),
        Answered(case.plan.basis),
        thediscdb=Reply(*next(iter(replies.items()))) if replies else None,
    )
