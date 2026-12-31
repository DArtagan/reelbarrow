"""What choose decides, and what its ways of deciding share: the deletion of
the job's own copies, and a disc title's tracks."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from reelbarrow.analyse import Folder, Tracks, Unmeasured, Video
from reelbarrow.model import DeleteFile, DeleteFolder, Operation, Rename
from reelbarrow.stages.join import Copy, Joined


@dataclass(frozen=True)
class NothingToAdd:
    """The job's every copy found in the library, the same or better: the
    operations that delete the job's own."""

    operations: list[Operation]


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
