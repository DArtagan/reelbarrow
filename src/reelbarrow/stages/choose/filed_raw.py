"""The library's raw copy of a job's disc, one kind for each form it is filed
in (*A set replaced for a better one*, in the design's *Confidence*): a
Blu-ray's backup, a DVD's image, or a DVD's MKVs.

Each kind says of itself what depends on the form: which files in its folder
are its own, how the job's raw copy compares with it, and what of it is deleted
where the job's replaces it, and when. `sets` asks these, and never which form
it is. The job's raw copy is a `join.RawCopy`.

Two copies of one form are compared by their bytes, never by a record of how
either was checked. The library's `disc.json` isn't read, and needn't be:

- **the same bytes**: the one filed stays. If the job's hashes passed as it
  was ripped, the filed one is as good as checked too;
- **not the same**: one was misread. A Blu-ray's job whose hashes passed has
  the good one, checked against the disc's own table. Otherwise nothing says
  which, and a DVD has no such table, whatever its `hashes` says.

A DVD's image replaces the MKVs filed of the disc where it holds every one. The
job has what MakeMKV extracted from its image, so each filed MKV is compared
with that, stream by stream (`VideoPackets`): the same packets, and the image
holds it. That is what each holds, so no id of the disc is asked, nor the filed
folder's name read, which alone says which disc it is of.
"""

from abc import ABC, abstractmethod
from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum
from pathlib import PurePosixPath
from typing import override

from reelbarrow import disc_record
from reelbarrow.analyse import (
    BlurayDisc,
    DvdDisc,
    File,
    Folder,
    MeasuredFile,
    Unmeasured,
    Video,
)
from reelbarrow.manifest import CheckState, Manifest, RawForm
from reelbarrow.model import DeleteFile, DeleteFolder, Operation
from reelbarrow.needs import (
    Answers,
    DiscStructure,
    FolderHash,
    LibraryEntry,
    VideoProperties,
)
from reelbarrow.stages.choose.outcome import (
    Found,
    NotApplicable,
    Outcome,
    Refused,
    Unanswered,
    deleted,
)
from reelbarrow.stages.choose.same import Same, Unknown, compare, sides
from reelbarrow.stages.join import (
    BACKUP_FOLDERS,
    STAMP,
    DiscIdentity,
    RawCopy,
    Unidentified,
)


class Raw(Enum):
    """Which raw copy is kept. Where nothing says, the comparison is refused."""

    # The two are the same, and the filed one stays.
    FILED = "filed"
    # The job's is the good one, or holds all the filed one does.
    JOB = "job"


@dataclass(frozen=True)
class RawKept:
    which: Raw
    # For a person.
    why: str


@dataclass(frozen=True)
class FiledRaw(ABC):
    """The library's raw copy of the job's disc, in the folder under `raw/`
    that is the disc's."""

    folder: Folder

    @abstractmethod
    def owns(self, file: File) -> bool:
        """Whether a library file is part of this copy: what is lost with it."""

    @abstractmethod
    def against(
        self,
        job: Manifest,
        raw: RawCopy,
        identity: DiscIdentity | Unidentified,
        answers: Answers,
    ) -> Outcome[RawKept]:
        """Which of the job's raw copy and this one to keep. Refused where the
        two differ, or can't be compared, and nothing says which is the good
        one."""

    @abstractmethod
    def making_way(self, target: str) -> list[Operation]:
        """What of it is deleted just before the job's moves in at `target`."""

    def superseded(self) -> list[Operation]:
        """What of it is deleted once the job's raw copy and its `disc.json`
        are in the library."""
        return []

    def recorded(self, content: dict) -> dict:
        """The job's `disc.json`, as it is written where this copy stays."""
        return content


