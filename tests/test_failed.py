"""A failed job's raw copy, deleted where the library holds its disc whole
(`stages.choose.failed`).

The fixture `bluray-failed-rip-incomplete` is *Everything Everywhere All at
Once*'s first rip, which stopped before the feature's clip: 224 files of the
227 its second rip filed. Planned, it deletes itself. Each test takes away one
thing that rests on, and the plan goes to review, deleting nothing; or varies
it, and the plan still deletes.

`dvd-failed-rip-raw-kept`, a DVD's one MKV, is given a library that holds its
disc, as an image or as MKVs.
"""

import json
from datetime import UTC, datetime, timedelta

import cases
import pytest

from reelbarrow.analyse import (
    BlurayDisc,
    DvdDisc,
    File,
    Folder,
    Hash,
    Packets,
    RawDisc,
    Read,
    Subfolder,
    Unmeasured,
    UnreadDisc,
)
from reelbarrow.answerers import Recording
from reelbarrow.case import Case
from reelbarrow.gather import Gatherer
from reelbarrow.manifest import Manifest, State
from reelbarrow.model import Answer, DeleteFile, DeleteFolder, Gate, Plan, Rule
from reelbarrow.needs import (
    CarriedOut,
    DiscStructure,
    Evidence,
    FolderHash,
    LibraryEntries,
    VideoPackets,
    VideoProperties,
)

EVERYTHING = "bluray-failed-rip-incomplete"
FILM = "movies/Everything Everywhere All at Once (2022) {tmdb-545611}"
DISC = (
    f"{FILM}/raw/EVERYTHINGEVERYWHEREALLATONCE "
    "{thediscdb-F51302026CCFDB00F00714F9B8B9A627}"
)
RAW = "import/automatic-ripping-machine/raw/Everything-Everywhere-All-at-Once"


def planned(case: Case) -> Plan:
    made, _ = Gatherer(Recording(case).answerer()).settle(
        Evidence(case.manifest, case.analysis)
    )
    return made


def library(case: Case) -> Folder:
    (folder,) = next(
        a.value.folders
        for a in case.evidence.answers
        if isinstance(a.need, LibraryEntries)
    )
    return folder


def holding(case: Case, folder: Folder) -> Answer:
    """The library's entry, `folder` all of it."""
    need = next(n for n in case.evidence.answers.needs if isinstance(n, LibraryEntries))
    return need.answered([folder])


def structure(folder: Folder | None, disc: RawDisc | None) -> Answer:
    assert folder is not None
    return DiscStructure(folder.path, folder.contents).made(Read(disc=disc))


def filed_disc(case: Case) -> BlurayDisc:
    """The filed backup's structure, as the case recorded it."""
    answers = case.evidence.answers
    need = next(
        n for n in answers.needs if isinstance(n, DiscStructure) and n.path == DISC
    )
    disc = answers[need].disc
    assert isinstance(disc, BlurayDisc)
    return disc


def everything(**changed) -> Plan:
    """The fixture's plan, the filed backup's structure changed."""
    case = cases.load(EVERYTHING)
    disc = filed_disc(case).model_copy(update=changed)
    answer = structure(library(case).folder(DISC), disc)
    return planned(cases.with_(case, answers=[answer]))


def raw_changed(update) -> Plan:
    """The fixture's plan, `update` applied to each of the raw copy's files."""
    case = cases.load(EVERYTHING)
    (raw,) = case.analysis.raw
    again = raw.model_copy(update={"files": [update(f) for f in raw.files]})
    analysis = case.analysis.model_copy(update={"raw": [again]})
    recorded = next(
        case.evidence.answers[n]
        for n in case.evidence.answers.needs
        if isinstance(n, DiscStructure) and n.path == RAW
    )
    # The case folder is asked where every file is since the job finished.
    never_filed = CarriedOut.of(case.unit).answered([])
    return planned(
        cases.with_(
            case,
            analysis=analysis,
            answers=[structure(again, recorded.disc), never_filed],
        )
    )


def refused(plan: Plan) -> str:
    """Why it is for review, deleting nothing."""
    assert plan.gate is Gate.REVIEW
    assert plan.operations == []
    (why,) = [c.detail for c in plan.checks if c.rule is Rule.CHOOSE]
    return why


def deletes_itself(plan: Plan, case: Case) -> None:
    """Every path of the job's deleted, a folder only once it is empty, and
    nothing else."""
    assert plan.gate is Gate.AUTOMATIC, [c for c in plan.checks if not c.passed]
    left = set(case.analysis.listing)
    for op in plan.operations:
        assert isinstance(op, DeleteFile | DeleteFolder)
        assert not [p for p in left if p.startswith(f"{op.path}/")], op.path
        left.remove(op.path)
    assert left == set()


