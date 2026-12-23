"""The answerers: each meets needs from one source, and `Answerers`
routes each need to the one for its kind. Every answerer has one shape,
`answer(needs)`, giving each need its `Answer`, whether its source is live
or recorded:

- **live** (`live`): a service's replies by request (`ReplyAnswers`, over
  TMDB's or TheDiscDB's client), the share's library (`LibraryAnswers`),
  the case folder (`CaseFolderAnswers`), and the share's files measured
  (`Measurer`). The gatherer plans with these, its measurements answered
  from the manifest's earlier cases first (`Measuring`), and the executor asks
  every recorded need of them again before filing, its measurements of
  the measurer alone.
- **recorded** (`Recording`): a case's own answers (`RecordedAnswers`), so a
  case plans again through the same loop and planner it was planned by.
  Replay plans so, and a test plans a fixture's case so, with a library of
  its own in place of the case's.

Each answer is made by its need (`Need.answered`), which keeps what the
source gave in the form a case records it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path, PurePosixPath
from typing import Protocol

from reelbarrow.analyse import MEASURE_VERSION, measure
from reelbarrow.case import Case
from reelbarrow.case_folder import CaseFolder
from reelbarrow.interfaces import Library, TrimmedReplies
from reelbarrow.library import holds_film
from reelbarrow.model import Answer, Need, PathState, ServiceError, Unit
from reelbarrow.needs import (
    ASKED_BY_STAGES,
    MEASUREMENTS,
    Answers,
    CarriedOut,
    DiscLabels,
    Filing,
    LibraryFolders,
    LibraryListing,
    LibraryPath,
    Measurement,
    ServiceReply,
    TmdbFind,
    TmdbMovie,
)
from reelbarrow.run_cache import cached_per_run


class Answerer(Protocol):
    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        """An answer to each of `needs`, each made by its need
        (`Need.answered`). A service that doesn't answer raises
        `ServiceError`; one that answers "no such thing" answers."""
        ...


class Unanswered(Exception):
    """A need no answerer takes: a kind of need the gatherer has no source
    for, which is a programming error, not a service down."""


class Unanswerable(Exception):
    """A need a recording holds no answer to: a gap in the case, which
    replay reports rather than guess.

    `service` is who would have been asked (`tmdb`, `thediscdb`, or
    `library`), `request` is what was asked, and `detail` says it in a
    sentence. Replay's `--json` gives the first two as the failure's
    `asked`.
    """

    def __init__(self, service: str, request: str, detail: str) -> None:
        super().__init__(detail)
        self.service = service
        self.request = request
        self.detail = detail


class Answerers:
    """Routes each need to the answerer for its kind, asking each answerer
    once for all of its needs."""

    def __init__(self, routes: Mapping[type[Need], Answerer]) -> None:
        self._routes = dict(routes)

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        by_answerer: dict[int, tuple[Answerer, set[Need]]] = {}
        for need in needs:
            answerer = self._route(need)
            by_answerer.setdefault(id(answerer), (answerer, set()))[1].add(need)
        return [
            answer
            for answerer, asked in by_answerer.values()
            for answer in answerer.answer(frozenset(asked))
        ]

    def _route(self, need: Need) -> Answerer:
        answerer = self._routes.get(type(need))
        if answerer is None:
            raise Unanswered(f"no answerer takes {type(need).__name__}")
        return answerer


@dataclass(frozen=True)
class ReplyAnswers:
    """A service's needs, answered by its client's replies, by request."""

    replies: TrimmedReplies

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            if not isinstance(need, ServiceReply):
                raise TypeError(f"a service's replies don't answer {need!r}")
            answers.append(need.answered(self.replies.trimmed(need.recorded_as)))
        return answers


@dataclass(frozen=True)
class LibraryAnswers:
    """The library's paths' states, and its folders for a film, as the
    share's library answers them."""

    library: Library

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            match need:
                case LibraryPath(path=path):
                    answers.append(need.answered(self.library.stat(path)))
                case LibraryFolders(name=name, tmdb_id=tmdb_id):
                    answers.append(
                        need.answered(self.library.film_folders(name, tmdb_id))
                    )
                case LibraryListing(path=path):
                    answers.append(need.answered(self.library.listing(path)))
                case _:
                    raise TypeError(f"the library doesn't answer {need!r}")
        return answers