@dataclass(frozen=True)
class FiledBackup(FiledRaw):
    """A Blu-ray's backup."""

    @override
    def owns(self, file: File) -> bool:
        if not file.path.startswith(f"{self.folder.path}/"):
            return False
        parts = PurePosixPath(file.path).relative_to(self.folder.path).parts
        return len(parts) > 1 and parts[0] in BACKUP_FOLDERS

    @override
    def against(
        self,
        job: Manifest,
        raw: RawCopy,
        identity: DiscIdentity | Unidentified,
        answers: Answers,
    ) -> Outcome[RawKept]:
        assert job.raw is not None
        disc, path = self.folder, raw.folder.path
        # Each file's size, by its path from its own folder: unequal, the two
        # can't hold the same files, and neither is read.
        ours, theirs = (
            {
                name: file.size
                for file in folder.files
                if (name := str(PurePosixPath(file.path).relative_to(folder.path)))
                != record
            }
            for folder, record in (
                (raw.folder, STAMP),
                (disc, disc_record.FILENAME),
            )
        )
        if ours == theirs:
            pairs = []
            for top in sorted({PurePosixPath(name).parts[0] for name in ours}):
                one = raw.folder.folder(f"{raw.folder.path}/{top}")
                other = disc.folder(f"{disc.path}/{top}")
                assert one is not None
                assert other is not None
                pairs.append((FolderHash.of(one), FolderHash.of(other)))
            compared = compare(pairs, answers)
            if isinstance(compared, Unanswered):
                return compared
            for result in compared:
                if isinstance(result, Unknown):
                    return Refused.because(f"not compared: {result.error}", path)
            if all(isinstance(result, Same) for result in compared):
                why = f"{disc.path}'s {len(theirs)} files, the same byte for byte, stay"
                return Found(RawKept(Raw.FILED, why))
        unlike = f"{disc.path}'s files aren't the same"
        if job.raw.check.hashes is not CheckState.PASSED:
            return Refused.because(
                f"{unlike}, and the job's weren't checked against the disc's hashes",
                path,
            )
        alone = sorted(theirs.keys() - ours.keys())
        if alone:
            return Refused.because(
                f"{unlike}: the job's has no {', '.join(alone)}", path
            )
        structure = DiscStructure(disc.path, disc.contents)
        if structure not in answers:
            return Unanswered(frozenset({structure}))
        read = answers[structure].disc
        assert isinstance(identity, DiscIdentity)
        if (
            not isinstance(read, BlurayDisc)
            or read.content_hash != identity.content_hash
        ):
            return Refused.because(f"{unlike}, nor is it told to be of this disc", path)
        why = (
            f"{unlike}, and the job's were checked against the disc's own hashes, so "
            "they replace them"
        )
        return Found(RawKept(Raw.JOB, why))

    @override
    def making_way(self, target: str) -> list[Operation]:
        if not self.folder.holds(target):
            return []
        return deleted(
            self.folder, target, "not the same as the job's, which is checked"
        )


@dataclass(frozen=True)
class FiledImage(FiledRaw):
    """A DVD's image. None of the job's ever replaces it: two that differ are a
    person's to decide."""

    @property
    def images(self) -> list[File]:
        """The images at the folder's top: one, where it is as it was filed."""
        return [file for file in self.folder.files if self.owns(file)]

    @override
    def owns(self, file: File) -> bool:
        path = PurePosixPath(file.path)
        return str(path.parent) == self.folder.path and path.suffix.lower() == ".iso"

    @override
    def against(
        self,
        job: Manifest,
        raw: RawCopy,
        identity: DiscIdentity | Unidentified,
        answers: Answers,
    ) -> Outcome[RawKept]:
        assert job.raw is not None
        assert job.raw.image is not None
        ours = raw.folder.file(job.raw.image.path)
        assert ours is not None
        path = raw.folder.path
        if len(self.images) != 1:
            return Refused.because(
                f"{self.folder.path} holds {len(self.images)} images, not one", path
            )
        (theirs,) = self.images
        unlike = Refused.because(
            f"{theirs.path} isn't the same, so one of the two was misread, and nothing "
            "on a DVD says which",
            path,
        )
        if ours.size != theirs.size:
            return unlike
        compared = compare([sides(ours, theirs)], answers)
        if isinstance(compared, Unanswered):
            return compared
        match compared:
            case [Same()]:
                why = f"{theirs.path}, the same byte for byte, stays"
                return Found(RawKept(Raw.FILED, why))
            case [Unknown(error=error)]:
                return Refused.because(f"not compared: {error}", path)
        return unlike

    @override
    def making_way(self, target: str) -> list[Operation]:
        return []

    @override
    def recorded(self, content: dict) -> dict:
        """Naming the image by the name it is kept under, this one's."""
        (image,) = self.images
        return content | {"raw": content["raw"] | {"image": {"path": image.name}}}


