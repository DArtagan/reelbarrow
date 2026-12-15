"""What the planner can need, and the evidence it plans from (*Needs*, in
the design): types alone, which the planner and its stages import.

A stage that lacks an answer returns a need instead of asking, and the
gatherer (`reelbarrow.gather`) answers it and plans again. Each kind of
need is a frozen value naming its question, and `Need.read` turns an
answer, in the form a case records it, into what the planner reads. So the
planner never holds a client, and a case's recorded answers plan exactly
as the services' did.

An answer is kept as it was given, not as it was read: the trimmed reply
a case records, or the library's `PathState` or `FilmFolders`. Reading
it is the need's own business, done each time it is read.
"""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Any, ClassVar

from reelbarrow import thediscdb
from reelbarrow.analyse import Analysis
from reelbarrow.manifest import Manifest
from reelbarrow.model import FilmFolders, Need, PathState
from reelbarrow.tmdb import Movie, find_request, movie_ids, movie_request


class WrongAnswer(TypeError):
    """An answer not of the form its need reads: a bug in an answerer, or
    a recording that doesn't fit the need it is given for."""

    def __init__(self, need: Need, answer: object) -> None:
        super().__init__(f"{need!r} answered with {type(answer).__name__}")


class ServiceReply[T](Need[T]):
    """A need met by an outside service's reply, which a case records in
    its `replies`, under the service's name and the request."""

    service: ClassVar[str]

    @property
    def request(self) -> str:
        """What the reply is recorded under, in the service's own terms."""
        raise NotImplementedError


@dataclass(frozen=True)
class TmdbFind(ServiceReply[list[int]]):
    """TMDB's films for an IMDb id: its `find` reply, trimmed."""

    service: ClassVar[str] = "tmdb"
    imdb_id: str

    @property
    def request(self) -> str:
        return find_request(self.imdb_id)

    def read(self, answer: object) -> list[int]:
        if not isinstance(answer, Mapping):
            raise WrongAnswer(self, answer)
        return movie_ids(answer)


@dataclass(frozen=True)
class TmdbMovie(ServiceReply[Movie]):
    """TMDB's record of one film: its `movie` reply, trimmed."""

    service: ClassVar[str] = "tmdb"
    tmdb_id: int

    @property
    def request(self) -> str:
        return movie_request(self.tmdb_id)

    def read(self, answer: object) -> Movie:
        return Movie.model_validate(answer)


@dataclass(frozen=True)
class DiscLabels(ServiceReply[thediscdb.Reply]):
    """TheDiscDB's reply for a disc's content hash, trimmed: every release
    record of the disc, none where TheDiscDB doesn't know it. TheDiscDB
    keys a disc by its hash in capitals, so the need does too, and one
    hash in either case is one need."""

    service: ClassVar[str] = "thediscdb"
    content_hash: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "content_hash", self.content_hash.upper())

    @property
    def request(self) -> str:
        return self.content_hash

    def read(self, answer: object) -> thediscdb.Reply:
        if not isinstance(answer, dict):
            raise WrongAnswer(self, answer)
        return thediscdb.Reply(self.content_hash, answer)


@dataclass(frozen=True)
class LibraryPath(Need[PathState]):
    """A library path's state: its size and time, or its absence. The
    plan's basis records it."""

    path: str

    def read(self, answer: object) -> PathState:
        if not isinstance(answer, PathState) or answer.path != self.path:
            raise WrongAnswer(self, answer)
        return answer


@dataclass(frozen=True)
class LibraryFolders(Need[FilmFolders]):
    """Which of the film library's folders hold a film, by its name or its
    TMDB id (*The library, as a question*, in the design). The plan's basis
    records it."""

    name: str
    tmdb_id: int

    def read(self, answer: object) -> FilmFolders:
        if not isinstance(answer, FilmFolders) or (answer.name, answer.tmdb_id) != (
            self.name,
            self.tmdb_id,
        ):
            raise WrongAnswer(self, answer)
        return answer


@dataclass(frozen=True)
class Answers:
    """The needs answered so far, each as it was given. Immutable:
    `merged` gives new answers and leaves these as they were."""

    given: Mapping[Need, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "given", MappingProxyType(dict(self.given)))

    def __contains__(self, need: Need) -> bool:
        return need in self.given

    def __getitem__[T](self, need: Need[T]) -> T:
        """The answer to `need`, as the planner reads it. KeyError where it
        isn't answered: a stage asks `need in answers` first."""
        return need.read(self.given[need])

    def __iter__(self) -> Iterator[Need]:
        return iter(self.given)

    def __len__(self) -> int:
        return len(self.given)

    def missing(self, needs: frozenset[Need]) -> frozenset[Need]:
        return frozenset(need for need in needs if need not in self.given)

    def merged(self, more: Mapping[Need, object]) -> "Answers":
        return Answers({**self.given, **more})

    def replies(self, service: str) -> dict[str, Any]:
        """Every answer of one service's, by request: what a case keeps in
        its `replies`."""
        return {
            need.request: answer
            for need, answer in self.given.items()
            if isinstance(need, ServiceReply) and need.service == service
        }


@dataclass(frozen=True)
class Evidence:
    """Everything a plan is made from: the manifest, its files measured,
    and the needs answered. The planner reads this and nothing else, so
    the same evidence always plans the same."""

    manifest: Manifest
    analysis: Analysis
    answers: Answers = field(default_factory=Answers)

    def __post_init__(self) -> None:
        ids = (self.analysis.source, self.analysis.id)
        if ids != (self.manifest.source, self.manifest.id):
            raise ValueError(
                f"{self.analysis.source} {self.analysis.id}'s analysis, "
                f"not {self.manifest.id}'s"
            )

    def answered(self, more: Mapping[Need, object]) -> "Evidence":
        """This evidence with more needs answered."""
        return replace(self, answers=self.answers.merged(more))
