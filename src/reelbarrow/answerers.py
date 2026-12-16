"""The answerers: each meets needs from one source, and `Answerers`
routes each need to the one for its kind. Every answerer has one shape,
`answer(needs)`, giving each need its `Answer`, whether its source is live
or recorded:

- **live**, over a source's interface (`reelbarrow.interfaces`):
  `TmdbAnswers`, `TheDiscDbAnswers`, and `LibraryAnswers`, which the
  gatherer gives TMDB's and TheDiscDB's clients and the share's library
  (`live`);
- **recorded**, from a case (`Recording`): `RecordedReplies` answers any
  service's need from the case's `replies`, and `BasisAnswers` the
  library's from its plan's basis.

So a case plans again through the same loop and planner it was planned
by, and only the source differs: replay does so, and a test plans a
fixture's case so, with a library of its own.

Each answer is given in the form a case records it: TMDB's and
TheDiscDB's replies trimmed, as their clients record them, and the
library's `PathState` and `FilmFolders` as the plan's basis keeps them.
"""

from collections.abc import Mapping, Sequence
from pathlib import PurePosixPath
from typing import Protocol

from reelbarrow.executor import Case
from reelbarrow.interfaces import Library, TheDiscDb, TmdbRecording
from reelbarrow.library import holds_film
from reelbarrow.model import Answer, Basis, FilmFolders, Need, PathState
from reelbarrow.needs import (
    DiscLabels,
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


class TmdbAnswers:
    """TMDB's films for an IMDb id, and a film's record, as its client
    recorded them."""

    def __init__(self, tmdb: TmdbRecording) -> None:
        self._tmdb = tmdb

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            match need:
                case TmdbFind(imdb_id=imdb_id):
                    self._tmdb.movie_ids_for_imdb(imdb_id)
                case TmdbMovie(tmdb_id=tmdb_id):
                    self._tmdb.details(tmdb_id)
                case _:
                    raise TypeError(f"TMDB doesn't answer {need!r}")
            answers.append(need.answered(self._tmdb.recorded[need.recorded_as]))
        return answers


class TheDiscDbAnswers:
    """TheDiscDB's reply for a disc, by its content hash."""

    def __init__(self, thediscdb: TheDiscDb) -> None:
        self._thediscdb = thediscdb

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            if not isinstance(need, DiscLabels):
                raise TypeError(f"TheDiscDB doesn't answer {need!r}")
            answers.append(need.answered(self._thediscdb.reply(need.content_hash).body))
        return answers


class LibraryAnswers:
    """The library's paths' states, and its folders for a film."""

    def __init__(self, library: Library) -> None:
        self._library = library

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            match need:
                case LibraryPath(path=path):
                    answers.append(need.answered(self._library.stat(path)))
                case LibraryFolders(name=name, tmdb_id=tmdb_id):
                    answers.append(
                        need.answered(self._library.film_folders(name, tmdb_id))
                    )
                case _:
                    raise TypeError(f"the library doesn't answer {need!r}")
        return answers


# Each service as a sentence names it.
_NAMED = {"tmdb": "TMDB", "thediscdb": "TheDiscDB"}


class RecordedReplies:
    """Any service's needs, answered from replies as a case records them:
    by the service, then by the request each answers
    (`ServiceReply.service` and `recorded_as`)."""

    def __init__(self, replies: Mapping[str, Mapping[str, object]]) -> None:
        self._replies = {service: dict(kept) for service, kept in replies.items()}

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            if not isinstance(need, ServiceReply):
                raise TypeError(f"a service's replies don't answer {need!r}")
            kept = self._replies.get(need.service, {})
            if need.recorded_as not in kept:
                named = _NAMED.get(need.service, need.service)
                raise Unanswerable(
                    need.service,
                    need.recorded_as,
                    f"{named} {need.recorded_as} is not among the case's replies",
                )
            answers.append(need.answered(kept[need.recorded_as]))
        return answers


# One of `BasisAnswers`' ways to answer a path's state: the state and the
# words for how it was answered, or None where this way can't.
type _PathAnswer = tuple[PathState, str] | None


class BasisAnswers:
    """The library's needs, answered from a plan's basis alone: which of
    its folders hold the film from `library.films`, and a path's state
    from `paths`.

    `movies` is the film library's folder (`Settings.movies`), whose paths
    the basis is written in. A question the basis can't answer raises
    `Unanswerable`. `answered_by` maps each path whose state was asked to
    the words for how it was answered, which replay's `--json` reports.
    """

    def __init__(self, basis: Basis, movies: str) -> None:
        self._states = {state.path: state for state in basis.paths}
        self._films = basis.library.films if basis.library is not None else []
        self._movies = PurePosixPath(movies)
        self.answered_by: dict[str, str] = {}

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            match need:
                case LibraryPath(path=path):
                    answers.append(need.answered(self._stat(path)))
                case LibraryFolders(name=name, tmdb_id=tmdb_id):
                    answers.append(need.answered(self._film_folders(name, tmdb_id)))
                case _:
                    raise TypeError(f"a plan's basis doesn't answer {need!r}")
        return answers

    def _film_folders(self, name: str, tmdb_id: int) -> FilmFolders:
        """The library's recorded answer for this film, by its `Title (Year)`
        name and TMDB id together."""
        for answer in self._films:
            if (answer.name, answer.tmdb_id) == (name, tmdb_id):
                return answer
        raise Unanswerable(
            "library",
            f"film folders for {name}, TMDB {tmdb_id}",
            f"the library's folders for {name} or TMDB {tmdb_id} are not among "
            "the case's answers",
        )

    def _stat(self, path: str) -> PathState:
        """A path's state, by the first way the basis can answer it:

        - the path's own recorded state;
        - absent, inside a folder recorded absent;
        - absent, in a folder for a film the library answered no folders
          for, since it holds no such folder.
        """
        for way in (self._recorded, self._inside_absent, self._in_film_without_any):
            answer = way(path)
            if answer is not None:
                state, how = answer
                self.answered_by[path] = how
                return state
        raise Unanswerable(
            "library", f"state of {path}", f"{path} is not among the case's paths"
        )

    def _recorded(self, path: str) -> _PathAnswer:
        """The path's own state, as the basis recorded it."""
        state = self._states.get(path)
        return None if state is None else (state, "recorded")

    def _inside_absent(self, path: str) -> _PathAnswer:
        """Absent, where a folder holding the path was recorded absent."""
        for folder in PurePosixPath(path).parents:
            state = self._states.get(str(folder))
            if state is not None and not state.present:
                return _absent(path), f"inside {folder}, recorded absent"
        return None

    def _in_film_without_any(self, path: str) -> _PathAnswer:
        """Absent, where the path's top folder under the film library is
        one for a film the library answered no folders for."""
        under = PurePosixPath(path)
        if under == self._movies or not under.is_relative_to(self._movies):
            return None
        top = under.relative_to(self._movies).parts[0]
        for answer in self._films:
            if not answer.folders and holds_film(top, answer.name, answer.tmdb_id):
                how = f"a folder for {answer.name}, of which the library answered none"
                return _absent(path), how
        return None


def _absent(path: str) -> PathState:
    """A path's state when it isn't there."""
    return PathState(path=path, present=False)


class Recording:
    """A case's recorded answers, as an answerer for planning its evidence
    (`Case.evidence`) again: the services' needs from its `replies`, and
    the library's from its plan's basis.

    `answerer(library)` puts another library in the basis's place, for a
    test that plans one case against several states of the library.
    `answered_by` is the basis's account of how it answered each path.
    """

    def __init__(self, case: Case, movies: str = "movies") -> None:
        self._replies = RecordedReplies(
            {"tmdb": case.replies.tmdb, "thediscdb": case.replies.thediscdb}
        )
        self._basis = BasisAnswers(case.plan.basis, movies)

    @property
    def answered_by(self) -> dict[str, str]:
        return self._basis.answered_by

    def answerer(self, library: Library | None = None) -> Answerers:
        return _routed(
            tmdb=self._replies,
            thediscdb=self._replies,
            library=self._basis if library is None else LibraryAnswers(library),
        )


def live(tmdb: TmdbRecording, thediscdb: TheDiscDb, library: Library) -> Answerers:
    """Every need the planner has, answered by the services' clients and
    the share's library, as `reelbarrow plan` answers them."""
    return _routed(
        tmdb=TmdbAnswers(tmdb),
        thediscdb=TheDiscDbAnswers(thediscdb),
        library=LibraryAnswers(library),
    )


def _routed(*, tmdb: Answerer, thediscdb: Answerer, library: Answerer) -> Answerers:
    """Each kind of need the planner has, routed to its source's answerer:
    the one table, live or recorded."""
    return Answerers(
        {
            TmdbFind: tmdb,
            TmdbMovie: tmdb,
            DiscLabels: thediscdb,
            LibraryPath: library,
            LibraryFolders: library,
        }
    )
