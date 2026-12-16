"""What the planner can need, and the evidence it plans from (*Needs*, in
the design): types alone, which the planner and its stages import.

Four types, each holding the one before:

- **A `Need`** is a question the planner can't answer from what it has,
  as a frozen value: `TmdbFind("tt0064688")` asks TMDB for the films with
  that IMDb id. A stage that lacks an answer returns the need rather than
  asking, so the planner holds no client.
- **An `Answer`** meets one need: it names the need, and holds what the
  source gave. The need makes it (`Need.answered`), and reads it into what a
  stage reads (`Answer.value`), so the two always agree on its form. Both
  are in `model`.
- **`Answers`** holds the answers so far, found by the need each names.
- **`Evidence`** is everything one plan is made from: the manifest, its
  files measured, and the `Answers` so far. The planner is a function of it
  alone, and the gatherer answers more of it each pass.

A case records the answers (`reelbarrow.case`), each need tagged by its
`kind`, so a case's evidence plans exactly as the sources' did. What an
answer holds is each fact once, as JSON: a service's reply trimmed, as its
client gives it; the library's answer without what its need already says,
the path or the film.

A fact the decision rests on is recorded inline, so a case is its own
witness to what the planner saw. Content too large to copy is recorded by
the hash that verifies it, and the file of that name holds it
(`Need.by_reference`): a filing's evidence, by its case's hash, which
covers that evidence exactly. Never an outcome: a case's `result` and
`finished` aren't hashed, so a name can't vouch for them, and they are
recorded inline (`Filing`).

The `kind` names are the case file's, apart from the classes' names, so
renaming a class changes no file.
"""

import dataclasses
from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import field, replace
from types import MappingProxyType
from typing import Annotated, Any, ClassVar, Final, Literal

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    TypeAdapter,
    field_validator,
)
from pydantic.dataclasses import dataclass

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


def _tag(kind: str) -> Any:
    """A need's `kind` field: fixed for its class, written to the case, and
    not part of its repr or its constructor's positional arguments."""
    return field(default=kind, kw_only=True, repr=False)


class ServiceReply[T](Need[T], ABC):
    """A need met by an outside service's reply: the trimmed reply its
    client gives for one request (`recorded_as`). Its service is named
    once, for the kind (`service`), and never on an instance."""

    @property
    @abstractmethod
    def service(self) -> str:
        """Who is asked. Each kind of need sets it as a
        `ClassVar[Final[str]]`: one value for the kind, never changed."""

    @property
    @abstractmethod
    def recorded_as(self) -> str:
        """The request, in the service's own terms: `find/tt0064688`, or a
        disc's content hash."""


@dataclass(frozen=True)
class TmdbFind(ServiceReply[list[int]]):
    """TMDB's films for an IMDb id: its `find` reply, trimmed."""

    service: ClassVar[Final[str]] = "tmdb"
    imdb_id: str
    kind: Literal["tmdb_find"] = _tag("tmdb_find")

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
    kind: Literal["tmdb_movie"] = _tag("tmdb_movie")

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
    kind: Literal["disc_labels"] = _tag("disc_labels")

    @field_validator("content_hash")
    @classmethod
    def _capitals(cls, value: str) -> str:
        return value.upper()

    @property
    def recorded_as(self) -> str:
        return self.content_hash

    def read(self, given: object) -> thediscdb.Reply:
        if not isinstance(given, dict):
            raise WrongAnswer(self, given)
        return thediscdb.Reply(self.content_hash, given)


