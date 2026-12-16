"""What the planner can need, and the evidence it plans from (*Needs*, in
the design): types alone, which the planner and its stages import.

Four types, each holding the one before:

- **A `Need`** is a question the planner can't answer from what it has,
  as a frozen value: `TmdbFind("tt0064688")` asks TMDB for the films with
  that IMDb id. A stage that lacks an answer returns the need rather than
  asking, so the planner holds no client.
- **An `Answer`** meets one need: it names the need, and holds the answer
  as the source gave it, the trimmed reply a case records, or the
  library's `PathState` or `FilmFolders`. The need makes it
  (`Need.answered`), and reads it into what a stage reads
  (`Answer.value`), so the two always agree on its form. Both are in
  `model`.
- **`Answers`** holds the answers so far, found by the need each names.
- **`Evidence`** is everything one plan is made from: the manifest, its
  files measured, and the `Answers` so far. The planner is a function of it
  alone, and the gatherer answers more of it each pass.

So a case's recorded answers, given back as `Answers`, plan exactly as the
services' did.
"""

from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field, replace
from types import MappingProxyType
from typing import Any, ClassVar, Final

from reelbarrow import thediscdb
from reelbarrow.analyse import Analysis
from reelbarrow.manifest import Manifest
from reelbarrow.model import Answer, FilmFolders, Need, PathState
from reelbarrow.tmdb import Movie, find_request, movie_ids, movie_request


class WrongAnswer(TypeError):
    """An answer not of the form its need reads: a bug in an answerer, or
    a recording that doesn't fit the need it is given for."""

    def __init__(self, need: Need, given: object) -> None:
        super().__init__(f"{need!r} answered with {type(given).__name__}")


class ServiceReply[T](Need[T], ABC):
    """A need met by an outside service's reply. A case records the reply
    in its `replies`, under the service's name (`service`) and the request
    that got it (`recorded_as`). The reply is what its `Answer` was
    given."""

    @property
    @abstractmethod
    def service(self) -> str:
        """Which of a case's `replies` holds the reply. Each kind of need
        sets it once, as a `ClassVar[Final[str]]`: one value for the kind,
        never set on an instance, and never changed."""

    @property
    @abstractmethod
    def recorded_as(self) -> str:
        """The request, in the service's own terms, that a case keys the
        reply by: `find/tt0064688`, or a disc's content hash."""


@dataclass(frozen=True)
class TmdbFind(ServiceReply[list[int]]):
    """TMDB's films for an IMDb id: its `find` reply, trimmed."""

    service: ClassVar[Final[str]] = "tmdb"
    imdb_id: str

    @property
    def recorded_as(self) -> str:
        return find_request(self.imdb_id)

    def read(self, given: object) -> list[int]:
        if not isinstance(given, Mapping):
            raise WrongAnswer(self, given)
        return movie_ids(given)


@dataclass(frozen=True)
class TmdbMovie(ServiceReply[Movie]):
    """TMDB's record of one film: its `movie` reply, trimmed."""

    service: ClassVar[Final[str]] = "tmdb"
    tmdb_id: int

    @property
    def recorded_as(self) -> str:
        return movie_request(self.tmdb_id)

    def read(self, given: object) -> Movie:
        return Movie.model_validate(given)


@dataclass(frozen=True)
class DiscLabels(ServiceReply[thediscdb.Reply]):
    """TheDiscDB's reply for a disc's content hash, trimmed: every release
    record of the disc, none where TheDiscDB doesn't know it. TheDiscDB
    keys a disc by its hash in capitals, so the need does too, and one
    hash in either case is one need."""

    service: ClassVar[Final[str]] = "thediscdb"
    content_hash: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "content_hash", self.content_hash.upper())

    @property
    def recorded_as(self) -> str:
        return self.content_hash

    def read(self, given: object) -> thediscdb.Reply:
        if not isinstance(given, dict):
            raise WrongAnswer(self, given)
        return thediscdb.Reply(self.content_hash, given)


@dataclass(frozen=True)
class LibraryPath(Need[PathState]):
    """A library path's state: its size and time, or its absence. The
    plan's basis records it."""

    path: str

    def read(self, given: object) -> PathState:
        if not isinstance(given, PathState) or given.path != self.path:
            raise WrongAnswer(self, given)
        return given


@dataclass(frozen=True)
class LibraryFolders(Need[FilmFolders]):
    """Which of the film library's folders hold a film, by its name or its
    TMDB id (*The library, as a question*, in the design). The plan's basis
    records it."""

    name: str
    tmdb_id: int

    def read(self, given: object) -> FilmFolders:
        if not isinstance(given, FilmFolders) or (given.name, given.tmdb_id) != (
            self.name,
            self.tmdb_id,
        ):
            raise WrongAnswer(self, given)
        return given


class Answers:
    """The needs met so far, each by its `Answer`, found by the need it
    names. Immutable: `with_` gives new answers and leaves these as they
    were.

    It is the planner's one lookup: a stage asks `need in answers`, and
    reads `answers[need]`. The gatherer asks the same, to catch a need
    asked again; and the case files each answer where it is recorded
    (`replies`)."""

    def __init__(self, answers: Iterable[Answer] = ()) -> None:
        self._by_need: Mapping[Need, Answer] = MappingProxyType(
            {answer.need: answer for answer in answers}
        )

    def __contains__(self, need: Need) -> bool:
        return need in self._by_need

    def __getitem__[T](self, need: Need[T]) -> T:
        """The answer to `need`, as the planner reads it. KeyError where it
        isn't answered: a stage asks `need in answers` first."""
        return self._by_need[need].value

    def __iter__(self) -> Iterator[Answer]:
        return iter(self._by_need.values())

    def __len__(self) -> int:
        return len(self._by_need)

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Answers) and dict(self._by_need) == dict(
            other._by_need
        )

    __hash__ = None  # type: ignore[assignment]

    def __repr__(self) -> str:
        return f"Answers({list(self._by_need.values())!r})"

    def missing(self, needs: frozenset[Need]) -> frozenset[Need]:
        return frozenset(need for need in needs if need not in self._by_need)

    def with_(self, more: Iterable[Answer]) -> "Answers":
        return Answers([*self, *more])

    def replies(self, service: str) -> dict[str, Any]:
        """Every answer of one service's, by request: what a case keeps in
        its `replies`."""
        return {
            answer.need.recorded_as: answer.given
            for answer in self
            if isinstance(answer.need, ServiceReply) and answer.need.service == service
        }


@dataclass(frozen=True)
class Evidence:
    """Everything a plan is made from: the manifest, its files measured,
    and the `Answers` to the needs met so far. The planner reads this and
    nothing else, so the same evidence always plans the same. Each pass of
    the gatherer's loop gives the planner this evidence with more answers
    (`answered`)."""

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

    def answered(self, more: Iterable[Answer]) -> "Evidence":
        """This evidence with more needs answered."""
        return replace(self, answers=self.answers.with_(more))
