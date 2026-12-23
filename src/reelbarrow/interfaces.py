"""The outside services, as the gatherer's answerers and the executor ask
them: one `Protocol` each, met by a client that calls the service and by a
recording that replays its replies (*The planner's structure*, in the
design).

The planner and its stages never import these: they ask nothing, needs
carrying their questions out, so nothing they run can reach the network.
`tests/test_planner_imports.py` holds that.
"""

from typing import Protocol

from reelbarrow.analyse import Folder
from reelbarrow.model import FilmFolders, PathState
from reelbarrow.thediscdb import Reply
from reelbarrow.tmdb import Credits, Details, Images


class TrimmedReplies(Protocol):
    """A service's replies, by request, trimmed as a case records them:
    what an answerer gives a need (`answerers.ReplyAnswers`), whether the
    service is asked or a case's recording read."""

    def trimmed(self, request: str, /) -> dict:
        """The reply to `request`, as `ServiceReply.recorded_as` names it:
        TMDB's API path, or TheDiscDB's content hash. A service that can't
        be asked raises `ServiceError`."""
        ...


class Tmdb(TrimmedReplies, Protocol):
    """TMDB, as a unit's own client is: every reply it gave, trimmed, by
    request (`recorded`), and each parsed for what filing asks of it."""

    recorded: dict[str, dict]

    def details(self, tmdb_id: int) -> Details: ...

    def credits(self, tmdb_id: int) -> Credits: ...

    def images(self, tmdb_id: int) -> Images: ...


class TheDiscDb(TrimmedReplies, Protocol):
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

    def listing(self, path: str) -> Folder | None:
        """A library folder, listed as a job's are: every folder and file
        under it, with its size and time. None where it isn't there."""
        ...