# --- A Blu-ray's backup --------------------------------------------------------


def test_an_incomplete_backup_of_a_disc_filed_whole_deletes_itself():
    case = cases.load(EVERYTHING)
    plan = planned(case)
    deletes_itself(plan, case)
    assert "incomplete, 1 of its 25 clips" in next(
        c.detail for c in plan.checks if c.rule is Rule.RAW_COPY
    )


@pytest.mark.parametrize("sizes", ["passed", "failed"])
@pytest.mark.parametrize("hashes", ["passed", "failed", "not_run"])
def test_however_the_failed_jobs_copy_was_checked(sizes, hashes):
    """The library holds the disc, so a failed job's incomplete copy of it goes,
    and neither is read."""
    case = cases.load(EVERYTHING)
    manifest = with_checks(case, sizes, hashes)
    deletes_itself(planned(cases.with_(case, manifest=manifest)), case)


def with_checks(case: Case, sizes: str, hashes: str) -> Manifest:
    document = json.loads(
        case.manifest.model_dump_json(exclude_unset=True, by_alias=True)
    )
    document["raw"]["check"] = {"sizes": sizes, "hashes": hashes}
    if "failed" in (sizes, hashes):
        document["raw"]["problems"] = ["a file misread"]
    return Manifest.model_validate(document)


def whole(*answers: Answer, hashes: str = "passed") -> Case:
    """The fixture as though its rip had copied every clip, and its hashes were
    as given."""
    case = cases.load(EVERYTHING)
    (raw,) = case.analysis.raw
    disc = filed_disc(case)
    assert disc.clips_short == []
    return cases.with_(
        case,
        manifest=with_checks(case, "passed", hashes),
        answers=[structure(raw, disc), *answers],
    )


def hashed(**theirs: Hash | Unmeasured) -> list[Answer]:
    """Each of the disc's folders in both backups, hashed: the same, but the
    library's as given."""
    case = cases.load(EVERYTHING)
    (raw,) = case.analysis.raw
    filed = library(case).folder(DISC)
    assert filed is not None
    same = Hash(sha256="a" * 64)
    answers = []
    for top in ("BDMV", "CERTIFICATE"):
        for folder, value in ((raw, same), (filed, theirs.get(top, same))):
            under = folder.folder(f"{folder.path}/{top}")
            assert under is not None
            answers.append(FolderHash.of(under).made(value))
    return answers


def test_a_whole_copy_that_was_checked_goes_only_where_the_librarys_is_the_same():
    case = whole(*hashed())
    plan = planned(case)
    deletes_itself(plan, case)
    (why,) = [c.detail for c in plan.checks if c.rule is Rule.CHOOSE]
    assert "the same byte for byte" in why


@pytest.mark.parametrize("top", ["BDMV", "CERTIFICATE"])
def test_a_checked_copy_that_differs_from_the_librarys_is_kept(top):
    """It may be the only good one: the library's was misread, or it was."""
    why = refused(planned(whole(*hashed(**{top: Hash(sha256="b" * 64)}))))
    assert "the library's may be the one misread" in why


def test_a_checked_copy_not_compared_is_kept():
    why = refused(planned(whole(*hashed(BDMV=Unmeasured(error="I/O error")))))
    assert "BDMV not compared: I/O error" in why


def test_a_whole_copy_never_checked_goes_with_neither_read():
    """*The Rescuers*' first rips: asked for a hash, the plan would raise, as
    none is recorded."""
    case = whole(hashes="not_run")
    deletes_itself(planned(case), case)


@pytest.mark.parametrize(
    ("changed", "why"),
    [
        ({"clips_short": ["02798"]}, "is this disc, 1 of its 25 clips absent or short"),
        ({"clips": None, "clips_short": None}, "its clips not measured"),
        ({"content_hash": "0" * 32}, "is another disc"),
    ],
    ids=["incomplete", "not measured", "another disc"],
)
def test_a_filed_backup_not_told_to_be_the_disc_whole_keeps_the_jobs(changed, why):
    """An incomplete copy in the library is a person's to decide: a filing
    never puts one there."""
    said = refused(everything(**changed))
    assert why in said
    assert said.startswith("no whole copy of this disc in the library")


