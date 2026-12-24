"""Choose: a job's copies weighed against the library's copies of the same
places (*The planner's structure*, choose; *Any order*, in the design).

Built as far as library-reconciliation's first tier (T1): a job whose every
copy is already in the library, file for file the same. Each place a copy
would be filed at is its place in the library, so a copy competes with the
library file at its target. Where every one is there and equal, the
library's copies stay and the job's are deleted: the plan files nothing,
and changes nothing in the library.

Two files are equal by what they hold, never by name or size:

- a transcode, by every stream's packets (`StreamsMd5`), so a copy whose
  audio differs isn't taken for one whose video alone matches. Filing's
  edit writes tags and flags, never packets, so a filed copy hashes as it
  did before it was filed;
- a raw image or any other raw file, by its bytes (`FileSha256`).

The library is read for its listing and its files' measurements alone,
never for what a file in it says (`disc.json`, a case): a copy is the same
by what it holds.

Anything else, a copy with no counterpart or one that differs, leaves the
plan as lay out made it, for the rules of the tiers after this one.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow.analyse import File, Folder, Md5, Sha256
from reelbarrow.model import (
    DeleteFile,
    DeleteFolder,
    Operation,
    Rename,
    Rule,
    Step,
)
from reelbarrow.needs import Answers, FileSha256, LibraryListing, StreamsMd5
from reelbarrow.stages import Checks
from reelbarrow.stages.join import Joined


@dataclass(frozen=True)
class Identical:
    """The job's every copy found in the library, each the same as the
    library's file at its place: the operations that delete the job's
    copies, and the checks that say each is the same."""

    operations: list[Operation]


def choose(
    operations: Sequence[Operation],
    joined: Joined,
    film_folder: str,
    answers: Answers,
) -> Step[Identical | None]:
    """Whether every copy lay out would file is already in the library at
    its place, each the same file; None where any isn't, or the library
    holds no folder at `film_folder`.

    Needs the library's listing of the film's folder, then each pair's
    measurement: a transcode's and its library file's streams, a raw
    file's and its library file's bytes. None until they are answered."""
    listed = LibraryListing(film_folder)
    if listed not in answers:
        return Step(None, needs=frozenset({listed}))
    folder = answers[listed]
    if folder is None:
        return Step(None)
    held = {file.path: file for file in folder.files}
    moves = [op for op in operations if isinstance(op, Rename)]
    pairs: list[tuple[File, File]] = []
    for move in moves:
        ours = _file(joined, move.source)
        theirs = held.get(move.target)
        if ours is None or theirs is None:
            return Step(None)
        pairs.append((ours, theirs))
    if not pairs:
        return Step(None)
    asked = {pair: _needs(pair) for pair in pairs}
    missing = answers.missing(frozenset(n for two in asked.values() for n in two))
    if missing:
        return Step(None, needs=missing)
    check = Checks()
    check(
        Rule.LIBRARY,
        True,
        f"{film_folder} holds this disc already, every copy identical: "
        "nothing is filed, and the library is unchanged",
    )
    for (ours, theirs), (one, other) in asked.items():
        mine, filed = answers[one], answers[other]
        same = _equal(mine, filed)
        if not same:
            return Step(None)
        check(
            Rule.IDENTICAL,
            True,
            f"{theirs.path}: "
            + (
                "every stream's packets equal"
                if isinstance(one, StreamsMd5)
                else "byte for byte"
            ),
            path=ours.path,
        )
    return Step(Identical(_deleted(operations, pairs)), check.checks)


def _needs(pair: tuple[File, File]) -> tuple[StreamsMd5 | FileSha256, ...]:
    """The measurement that says whether the two are the same: a video's
    streams, whose tags filing edits, else the bytes."""
    ours, theirs = pair
    if ours.is_video and theirs.is_video:
        return StreamsMd5.of(ours), StreamsMd5.of(theirs)
    return FileSha256.of(ours), FileSha256.of(theirs)


def _equal(one: object, other: object) -> bool:
    """Both measured, and the same."""
    if isinstance(one, Md5) and isinstance(other, Md5):
        return one.md5 == other.md5
    if isinstance(one, Sha256) and isinstance(other, Sha256):
        return one.sha256 == other.sha256
    return False


def _file(joined: Joined, path: str) -> File | None:
    """The job's file at `path`, as its listing found it."""
    folders: list[Folder] = []
    if joined.completed is not None:
        folders.append(joined.completed)
    if joined.raw is not None:
        folders.append(joined.raw.folder)
    for folder in folders:
        for file in folder.files:
            if file.path == path:
                return File(path=file.path, mtime=file.mtime, size=file.size)
    return None


def _deleted(
    operations: Sequence[Operation], pairs: list[tuple[File, File]]
) -> list[Operation]:
    """Each of the job's copies deleted, the library's staying, and then
    lay out's own leftovers: what MakeMKV extracted, which the image
    holds, the raw copy's stamp, and the job's folders, emptied. The edits,
    the library's folders, and the sidecars are gone: the library has them
    already, and nothing of it changes."""
    deletions: list[Operation] = [
        DeleteFile(
            path=ours.path,
            reason=f"identical to {theirs.path}, which stays",
        )
        for ours, theirs in pairs
    ]
    deleting = {ours.path for ours, _ in pairs}
    deletions += [
        op
        for op in operations
        if isinstance(op, DeleteFile | DeleteFolder) and op.path not in deleting
    ]
    return deletions


def film_folder(operations: Sequence[Operation], movies: str) -> str | None:
    """The one film folder lay out's renames file into: the folder the
    job's copies compete for."""
    folders = {
        str(PurePosixPath(*PurePosixPath(op.target).parts[:2]))
        for op in operations
        if isinstance(op, Rename) and op.target.startswith(f"{movies}/")
    }
    return folders.pop() if len(folders) == 1 else None
