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

Every answer is recorded inline, so a case is its own witness to what the
planner saw, and replays from its own file alone.

The measurements are needs too (`Measurement`), each keyed by the file or
folder it measures as the listing found it, so an earlier case's answer
holds for as long as the file is unchanged. Each kind says which entries of
a listing it is asked of (`asked_of`), and the planner asks every one of
them (`measurements`), so every case holds every measurement of its
listing.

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
from reelbarrow.analyse import (
    MEASURE_VERSION,
    Analysis,
    File,
    Md5,
    Probed,
    Read,
    Tracks,
    Unmeasured,
    UnreadDisc,
)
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
    answers it: the facts deciding nothing left."""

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


class Measurement[T](Need[T], ABC):
    """A measurement of one file or folder on the share, keyed by what the
    listing found there, so an answer to it holds while that is unchanged.

    Its answer, as a case records it, is `{"measure_version": n,
    "measured": ...}`: the measurement, and the version of the measuring
    that made it (`analyse.MEASURE_VERSION`). The version is the answer's,
    not the need's: the need is what is asked, and the version how it was
    answered. An earlier case's answer of another version is never reused,
    and replay reads it as recorded."""

    # What a person counts it as: a video, or a disc.
    counted_as: ClassVar[Literal["video", "disc"]]

    @property
    @abstractmethod
    def at(self) -> str:
        """The share path it measures."""

    @property
    @abstractmethod
    def kind(self) -> str:
        """Its kind, as a case records it: each sets it as its tagged
        field."""

    @classmethod
    @abstractmethod
    def asked_of(cls, analysis: Analysis) -> "Iterable[Measurement]":
        """This kind's needs of a listing: every entry it measures."""

    @abstractmethod
    def measured(self, given: object) -> T:
        """The measurement in `given`'s `measured`, in its form."""

    @abstractmethod
    def failed(self, value: T) -> bool:
        """Whether the measurement couldn't be made: never reused from an
        earlier case, so the next run measures again."""

    def read(self, given: object) -> T:
        _version(self, given)
        assert isinstance(given, Mapping)
        return self.measured(given["measured"])

    def version(self, given: object) -> int:
        """The `measure_version` its answer was made at."""
        return _version(self, given)

    def made(
        self, value: BaseModel | None, version: int = MEASURE_VERSION
    ) -> Answer[T]:
        """Its answer, from a measurement made by the measuring of
        `version`: by default this code's."""
        measured = None if value is None else value.model_dump(mode="json")
        return self.answered({"measure_version": version, "measured": measured})


def _version(need: Need, given: object) -> int:
    if (
        not isinstance(given, Mapping)
        or set(given) != {"measure_version", "measured"}
        or not isinstance(given["measure_version"], int)
    ):
        raise WrongAnswer(need, given)
    return given["measure_version"]


def _form[T](need: Need, adapter: TypeAdapter[T], given: object) -> T:
    try:
        return adapter.validate_python(given)
    except ValueError as error:
        raise WrongAnswer(need, given) from error


_PROBED = TypeAdapter(Probed | Unmeasured)
# None: not taken, which only a case upgraded from schema 2 records, of a
# file the reelbarrow that planned it didn't measure so (`case`).
_MD5 = TypeAdapter(Md5 | Unmeasured | None)
_TRACKS = TypeAdapter(Tracks | Unmeasured | None)
_READ = TypeAdapter(Read)


def _videos(analysis: Analysis, *, transcodes: bool) -> list[File]:
    """The listing's videos: the completed folder's alone, its transcodes,
    or every folder's."""
    folders = [analysis.completed] if analysis.completed else []
    if not transcodes:
        folders += analysis.raw
    return [file for folder in folders for file in folder.files if file.is_video]


@dataclass(frozen=True)
class VideoProbe(Measurement[Probed | Unmeasured]):
    """A video's lengths and chapters, by ffprobe: asked of every video, a
    transcode's and a raw MKV's, since pairing reads both."""

    counted_as: ClassVar[Literal["video", "disc"]] = "video"
    path: str
    size: int
    mtime: AwareDatetime
    kind: Literal["video_probe"] = _tag("video_probe")

    @property
    def at(self) -> str:
        return self.path

    @classmethod
    def asked_of(cls, analysis: Analysis) -> "list[Measurement]":
        return [
            cls(f.path, f.size, f.mtime) for f in _videos(analysis, transcodes=False)
        ]

    def measured(self, given: object) -> Probed | Unmeasured:
        return _form(self, _PROBED, given)

    def failed(self, value: Probed | Unmeasured) -> bool:
        return isinstance(value, Unmeasured)