def test_a_filed_backup_not_read_keeps_the_jobs():
    case = cases.load(EVERYTHING)
    answer = structure(library(case).folder(DISC), UnreadDisc(error="no .clpi"))
    assert "isn't read: no .clpi" in refused(
        planned(cases.with_(case, answers=[answer]))
    )


def test_a_file_the_library_lacks_keeps_the_jobs():
    def renamed(file: File) -> File:
        if not file.path.endswith("BDMV/index.bdmv") or "BACKUP" in file.path:
            return file
        return file.model_copy(update={"path": f"{RAW}/BDMV/notes.txt"})

    why = refused(raw_changed(renamed))
    assert "doesn't account for BDMV/notes.txt" in why


def longer(name: str):
    def update(file: File) -> File:
        if file.path != f"{RAW}/{name}":
            return file
        return file.model_copy(update={"size": file.size + 1})

    return update


def test_a_file_longer_than_the_librarys_keeps_the_jobs():
    why = refused(raw_changed(longer("BDMV/index.bdmv")))
    assert "doesn't account for BDMV/index.bdmv" in why


def test_makemkvs_record_of_the_rip_is_no_part_of_the_disc():
    """*The Rescuers*' four rips are the same in every file but this one, which
    is 270 bytes in one and 282 in another."""
    plan = raw_changed(longer("MAKEMKV/discattd.dat"))
    assert plan.gate is Gate.AUTOMATIC


def test_files_written_since_the_job_finished_arent_deleted():
    """A later rip still running in a folder of the same name has less of the
    disc than the library, just as a failed one does."""
    finished = cases.load(EVERYTHING).manifest.finish_time
    assert finished is not None

    def after(margin: timedelta):
        return raw_changed(
            lambda file: file.model_copy(update={"mtime": finished + margin})
        )

    assert "a later job's" in refused(after(timedelta(minutes=2)))
    # Its own last write, just past the finish ARM recorded.
    assert after(timedelta(seconds=1)).gate is Gate.AUTOMATIC


def test_a_film_the_library_doesnt_hold_says_nothing_of_the_job():
    case = cases.load(EVERYTHING)
    need = next(n for n in case.evidence.answers.needs if isinstance(n, LibraryEntries))
    plan = planned(cases.with_(case, answers=[need.answered([])]))
    assert plan.gate is Gate.REVIEW
    assert plan.operations == []
    assert Rule.CHOOSE not in {c.rule for c in plan.checks}


def test_a_job_that_succeeded_with_no_transcode_is_a_persons_to_look_into():
    case = cases.load(EVERYTHING)
    manifest = case.manifest.model_copy(update={"state": State.SUCCEEDED})
    plan = planned(cases.with_(case, manifest=manifest))
    assert plan.gate is Gate.REVIEW
    assert plan.operations == []


# --- A DVD's MKV ---------------------------------------------------------------

FIELD = "dvd-failed-rip-raw-kept"
DREAMS = "movies/Field of Dreams (1989) {tmdb-2323}"
CRC64 = "478da2dd54fab4f4"
WHEN = datetime(2026, 12, 31, tzinfo=UTC)


def film(*files: File) -> Folder:
    """*Field of Dreams*' folder, a raw copy of one disc in it."""
    disc = f"{DREAMS}/raw/FIELD"
    return Folder(
        path=DREAMS,
        mtime=WHEN,
        folders=[
            Subfolder(path=f"{DREAMS}/raw", mtime=WHEN),
            Subfolder(path=disc, mtime=WHEN),
        ],
        files=[f.model_copy(update={"path": f"{disc}/{f.path}"}) for f in files],
    )


def field_of_dreams(folder: Folder, *answers: Answer) -> Plan:
    case = cases.load(FIELD)
    return planned(
        cases.with_(
            case,
            answers=[
                holding(case, folder),
                structure(folder.folder(f"{DREAMS}/raw/FIELD"), None),
                *answers,
            ],
        )
    )


def image(**changed) -> Plan:
    folder = film(File(path="Field.iso", mtime=WHEN, size=8 << 30))
    disc = DvdDisc(content_hash="8" * 32, crc64=CRC64, bytes_missing=0)
    disc = disc.model_copy(update=changed)
    return field_of_dreams(
        folder, structure(folder.folder(f"{DREAMS}/raw/FIELD"), disc)
    )


def test_a_failed_jobs_mkv_goes_where_the_disc_is_filed_as_an_image():
    deletes_itself(image(), cases.load(FIELD))


