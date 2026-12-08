"""reelbarrow's own types: a plan, its checks and operations, the tags it
sets inside a file, and the `Step` each of the planner's stages returns.

It imports nothing of reelbarrow's, so every other module can import it
without a cycle, and the planner can import it without reaching a client
(*The planner's structure*, in the design).
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Annotated, Literal, Self

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

SCHEMA = 1


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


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
    EXTRAS = "extras"
    MATROSKA = "matroska"
    SUBTITLES = "subtitles"
    DISC_IDENTITY = "disc identity"
    RAW_COPY = "raw copy"
    RAW_FOLDER = "raw folder"
    PAIRING = "pairing"
    NAME = "name"
    IGNORE_MARKERS = "ignore markers"
    LIBRARY = "library"
    LEFTOVERS = "leftovers"


class Check(Model):
    rule: Rule
    passed: bool
    detail: str


@dataclass(frozen=True)
class Step[T]:
    """What one of the planner's stages returns: its value, and the checks
    it made on the way (*The planner's structure*, in the design). Needs
    join them with the first stage that has one."""

    value: T
    checks: list[Check] = field(default_factory=list)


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


class DeleteFolder(Model):
    """A folder the operations before it have emptied."""

    op: Literal["delete_folder"] = "delete_folder"
    path: str
    reason: str


Operation = Annotated[
    Edit | MakeFolder | Rename | Write | DeleteFolder, Field(discriminator="op")
]


class PathState(Model):
    path: str
    present: bool
    size: int | None = None
    mtime: AwareDatetime | None = None


class Basis(Model):
    """What the plan was made from: if any of it differs when the plan is
    carried out, nothing is done and the manifest is planned again."""

    manifest_sha256: str
    paths: list[PathState] = Field(
        description="Every path it reads, and every library path it writes, "
        "renames onto or deletes, absent ones included."
    )


class Plan(Model):
    schema_: Literal[1] = Field(alias="schema", default=SCHEMA)
    source: str
    id: str
    gate: Gate
    checks: list[Check]
    operations: list[Operation]
    record: str | None = Field(
        default=None,
        description="Where the executor writes the filing's record: what it "
        "was given and what each operation did. Null: the plan files nothing "
        "into the library, so there is nowhere to keep a record. Such a plan "
        "may only delete empty folders, and the executor's report is all "
        "that is kept of it.",
    )
    basis: Basis

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    def to_json(self) -> dict:
        return self.model_dump(mode="json", by_alias=True)