@dataclass(frozen=True)
class CaseFolderAnswers:
    """The case folder's record of a unit, as `REELBARROW_CASE_DIR` holds
    it: its filings, the cases whose plans were carried out (`CarriedOut`).
    `folder` is None where no case folder is set, which records no filing:
    a unit filed then plans gone, which still buries nothing.

    Never cached: the run writes the case folder as it files."""

    folder: CaseFolder | None

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            match need:
                case CarriedOut():
                    found = (
                        []
                        if self.folder is None
                        else self.folder.unit_folder(need.unit).carried_out
                    )
                    answers.append(need.answered(_filings(found)))
                case _:
                    raise TypeError(f"the case folder doesn't answer {need!r}")
        return answers


def _filings(found: Sequence[Case]) -> list[Filing]:
    """Each carried-out case as `CarriedOut`'s answer holds it."""
    return [
        Filing(
            hash=case.hash,
            result=case.result.value,
            finished=case.finished,
            manifest_sha256=case.manifest.sha256,
        )
        for case in found
        if case.result is not None and case.finished is not None
    ]


class ShareChanged(ServiceError):
    """A file or folder changed between its listing and its measuring: not
    measured, since its new content would be recorded under its old key.
    The unit is left unplanned, and the next run lists it again."""


@dataclass(eq=False)
class Measurer:
    """The share's files measured, live: the one answerer that reads
    media. Each measurement is kept for the run (`cached_per_run`), keyed
    by its need, so a file is measured once a run however often it is
    asked, the check before filing included.

    It refuses a need whose file no longer matches it, rather than measure
    the file's new content under the old key (`ShareChanged`). `read` is
    each need it measured, not served from the run's cache: what this run
    read of the share for whoever holds this measurer."""

    video_root: Path
    read: list[Measurement] = field(default_factory=list)

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            if not isinstance(need, Measurement):
                raise TypeError(f"the measurer doesn't answer {need!r}")
            answers.append(self._measured(need))
        return answers

    @cached_per_run
    def _measured(self, need: Measurement) -> Answer:
        changed = measure.unchanged(self.video_root, need)
        if changed is not None:
            raise ShareChanged(f"{changed} since it was listed, so it isn't measured")
        self.read.append(need)
        return need.made(measure.measure(self.video_root, need))


class Why(StrEnum):
    """Why a measurement wasn't answered from an earlier case, and so was
    measured."""

    NEW = "new"
    CHANGED = "changed since its last case"
    VERSION = "measured by older code"
    FAILED = "failed last time"


@dataclass(eq=False)
class EarlierCases:
    """The measurements a manifest's earlier cases hold, as the case
    folder keeps them, the newest case's first. Only its own: a file is
    never answered from another manifest's case of the same path, so a
    measurement can't leave its job. None where no case folder is set,
    which holds none."""

    folder: CaseFolder | None
    unit: Unit
    _held: dict[Need, Answer] | None = None
    _paths: set[tuple[str, tuple[str, ...]]] | None = None

    def find(self, need: Measurement) -> Answer | Why:
        """The answer to reuse, or why there is none."""
        held, paths = self._read()
        found = held.get(need)
        if found is None:
            return Why.CHANGED if (need.kind, need.paths) in paths else Why.NEW
        assert isinstance(found.need, Measurement)
        if found.need.version(found.given) != MEASURE_VERSION:
            return Why.VERSION
        if need.failed(found.value):
            return Why.FAILED
        return found

    def _read(self) -> tuple[dict[Need, Answer], set[tuple[str, tuple[str, ...]]]]:
        if self._held is None or self._paths is None:
            cases = (
                [] if self.folder is None else self.folder.unit_folder(self.unit).cases
            )
            held: dict[Need, Answer] = {}
            paths: set[tuple[str, tuple[str, ...]]] = set()
            for case in sorted(cases, key=lambda case: case.planned, reverse=True):
                for recorded in case.answers:
                    if isinstance(recorded.need, Measurement):
                        held.setdefault(recorded.need, recorded.answer)
                        paths.add((recorded.need.kind, recorded.need.paths))
            self._held, self._paths = held, paths
        return self._held, self._paths