@dataclass(frozen=True)
class FiledMkvs(FiledRaw):
    """A DVD's MKVs, which the job's image may replace."""

    # Each, with those as long as it that MakeMKV extracted from the job's
    # image.
    as_long: list[tuple[File, list[MeasuredFile]]]

    @override
    def owns(self, file: File) -> bool:
        return file.path in {mkv.path for mkv, _ in self.as_long}

    @override
    def against(
        self,
        job: Manifest,
        raw: RawCopy,
        identity: DiscIdentity | Unidentified,
        answers: Answers,
    ) -> Outcome[RawKept]:
        """Whether the job's image holds each of them: one that MakeMKV
        extracted from it has every stream's packets the same. Join has found
        the image to hold each of those."""
        disc = raw.folder.disc
        path = raw.folder.path
        if not isinstance(disc, DvdDisc) or disc.bytes_missing != 0:
            # The MKVs are deleted for it, so its own directory has to say it is
            # whole, beside MakeMKV's check.
            return Refused.because("the job's image isn't told to be whole", path)
        # A filed MKV can be as long as several of the job's: held, it is any one's.
        pairs = [(filed, one) for filed, ours in self.as_long for one in ours]
        compared = compare([sides(filed, one) for filed, one in pairs], answers)
        if isinstance(compared, Unanswered):
            return compared
        for result in compared:
            if isinstance(result, Unknown):
                return Refused.because(
                    f"{result.path} not compared: {result.error}", path
                )
        held = {
            filed.path
            for (filed, _), result in zip(pairs, compared, strict=True)
            if isinstance(result, Same)
        }
        unlike = [filed for filed, _ in self.as_long if filed.path not in held]
        if unlike:
            return Refused.because(
                f"{self.folder.path}: {_names(unlike)} isn't the same as what MakeMKV "
                "extracted from the job's image, so the image isn't told to hold it",
                path,
            )
        count = len(self.as_long)
        why = (
            f"the job's image holds {'the MKV' if count == 1 else f'each of the {count} MKVs'}"
            f" in {self.folder.path}, every stream's packets the same as MakeMKV "
            "extracted from it, and replaces "
            f"{'it' if count == 1 else 'them'}"
        )
        return Found(RawKept(Raw.JOB, why))

    @override
    def making_way(self, target: str) -> list[Operation]:
        """Nothing: the image goes into another folder."""
        return []

    @override
    def superseded(self) -> list[Operation]:
        """All of it, and its folder, which is the MKVs' own."""
        return [
            *(
                DeleteFile(
                    path=file.path,
                    reason="an MKV of the disc, which its image holds"
                    if self.owns(file)
                    else "the record of the disc as MKVs, which the image's supersedes",
                )
                for file in self.folder.files
            ),
            *(
                DeleteFolder(path=path, reason="the disc's folder of MKVs, emptied")
                for path in self.folder.deepest_first
            ),
        ]


def filed_raw(
    raw: RawCopy, place: str, entry: LibraryEntry, answers: Answers
) -> Outcome[FiledRaw]:
    """The library's raw copy to weigh the job's against: the one in `place`,
    the folder the job's would be filed in, which is of the same form; or else,
    for a DVD's image, the disc's MKVs. Not applicable where it has neither."""
    folder = entry.under(place)
    if folder is None:
        return _filed_mkvs(raw, entry, answers)
    if raw.form is RawForm.DVD_IMAGE:
        return Found(FiledImage(folder))
    return Found(FiledBackup(folder))


def _filed_mkvs(
    raw: RawCopy, entry: LibraryEntry, answers: Answers
) -> Outcome[FiledRaw]:
    """The library's folder of MKVs that the job's image may replace, and for
    each MKV, those MakeMKV extracted from the image that it could be the same
    as, by length and chapters. Whether any is the same is
    `FiledMkvs.against`'s to say, by their packets.

    Not applicable where the job's raw copy isn't a DVD's image, or no filed MKV
    matches an extracted one: those filed are another disc's. Refused where MKVs
    in more than one folder match, or only some of a folder's do."""
    if raw.form is not RawForm.DVD_IMAGE:
        return NotApplicable()
    folders: dict[str, list[File]] = {}
    for film in entry.folders:
        for file in film.files:
            folder = PurePosixPath(file.path).parent
            # One folder a disc: an entry from before reelbarrow has its raw
            # copy in `raw/` itself, which holds more than one disc's.
            if file.is_video and str(folder.parent) == f"{film.path}/raw":
                folders.setdefault(str(folder), []).append(file)
    asked = {
        file.path: VideoProperties.of(file)
        for files in folders.values()
        for file in files
    }
    missing = answers.missing(frozenset(asked.values()))
    if missing:
        return Unanswered(missing)

    def as_long(file: File) -> list[MeasuredFile]:
        properties = answers[asked[file.path]]
        if isinstance(properties, Unmeasured):
            return []
        return [
            ours
            for ours in raw.files
            if isinstance(ours.video, Video) and ours.video.same_title_as(properties)
        ]

    found = []
    for path, files in folders.items():
        alike = [(file.listed, as_long(file)) for file in files]
        if any(ours for _, ours in alike):
            folder = entry.under(path)
            assert folder is not None
            found.append(FiledMkvs(folder, alike))
    if not found:
        return NotApplicable()
    if len(found) > 1:
        paths = ", ".join(mkvs.folder.path for mkvs in found)
        return Refused.because(
            f"{paths} each hold MKVs as long as the disc's", raw.folder.path
        )
    (mkvs,) = found
    alone = [file for file, ours in mkvs.as_long if not ours]
    if alone:
        return Refused.because(
            f"{mkvs.folder.path}: MakeMKV extracted nothing from the job's image of "
            f"the length and chapters of {_names(alone)}",
            raw.folder.path,
        )
    return Found(mkvs)


def _names(files: Iterable[File]) -> str:
    return ", ".join(file.name for file in files)
