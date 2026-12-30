"""Choose: a job's copies weighed against the library's copies of the same
places (*The planner's structure*, choose; *Any order*, in the design).

Built as far as library-reconciliation's first tier (T1): a job whose every
copy is already in the library, file for file the same. Each place a copy
would be filed at is its place in the library, so a copy competes with the
library's file at its target. Where every one is there and the same, the
library's copies stay and the job's are deleted: the plan files nothing,
and changes nothing in the library.

Two files are the same by what they hold, never by name or size:

- a video, by every stream's packets (`StreamHashes`), so a copy whose
  audio differs isn't taken for one whose video alone matches. Filing's
  edit writes tags and flags, never packets, so a filed copy hashes as it
  did before it was filed;
- any other file, a raw image among them, by its bytes (`FileSha256`).

The library is read for what it holds of the film (`LibraryEntry`, the
answer lay out already has) and its files' measurements alone, never for
what a file in it says, such as `disc.json`.

Anything else, a copy with no counterpart or one that differs, leaves the
plan as lay out made it, for the rules of the tiers after this one.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from reelbarrow.analyse import File, Sha256, Streams
from reelbarrow.model import DeleteFile, DeleteFolder, Operation, Rename, Rule, Step
from reelbarrow.needs import Answers, FileSha256, LibraryEntry, StreamHashes
from reelbarrow.stages import Checks
from reelbarrow.stages.join import Joined


@dataclass(frozen=True)
class Identical:
    """The job's every copy found in the library, each the same as the
    library's file at its place: the operations that delete the job's
    copies, and lay out's own leftovers."""

    operations: list[Operation]


def choose(
    operations: Sequence[Operation],
    joined: Joined,
    entry: LibraryEntry,
    answers: Answers,
) -> Step[Identical | None]:
    """Whether every copy lay out would file is already in the library at
    its place, each the same file; None where any isn't.

    Asks each pair's measurement, a video's and its library file's streams,
    any other file's and its library file's bytes, only once every copy has
    a library file at its place: a re-rip that adds anything the library
    lacks costs nothing more to plan. None until they are answered."""
    pairs: list[tuple[File, File]] = []
    for move in (op for op in operations if isinstance(op, Rename)):
        ours, theirs = _file(joined, move.source), entry.file(move.target)
        if ours is None or theirs is None:
            return Step(None)
        pairs.append((ours, _listed(theirs)))
    if not pairs:
        return Step(None)
    asked = {pair: _needs(pair) for pair in pairs}
    missing = answers.missing(frozenset(n for two in asked.values() for n in two))
    if missing:
        return Step(None, needs=missing)
    if not all(_same(answers[one], answers[other]) for one, other in asked.values()):
        return Step(None)
    check = Checks()
    folders = ", ".join(f.path for f in entry.folders)
    check(
        Rule.LIBRARY,
        True,
        f"{folders} holds this disc already, every copy the same: nothing is "
        "filed, and the library is unchanged",
    )
    for (ours, theirs), (one, _) in asked.items():
        check(
            Rule.IDENTICAL,
            True,
            f"{theirs.path}: "
            + (
                "every stream's packets the same"
                if isinstance(one, StreamHashes)
                else "byte for byte"
            ),
            path=ours.path,
        )
    return Step(Identical(_deleted(operations, pairs)), check.checks)


def _needs(pair: tuple[File, File]) -> tuple[StreamHashes | FileSha256, ...]:
    """What says whether the two are the same: a video's streams, whose
    tags filing edits, else the bytes."""
    ours, theirs = pair
    if ours.is_video and theirs.is_video:
        return StreamHashes(*_key(ours)), StreamHashes(*_key(theirs))
    return FileSha256.of(ours), FileSha256.of(theirs)


def _key(file: File) -> tuple:
    return file.path, file.size, file.mtime


def _same(one: object, other: object) -> bool:
    """Both measured, and the same."""
    if isinstance(one, Streams) and isinstance(other, Streams):
        return one == other
    if isinstance(one, Sha256) and isinstance(other, Sha256):
        return one == other
    return False


def _listed(file: File) -> File:
    """`file` as a listing found it: its path, size, and time alone."""
    return File(path=file.path, mtime=file.mtime, size=file.size)


def _file(joined: Joined, path: str) -> File | None:
    """The job's file at `path`, as its listing found it."""
    folders = [joined.completed] if joined.completed is not None else []
    if joined.raw is not None:
        folders.append(joined.raw.folder)
    for folder in folders:
        found = folder.file(path)
        if found is not None:
            return _listed(found)
    return None


def _deleted(
    operations: Sequence[Operation], pairs: list[tuple[File, File]]
) -> list[Operation]:
    """Each of the job's copies deleted, the library's staying, and then
    lay out's own leftovers: what MakeMKV extracted, which the image
    holds, the raw copy's stamp, and the job's folders, emptied. The edits,
    the library's folders, and the sidecars go: the library has them
    already, and nothing of it changes."""
    deletions: list[Operation] = [
        DeleteFile(path=ours.path, reason=f"the same as {theirs.path}, which stays")
        for ours, theirs in pairs
    ]
    deleting = {ours.path for ours, _ in pairs}
    deletions += [
        op
        for op in operations
        if isinstance(op, DeleteFile | DeleteFolder) and op.path not in deleting
    ]
    return deletions
