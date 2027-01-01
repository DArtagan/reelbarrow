"""A failed job's raw copy, where the library holds the disc whole (*A failed
job deleted*, in the design's *Confidence*).

A job that failed before anything was transcoded leaves a raw copy at most:
part of the disc, where the rip itself failed, or all of it. It has nothing to
file, so nothing else reads it. Where the library has a whole raw copy of the
same disc, the job's is deleted, and the library doesn't change.

What the library holds is found by measuring it, in one of three ways:

- **a Blu-ray's backup** with the disc's content hash, every clip as long as
  its own `.clpi` says. A backup short of its clips still has all their
  `.clpi`s, so its hash is its whole twin's, and says nothing of being whole;
- **a DVD's image** with its content hash or its CRC64, no shorter than its own
  directory says;
- **a DVD's MKVs**, for a job that ripped to MKVs too: every stream's packets of
  each of the job's are one of theirs. An MKV says nothing else of its disc.

The first two hold everything of the disc, so the job's bytes aren't read, but
for one: a whole Blu-ray backup whose hashes passed. That one is known to be
read right, and the library's isn't (its `disc.json` isn't read), so the job's
goes only where the two are the same byte for byte. A DVD's `hashes` checks
nothing, so says nothing here.

A file of the job's that isn't of the disc, or is longer than the library's of
its name, is what that can't explain, and a person's to look at.
"""

from collections.abc import Callable
from pathlib import PurePosixPath

from reelbarrow import disc_record
from reelbarrow.analyse import (
    BlurayDisc,
    DvdDisc,
    File,
    Folder,
    Measured,
    MeasuredRawFolder,
    RawDisc,
    Unmeasured,
    UnreadDisc,
    Video,
)
from reelbarrow.manifest import CheckState, Manifest, RawForm, State
from reelbarrow.model import Operation, Rule
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    FolderHash,
    LibraryEntry,
    VideoProperties,
)
from reelbarrow.stages import Checks, emptied, folders_of, since_finished
from reelbarrow.stages.choose.outcome import (
    Found,
    NotApplicable,
    NothingToAdd,
    Outcome,
    Refused,
    Unanswered,
    deleted,
)
from reelbarrow.stages.choose.same import Same, Unknown, compare, sides
from reelbarrow.stages.join import EXTRACTED, STAMP, DiscIdentity, Unidentified

# MakeMKV's own record of a rip, beside the disc's files in a backup: it
# differs between two rips of one disc whose every other file is the same.
_RIPS_OWN = "MAKEMKV/discattd.dat"


def left_by_failure(job: Manifest, analysis: Measured) -> MeasuredRawFolder | None:
    """The raw folder that is all a failed job left. None for any other job: one
    that transcoded something is weighed as any is, and one that left no file has
    empty folders alone (`join.nothing_to_file`)."""
    if job.state is not State.FAILED or analysis.unreadable:
        return None
    if analysis.completed is not None and analysis.completed.files:
        return None
    raw = [folder for folder in analysis.raw if folder.files]
    return raw[0] if len(raw) == 1 and len(analysis.raw) == 1 else None


