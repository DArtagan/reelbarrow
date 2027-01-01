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

Each kind of need declares the form its answer takes as a case records it
(`given_form`): a type the answer is read through, and from which the
case's schema documents it (`case.case_schema`), so the two can't differ.
A service's reply is its own JSON, trimmed, and documented as no more.
"""

import dataclasses
from abc import ABC, abstractmethod
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import field, replace
from datetime import datetime
from functools import cache
from pathlib import PurePosixPath
from types import MappingProxyType
from typing import Annotated, Any, ClassVar, Final, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    StrictInt,
    StrictStr,
    TypeAdapter,
    field_validator,
)
from pydantic.dataclasses import dataclass

from reelbarrow import thediscdb
from reelbarrow.analyse import (
    MEASURE_VERSION,
    Analysis,
    File,
    Folder,
    Hash,
    Overlap,
    Packets,
    Properties,
    RawDisc,
    Read,
    Tracks,
    Unmeasured,
    UnreadDisc,
)
from reelbarrow.manifest import Manifest
from reelbarrow.model import Answer, FilmKey, Need, Unit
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

    # The service's own JSON, trimmed by its client: documented as JSON.
    given_form: ClassVar[Any] = JsonValue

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
    """An answer's form as a case records it. Its scalars are strict, so
    the reader refuses what the case's schema refuses: `"yes"` is no
    `present`, nor `"1"` a size."""

    model_config = ConfigDict(extra="forbid", frozen=True)


class EntriesGiven(_Given):
    """What the library holds of a film: each of its folders, listed.
    Empty: it holds none."""

    folders: list[Folder]


@dataclass(frozen=True)
class LibraryEntries(Need["LibraryEntry"]):
    """What the film library holds of a film (*The library, as a
    question*, in the design): every folder that holds it, by
    `FilmKey.matches`, each listed as a job's folders are, its entries'
    sizes and times and no media read.

    The folder a plan would file into is among them where it is there,
    since it is named for the film, so a path a plan writes is there or not
    by these listings alone. Given as `EntriesGiven`, or the folders."""

    given_form: ClassVar[Any] = EntriesGiven
    name: str
    tmdb_id: int
    kind: Literal["library_entries"] = _tag("library_entries")

    @classmethod
    def of(cls, key: FilmKey) -> "LibraryEntries":
        return cls(key.name, key.tmdb_id)

    @property
    def key(self) -> FilmKey:
        return FilmKey(self.name, self.tmdb_id)

    def read(self, given: object) -> "LibraryEntry":
        if isinstance(given, list) and all(isinstance(f, Folder) for f in given):
            return LibraryEntry(self.key, tuple(sorted(given, key=_by_path)))
        try:
            stated = EntriesGiven.model_validate(given)
        except ValueError as error:
            raise WrongAnswer(self, given) from error
        return LibraryEntry(self.key, tuple(sorted(stated.folders, key=_by_path)))

    def answered(self, given: object) -> Answer["LibraryEntry"]:
        """The answer as a case records it: each folder's listing, in
        order by path."""
        entry = self.read(given)
        return Answer(
            self, {"folders": [f.model_dump(mode="json") for f in entry.folders]}
        )


def _by_path(folder: Folder) -> str:
    return folder.path


@dataclass(frozen=True)
class LibraryEntry:
    """What the library holds of one film: each folder holding it, listed
    (`LibraryEntries`'s answer, as the stages read it)."""

    key: FilmKey
    folders: tuple[Folder, ...]

    @property
    def held(self) -> bool:
        """Whether the library holds the film at all."""
        return bool(self.folders)

    def folder(self, path: str) -> Folder | None:
        """The folder at `path`, one of those holding the film; None where
        none is."""
        return next((f for f in self.folders if f.path == path), None)

    def under(self, path: str) -> Folder | None:
        """The folder at `path`, listed: one of the film's, or one under
        one. None where none is."""
        return next(
            (found for f in self.folders if (found := f.folder(path)) is not None),
            None,
        )

    def holds(self, path: str) -> bool:
        """Whether anything is at `path`: one of the film's folders, or an
        entry in one. A path in none of them isn't there, since a folder
        named for the film is among them."""
        return any(folder.holds(path) for folder in self.folders)

    def file(self, path: str) -> File | None:
        """The file at `path`, in one of the film's folders."""
        return next(
            (found for f in self.folders if (found := f.file(path)) is not None), None
        )

    @property
    def as_filed(self) -> bool:
        """Whether it is one folder, under the name a filing gives it. One
        from before reelbarrow is named otherwise."""
        names = [PurePosixPath(folder.path).name for folder in self.folders]
        return names == [self.key.folder_name]

    @property
    def images(self) -> list[File]:
        """Each disc image among its files."""
        return [
            file
            for folder in self.folders
            for file in folder.files
            if PurePosixPath(file.path).suffix.lower() == ".iso"
        ]

    def around(self, file: File) -> Folder:
        """The folder holding one of its files, listed: what a measurement of
        the disc in it is keyed by."""
        path = str(PurePosixPath(file.path).parent)
        found = self.under(path)
        if found is not None:
            return found
        raise ValueError(f"{file.path} is in none of the film's folders")

    @property
    def transcodes(self) -> list[File]:
        """Each video but the raw copies, which are under a `raw/`."""
        return [
            file
            for folder in self.folders
            for file in folder.files
            if file.is_video
            and "raw"
            not in PurePosixPath(file.path).relative_to(folder.path).parts[:-1]
        ]


class Filing(_Given):
    """One case of the unit's whose plan was carried out, as `CarriedOut`
    answers it: the facts deciding nothing left."""

    hash: StrictStr = Field(description="Its case's, which names its file.")
    result: Literal["filed", "incomplete"]
    finished: AwareDatetime
    manifest_sha256: StrictStr = Field(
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

    given_form: ClassVar[Any] = list[Filing]
    # The unit's, as fields of their own: what a case records.
    source: str
    id: str
    kind: Literal["carried_out"] = _tag("carried_out")

    @classmethod
    def of(cls, unit: Unit) -> "CarriedOut":
        return cls(unit.source, unit.id)

    @property
    def unit(self) -> Unit:
        return Unit(self.source, self.id)

    def read(self, given: object) -> list[Filing]:
        try:
            filings = _Filings.validate_python(given)
        except ValueError as error:
            raise WrongAnswer(self, given) from error
        return sorted(filings, key=lambda filing: filing.hash)

    def answered(self, given: object) -> Answer[list[Filing]]:
        """The answer as a case records it: the filings, in order by hash."""
        return Answer(self, _Filings.dump_python(self.read(given), mode="json"))


class MeasuredGiven[T](_Given):
    """What a measurement's answer holds, as a case records it: the
    measurement, and the version of the measuring that made it."""

    measure_version: StrictInt = Field(
        description="The `analyse.MEASURE_VERSION` that made it: one of "
        "another version is never reused, and 0 is a case upgraded from "
        "schema 2."
    )
    measured: T


# Each measurement's answer, named as the case's schema names it.


class PropertiesGiven(MeasuredGiven[Properties | Unmeasured]):
    """A video's properties, or why they couldn't be read."""


class PacketsGiven(MeasuredGiven[Packets | Unmeasured]):
    """A video's streams' packets, or why they couldn't be read."""


class HashGiven(MeasuredGiven[Hash | Unmeasured]):
    """A file's bytes hashed, or a folder's files', or why they couldn't be."""


class TracksGiven(MeasuredGiven[Tracks | Unmeasured]):
    """A playlist's tracks, or why they couldn't be read."""


class OverlapGiven(MeasuredGiven[Overlap | Unmeasured]):
    """How much audio two videos share, or why it couldn't be found."""


class DiscGiven(MeasuredGiven[RawDisc | None]):
    """A raw folder's disc, read or why not. Null: the folder holds no
    disc structure, as a DVD ripped to MKVs alone doesn't."""


@cache
def _adapter(form: Any) -> TypeAdapter:
    return TypeAdapter(form)


# What a person counts a measurement as, in a run's report: the file it
# read, a video, or the raw folder it read, a disc. `COUNTED` is the order
# every report counts them in.
type Counted = Literal["video", "disc"]
COUNTED: tuple[Counted, ...] = ("video", "disc")


class Measurement[T](Need[T], ABC):
    """A measurement of one file or folder on the share, keyed by what the
    listing found there, so an answer to it holds while that is unchanged.

    Its answer, as a case records it, is `MeasuredGiven`: `{"measure_version":
    n, "measured": ...}`, the measurement and the version of the measuring
    that made it (`analyse.MEASURE_VERSION`). The version is the answer's,
    not the need's: the need is what is asked, and the version how it was
    answered. An earlier case's answer of another version is never reused,
    and replay reads it as recorded."""

    # What a person counts it as: a video, or a disc. The report counts
    # the files read, by `at`, so a video measured several ways is one.
    counted_as: ClassVar[Counted]
    # Its answer's form, `MeasuredGiven` of what it measures: each kind
    # sets it.
    given_form: ClassVar[Any]

    @property
    @abstractmethod
    def at(self) -> str:
        """The share path it measures."""

    @property
    @abstractmethod
    def kind(self) -> str:
        """Its kind, as a case records it: each sets it as its tagged
        field."""

    @property
    def files(self) -> "tuple[tuple[str, int, datetime], ...]":
        """Each file it reads, by its path, size, and time as it was
        listed: none of a folder, which is keyed by its contents."""
        return ()

    @property
    def paths(self) -> tuple[str, ...]:
        """Each share path it reads: the files it is keyed by, or the
        folder it measures. What a run's report counts it by."""
        return tuple(path for path, _, _ in self.files) or (self.at,)

    @classmethod
    def asked_of(cls, analysis: Analysis) -> "Iterable[Measurement]":  # noqa: ARG003
        """This kind's needs of a listing: every entry it measures. None
        of a kind a stage asks (`ASKED_BY_STAGES`)."""
        return ()

    def measured(self, value: Any) -> T:
        """The measurement as a stage reads it, from `value`, its answer's
        `measured` read in its form."""
        return value

    @abstractmethod
    def failed(self, value: T) -> bool:
        """Whether the measurement couldn't be made: never reused from an
        earlier case, so the next run measures again."""

    def read(self, given: object) -> T:
        return self.measured(self._given(given).measured)

    def version(self, given: object) -> int:
        """The `measure_version` its answer was made at."""
        return self._given(given).measure_version

    def _given(self, given: object) -> MeasuredGiven:
        try:
            return _adapter(self.given_form).validate_python(given)
        except ValueError as error:
            raise WrongAnswer(self, given) from error

    def made(
        self, value: BaseModel | None, version: int = MEASURE_VERSION
    ) -> Answer[T]:
        """Its answer, from a measurement made by the measuring of
        `version`: by default this code's."""
        measured = None if value is None else value.model_dump(mode="json")
        return self.answered({"measure_version": version, "measured": measured})


def _videos(analysis: Analysis, *, transcodes: bool) -> list[File]:
    """The listing's videos: the completed folder's alone, its transcodes,
    or every folder's."""
    folders = [analysis.completed] if analysis.completed else []
    if not transcodes:
        folders += analysis.raw
    return [file for folder in folders for file in folder.files if file.is_video]


@dataclass(frozen=True)
class FileMeasurement[T](Measurement[T | Unmeasured], ABC):
    """A measurement of one file, keyed by its path, size, and time as the
    listing found it. One that can't be made is `Unmeasured`."""

    path: str
    size: int
    mtime: AwareDatetime

    @property
    def at(self) -> str:
        return self.path

    @property
    def files(self) -> tuple[tuple[str, int, datetime], ...]:
        return ((self.path, self.size, self.mtime),)

    @classmethod
    def of(cls, file: File) -> Self:
        """This measurement of `file`, as a listing found it."""
        return cls(file.path, file.size, file.mtime)

    def failed(self, value: T | Unmeasured) -> bool:
        return isinstance(value, Unmeasured)


@dataclass(frozen=True)
class VideoProperties(FileMeasurement[Properties]):
    """What a video says of itself, without reading it whole: its lengths and
    chapters, its tracks, how it is encoded, and what wrote it and when, by
    ffprobe and mkvmerge. The video's properties, never the film's. Asked of every video, a transcode's and a raw MKV's, since pairing reads
    both; and by choose of the library's, to find each one's title and
    which transcode of it is the better."""

    counted_as: ClassVar[Counted] = "video"
    given_form: ClassVar[Any] = PropertiesGiven
    kind: Literal["video_properties"] = _tag("video_properties")

    @classmethod
    def asked_of(cls, analysis: Analysis) -> "list[Measurement]":
        return [cls.of(f) for f in _videos(analysis, transcodes=False)]


@dataclass(frozen=True)
class VideoPackets(FileMeasurement[Packets]):
    """What a video's streams hold: each one's packets, hashed and counted
    (`analysis.video.stream_packets`). Classify reads the video stream's hash
    for duplicates; a file's every stream equal to another's makes the two
    the same copy; and name reads a subtitle stream's count, its events, to
    judge a forced flag. Asked of the completed folder's videos, and by
    choose of the library's, and of the MKVs extracted from a DVD's image, to
    compare filed ones with. It reads the whole file, so it is apart from
    `VideoProperties`, which is cheap to ask of any video."""

    counted_as: ClassVar[Counted] = "video"
    given_form: ClassVar[Any] = PacketsGiven
    kind: Literal["video_packets"] = _tag("video_packets")

    @classmethod
    def asked_of(cls, analysis: Analysis) -> "list[Measurement]":
        return [cls.of(f) for f in _videos(analysis, transcodes=True)]


@dataclass(frozen=True)
class FolderMeasurement[T](Measurement[T], ABC):
    """A measurement of a folder's files, keyed by the folder's contents
    (`Folder.contents`): every path under it with its size and time, so a
    folder that gained or changed a file is measured again."""

    path: str
    contents: str

    @property
    def at(self) -> str:
        return self.path


@dataclass(frozen=True)
class DiscStructure(FolderMeasurement[Read]):
    """A raw folder's disc: its content hash, and a Blu-ray's playlists."""

    counted_as: ClassVar[Counted] = "disc"
    given_form: ClassVar[Any] = DiscGiven
    kind: Literal["disc_structure"] = _tag("disc_structure")

    @classmethod
    def asked_of(cls, analysis: Analysis) -> "list[Measurement]":
        return [cls(folder.path, folder.contents) for folder in analysis.raw]

    def measured(self, value: Any) -> Read:
        return Read(disc=value)

    def failed(self, value: Read) -> bool:
        return isinstance(value.disc, UnreadDisc)

    def made(
        self, value: BaseModel | None, version: int = MEASURE_VERSION
    ) -> Answer[Read]:
        assert isinstance(value, Read)
        return super().made(value.disc, version)


@dataclass(frozen=True)
class AudioOverlap(Measurement[Overlap | Unmeasured]):
    """How much audio two videos share, by their Chromaprint fingerprints
    (*Title identity* 2, in the design): the share of the shorter's audio
    found in the longer's. Classify asks it of a title as long as a film
    and the feature, to tell another cut; a whole and its parts, and a
    library's copy against a new one, are the same question of other
    pairs.

    The pair is unordered: the comparison looks for the shorter in the
    longer whichever is given first, so the two are kept in path order,
    and any rule comparing the same two files asks the one need. Which of
    them is the feature is the asker's to know.

    Asked by a stage, not up front, since a pair exists only once a stage
    has chosen it. So a case holds it only where its plan reached that
    stage, and an old case replayed under a rule that asks a pair it never
    recorded can't be answered. Keyed by both files, each by its path,
    size, and time, so it is answered from an earlier case while neither
    has changed. Decoding each file's audio reads the whole file.

    Each video is a `File` as the listing found it, never a measured one:
    a need says which file to measure, and a file's other measurements are
    answers of their own, so they are neither repeated here nor part of
    its key.

    The case records what the rule reads, the coverage, and not the
    fingerprints: a film's is about 200 KB, compressed, and the case is
    read by people too."""

    # Counted as its two videos read, which they are: the report counts
    # files, each saying why it was read.
    counted_as: ClassVar[Counted] = "video"
    given_form: ClassVar[Any] = OverlapGiven
    videos: tuple[File, File]
    kind: Literal["audio_overlap"] = _tag("audio_overlap")

    @field_validator("videos")
    @classmethod
    def _in_path_order(cls, videos: tuple[File, File]) -> tuple[File, File]:
        one, other = sorted(videos, key=lambda video: video.path)
        if one.path == other.path:
            raise ValueError(f"{one.path} compared with itself")
        return one, other

    @property
    def at(self) -> str:
        """The first of the two, in path order."""
        return self.videos[0].path

    @property
    def files(self) -> tuple[tuple[str, int, datetime], ...]:
        return tuple((video.path, video.size, video.mtime) for video in self.videos)

    @classmethod
    def of(cls, one: File, other: File) -> "AudioOverlap":
        """The comparison of two files, each as the listing found it: a
        measured file is taken back to its listing, so the need is the
        same whatever was measured of it."""
        return cls((one.listed, other.listed))

    def failed(self, value: Overlap | Unmeasured) -> bool:
        return isinstance(value, Unmeasured)


@dataclass(frozen=True)
class FileHash(FileMeasurement[Hash]):
    """A file's bytes, hashed whole (`analysis.whole.file_hash`): equal in two
    files, the same file. Choose asks it of a job's raw file and the
    library's file at its place, to find the two the same copy; a video is
    compared by its packets instead (`VideoPackets`), since filing edits a
    transcode's tags.

    Asked by a stage, of a library file as well as a job's, so never of the
    listing up front: the library's files are no unit's listing. Reads the
    whole file, an image's several gigabytes."""

    counted_as: ClassVar[Counted] = "disc"
    given_form: ClassVar[Any] = HashGiven
    kind: Literal["file_hash"] = _tag("file_hash")


@dataclass(frozen=True)
class FolderHash(FolderMeasurement[Hash | Unmeasured]):
    """Every file under a folder, hashed whole as one
    (`analysis.whole.folder_hash`): equal in two folders, the same files under
    the same names. Choose asks it of a job's Blu-ray backup and the library's,
    a top folder of each at a time, once their listings agree. It reads tens
    of gigabytes, so choose asks it last."""

    counted_as: ClassVar[Counted] = "disc"
    given_form: ClassVar[Any] = HashGiven
    kind: Literal["folder_hash"] = _tag("folder_hash")

    @classmethod
    def of(cls, folder: Folder) -> Self:
        return cls(folder.path, folder.contents)

    def failed(self, value: Hash | Unmeasured) -> bool:
        return isinstance(value, Unmeasured)


@dataclass(frozen=True)
class PlaylistTracks(FolderMeasurement[Tracks | Unmeasured]):
    """The audio and subtitle tracks of one playlist of the Blu-ray backup in
    a folder: what a transcode of it could have kept, which a DVD title's MKV
    says itself (`VideoProperties`). Choose asks it of each playlist two
    transcodes are compared of, and not of every one: a disc can have
    hundreds, at two seconds each."""

    counted_as: ClassVar[Counted] = "disc"
    given_form: ClassVar[Any] = TracksGiven
    playlist: str
    kind: Literal["playlist_tracks"] = _tag("playlist_tracks")

    def failed(self, value: Tracks | Unmeasured) -> bool:
        return isinstance(value, Unmeasured)


@dataclass(frozen=True)
class TitleStreams(FileMeasurement[Packets]):
    """What a DVD title's MKV holds, each stream hashed as the disc has it
    (`analysis.video.title_streams`): the closed captions are left out of the
    picture, which MakeMKV moves into a text track. Choose asks it of a job's MKVs
    whose disc has no id, to look for each in a filed image (`CellStreams`).
    Reads the whole file."""

    counted_as: ClassVar[Counted] = "video"
    given_form: ClassVar[Any] = PacketsGiven
    kind: Literal["title_streams"] = _tag("title_streams")


@dataclass(frozen=True)
class CellStreams(FileMeasurement[Packets]):
    """What a stretch of a DVD image holds, each stream hashed as `TitleStreams`
    hashes an MKV's (`analysis.video.cell_streams`): the same hashes, and the
    image holds that MKV. Keyed by the image, and by `sectors`, the image's that
    the title's cells play, as `DvdTitle.place` gives them. Reads all of them, a
    film's several gigabytes."""

    counted_as: ClassVar[Counted] = "disc"
    given_form: ClassVar[Any] = PacketsGiven
    sectors: tuple[tuple[int, int], ...]
    kind: Literal["cell_streams"] = _tag("cell_streams")

    @classmethod
    def at_sectors(cls, image: File, sectors: tuple[tuple[int, int], ...]) -> Self:
        return cls(image.path, image.size, image.mtime, sectors)


# Every kind of measurement asked before planning, each of the entries it
# says (`asked_of`).
MEASUREMENTS: tuple[type[Measurement], ...] = (
    VideoProperties,
    VideoPackets,
    DiscStructure,
)
# The kinds a stage asks as it plans, of what it has found, rather than
# of the listing. A kind of measurement in `AnyNeed` and in neither fails
# `tests/test_measurements.py`.
ASKED_BY_STAGES: tuple[type[Measurement], ...] = (
    AudioOverlap,
    FileHash,
    FolderHash,
    PlaylistTracks,
    TitleStreams,
    CellStreams,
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
    | LibraryEntries
    | CarriedOut
    | VideoProperties
    | VideoPackets
    | DiscStructure
    | AudioOverlap
    | FileHash
    | FolderHash
    | PlaylistTracks
    | TitleStreams
    | CellStreams,
    Field(discriminator="kind"),
]

# The same kinds, in the same order, for what reads each one's
# `given_form`: the case's schema (`case.case_schema`).
# `tests/test_measurements.py` holds the two alike.
KINDS: tuple[type[Need], ...] = (
    TmdbFind,
    TmdbMovie,
    DiscLabels,
    LibraryEntries,
    CarriedOut,
    *MEASUREMENTS,
    *ASKED_BY_STAGES,
)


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
