"""The planner's cases, as a test plans and carries them out: each fixture
is a case (`reelbarrow.case.Case`), planned as the application plans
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

Three helpers, each named for what it gives, all through one
`Gatherer.settle`:

- `plan`: the plan, which most tests read;
- `settled`: the evidence the plan was made from, every need answered;
- `made`: the case `reelbarrow plan` would record of the two
  (`Case.made`), for a test that carries it out with `sidecars`.
"""

import json
import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from reelbarrow import answerers, fanart
from reelbarrow.analyse import (
    MEASURE_VERSION,
    Analysis,
    File,
    Folder,
    Measured,
    MeasuredFolder,
    Node,
    Packets,
    Properties,
    RawFolder,
    Read,
    StreamPackets,
    Unmeasured,
)
from reelbarrow.analyse import SCHEMA as ANALYSIS_SCHEMA
from reelbarrow.answerers import Answerers, CaseFolderAnswers, Recording
from reelbarrow.case import Case, recorded
from reelbarrow.case_folder import CaseFolder
from reelbarrow.gather import Gatherer
from reelbarrow.interfaces import Library as LibraryInterface
from reelbarrow.library import ShareLibrary
from reelbarrow.manifest import Manifest
from reelbarrow.model import Answer, FilmKey, Need, Plan
from reelbarrow.needs import (
    DiscStructure,
    Evidence,
    Measurement,
    ServiceReply,
    TmdbFind,
    TmdbMovie,
    VideoPackets,
    VideoProperties,
)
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
    """A film library: its folders by name, each holding the files given
    for it, every one empty and of the time given."""

    folders: dict[str, list[str]] = field(default_factory=dict)
    when: datetime = PLANNED

    @classmethod
    def with_folders(cls, *names: str) -> "Library":
        """Folders by these names, each empty."""
        return cls({name: [] for name in names})

    @classmethod
    def holding(cls, *paths: str, when: datetime) -> "Library":
        """The files at `paths`, each in its film folder, `movies/<name>`."""
        folders: dict[str, list[str]] = {}
        for path in paths:
            name = PurePosixPath(path).relative_to("movies").parts[0]
            folders.setdefault(name, []).append(path)
        return cls(folders, when)

    def entries(self, key: FilmKey) -> list[Folder]:
        return [
            Folder(
                path=f"movies/{name}",
                mtime=self.when,
                folders=[],
                files=[File(path=p, mtime=self.when, size=0) for p in sorted(files)],
            )
            for name, files in sorted(self.folders.items())
            if key.matches(name)
        ]


def _settle(
    case: Case,
    library: LibraryInterface | None,
    case_folder: CaseFolder | None = None,
) -> tuple[Plan, Evidence]:
    """`case` planned afresh as `reelbarrow plan` plans one: from its
    manifest and analysis alone, every need asked again, of its recording
    for the services, of `library` (by default, an empty one), and of
    `case_folder` (by default, none set, which records nothing carried
    out)."""
    answerer = Recording(case).answerer(
        library or Library(), CaseFolderAnswers(case_folder)
    )
    return Gatherer(answerer).settle(Evidence(case.manifest, case.analysis))


def plan(case: Case, library: LibraryInterface | None = None) -> Plan:
    """`case`'s plan, made afresh."""
    made, _ = _settle(case, library)
    return made


def settled(case: Case, library: LibraryInterface | None = None) -> Evidence:
    """The evidence `case`'s plan is made from, every need answered: for
    a test of what a stage is given."""
    _, evidence = _settle(case, library)
    return evidence


def made(
    case: Case,
    library: LibraryInterface | None = None,
    case_folder: CaseFolder | None = None,
) -> Case:
    """`case` planned afresh, as the case `reelbarrow plan` would record:
    what the executor carries out, planned at `PLANNED`."""
    return Case.made(*_settle(case, library, case_folder), PLANNED)


def made_by(case: Case, answerer: Answerers) -> Case:
    """`case` planned afresh from `answerer`'s answers alone, planned at
    `PLANNED`: for a test that answers as a command does (`checked`)."""
    settled = Gatherer(answerer).settle(Evidence(case.manifest, case.analysis))
    return Case.made(*settled, PLANNED)


def with_(
    case: Case,
    *,
    manifest: Manifest | None = None,
    analysis: Analysis | Measured | None = None,
    answers: Iterable[Answer] = (),
    without: Iterable[Need] = (),
) -> Case:
    """`case` with another input in place of its own, as it would arrive:
    the manifest, the analysis, `answers` in place of the case's to their
    needs, and the needs in `without` answered no more.

    `analysis` given measured, as `Case.measured` gives it, is its
    analysis, and its measurements in place of every one the case
    recorded, made by this code's measuring."""
    given = {answer.need: answer for answer in case.evidence.answers}
    if isinstance(analysis, Measured):
        analysis, made = split(analysis, MEASURE_VERSION)
        given = {n: a for n, a in given.items() if not isinstance(n, Measurement)}
        given |= {answer.need: answer for answer in made}
    for need in without:
        given.pop(need, None)
    given |= {answer.need: answer for answer in answers}
    update: dict = {"answers": recorded(given.values())}
    if manifest is not None:
        update["manifest"] = manifest
    if analysis is not None:
        update["analysis"] = analysis
    return case.model_copy(update=update)