def weigh_failed(
    job: Manifest,
    analysis: Measured,
    raw: MeasuredRawFolder,
    identity: DiscIdentity | Unidentified,
    entry: LibraryEntry,
    answers: Answers,
) -> Outcome[NothingToAdd]:
    """The deletion of `raw`, all that a failed job left, where the library
    holds its disc whole. Not applicable where the library has no raw copy that
    could be."""
    if not isinstance(identity, DiscIdentity):
        return NotApplicable()
    # ARM can give a later job a folder of the same name, and one still
    # ripping has less of the disc than the library. A stamp is written
    # afterwards, and says nothing.
    files = [f for f in raw.files if f.name != STAMP]
    left = [] if analysis.completed is None else folders_of(analysis.completed)
    if since_finished(job, [*files, *left]):
        return Refused.because(
            "changed since the job finished, so perhaps a later job's", raw.path
        )
    found = _held(job, raw, identity, entry, answers)
    if not isinstance(found, Found):
        return found

    check = Checks()
    check(Rule.STATE, True, "the job failed, and the library holds all it left")
    if analysis.completed is not None:
        check(Rule.COMPLETED_FOLDER, True, "empty", path=analysis.completed.path)
    check(Rule.RAW_COPY, True, _described(job, raw), path=raw.path)
    check.extend(found.checks)
    film = next(f for f in entry.folders if f.holds(found.value.path))
    check(
        Rule.LIBRARY,
        True,
        f"{film.path} holds this disc already: nothing is filed, and the library is "
        "unchanged",
    )
    operations: list[Operation] = deleted(
        raw, raw.path, "a failed job's, of a disc the library holds whole"
    )
    if analysis.completed is not None:
        operations += emptied(analysis.completed, "the failed job's completed folder")
    return Found(NothingToAdd(operations), check.checks)


def _described(job: Manifest, raw: MeasuredRawFolder) -> str:
    """The job's raw copy, for a person: its form, its checks, and how much of
    it there is."""
    if job.raw is None:
        return f"{len(raw.files)} MKVs, written while the job ran"
    checked = job.raw.check
    form = "Blu-ray backup" if job.raw.form is RawForm.BLURAY_BACKUP else "DVD image"
    said = f"a {form}, recorded: sizes {checked.sizes}, hashes {checked.hashes}"
    match raw.disc:
        case BlurayDisc(clips=int(clips), clips_short=list(short)):
            return f"{said}; " + (
                f"incomplete, {len(short)} of its {clips} clips absent or short"
                if short
                else f"all {clips} clips whole"
            )
        case DvdDisc(bytes_missing=int(missing)):
            return f"{said}; " + (
                f"incomplete, {missing:,} bytes short" if missing else "whole"
            )
    return said


# --- What the library holds ----------------------------------------------------


def _held(
    job: Manifest,
    raw: MeasuredRawFolder,
    identity: DiscIdentity,
    entry: LibraryEntry,
    answers: Answers,
) -> Outcome[Folder]:
    """The library's folder holding the disc whole, and the check saying so."""
    backups, images = _backups(entry), [entry.around(i) for i in entry.images]
    asked = {f.path: DiscStructure(f.path, f.contents) for f in [*backups, *images]}
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Unanswered(missing)

    others = []
    for folder in backups:
        disc = answers[asked[folder.path]].disc
        why = _not_the_backup(disc, identity)
        if why is None:
            assert isinstance(disc, BlurayDisc)
            whole = f"whole, {disc.clips} of {disc.clips} clips"
            beyond = _backup_beyond(raw, folder)
            if not beyond and _checked(job, raw):
                return _same_backup(raw, folder, answers)
            return _covered(raw, folder, beyond, whole)
        others.append(f"{folder.path} {why}")
    for image, folder in zip(entry.images, images, strict=True):
        why = _not_the_image(answers[asked[folder.path]].disc, identity)
        if why is None:
            beyond = _image_beyond(raw, image)
            return _covered(raw, folder, beyond, "an image, whole")
        others.append(f"{image.path} {why}")

    mkvs = _same_mkvs(raw, entry, answers)
    if not isinstance(mkvs, NotApplicable):
        return mkvs
    if not others:
        return NotApplicable()
    return Refused.because(
        f"no whole copy of this disc in the library: {'; '.join(others)}", raw.path
    )


def _covered(
    raw: MeasuredRawFolder, folder: Folder, beyond: list[str], whole: str
) -> Outcome[Folder]:
    """`folder`, the disc whole, unless the job has files `beyond` it."""
    if beyond:
        return Refused.because(
            f"{folder.path} is this disc, {whole}, but doesn't account for "
            f"{', '.join(beyond)}",
            raw.path,
        )
    check = Checks()
    check(
        Rule.CHOOSE,
        True,
        f"{folder.path} is this disc, {whole}, and accounts for each of the "
        f"{len(raw.files)} files",
        path=raw.path,
    )
    return Found(folder, check.checks)


