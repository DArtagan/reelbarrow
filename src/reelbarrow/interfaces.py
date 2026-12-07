"""The outside services, as the gatherer and the executor ask them: one
`Protocol` each, met by a client that calls the service and by a recording
that replays its replies (*The planner's structure*, in the design).

The planner and its stages never import these: they ask nothing, so nothing
they run can reach the network. `tests/test_planner_imports.py` holds that.
"""

from collections.abc import Sequence
from typing import Protocol

from reelbarrow.model import PathState
from reelbarrow.thediscdb import ReleaseRecord
from reelbarrow.tmdb import Credits, Details, Images, Movie


class Tmdb(Protocol):
    def movie_ids_for_imdb(self, imdb_id: str) -> list[int]:
        """TMDB's ids of the films with this IMDb id."""
        ...

    def movie(self, tmdb_id: int) -> Movie: ...


class TmdbSidecars(Tmdb, Protocol):
    """What filing asks TMDB besides what planning does, and every reply it
    gave, trimmed, by request: a unit's own client holds that unit's."""

    recorded: dict[str, dict]

    def details(self, tmdb_id: int) -> Details: ...

    def credits(self, tmdb_id: int) -> Credits: ...

    def images(self, tmdb_id: int) -> Images: ...


class TheDiscDb(Protocol):
    recorded: dict[str, dict]

    def disc(self, content_hash: str) -> list[ReleaseRecord]:
        """Every release record of the disc with this content hash; none if
        TheDiscDB doesn't know it."""
        ...


class Library(Protocol):
    def movie_folders(self) -> Sequence[str]:
        """The names of the film library's folders."""
        ...

    def stat(self, path: str) -> PathState: ...
