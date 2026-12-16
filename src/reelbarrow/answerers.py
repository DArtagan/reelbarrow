"""The answerers: each meets one source's needs through that source's
interface (`reelbarrow.interfaces`), whatever stands behind it, and
`Answerers` routes each need to the one for its kind.

The gatherer gives each a live client: TMDB's, TheDiscDB's, and the
share's library. Replay gives each a recording of a case instead, so a
case plans again through the same code it was planned by, and only the
source differs (`reelbarrow.replay`).

Each answer is given in the form a case records it: TMDB's and
TheDiscDB's replies trimmed, as their clients record them, and the
library's `PathState` and `FilmFolders` as the plan's basis keeps them.
"""

from collections.abc import Mapping, Sequence
from typing import Protocol

from reelbarrow.interfaces import Library, TheDiscDb, TmdbRecording
from reelbarrow.model import Answer, Need
from reelbarrow.needs import (
    DiscLabels,
    LibraryFolders,
    LibraryPath,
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


def sources(tmdb: TmdbRecording, thediscdb: TheDiscDb, library: Library) -> Answerers:
    """Every need the planner has today, each routed to its source."""
    tmdb_answers = TmdbAnswers(tmdb)
    library_answers = LibraryAnswers(library)
    return Answerers(
        {
            TmdbFind: tmdb_answers,
            TmdbMovie: tmdb_answers,
            DiscLabels: TheDiscDbAnswers(thediscdb),
            LibraryPath: library_answers,
            LibraryFolders: library_answers,
        }
    )
