"""reelbarrow's own types: a plan, its checks and operations, the tags it
sets inside a file, and the `Step` each of the planner's stages returns.

It imports nothing of reelbarrow's, so every other module can import it
without a cycle, and the planner can import it without reaching a client
(*The planner's structure*, in the design).
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import PurePosixPath
from typing import Annotated, Any, ClassVar, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

SCHEMA = 2


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class ServiceError(Exception):
    """An outside service could not be asked, or gave a reply that isn't
    understood: no answer, which is never taken for one (*A service that
    doesn't answer is not an answer*, in the design)."""


class Gate(StrEnum):
    # Every check passed: it files without a person.
    AUTOMATIC = "automatic"
    # A person can decide it now, from what the plan shows.
    REVIEW = "review"
    # No one can decide it until something else is ripped.
    HOLD = "hold"


class Rule(StrEnum):
    """What a check judges: one rule each, a fixed set, so the review UI and
    the metrics can count them. A plan lists its checks in this order,
    whichever stage made them, so it reads the same however the stages are
    arranged."""

    STATE = "state"
    RECORDED_PATHS = "recorded paths"
    COMPLETED_FOLDER = "completed folder"
    KIND = "kind"
    IDENTIFIED = "identified"
    TMDB = "tmdb"
    TMDB_RECORD = "tmdb record"
    RUNTIME = "runtime"
    WHOLES_AND_PARTS = "wholes and parts"
    EXTRA = "extra"
    LABELS = "labels"
    MATROSKA = "matroska"
    SUBTITLES = "subtitles"
    DISC_IDENTITY = "disc identity"
    THEDISCDB = "thediscdb"
    RAW_COPY = "raw copy"
    RAW_FOLDER = "raw folder"
    PAIRING = "pairing"
    NAME = "name"
    IGNORE_MARKERS = "ignore markers"
    CHOOSE = "choose"
    LIBRARY = "library"
    LEFTOVERS = "leftovers"
    NOTHING_LEFT = "nothing left"


class Check(Model):
    """One rule's verdict. A rule and a path are made once in a plan, so a
    check, the operation it supports, and that operation's step line up by
    the path they share."""

    rule: Rule
    path: str | None = Field(
        default=None,
        description="The share path the verdict is about: a copy, a folder, or "
        "a raw file. Null: it is about the job or the plan as a whole.",
    )
    passed: bool
    detail: str


class Role(StrEnum):
    """What a copy is to the work it is of, as classify decides."""

    FEATURE = "feature"
    EXTRA = "extra"


# A disc title, by what is known of it: the disc's own number where known, a
# DVD's title or a Blu-ray's playlist, else only the MKV MakeMKV made of it.
# Exactly one: each is its own type, and a rule that differs by kind matches
# on them. Each one's `name` is its numbering, as an extra's fallback name
# ends in it.


@dataclass(frozen=True)
class DvdTitle:
    # The DVD's own title number, the one ARM's record calls `disc_title`.
    number: int
    # Its length as MakeMKV, and so TheDiscDB, counts it, over the cells
    # MakeMKV kept (`analyse.makemkv_seconds`). None: not measured.
    seconds: float | None = None
    # What its transcode plays: each cell's title set, and its first sector
    # and the one after its last. Empty: not known.
    plays: tuple[tuple[int, int, int], ...] = ()

    @property
    def name(self) -> str:
        return f"disc_title_{self.number}"

    def shares_with(self, other: "DvdTitle") -> bool:
        """Whether the two play any of the same sectors of a title set."""
        return self.sectors_shared(other) > 0

    @property
    def sectors(self) -> int:
        """The sectors it plays."""
        return sum(end - start for _, start, end in self.plays)

    def sectors_shared(self, other: "DvdTitle") -> int:
        """How many sectors of a title set both play."""
        return sum(
            max(0, min(end, their_end) - max(start, their_start))
            for vts, start, end in self.plays
            for theirs, their_start, their_end in other.plays
            if vts == theirs
        )


@dataclass(frozen=True)
class BlurayPlaylist:
    # Its file name in `BDMV/PLAYLIST/`: `00800.mpls`.
    filename: str
    seconds: float
    # The other playlists that play exactly what it does, the same clips
    # between the same times: one disc title by two numbers.
    twins: tuple[str, ...] = ()
    # The one clip it plays, where it plays it whole and nothing else, so
    # that clip's TheDiscDB entry is its; None where it plays several clips,
    # or part of one.
    whole_clip: str | None = None
    # What it plays: each play item's clip, and its in and out times in the
    # clip's 45 kHz ticks. Empty: not known.
    plays: tuple[tuple[str, int, int], ...] = ()

    @property
    def name(self) -> str:
        return f"playlist_{PurePosixPath(self.filename).stem}"

    def shares_with(self, other: "BlurayPlaylist") -> bool:
        """Whether the two play any of the same stretch of any clip."""
        return any(
            clip == theirs and max(start, their_start) < min(end, their_end)
            for clip, start, end in self.plays
            for theirs, their_start, their_end in other.plays
        )


@dataclass(frozen=True)
class ExtractedTitle:
    # The MKV MakeMKV made of it: `THE GREAT RACE-B2_t01.mkv`.
    filename: str

    @property
    def name(self) -> str:
        # MakeMKV's `<its name for the disc>-<segment>_t<NN>`: the part after
        # the last `-` is its numbering, and follows the label.
        return PurePosixPath(self.filename).stem.rsplit("-", 1)[-1]


type DiscTitle = DvdTitle | BlurayPlaylist | ExtractedTitle


class Need[T](ABC):
    """Evidence the planner is missing, as a value: what a stage asks for
    rather than asking (*Needs*, in the design). An answerer meets it with
    an `Answer`, which the need makes (`answered`).

    A need is frozen, hashable, and equal to another of its kind with the
    same fields, so a set of needs is a fact the gatherer can compare from
    one pass to the next. The kinds of need are `reelbarrow.needs`', each
    tagged by its `kind`, as a case records it."""

    # The form of its answer as a case records it, a type: what `read`
    # takes, and what the case's schema documents. Each kind sets it.
    given_form: ClassVar[Any]

    @abstractmethod
    def read(self, given: object) -> T:
        """Turn `given`, an answer to this need as the source gave it and a
        case records it (TMDB's trimmed reply, say), into what the planner
        reads (TMDB's `Movie`). It belongs to the kind of need, since every
        answer to one kind of question has one form; `Answer.value` calls
        it."""

    def answered(self, given: object) -> "Answer[T]":
        """This need's answer: `given`, as the source gave it. Read once
        here, so an answer of the wrong form fails where it is made, not
        where a stage first reads it."""
        self.read(given)
        return Answer(self, given)


@dataclass(frozen=True)
class Answer[T]:
    """One need met: the need it answers, and the answer as the source
    gave it, which a case records unchanged. Made by the need
    (`Need.answered`), so an answer always names the question it
    answers. What a source gives is often JSON, which can't be hashed, so
    answers are found by their need, never by themselves."""

    need: Need[T]
    given: object

    @property
    def value(self) -> T:
        """The answer as the planner reads it."""
        return self.need.read(self.given)


@dataclass(frozen=True)
class Step[T]:
    """What one of the planner's stages returns: its value, the checks it
    made on the way, and the needs it has no answer to (*The planner's
    structure*, in the design). A stage with needs has no value the next
    stage can use, so the planner stops at it and returns its needs."""

    value: T
    checks: list[Check] = field(default_factory=list)
    needs: frozenset[Need] = frozenset()


class Sidecar(StrEnum):
    MOVIE_NFO = "movie_nfo"
    ARTWORK = "artwork"
    IGNORE_MARKER = "ignore_marker"
    DISC_JSON = "disc_json"


class TargetTags(Model):
    """One of Matroska's tags: named values, all about one level of what the
    file holds, which its target names. A film is 50, MOVIE; an episode is 50,
    EPISODE, in a season at 60, SEASON, of a show at 70, COLLECTION."""

    level: Literal[10, 20, 30, 40, 50, 60, 70]
    type: str
    simple: dict[str, str]


class SubtitleFlags(Model):
    """A subtitle track's flags as they are to be. Only `forced` is set:
    a track's default flag is left as it is (*Subtitle flags*)."""

    track: int = Field(
        ge=1,
        description="Its place among the file's subtitle tracks, from 1: "
        "mkvpropedit's `track:s<n>`.",
    )
    forced: bool
    reason: str


class Edit(Model):
    """Everything reelbarrow sets inside one Matroska file, in place, by one
    edit of its metadata (*Sidecars and embedded metadata*): its segment
    title, which most players show as its name; its global tags, by level;
    and its subtitle tracks' flags.

    A global tag already in the file is kept unless one of these has the same
    name at the same level, which then replaces it. A track not named in
    `subtitles` is left as it is."""

    op: Literal["edit"] = "edit"
    path: str
    reason: str
    title: str
    tags: list[TargetTags]
    subtitles: list[SubtitleFlags] = Field(default_factory=list)

    @model_validator(mode="after")
    def _one_target_each(self) -> Self:
        # ffprobe names a tag by its target's type, so that is how one is
        # read back after the edit, and two with one type couldn't be told
        # apart.
        levels = [t.level for t in self.tags]
        types = [t.type for t in self.tags]
        if len(set(levels)) != len(levels) or len(set(types)) != len(types):
            raise ValueError("each level and type is tagged once")
        tracks = [s.track for s in self.subtitles]
        if len(set(tracks)) != len(tracks):
            raise ValueError("each subtitle track is set once")
        return self


class MakeFolder(Model):
    op: Literal["make_folder"] = "make_folder"
    path: str
    reason: str


class Rename(Model):
    op: Literal["rename"] = "rename"
    source: str
    target: str
    reason: str


class Write(Model):
    op: Literal["write"] = "write"
    path: str
    sidecar: Sidecar
    reason: str
    content: dict | None = Field(
        default=None,
        description="What it holds: a document written as it stands, or for a "
        "sidecar rendered from a source, which record. Null: an empty file.",
    )
    replaces: bool = Field(
        default=False,
        exclude_if=lambda replaces: not replaces,
        description="A file is at its path, and this is written in its place. "
        "Where its source has nothing to write, the one there stays. Left out: "
        "nothing is there.",
    )


class DeleteFile(Model):
    """A file a leftover: superseded by what the filing writes, as a raw
    folder's `arm-job.json` is by `disc.json`; the same as one that stays, or
    the lesser. Its size and modification time are in the analysis, or in the
    library's listing for a library file. The executor compares them before
    anything is done, and again as it deletes it, so one changed since
    planning isn't deleted."""

    op: Literal["delete_file"] = "delete_file"
    path: str
    reason: str


class DeleteFolder(Model):
    """A folder the operations before it have emptied."""

    op: Literal["delete_folder"] = "delete_folder"
    path: str
    reason: str


Operation = Annotated[
    Edit | MakeFolder | Rename | Write | DeleteFile | DeleteFolder,
    Field(discriminator="op"),
]


@dataclass(frozen=True)
class FilmKey:
    """A film as the library knows it: its folded name, `Title (Year)`, and
    its TMDB id. The one place a film's folder is named, and a folder is
    found to hold the film."""

    name: str
    tmdb_id: int

    @property
    def folder_name(self) -> str:
        """The folder reelbarrow files the film into: its name, and its
        TMDB id in braces, which Plex and Jellyfin match by."""
        return f"{self.name} {{tmdb-{self.tmdb_id}}}"

    def folder(self, library: str) -> str:
        """Its folder in `library`, the film library's folder, as a share
        path."""
        return f"{library}/{self.folder_name}"

    def matches(self, folder_name: str) -> bool:
        """Whether a film library's folder, by its name, holds this film:
        named for it, with or without an id in braces, or tagged with its
        TMDB id. A 2024 entry is named for the film alone; reelbarrow's,
        `folder_name`."""
        return (
            folder_name == self.name
            or folder_name.startswith(f"{self.name} {{")
            or folder_name.endswith(f"{{tmdb-{self.tmdb_id}}}")
        )


class Plan(Model):
    """What a plan decided: its gate, the checks that set it, and the
    operations. What it was decided from is its case's (`reelbarrow.case`):
    the evidence, every answer once. Where its case is kept follows from its
    operations, the one film folder they write into
    (`executor.film_folder`), so the plan doesn't name it."""

    schema_: Literal[2] = Field(alias="schema", default=SCHEMA)
    source: str
    id: str
    gate: Gate
    checks: list[Check]
    operations: list[Operation]

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    def to_json(self) -> dict:
        return self.model_dump(mode="json", by_alias=True)

    @property
    def nothing_left(self) -> bool:
        """Whether it plans nothing left: none of the manifest's files is
        on the share, and its `nothing left` check passed. It has nothing
        to do, so it is listed apart and never carried out. Why, filed or
        gone, is its case's to say (`Case.left`)."""
        return any(
            check.rule is Rule.NOTHING_LEFT and check.passed for check in self.checks
        )


@dataclass(frozen=True)
class Unit:
    """One unit of work, planned as one (*Words, one meaning each*, in the
    design): today, one manifest, by its `source` and `id`. The exporter
    rewrites a manifest in place, so every version of it is the same unit,
    and a filing is of the unit, not of one version of its manifest."""

    source: str
    id: str

    @property
    def name(self) -> str:
        """`<source>-<id>`: its folder's name in the case folder."""
        return f"{self.source}-{self.id}"

    def __str__(self) -> str:
        """As a person reads it: `arm 34-178993082181`."""
        return f"{self.source} {self.id}"


class NothingLeft(StrEnum):
    """Why a manifest with nothing left on the share needs nothing done,
    as its `nothing left` check's detail opens."""

    # A case in the case folder carried this manifest out.
    FILED = "filed"
    # No case records where its files went.
    GONE = "gone"