@dataclass(frozen=True)
class VideoMd5(Measurement[Md5 | Unmeasured | None]):
    """A transcode's video MD5, which classify reads for duplicates. Reads
    the whole file. None: not taken, as an upgraded case can record."""

    counted_as: ClassVar[Literal["video", "disc"]] = "video"
    path: str
    size: int
    mtime: AwareDatetime
    kind: Literal["video_md5"] = _tag("video_md5")

    @property
    def at(self) -> str:
        return self.path

    @classmethod
    def asked_of(cls, analysis: Analysis) -> "list[Measurement]":
        return [
            cls(f.path, f.size, f.mtime) for f in _videos(analysis, transcodes=True)
        ]

    def measured(self, given: object) -> Md5 | Unmeasured | None:
        return _form(self, _MD5, given)

    def failed(self, value: Md5 | Unmeasured | None) -> bool:
        return not isinstance(value, Md5)


@dataclass(frozen=True)
class SubtitleTracks(Measurement[Tracks | Unmeasured | None]):
    """A transcode's subtitle tracks, each with its codec, language, flags,
    and events, which name reads to judge the forced flag. Counting the
    events reads the whole file. None: not taken, as an upgraded case can
    record."""

    counted_as: ClassVar[Literal["video", "disc"]] = "video"
    path: str
    size: int
    mtime: AwareDatetime
    kind: Literal["subtitle_tracks"] = _tag("subtitle_tracks")

    @property
    def at(self) -> str:
        return self.path

    @classmethod
    def asked_of(cls, analysis: Analysis) -> "list[Measurement]":
        return [
            cls(f.path, f.size, f.mtime) for f in _videos(analysis, transcodes=True)
        ]

    def measured(self, given: object) -> Tracks | Unmeasured | None:
        return _form(self, _TRACKS, given)

    def failed(self, value: Tracks | Unmeasured | None) -> bool:
        return not isinstance(value, Tracks)


@dataclass(frozen=True)
class DiscStructure(Measurement[Read]):
    """A raw folder's disc: its content hash, and a Blu-ray's playlists.
    Keyed by the folder's contents (`Folder.contents`), every path
    under it with its size and time, so a folder that gained or changed a
    file is read again."""

    counted_as: ClassVar[Literal["video", "disc"]] = "disc"
    path: str
    contents: str
    kind: Literal["disc_structure"] = _tag("disc_structure")

    @property
    def at(self) -> str:
        return self.path

    @classmethod
    def asked_of(cls, analysis: Analysis) -> "list[Measurement]":
        return [cls(folder.path, folder.contents) for folder in analysis.raw]

    def measured(self, given: object) -> Read:
        return _form(self, _READ, {"disc": given})

    def failed(self, value: Read) -> bool:
        return isinstance(value.disc, UnreadDisc)

    def made(
        self, value: BaseModel | None, version: int = MEASURE_VERSION
    ) -> Answer[Read]:
        assert isinstance(value, Read)
        return super().made(value.disc, version)


# Every kind of measurement, each asked of the entries it says
# (`asked_of`). A kind added to `AnyNeed` and not here fails
# `tests/test_measurements.py`.
MEASUREMENTS: tuple[type[Measurement], ...] = (
    VideoProbe,
    VideoMd5,
    SubtitleTracks,
    DiscStructure,
)


def measurements(analysis: Analysis) -> frozenset[Measurement]:
    """Every measurement of a listing: what the planner asks before it
    plans, so a case holds them all whichever stage its plan stops at."""
    return frozenset(need for kind in MEASUREMENTS for need in kind.asked_of(analysis))


# Every kind of need, as a case records it: tagged by `kind`.
AnyNeed = Annotated[
    TmdbFind
    | TmdbMovie
    | DiscLabels
    | LibraryPath
    | LibraryFolders
    | CarriedOut
    | VideoProbe
    | VideoMd5
    | SubtitleTracks
    | DiscStructure,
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
