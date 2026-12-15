"""The outside services, as the gatherer's answerers and the executor ask
them: one `Protocol` each, met by a client that calls the service and by a
recording that replays its replies (*The planner's structure*, in the
design).

The planner and its stages never import these: they ask nothing, needs
carrying their questions out, so nothing they run can reach the network.
`tests/test_planner_imports.py` holds that.
"""

from typing import Protocol

from reelbarrow.model import FilmFolders, PathState
from reelbarrow.thediscdb import Reply
from reelbarrow.tmdb import Credits, Details, Images, Movie


class Tmdb(Protocol):
    def movie_ids_for_imdb(self, imdb_id: str) -> list[int]:
        """TMDB's ids of the films with this IMDb id."""
        ...

    def movie(self, tmdb_id: int) -> Movie: ...


class TmdbRecording(Tmdb, Protocol):
    """TMDB as a unit's own client is: every reply it gave, trimmed, by
    request. The planner's answers are read from it."""

    recorded: dict[str, dict]

    def details(self, tmdb_id: int) -> Details: ...


class TmdbSidecars(TmdbRecording, Protocol):
    """What filing asks TMDB besides what planning does."""

    def credits(self, tmdb_id: int) -> Credits: ...

    def images(self, tmdb_id: int) -> Images: ...


class TheDiscDb(Protocol):
    def reply(self, content_hash: str) -> Reply:
        """Its reply for the disc with this content hash: every release
        record of the disc, none if TheDiscDB doesn't know it."""
        ...


class Library(Protocol):
    def film_folders(self, name: str, tmdb_id: int) -> FilmFolders:
        """Which of the film library's folders hold this film, by its name
        (`Title (Year)`) or its TMDB id: the planner's one question of the
        library, answered by the library's client."""
        ...

    def stat(self, path: str) -> PathState: ...