@pytest.mark.parametrize(
    ("changed", "why"),
    [
        ({"crc64": "0" * 16}, "is another disc"),
        ({"crc64": None}, "is another disc"),
        ({"bytes_missing": 1}, "ends 1 bytes short"),
        (
            {"bytes_missing": None, "directory_unread": "no UDF"},
            "its directory not read: no UDF",
        ),
    ],
    ids=["another", "no crc64", "short", "unread"],
)
def test_an_image_not_told_to_be_the_disc_whole_keeps_the_mkv(changed, why):
    assert why in refused(image(**changed))


def mkvs(packets: Packets | Unmeasured, duration: float = 0) -> Plan:
    """The library's one MKV of the film, as long as the job's but for
    `duration`, and its packets; the job's are `cases.packets("a")`."""
    case = cases.load(FIELD)
    (ours,) = [f for raw in case.analysis.raw for f in raw.files]
    folder = film(File(path="A1_t00.mkv", mtime=WHEN, size=ours.size + 1))
    (theirs,) = folder.files
    measured = case.evidence.answers[VideoProperties.of(ours)]
    assert not isinstance(measured, Unmeasured)
    alike = measured.model_copy(update={"duration": measured.duration + duration})
    return field_of_dreams(
        folder,
        VideoProperties.of(theirs).made(alike),
        VideoPackets.of(ours).made(cases.packets("a")),
        VideoPackets.of(theirs).made(packets),
    )


def test_a_failed_jobs_mkv_goes_where_the_same_one_is_filed():
    deletes_itself(mkvs(cases.packets("a")), cases.load(FIELD))


def test_a_filed_mkv_that_differs_keeps_the_jobs():
    assert "aren't the same as A1_t00.mkv" in refused(mkvs(cases.packets("b")))


def test_a_filed_mkv_not_measured_keeps_the_jobs():
    why = refused(mkvs(Unmeasured(error="the share went away")))
    assert "not compared: the share went away" in why


def test_a_filed_mkv_of_another_length_is_no_copy_of_it():
    plan = mkvs(cases.packets("a"), duration=1)
    assert plan.gate is Gate.REVIEW
    assert Rule.CHOOSE not in {c.rule for c in plan.checks}


# --- A DVD's image -------------------------------------------------------------


@pytest.mark.parametrize("extra", [0, 1], ids=["no longer", "longer"])
def test_a_failed_jobs_image_goes_where_the_disc_is_filed_as_one(extra):
    """*Von Ryan's Express*'s re-rip, as though it failed before it transcoded
    anything: its image, and the MKVs extracted from it."""
    case = cases.load("dvd-image-film-rerip-identical")
    film = library(case)
    completed = case.analysis.completed
    assert completed is not None
    (raw,) = case.analysis.raw
    recorded = next(
        case.evidence.answers[n]
        for n in case.evidence.answers.needs
        if isinstance(n, DiscStructure) and n.path == raw.path
    )
    assert isinstance(recorded.disc, DvdDisc)
    whole = recorded.disc.model_copy(update={"bytes_missing": 0})
    raw = raw.model_copy(
        update={
            "files": [
                f.model_copy(update={"size": f.size + extra})
                if f.path.endswith(".iso")
                else f
                for f in raw.files
            ]
        }
    )
    filed = next(f for f in film.files if f.path.endswith(".iso"))
    failed = cases.with_(
        case,
        manifest=case.manifest.model_copy(update={"state": State.FAILED}),
        analysis=case.analysis.model_copy(
            update={
                "completed": completed.model_copy(update={"files": []}),
                "raw": [raw],
            }
        ),
        answers=[
            structure(film.folder(filed.path.rsplit("/", 1)[0]), whole),
            structure(raw, whole),
        ],
    )
    plan = planned(failed)
    if extra:
        assert "doesn't account for" in refused(plan)
    else:
        deletes_itself(plan, failed)


# --- A failed job that transcoded something -------------------------------------


def test_a_failed_job_whose_every_copy_the_library_betters_deletes_itself():
    """Weighed as any job's are: that it failed is no reason to keep what the
    library has better."""
    case = cases.load("dvd-film-rerip-bettered")
    manifest = case.manifest.model_copy(update={"state": State.FAILED})
    deletes_itself(planned(cases.with_(case, manifest=manifest)), case)


def test_a_failed_job_the_better_replaces_nothing():
    case = cases.load("bluray-film-rerip-better")
    manifest = case.manifest.model_copy(update={"state": State.FAILED})
    plan = planned(cases.with_(case, manifest=manifest))
    assert plan.gate is Gate.REVIEW
    assert [c.rule for c in plan.checks if not c.passed] == [Rule.STATE]