def _checked(job: Manifest, raw: MeasuredRawFolder) -> bool:
    """Whether the job's is a whole Blu-ray backup, each clip checked against
    the disc's hashes as it was ripped."""
    return (
        job.raw is not None
        and job.raw.check.hashes is CheckState.PASSED
        and isinstance(raw.disc, BlurayDisc)
        and raw.disc.clips_short == []
    )


def _same_backup(
    raw: MeasuredRawFolder, filed: Folder, answers: Answers
) -> Outcome[Folder]:
    """`filed`, where what the disc holds is the same in it as in the job's
    checked backup: every file but those of `MAKEMKV/`, which MakeMKV writes or
    moves aside, and no player reads. It reads both whole."""
    pairs = []
    for top in sorted({PurePosixPath(name).parts[0] for name in _inside(raw)}):
        ours = raw.folder(f"{raw.path}/{top}")
        theirs = filed.folder(f"{filed.path}/{top}")
        if top == "MAKEMKV" or ours is None:
            continue
        # Each of the job's files is in the filed backup, so its folder is.
        assert theirs is not None
        pairs.append((FolderHash.of(ours), FolderHash.of(theirs)))
    compared = compare(pairs, answers)
    if isinstance(compared, Unanswered):
        return compared
    for result in compared:
        if isinstance(result, Unknown):
            return Refused.because(
                f"{result.path} not compared: {result.error}", raw.path
            )
    if not compared or not all(isinstance(result, Same) for result in compared):
        return Refused.because(
            f"{filed.path} isn't the same as the job's, which was checked against the "
            "disc's hashes, so the library's may be the one misread",
            raw.path,
        )
    check = Checks()
    check(
        Rule.CHOOSE,
        True,
        f"{filed.path} is this disc, whole, and the same byte for byte as the "
        "job's, which was checked against the disc's hashes",
        path=raw.path,
    )
    return Found(filed, check.checks)


def _backups(entry: LibraryEntry) -> list[Folder]:
    """Each folder of the film's holding a Blu-ray's `BDMV/`."""
    found = []
    for film in entry.folders:
        for sub in film.folders:
            path = PurePosixPath(sub.path)
            if path.name == "BDMV":
                folder = entry.under(str(path.parent))
                assert folder is not None
                found.append(folder)
    return found


def _not_the_backup(disc: RawDisc | None, identity: DiscIdentity) -> str | None:
    """Why a filed folder isn't the disc's whole backup; None where it is."""
    if not isinstance(disc, BlurayDisc):
        return _unread(disc)
    if disc.content_hash != identity.content_hash:
        return f"is another disc, content hash {disc.content_hash}"
    if disc.clips is None or disc.clips_short is None:
        return "is this disc, its clips not measured"
    if disc.clips_short:
        short = len(disc.clips_short)
        return f"is this disc, {short} of its {disc.clips} clips absent or short"
    return None


def _not_the_image(disc: RawDisc | None, identity: DiscIdentity) -> str | None:
    """Why a filed image isn't the disc's, whole; None where it is."""
    if not isinstance(disc, DvdDisc):
        return _unread(disc)
    same = disc.content_hash == identity.content_hash or (
        disc.crc64 is not None and disc.crc64 == identity.crc64
    )
    if not same:
        return f"is another disc, content hash {disc.content_hash}"
    if disc.bytes_missing is None:
        return f"is this disc, its directory not read: {disc.directory_unread}"
    if disc.bytes_missing:
        return f"is this disc, and ends {disc.bytes_missing:,} bytes short"
    return None


def _unread(disc: RawDisc | None) -> str:
    return f"isn't read: {disc.error if isinstance(disc, UnreadDisc) else 'no disc'}"


# --- What the job has that it doesn't ------------------------------------------