class _Given(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class PathGiven(_Given):
    """What a library path's answer holds beside its need's path: whether
    it is there, and if so its size (a file's) and time."""

    present: bool
    size: int | None = Field(default=None, exclude_if=lambda size: size is None)
    mtime: AwareDatetime | None = Field(
        default=None, exclude_if=lambda mtime: mtime is None
    )


class FoldersGiven(_Given):
    """What the library's folders for a film hold beside its need's film."""

    folders: list[str]


@dataclass(frozen=True)
class LibraryPath(Need[PathState]):
    """A library path's state: its size and time, or its absence. Given as
    `PathGiven`, or the library's `PathState` of this path."""

    path: str
    kind: Literal["library_path"] = _tag("library_path")

    def read(self, given: object) -> PathState:
        if isinstance(given, PathState) and given.path == self.path:
            return given
        try:
            stated = PathGiven.model_validate(given)
        except ValueError as error:
            raise WrongAnswer(self, given) from error
        return PathState(path=self.path, **stated.model_dump())

    def answered(self, given: object) -> Answer[PathState]:
        """The answer as a case records it, as JSON: what the library said
        of the path, without the path."""
        state = self.read(given)
        recorded = PathGiven.model_validate(state.model_dump(exclude={"path"}))
        return Answer(self, recorded.model_dump(mode="json"))


@dataclass(frozen=True)
class LibraryFolders(Need[FilmFolders]):
    """Which of the film library's folders hold a film, by its name or its
    TMDB id (*The library, as a question*, in the design). Given as
    `FoldersGiven`, or the library's `FilmFolders` for this film."""

    name: str
    tmdb_id: int
    kind: Literal["library_folders"] = _tag("library_folders")

    def read(self, given: object) -> FilmFolders:
        if isinstance(given, FilmFolders) and (given.name, given.tmdb_id) == (
            self.name,
            self.tmdb_id,
        ):
            return given
        try:
            stated = FoldersGiven.model_validate(given)
        except ValueError as error:
            raise WrongAnswer(self, given) from error
        return FilmFolders(name=self.name, tmdb_id=self.tmdb_id, folders=stated.folders)

    def answered(self, given: object) -> Answer[FilmFolders]:
        """The answer as a case records it: the folders, without the film."""
        return Answer(self, {"folders": self.read(given).folders})


class Filing(_Given):
    """One case of the unit's whose plan was carried out, as `CarriedOut`
    answers it: the facts deciding nothing left, recorded inline. Its
    evidence is `FilingEvidence`'s, by `hash`."""

    hash: str = Field(description="Its case's, which names its file.")
    result: Literal["filed", "incomplete"]
    finished: AwareDatetime
    manifest_sha256: str = Field(
        description="Of the manifest it was planned from: today's differing "
        "says the manifest has changed since."
    )


_Filings = TypeAdapter(list[Filing])


@dataclass(frozen=True)
class CarriedOut(Need[list[Filing]]):
    """The unit's filings: its cases whose plans were carried out, as the
    case folder holds them. None where nothing of its was ever carried out,
    or no case folder is set. Asked only of a manifest with nothing left on
    the share (*Nothing left*, in the design)."""

    source: str
    id: str
    kind: Literal["carried_out"] = _tag("carried_out")

    def read(self, given: object) -> list[Filing]:
        try:
            filings = _Filings.validate_python(given)
        except ValueError as error:
            raise WrongAnswer(self, given) from error
        return sorted(filings, key=lambda filing: filing.hash)

    def answered(self, given: object) -> Answer[list[Filing]]:
        """The answer as a case records it: the filings, in order by hash."""
        return Answer(self, _Filings.dump_python(self.read(given), mode="json"))


@dataclass(frozen=True)
class FilingEvidence(Need["Evidence"]):
    """The evidence one filing (`Filing`) was planned from: its manifest,
    its analysis, and its answers. Asked only where the manifest has changed
    since that filing, so the planner can plan it again with today's
    manifest in its place (*A changed manifest*, in the design).

    Recorded by reference: the filing's case is named by its hash, which
    covers exactly this evidence, and that case's own file holds it."""

    source: str
    id: str
    hash: str
    kind: Literal["filing_evidence"] = _tag("filing_evidence")

    by_reference: ClassVar[bool] = True

    def read(self, given: object) -> "Evidence":
        if not isinstance(given, Evidence):
            raise WrongAnswer(self, given)
        return given


# Every kind of need, as a case records it: tagged by `kind`.
AnyNeed = Annotated[
    TmdbFind
    | TmdbMovie
    | DiscLabels
    | LibraryPath
    | LibraryFolders
    | CarriedOut
    | FilingEvidence,
    Field(discriminator="kind"),
]


class Answers:
    """The needs met so far, each by its `Answer`, found by the need it
    names. Immutable: `with_` gives new answers and leaves these as they
    were.

    It is the planner's one lookup: a stage asks `need in answers`, and
    reads `answers[need]`. The gatherer asks the same, to catch a need
    asked again; and the executor asks every one again before filing."""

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

    def answer[T](self, need: Need[T]) -> Answer[T]:
        """`need`'s answer itself, as its source gave it. KeyError where it
        isn't answered."""
        return self._by_need[need]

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

    @property
    def needs(self) -> frozenset[Need]:
        return frozenset(self._by_need)

    def missing(self, needs: frozenset[Need]) -> frozenset[Need]:
        return frozenset(need for need in needs if need not in self._by_need)

    def with_(self, more: Iterable[Answer]) -> "Answers":
        return Answers([*self, *more])


# A plain dataclass, not pydantic's: the manifest and analysis it holds
# are validated once, as they are read, not again on every pass.
@dataclasses.dataclass(frozen=True)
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