def split(measured: Measured, version: int) -> tuple[Analysis, list[Answer]]:
    """The analysis `measured` was joined from, and an answer to each
    measurement of it, made at `version`: the inverse of `measure`, so
    `measure(*split(measured))` is `measured` again.

    How a test varies a case's measurements: by changing `Case.measured`.

    A video that couldn't be measured gives every measurement of it the
    same failure. A transcode's packets not read, as in a case from before
    they were, give no answer, so planning it asks for them."""
    answers: list[Answer] = []

    def listed(folder: MeasuredFolder, *, transcodes: bool) -> Folder:
        for file in folder.files:
            if file.video is None:
                continue
            key = (file.path, file.size, file.mtime)
            video = file.video
            if isinstance(video, Unmeasured):
                answers.append(VideoProperties(*key).made(video, version))
                if transcodes:
                    answers.append(VideoPackets(*key).made(video, version))
                continue
            fields = {name: getattr(video, name) for name in Properties.model_fields}
            answers.append(VideoProperties(*key).made(Properties(**fields), version))
            if transcodes and video.packets is not None:
                answers.append(VideoPackets(*key).made(video.packets, version))
        return Folder(
            path=folder.path,
            mtime=folder.mtime,
            folders=folder.folders,
            files=[File(path=f.path, mtime=f.mtime, size=f.size) for f in folder.files],
        )

    completed = None
    if measured.completed is not None:
        completed = listed(measured.completed, transcodes=True)
    raw = []
    for folder in measured.raw:
        found = RawFolder(**dict(listed(folder, transcodes=False)), found=folder.found)
        answers.append(
            DiscStructure(found.path, found.contents).made(
                Read(disc=folder.disc), version
            )
        )
        raw.append(found)
    analysis = Analysis(
        schema=ANALYSIS_SCHEMA,
        source=measured.source,
        id=measured.id,
        completed=completed,
        raw=raw,
        missing=measured.missing,
        unreadable=measured.unreadable,
    )
    return analysis, answers


def packets(digit: str, subtitles: Sequence[int | None] = ()) -> Packets:
    """A video's packets, its video stream's hash made of `digit`, for a test
    that needs two videos alike, or unlike, by what classify reads; and a
    subtitle stream for each of `subtitles`, of that many packets, or None,
    not counted."""
    return Packets(
        streams=[
            StreamPackets(kind="video", sha256=digit * 64),
            *(
                StreamPackets(kind="subtitle", sha256=f"{place:064x}", count=count)
                for place, count in enumerate(subtitles)
            ),
        ]
    )


def tmdb_answers(replies: dict[str, dict]) -> list[Answer]:
    """TMDB's replies, by request, as the answers to their needs: for a
    test that gives TMDB's replies in place of a case's."""
    answers: list[Answer] = []
    for request, given in replies.items():
        kind, _, rest = request.partition("/")
        need = TmdbFind(rest) if kind == "find" else TmdbMovie(int(rest))
        answers.append(need.answered(given))
    return answers


def reply(case: Case, need: ServiceReply) -> dict:
    """The service's reply the case recorded for `need`, as a copy to
    change."""
    given = case.evidence.answers.answer(need).given
    return json.loads(json.dumps(given))


def tmdb_replies(case: Case) -> dict[str, dict]:
    """Every TMDB reply the case recorded, the planner's and the
    sidecars' together, by request: what the unit's one client was
    asked."""
    planned = {
        need.recorded_as: reply(case, need)
        for need in case.evidence.answers.needs
        if isinstance(need, ServiceReply) and need.service == "tmdb"
    }
    sidecar = case.sidecar_replies.tmdb if case.sidecar_replies else {}
    return planned | sidecar


def tmdb(case: Case) -> RecordedTmdb:
    """TMDB as the case recorded it (`tmdb_replies`)."""
    return RecordedTmdb(tmdb_replies(case))


def checked(
    case: Case, root: Path, measurements: answerers.Answerer | None = None
) -> Answerers:
    """Every need `case` has, answered as the command line routes them: the
    services as the case recorded them, the library as the share under
    `root` stands, and the measurements by `measurements`, by default the
    case's own, since a test's share holds no media to measure. What the
    executor asks again before filing, and what `reelbarrow file` plans
    from."""
    services = RecordedReplies(case)
    return answerers.live(
        services,
        services,
        ShareLibrary(root, "movies"),
        None,
        measurements or Recording(case).answers,
    )


class RecordedReplies:
    """TMDB's and TheDiscDB's clients, as a case recorded what each
    gave: `trimmed` by request, as the live clients give it."""

    def __init__(self, case: Case) -> None:
        self._given = {
            answer.need.recorded_as: answer.given
            for answer in case.evidence.answers
            if isinstance(answer.need, ServiceReply)
        }

    def trimmed(self, request: str, /) -> dict:
        given = self._given[request]
        assert isinstance(given, dict)
        return given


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
    measured them: each file sparse, at its size, and every node at its
    modification time, so the plan's basis matches the tree exactly. The
    files hold no media; nothing here reads them."""
    analysis = case.analysis
    folders = [analysis.completed] if analysis.completed else []
    folders += analysis.raw
    nodes: list[Node] = []
    for folder in folders:
        (root / folder.path).mkdir(parents=True)
        nodes.append(folder)
        for under in folder.folders:
            (root / under.path).mkdir(parents=True, exist_ok=True)
            nodes.append(under)
        for file in folder.files:
            with open(root / file.path, "wb") as made:
                made.truncate(file.size)
            nodes.append(file)
    # Deepest first, so a folder's time is set after what is made in it.
    for node in sorted(nodes, key=lambda n: -len(PurePosixPath(n.path).parts)):
        ns = _ns(node.mtime)
        os.utime(root / node.path, ns=(ns, ns))


def _ns(when: datetime) -> int:
    # Exact, where a float timestamp would round the microseconds.
    delta = when - datetime.fromtimestamp(0, when.tzinfo)
    return (delta.days * 86_400 + delta.seconds) * 10**9 + delta.microseconds * 1000