def _inside(folder: Folder) -> dict[str, int]:
    """Each file's size, by its path from the folder."""
    return {
        str(PurePosixPath(file.path).relative_to(folder.path)): file.size
        for file in folder.files
    }


def _beyond(raw: MeasuredRawFolder, explained: Callable[[str, int], bool]) -> list[str]:
    return sorted(
        name
        for name, size in _inside(raw).items()
        if name != STAMP and not explained(name, size)
    )


def _backup_beyond(raw: MeasuredRawFolder, filed: Folder) -> list[str]:
    """The job's files that aren't in the filed backup, or are longer there."""
    theirs = _inside(filed)
    theirs.pop(disc_record.FILENAME, None)
    return _beyond(
        raw,
        lambda name, size: (
            name == _RIPS_OWN or (name in theirs and size <= theirs[name])
        ),
    )


def _image_beyond(raw: MeasuredRawFolder, filed: File) -> list[str]:
    """The job's files that aren't an image no longer than the filed one, or
    MKVs extracted from the disc."""

    def explained(name: str, size: int) -> bool:
        path = PurePosixPath(name)
        if path.suffix.lower() == ".iso":
            return len(path.parts) == 1 and size <= filed.size
        return path.suffix.lower() == ".mkv" and path.parts[:-1] in ((), (EXTRACTED,))

    return _beyond(raw, explained)


# --- MKVs ----------------------------------------------------------------------


def _same_mkvs(
    raw: MeasuredRawFolder, entry: LibraryEntry, answers: Answers
) -> Outcome[Folder]:
    """The library's folder of MKVs of which each of the job's MKVs is one,
    every stream's packets the same. Not applicable where the job has anything
    but MKVs, or the library none as long as any."""
    if not all(isinstance(file.video, Video) for file in raw.files):
        return NotApplicable()
    folders: dict[str, list[File]] = {}
    for film in entry.folders:
        for file in film.files:
            parent = PurePosixPath(file.path).parent
            if file.is_video and str(parent.parent) == f"{film.path}/raw":
                folders.setdefault(str(parent), []).append(file)
    filed = [file for files in folders.values() for file in files]
    asked = {file.path: VideoProperties.of(file) for file in filed}
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Unanswered(missing)

    def as_long(ours: Video, theirs: File) -> bool:
        properties = answers[asked[theirs.path]]
        return not isinstance(properties, Unmeasured) and ours.same_title_as(properties)

    alike = {
        path: [
            (ours, theirs)
            for ours in raw.files
            for theirs in files
            if isinstance(ours.video, Video) and as_long(ours.video, theirs)
        ]
        for path, files in folders.items()
    }
    pairs = [pair for found in alike.values() for pair in found]
    if not pairs:
        return NotApplicable()
    compared = compare([sides(ours, theirs) for ours, theirs in pairs], answers)
    if isinstance(compared, Unanswered):
        return compared
    for result in compared:
        if isinstance(result, Unknown):
            return Refused.because(
                f"{result.path} not compared: {result.error}", raw.path
            )
    same = {
        (ours.path, theirs.path)
        for (ours, theirs), result in zip(pairs, compared, strict=True)
        if isinstance(result, Same)
    }
    for path, found in alike.items():
        held = {ours.path for ours, theirs in found if (ours.path, theirs.path) in same}
        if held == {file.path for file in raw.files}:
            folder = entry.under(path)
            assert folder is not None
            check = Checks()
            check(
                Rule.CHOOSE,
                True,
                f"{path} holds each of the {len(held)} MKVs, every stream's packets "
                "the same",
                path=raw.path,
            )
            return Found(folder, check.checks)
    held = {ours for ours, _ in same}
    unlike = ", ".join(f.name for f in raw.files if f.path not in held)
    return Refused.because(
        f"the library's MKVs of the film aren't the same as {unlike}"
        if unlike
        else "the job's MKVs are in more than one folder of the library's",
        raw.path,
    )
