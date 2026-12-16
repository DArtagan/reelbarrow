"""The answerers: each meets needs from one source, and `Answerers`
routes each need to the one for its kind. Every answerer has one shape,
`answer(needs)`, giving each need its `Answer`, whether its source is live
or recorded, and says in each answer how it came by it (`Answer.how`):

- **a service's replies**, by request (`ReplyAnswers`): TMDB's or
  TheDiscDB's client, asked (`live`), or a case's `replies`, read
  (`RecordedReplies`, in `Recording`). One answerer serves all of them,
  since each gives the trimmed reply a case records, by the request
  `ServiceReply.recorded_as` names;
- **the library**: the share's, asked (`LibraryAnswers`), or a case's
  plan's basis, read (`BasisAnswers`).

So a case plans again through the same loop and planner it was planned
by, and only the source differs: replay does so, and a test plans a
fixture's case so, with a library of its own.

Each answer is given in the form a case records it: TMDB's and
TheDiscDB's replies trimmed, as their clients record them, and the
library's `PathState` and `FilmFolders` as the plan's basis keeps them.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Protocol

from reelbarrow.case import Case
from reelbarrow.interfaces import Library, TheDiscDb, Tmdb, TrimmedReplies
from reelbarrow.library import holds_film
from reelbarrow.model import (
    ASKED,
    RECORDED,
    Answer,
    Basis,
    FilmFolders,
    Need,
    PathState,
)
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


@dataclass(frozen=True)
class ReplyAnswers:
    """A service's needs, answered by its replies, by request: a client
    asks the service, and a recording reads a case. `how` is what each
    answer says of how it was come by."""

    replies: TrimmedReplies
    how: str = ASKED

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            if not isinstance(need, ServiceReply):
                raise TypeError(f"a service's replies don't answer {need!r}")
            reply = self.replies.trimmed(need.recorded_as)
            answers.append(need.answered(reply, self.how))
        return answers


# Each service as a sentence names it.
_NAMED = {"tmdb": "TMDB", "thediscdb": "TheDiscDB"}


@dataclass(frozen=True)
class RecordedReplies:
    """One service's replies as a case records them, by request: the
    `TrimmedReplies` a `ReplyAnswers` reads, naming any gap."""

    service: str
    kept: Mapping[str, dict]

    def trimmed(self, request: str) -> dict:
        if request not in self.kept:
            named = _NAMED.get(self.service, self.service)
            raise Unanswerable(
                self.service,
                request,
                f"{named} {request} is not among the case's replies",
            )
        return self.kept[request]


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


# One of `BasisAnswers`' ways to answer a path's state: the state and how
# it was answered, or None where this way can't.
type _PathAnswer = tuple[PathState, str] | None


@dataclass(frozen=True)
class BasisAnswers:
    """The library's needs, answered from a plan's basis alone: which of
    its folders hold the film from `library.films`, and a path's state
    from `paths`, each answer saying how the basis gave it.

    `movies` is the film library's folder (`Settings.movies`), whose paths
    the basis is written in. A question the basis can't answer raises
    `Unanswerable`.
    """

    basis: Basis
    movies: str = "movies"

    def answer(self, needs: frozenset[Need]) -> Sequence[Answer]:
        answers: list[Answer] = []
        for need in needs:
            match need:
                case LibraryPath(path=path):
                    state, how = self._stat(path)
                    answers.append(need.answered(state, how))
                case LibraryFolders(name=name, tmdb_id=tmdb_id):
                    folders = self._film_folders(name, tmdb_id)
                    answers.append(need.answered(folders, RECORDED))
                case _:
                    raise TypeError(f"a plan's basis doesn't answer {need!r}")
        return answers

    def _film_folders(self, name: str, tmdb_id: int) -> FilmFolders:
        """The library's recorded answer for this film, by its `Title (Year)`
        name and TMDB id together."""
        films = self.basis.library.films if self.basis.library is not None else []
        for answer in films:
            if (answer.name, answer.tmdb_id) == (name, tmdb_id):
                return answer
        raise Unanswerable(
            "library",
            f"film folders for {name}, TMDB {tmdb_id}",
            f"the library's folders for {name} or TMDB {tmdb_id} are not among "
            "the case's answers",
        )

    def _stat(self, path: str) -> tuple[PathState, str]:
        """A path's state, and how, by the first way the basis can answer
        it:

        - the path's own recorded state;
        - absent, inside a folder recorded absent;
        - absent, in a folder for a film the library answered no folders
          for, since it holds no such folder.
        """
        for way in (self._recorded, self._inside_absent, self._in_film_without_any):
            answer = way(path)
            if answer is not None:
                return answer
        raise Unanswerable(
            "library", f"state of {path}", f"{path} is not among the case's paths"
        )

    def _states(self) -> dict[str, PathState]:
        return {state.path: state for state in self.basis.paths}

    def _recorded(self, path: str) -> _PathAnswer:
        """The path's own state, as the basis recorded it."""
        state = self._states().get(path)
        return None if state is None else (state, RECORDED)

    def _inside_absent(self, path: str) -> _PathAnswer:
        """Absent, where a folder holding the path was recorded absent."""
        states = self._states()
        for folder in PurePosixPath(path).parents:
            state = states.get(str(folder))
            if state is not None and not state.present:
                return _absent(path), f"inside {folder}, recorded absent"
        return None

    def _in_film_without_any(self, path: str) -> _PathAnswer:
        """Absent, where the path's top folder under the film library is
        one for a film the library answered no folders for."""
        movies = PurePosixPath(self.movies)
        under = PurePosixPath(path)
        if under == movies or not under.is_relative_to(movies):
            return None
        top = under.relative_to(movies).parts[0]
        films = self.basis.library.films if self.basis.library is not None else []
        for answer in films:
            if not answer.folders and holds_film(top, answer.name, answer.tmdb_id):
                how = f"a folder for {answer.name}, of which the library answered none"
                return _absent(path), how
        return None


def _absent(path: str) -> PathState:
    """A path's state when it isn't there."""
    return PathState(path=path, present=False)


@dataclass(frozen=True)
class Recording:
    """A case's recorded answers, as an answerer for planning its evidence
    (`Case.evidence`) again: the services' needs from its `replies`, and
    the library's from its plan's basis.

    `answerer(library)` puts another library in the basis's place, for a
    test that plans one case against several states of the library.
    """

    case: Case
    movies: str = "movies"

    def answerer(self, library: Library | None = None) -> Answerers:
        replies = self.case.replies
        return _routed(
            tmdb=ReplyAnswers(RecordedReplies("tmdb", replies.tmdb), RECORDED),
            thediscdb=ReplyAnswers(
                RecordedReplies("thediscdb", replies.thediscdb), RECORDED
            ),
            library=(
                BasisAnswers(self.case.plan.basis, self.movies)
                if library is None
                else LibraryAnswers(library)
            ),
        )


def live(tmdb: Tmdb, thediscdb: TheDiscDb, library: Library) -> Answerers:
    """Every need the planner has, answered by the services' clients and
    the share's library, as `reelbarrow plan` answers them."""
    return _routed(
        tmdb=ReplyAnswers(tmdb),
        thediscdb=ReplyAnswers(thediscdb),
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
