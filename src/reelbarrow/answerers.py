"""The answerers: each meets needs from one source, and `Answerers`
routes each need to the one for its kind. Every answerer has one shape,
`answer(needs)`, giving each need its `Answer`, whether its source is live
or recorded:

- **live** (`live`): a service's replies by request (`ReplyAnswers`, over
  TMDB's or TheDiscDB's client), the share's library (`LibraryAnswers`),
  and the case folder (`CaseFolderAnswers`). The gatherer plans with
  these, and the executor asks every recorded need of them again before
  filing.
- **recorded** (`Recording`): a case's own answers (`RecordedAnswers`), so a
  case plans again through the same loop and planner it was planned by.
  Replay plans so, and a test plans a fixture's case so, with a library of
  its own in place of the case's. A filed case the case names by its hash
  is read from beside it (`FiledBeside`).

Each answer is made by its need (`Need.answered`), which keeps what the
source gave in the form a case records it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Protocol

from reelbarrow import case_dir
from reelbarrow.case import Case
from reelbarrow.interfaces import Library, TrimmedReplies
from reelbarrow.library import holds_film
from reelbarrow.model import Answer, Need, PathState
from reelbarrow.needs import (
    Answers,
    CarriedOut,
    CarriedOutCase,
    DiscLabels,
    FiledCase,
    LibraryFolders,
    LibraryPath,
    ServiceReply,
    TmdbFind,
    TmdbMovie,
)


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
                case _:
                    raise TypeError(f"the library doesn't answer {need!r}")
        return answers


@dataclass(frozen=True)
class CaseFolderAnswers:
    """The case folder's record of a unit, as `REELBARROW_CASE_DIR` holds
    it: the cases of its that were carried out (`CarriedOut`), and a filed
    case's evidence by its hash (`FiledCase`). `folder` is None where no
    case folder is set, which records nothing carried out: a unit filed
    then plans gone, which still buries nothing.

    Never cached: the run writes the case folder as it files."""

    folder: Path | None

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            match need:
                case CarriedOut(source=source, id=id):
                    found = (
                        []
                        if self.folder is None
                        else case_dir.carried_out(self.folder, source, id)
                    )
                    answers.append(need.answered({"cases": _carried(found)}))
                case FiledCase(source=source, id=id, hash=hash):
                    if self.folder is None:
                        raise case_dir.Unreadable("no case folder is set")
                    unit = case_dir.unit(self.folder, source, id)
                    answers.append(need.answered(case_dir.filed(unit, hash).evidence))
                case _:
                    raise TypeError(f"the case folder doesn't answer {need!r}")
        return answers


def _carried(found: Sequence[Case]) -> list[dict]:
    """Each carried-out case as `CarriedOut`'s answer holds it."""
    return [
        CarriedOutCase(
            hash=case.hash,
            result=case.result.value,
            finished=case.finished,
            manifest_sha256=case.manifest.sha256,
        ).model_dump(mode="json")
        for case in found
        if case.result is not None and case.finished is not None
    ]


@dataclass(frozen=True)
class FiledBeside:
    """A filed case a recorded case names by its hash (`FiledCase`), read
    from beside it: the case folder's unit folder a case file is in, or a
    fixture's folder, where `replay --export` copies it. `folder` is None
    where the case has no file, which answers nothing."""

    folder: Path | None

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            if not isinstance(need, FiledCase):
                raise TypeError(f"a filed case beside doesn't answer {need!r}")
            if self.folder is None:
                raise _gap(need)
            try:
                filed = case_dir.filed(self.folder, need.hash)
            except case_dir.Unreadable as error:
                raise _gap(need, str(error)) from error
            answers.append(need.answered(filed.evidence))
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


def _gap(need: Need, why: str | None = None) -> Unanswerable:
    """A need a case holds no answer to, named as replay reports it."""
    match need:
        case CarriedOut(source=source, id=id):
            return Unanswerable(
                "case folder",
                f"cases carried out of {source} {id}",
                f"the cases carried out of {source} {id} are not among the "
                "case's answers",
            )
        case FiledCase(hash=hash):
            return Unanswerable(
                "case folder",
                f"filed case reelbarrow-{hash}",
                why or f"the filed case reelbarrow-{hash} isn't beside the case",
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
        case LibraryFolders(name=name, tmdb_id=tmdb_id):
            return Unanswerable(
                "library",
                f"film folders for {name}, TMDB {tmdb_id}",
                f"the library's folders for {name} or TMDB {tmdb_id} are not "
                "among the case's answers",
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
    # The folder the case's file is in, where a filed case it names by its
    # hash is read from (`FiledBeside`). None: the case has no file.
    beside: Path | None = None

    @property
    def answers(self) -> RecordedAnswers:
        return RecordedAnswers(self.case.evidence.answers, self.movies)

    def answerer(
        self, library: Library | None = None, cases: Answerer | None = None
    ) -> Answerers:
        """The case's answers, routed as live ones are. `library` puts a
        library in the case's place, and `cases` a case folder."""
        recorded = self.answers
        return _routed(
            tmdb=recorded,
            thediscdb=recorded,
            library=recorded if library is None else LibraryAnswers(library),
            carried_out=recorded if cases is None else cases,
            filed=FiledBeside(self.beside) if cases is None else cases,
        )


def live(
    tmdb: TrimmedReplies,
    thediscdb: TrimmedReplies,
    library: Library,
    case_folder: Path | None,
) -> Answerers:
    """Every need the planner has, answered by the services' replies, the
    share's library, and the case folder (`REELBARROW_CASE_DIR`, None where
    it is unset), as `reelbarrow plan` answers them, and the executor asks
    them again before filing. Of a service, only its replies by request are
    asked (`trimmed`)."""
    cases = CaseFolderAnswers(case_folder)
    return _routed(
        tmdb=ReplyAnswers(tmdb),
        thediscdb=ReplyAnswers(thediscdb),
        library=LibraryAnswers(library),
        carried_out=cases,
        filed=cases,
    )


def _routed(
    *,
    tmdb: Answerer,
    thediscdb: Answerer,
    library: Answerer,
    carried_out: Answerer,
    filed: Answerer,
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
            CarriedOut: carried_out,
            FiledCase: filed,
        }
    )