@dataclass(eq=False)
class Measuring:
    """A manifest's measurements while it is planned: each answered from its
    earlier cases where its file is unchanged, and measured by `live`
    where not. The account of what it asked, and what it read and why, is
    the run's report of its measuring."""

    earlier: EarlierCases
    live: Measurer
    # Each path asked of, as a person counts it: a video, or a disc.
    asked: dict[str, str] = field(default_factory=dict)
    # Each path read of the share, and why it wasn't answered from a case.
    measured: dict[str, Why] = field(default_factory=dict)

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in sorted(needs, key=repr):
            if not isinstance(need, Measurement):
                raise TypeError(f"measuring doesn't answer {need!r}")
            self.asked |= dict.fromkeys(need.paths, need.counted_as)
            found = self.earlier.find(need)
            if isinstance(found, Answer):
                answers.append(found)
                continue
            before = len(self.live.read)
            answers += self.live.answer(frozenset({need}))
            if len(self.live.read) > before:
                for path in need.paths:
                    self.measured.setdefault(path, found)
        return answers


# Each source as a sentence names it.
_NAMED = {"tmdb": "TMDB", "thediscdb": "TheDiscDB"}


@dataclass(frozen=True)
class RecordedAnswers:
    """Every need, answered from a case's answers.

    A need the case holds is answered as it was. A library path it doesn't
    is answered where the recorded answers imply it (`inferred`): a rule
    changed since may ask of a path the case never recorded, and these are
    the only answers the case holds the fact for. Any other need it doesn't
    hold raises `Unanswerable`, never guessed at.

    `movies` is the film library's folder (`Settings.movies`), whose paths
    the needs name.
    """

    answers: Answers
    movies: str = "movies"

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        return [self._answer(need) for need in needs]

    def _answer(self, need: Need) -> Answer:
        if need in self.answers:
            return self.answers.answer(need)
        if isinstance(need, LibraryPath):
            implied = inferred(need.path, self.answers, self.movies)
            if implied is not None:
                return need.answered(implied[0])
        raise _gap(need)

    def inferred(self, path: str) -> str | None:
        """How the answers imply a library path's state the case didn't
        record, in words; None where it recorded it, or they don't."""
        if LibraryPath(path) in self.answers:
            return None
        implied = inferred(path, self.answers, self.movies)
        return None if implied is None else implied[1]


def inferred(path: str, answers: Answers, movies: str) -> tuple[PathState, str] | None:
    """A library path's state, and the words for why, where answers about
    other paths imply it:

    - absent, inside a folder answered absent, since a file can't be inside
      a folder that isn't there;
    - absent, in a folder for a film the library answered it holds no
      folder of.

    None where neither does."""
    absent = PathState(path=path, present=False)
    for folder in PurePosixPath(path).parents:
        holder = LibraryPath(str(folder))
        if holder in answers and not answers[holder].present:
            return absent, f"inside {folder}, recorded absent"
    under, library = PurePosixPath(path), PurePosixPath(movies)
    if under == library or not under.is_relative_to(library):
        return None
    top = under.relative_to(library).parts[0]
    for answer in answers:
        if isinstance(answer.need, LibraryFolders):
            films = answer.value
            if not films.folders and holds_film(top, films.name, films.tmdb_id):
                why = f"a folder for {films.name}, of which the library answered none"
                return absent, why
    return None


