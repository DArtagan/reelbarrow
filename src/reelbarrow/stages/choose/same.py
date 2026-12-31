"""Whether two files, or two folders, are the same by what they hold (*Confidence*,
best copy rule 1, in the design).

A copy is deleted for being the same as one kept, so every rule that says so
asks it here. The answer is one of three: a comparison that couldn't be made is
neither the same nor different, and what it means is the asking rule's to say.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from reelbarrow.analyse import File, Hash, Packets, Unmeasured
from reelbarrow.needs import Answers, FileHash, FolderHash, VideoPackets
from reelbarrow.stages.choose.outcome import Unanswered


@dataclass(frozen=True)
class Same:
    """Both measured, and the same."""


@dataclass(frozen=True)
class Different:
    """Both measured, and not the same."""


@dataclass(frozen=True)
class Unknown:
    """One couldn't be measured: which, by its path, and why."""

    path: str
    error: str


type Comparison = Same | Different | Unknown

# The two sides of a comparison, each by the measurement that says what it holds.
type Sides = (
    tuple[VideoPackets, VideoPackets]
    | tuple[FileHash, FileHash]
    | tuple[FolderHash, FolderHash]
)


def sides(one: File, other: File) -> Sides:
    """Two files by what says whether they are the same: a video's packets,
    since filing edits its tags, else the bytes."""
    if one.is_video and other.is_video:
        return VideoPackets.of(one), VideoPackets.of(other)
    return FileHash.of(one), FileHash.of(other)


def compare(pairs: Sequence[Sides], answers: Answers) -> list[Comparison] | Unanswered:
    """Each pair compared, in their order. Every measurement is asked at once,
    and each reads all of a file or a folder, so a rule asks this last."""
    missing = answers.missing(frozenset(need for pair in pairs for need in pair))
    if missing:
        return Unanswered(missing)
    return [_compared(pair, answers) for pair in pairs]


def _compared(pair: Sides, answers: Answers) -> Comparison:
    values: list[Packets | Hash] = []
    for need in pair:
        value = answers[need]
        if isinstance(value, Unmeasured):
            return Unknown(need.at, value.error)
        values.append(value)
    match values:
        case [Packets() as one, Packets() as other]:
            same = one.same_as(other)
        case [Hash() as one, Hash() as other]:
            same = one == other
        case _:
            raise ValueError(f"{pair[0].at} and {pair[1].at} measured unalike")
    return Same() if same else Different()
