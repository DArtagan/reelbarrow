"""The answerers: each meets one source's needs through that source's
interface (`reelbarrow.interfaces`), whatever stands behind it.

The gatherer gives each a live client: TMDB's, TheDiscDB's, and the
share's library. Replay gives each a recording of a case instead, so a
case plans again through the same code it was planned by, and only the
source differs (`reelbarrow.replay`).

Each answer is given in the form a case records it: TMDB's and
TheDiscDB's replies trimmed, as their clients record them, and the
library's `PathState` and `FilmFolders` as the plan's basis keeps them.
"""

from collections.abc import Mapping

from reelbarrow.gather import Answerers
from reelbarrow.interfaces import Library, TheDiscDb, TmdbRecording
from reelbarrow.model import Need
from reelbarrow.needs import (
    DiscLabels,
    LibraryFolders,
    LibraryPath,
    TmdbFind,
    TmdbMovie,
)


class TmdbAnswers:
    """TMDB's films for an IMDb id, and a film's record, as its client
    recorded them."""

    def __init__(self, tmdb: TmdbRecording) -> None:
        self._tmdb = tmdb

    def answer(self, needs: frozenset[Need]) -> Mapping[Need, object]:
        answers: dict[Need, object] = {}
        for need in needs:
            match need:
                case TmdbFind(imdb_id=imdb_id):
                    self._tmdb.movie_ids_for_imdb(imdb_id)
                case TmdbMovie(tmdb_id=tmdb_id):
                    self._tmdb.details(tmdb_id)
                case _:
                    raise TypeError(f"TMDB doesn't answer {need!r}")
            answers[need] = self._tmdb.recorded[need.recorded_as]
        return answers


class TheDiscDbAnswers:
    """TheDiscDB's reply for a disc, by its content hash."""

    def __init__(self, thediscdb: TheDiscDb) -> None:
        self._thediscdb = thediscdb

    def answer(self, needs: frozenset[Need]) -> Mapping[Need, object]:
        answers: dict[Need, object] = {}
        for need in needs:
            if not isinstance(need, DiscLabels):
                raise TypeError(f"TheDiscDB doesn't answer {need!r}")
            answers[need] = self._thediscdb.reply(need.content_hash).body
        return answers


class LibraryAnswers:
    """The library's paths' states, and its folders for a film."""

    def __init__(self, library: Library) -> None:
        self._library = library

    def answer(self, needs: frozenset[Need]) -> Mapping[Need, object]:
        answers: dict[Need, object] = {}
        for need in needs:
            match need:
                case LibraryPath(path=path):
                    answers[need] = self._library.stat(path)
                case LibraryFolders(name=name, tmdb_id=tmdb_id):
                    answers[need] = self._library.film_folders(name, tmdb_id)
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