def _gap(need: Need) -> Unanswerable:
    """A need a case holds no answer to, named as replay reports it."""
    match need:
        case CarriedOut():
            return Unanswerable(
                "case folder",
                f"filings of {need.unit}",
                f"the filings of {need.unit} are not among the case's answers",
            )
        case ServiceReply():
            named = _NAMED.get(need.service, need.service)
            return Unanswerable(
                need.service,
                need.recorded_as,
                f"{named} {need.recorded_as} is not among the case's answers",
            )
        case LibraryPath(path=path):
            return Unanswerable(
                "library", f"state of {path}", f"{path} is not among the case's paths"
            )
        case LibraryListing(path=path):
            return Unanswerable(
                "library",
                f"listing of {path}",
                f"the listing of {path} is not among the case's answers",
            )
        case LibraryFolders(name=name, tmdb_id=tmdb_id):
            return Unanswerable(
                "library",
                f"film folders for {name}, TMDB {tmdb_id}",
                f"the library's folders for {name} or TMDB {tmdb_id} are not "
                "among the case's answers",
            )
        case Measurement():
            what = f"{need.kind.replace('_', ' ')} of {' and '.join(need.paths)}"
            return Unanswerable(
                "share", what, f"the {what} is not among the case's answers"
            )
    return Unanswerable("", repr(need), f"{need!r} is not among the case's answers")


@dataclass(frozen=True)
class Recording:
    """A case's answers, as an answerer for planning its evidence again.

    `answerer(library)` puts another library in the case's place, for a
    test that plans one case against several states of the library.
    """

    case: Case
    movies: str = "movies"

    @property
    def answers(self) -> RecordedAnswers:
        return RecordedAnswers(self.case.evidence.answers, self.movies)

    def answerer(
        self,
        library: Library | None = None,
        cases: Answerer | None = None,
        measurements: Answerer | None = None,
    ) -> Answerers:
        """The case's answers, routed as live ones are. `library` puts a
        library in the case's place, `cases` a case folder, and
        `measurements` a measurer."""
        recorded = self.answers
        return _routed(
            tmdb=recorded,
            thediscdb=recorded,
            library=recorded if library is None else LibraryAnswers(library),
            carried_out=recorded if cases is None else cases,
            measurements=recorded if measurements is None else measurements,
        )


def live(
    tmdb: TrimmedReplies,
    thediscdb: TrimmedReplies,
    library: Library,
    case_folder: CaseFolder | None,
    measurements: Answerer,
) -> Answerers:
    """Every need the planner has, answered by the services' replies, the
    share's library, the case folder (`REELBARROW_CASE_DIR`, None where it
    is unset), and `measurements`, as `reelbarrow plan` answers them, and
    the executor asks them again before filing. Of a service, only its
    replies by request are asked (`trimmed`). `measurements` is `Measuring`
    while planning, and the `Measurer` alone before filing, so a file whose
    measurement came from an earlier case is measured afresh."""
    return _routed(
        tmdb=ReplyAnswers(tmdb),
        thediscdb=ReplyAnswers(thediscdb),
        library=LibraryAnswers(library),
        carried_out=CaseFolderAnswers(case_folder),
        measurements=measurements,
    )


def _routed(
    *,
    tmdb: Answerer,
    thediscdb: Answerer,
    library: Answerer,
    carried_out: Answerer,
    measurements: Answerer,
) -> Answerers:
    """Each kind of need the planner has, routed to its source's answerer:
    the one table, live or recorded."""
    return Answerers(
        {
            TmdbFind: tmdb,
            TmdbMovie: tmdb,
            DiscLabels: thediscdb,
            LibraryPath: library,
            LibraryFolders: library,
            LibraryListing: library,
            CarriedOut: carried_out,
            **dict.fromkeys((*MEASUREMENTS, *ASKED_BY_STAGES), measurements),
        }
    )
