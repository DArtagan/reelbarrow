"""What choose decides, and what its ways of deciding share: the outcome of a
rule, the deletion of the job's own copies, and a disc title's tracks.

A rule of choose's ends one of four ways (`Outcome`), each a type of its own.
A rule with no value has three reasons to have none, which send the plan
different ways, so a `None` would leave a reader to tell them apart by what
else came with it. Only `Found` holds a value, so a rule hands on another's
outcome as it is unless it found something:

    found = a_rule(...)
    if not isinstance(found, Found):
        return found
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Self

from reelbarrow.analyse import Folder, Tracks, Unmeasured, Video
from reelbarrow.model import (
    Check,
    DeleteFile,
    DeleteFolder,
    Need,
    Operation,
    Rename,
    Rule,
)
from reelbarrow.stages.join import Copy, Joined


@dataclass(frozen=True)
class Found[T]:
    """The rule holds: what it found, and the checks saying why."""

    value: T
    checks: list[Check] = field(default_factory=list)


@dataclass(frozen=True)
class NotApplicable:
    """The rule isn't about this job and library: another's to decide, or a
    later tier's. It has nothing to say, so it makes no check."""


@dataclass(frozen=True)
class Refused:
    """The rule is about this job and library, and something it requires
    doesn't hold: the plan goes to review, and each check says why."""

    checks: list[Check]

    def __post_init__(self) -> None:
        if not self.checks or any(check.passed for check in self.checks):
            raise ValueError("refused, and not every check a failed one")

    @classmethod
    def because(cls, why: str, path: str | None = None) -> Self:
        """Refused for one reason, about `path` or the plan as a whole."""
        return cls([Check(rule=Rule.CHOOSE, path=path, passed=False, detail=why)])


@dataclass(frozen=True)
class Unanswered:
    """The rule can't tell yet: the needs the evidence doesn't answer."""

    needs: frozenset[Need]

    def __post_init__(self) -> None:
        if not self.needs:
            raise ValueError("unanswered, and no need named")


type Outcome[T] = Found[T] | NotApplicable | Refused | Unanswered


@dataclass(frozen=True)
class NothingToAdd:
    """The job's every copy found in the library, the same or better: the
    operations that delete the job's own."""

    operations: list[Operation]
    # The library's copy was found by what each holds, every file of the job's
    # raw copy among it, so the plan rests on no id of the disc.
    by_contents: bool = False


@dataclass(frozen=True)
class Replaces:
    """The job's every copy the same as the library's or better: the
    operations that file them in the place of the library's."""

    operations: list[Operation]


def job_deleted(
    operations: Sequence[Operation], joined: Joined, reasons: Mapping[str, str]
) -> list[Operation]:
    """Each of the job's copies lay out would move deleted instead, the
    library's staying, and then lay out's own leftovers: what MakeMKV
    extracted, which the image holds, the raw copy's stamp, and the job's
    folders, emptied. `reasons` is why each file can go, by its path; what
    has none is of the raw copy, the same as the library's. The edits, the
    library's folders, and the sidecars go: the library has them already,
    and nothing of it changes."""
    assert joined.raw is not None
    deletions: list[Operation] = []
    for op in operations:
        if not isinstance(op, Rename):
            continue
        if op.source in reasons:
            deletions.append(DeleteFile(path=op.source, reason=reasons[op.source]))
        else:
            deletions += deleted(
                joined.raw.folder, op.source, "the same as the library's, which stays"
            )
    deleting = {op.path for op in deletions if isinstance(op, DeleteFile)}
    deletions += [
        op
        for op in operations
        if isinstance(op, DeleteFile | DeleteFolder) and op.path not in deleting
    ]
    return deletions


def deleted(folder: Folder, path: str, reason: str) -> list[Operation]:
    """The deletion of what is at `path` in `folder`: a file, or a folder's
    every file, and then the folders, deepest first."""
    under = folder.folder(path)
    if under is None:
        return [DeleteFile(path=path, reason=reason)]
    return [
        *(DeleteFile(path=file.path, reason=reason) for file in under.files),
        *(
            DeleteFolder(path=p, reason=f"{reason}: emptied")
            for p in under.deepest_first
        ),
    ]


def tracks_of(copy: Copy) -> Tracks | Unmeasured:
    """The tracks of the disc title a copy was made from, as its raw MKV has
    them."""
    assert copy.source is not None
    video = copy.source.video
    assert isinstance(video, Video)
    if video.encoding is None or video.subtitles is None:
        return Unmeasured(error=video.encoding_unread or "not measured")
    return Tracks(audio=video.encoding.audio, subtitles=video.subtitles)
