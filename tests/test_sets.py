"""A disc ripped again whole, its set of copies weighed against the library's
(`stages.choose.sets`).

The fixture `bluray-film-rerip-better` is a second rip of a filed Blu-ray,
*The Polar Express*: the two backups are the same byte for byte, the four
transcodes filed are each the lesser of the job's, and the job has six more.
Planned, it replaces the four, adds the six, and leaves the filed backup where
it is. Each test breaks one thing that rests on, and the plan goes to review
with nothing deleted; or varies it, and other copies stay.

No DVD was filed as an image and then ripped again better, so
`dvd-image-film-rerip-identical` stands in, its transcodes made to differ.

The fixture `dvd-image-film-rerip-over-mkvs` is a second rip of a DVD filed as
MKVs, *The Great Race*, to an image. The image holds both MKVs filed, and the
job's transcodes are the better, so planned, it replaces all of it.
"""

import json
from collections.abc import Collection
from typing import Any

import cases
import pytest

from reelbarrow.analyse import (
    AudioTrack,
    BlurayDisc,
    Encoding,
    File,
    Folder,
    Hash,
    Packets,
    PlayItem,
    Properties,
    Read,
    Unmeasured,
    UnreadDisc,
)
from reelbarrow.answerers import Recording
from reelbarrow.case import Case
from reelbarrow.gather import Gatherer
from reelbarrow.manifest import Manifest
from reelbarrow.model import (
    Answer,
    DeleteFile,
    DeleteFolder,
    Edit,
    Gate,
    MakeFolder,
    Plan,
    Rename,
    Rule,
    Sidecar,
    Write,
)
from reelbarrow.needs import (
    DiscStructure,
    Evidence,
    FileHash,
    FolderHash,
    LibraryEntries,
    Measurement,
    PlaylistTracks,
    VideoPackets,
    VideoProperties,
)

EXPRESS = "bluray-film-rerip-better"
FILM = "movies/The Polar Express (2004) {tmdb-5255}"
FEATURE = f"{FILM}/The Polar Express (2004).mkv"
DISC = f"{FILM}/raw/LOGICAL_VOLUME_ID {{thediscdb-99A2FE4CD098CF02A7368BB007F882B1}}"
JOB = "import/automatic-ripping-machine"
COMPLETED = f"{JOB}/completed/movies/The Polar Express (2004)_179766602756"
RAW = f"{JOB}/raw/The Polar Express"


def extra(number: int) -> str:
    return f"{FILM}/Other/LOGICAL_VOLUME_ID_playlist_{number:05d}.mkv"


REPLACED = {FEATURE, extra(19), extra(26), extra(27)}


def planned(case: Case, *answers: Answer, **checks: str) -> Plan:
    """`case`'s plan from its recorded answers, `answers` in place of those to
    the same needs, and its raw copy's checks as given."""
    manifest = case.manifest
    if checks:
        document = json.loads(
            manifest.model_dump_json(exclude_unset=True, by_alias=True)
        )
        document["raw"]["check"] |= checks
        manifest = Manifest.model_validate(document)
    varied = cases.with_(case, manifest=manifest, answers=answers)
    made, _ = Gatherer(Recording(varied).answerer()).settle(
        Evidence(varied.manifest, varied.analysis)
    )
    return made


def express(*answers: Answer, **checks: str) -> Plan:
    return planned(cases.load(EXPRESS), *answers, **checks)


def answer_to(kind: type[Measurement], path: str, name: str = EXPRESS) -> Any:
    recorded = cases.load(name).evidence.answers
    (need,) = [
        n
        for n in recorded.needs
        if isinstance(n, Measurement) and type(n) is kind and n.at == path
    ]
    return recorded.answer(need)


def remade(answer: Answer, **changed) -> Answer:
    need = answer.need
    assert isinstance(need, Measurement)
    return need.made(answer.value.model_copy(update=changed))


def encoded(path: str, **changed) -> Answer:
    """A video's properties, how it is encoded changed."""
    found = answer_to(VideoProperties, path)
    encoding = found.value.encoding
    assert isinstance(encoding, Encoding)
    return remade(found, encoding=encoding.model_copy(update=changed))


def library(
    *more: str, name: str = EXPRESS, without: Collection[str] = frozenset()
) -> Answer:
    """The library's entry, with files at `more` and none at any of `without`."""
    entries = next(
        a
        for a in cases.load(name).evidence.answers
        if isinstance(a.need, LibraryEntries)
    )
    (folder,) = entries.value.folders
    files = [f for f in folder.files if f.path not in without]
    files += [File(path=path, mtime=folder.mtime, size=1) for path in more]
    return entries.need.answered([folder.model_copy(update={"files": files})])


def refused(plan: Plan) -> str:
    """Why the plan is for review: nothing of the library's is deleted or
    written again, and one `choose` check says why."""
    assert plan.gate is Gate.REVIEW
    assert not deletions(plan, "movies/")
    assert not [op for op in plan.operations if isinstance(op, Write) and op.replaces]
    assert Rule.LIBRARY in {c.rule for c in plan.checks if not c.passed}
    (why,) = [c.detail for c in plan.checks if c.rule is Rule.CHOOSE]
    return why


def deletions(plan: Plan, under: str) -> set[str]:
    return {
        op.path
        for op in plan.operations
        if isinstance(op, DeleteFile | DeleteFolder) and op.path.startswith(under)
    }


def in_order(plan: Plan, name: str = EXPRESS) -> None:
    """Every operation finds the share as it needs it: nothing is moved onto
    a file, nor a folder deleted while it holds one."""
    case = cases.load(name)
    files = {f for f, (size, _) in case.analysis.listing.items() if size is not None}
    for answer in case.evidence.answers:
        if isinstance(answer.need, LibraryEntries):
            files |= {f.path for folder in answer.value.folders for f in folder.files}
    for op in plan.operations:
        match op:
            case Edit():
                assert op.path in files
            case DeleteFile():
                files.remove(op.path)
            case DeleteFolder():
                assert not [f for f in files if f.startswith(f"{op.path}/")], op.path
            case Write():
                assert (op.path in files) == op.replaces, op.path
                files.add(op.path)
            case Rename():
                assert not [
                    f for f in files if f == op.target or f.startswith(f"{op.target}/")
                ], op.target
                moving = {
                    f for f in files if f == op.source or f.startswith(f"{op.source}/")
                }
                # A disc's CERTIFICATE/ can be empty.
                assert moving or op.source.endswith("/CERTIFICATE"), op.source
                files -= moving
                files |= {op.target + f.removeprefix(op.source) for f in moving}


# --- The Polar Express ---------------------------------------------------------


def test_the_better_set_replaces_the_filed_one_and_the_same_backup_stays():
    plan = express()
    assert plan.gate is Gate.AUTOMATIC
    in_order(plan)
    # Of the library's, its four transcodes alone; the backup isn't touched.
    assert deletions(plan, "movies/") == REPLACED
    moved = {op.target for op in plan.operations if isinstance(op, Rename)}
    assert moved == REPLACED | {extra(n) for n in (3, 11, 12, 20, 21, 22)}
    # Every path of the job's raw copy goes.
    listing = cases.load(EXPRESS).analysis.listing
    assert deletions(plan, RAW) == {p for p in listing if p.startswith(RAW)}


def test_each_file_replaced_goes_just_before_its_replacement_moves_in():
    """So a filing stopped between the two has the new one in `import/`."""
    operations = express().operations
    for at, op in enumerate(operations):
        if isinstance(op, DeleteFile) and op.path in REPLACED:
            following = operations[at + 1]
            assert isinstance(following, Rename)
            assert following.target == op.path


def test_no_folder_there_is_made_and_each_sidecar_there_is_written_again():
    operations = express().operations
    assert not [op for op in operations if isinstance(op, MakeFolder)]
    writes = [op for op in operations if isinstance(op, Write)]
    assert all(op.replaces for op in writes)
    assert {op.path.rsplit("/", 1)[-1] for op in writes} == {
        "movie.nfo",
        "poster.jpg",
        "fanart.jpg",
        "clearlogo.png",
        "clearart.png",
        "landscape.jpg",
        "disc.png",
        "disc.json",
    }


def test_a_sidecar_the_library_lacks_is_written_as_new():
    plan = express(library(without={f"{FILM}/clearart.png"}))
    assert plan.gate is Gate.AUTOMATIC
    (art,) = [
        op
        for op in plan.operations
        if isinstance(op, Write) and op.path.endswith("clearart.png")
    ]
    assert not art.replaces


@pytest.mark.parametrize(
    "lacking",
    [{FEATURE}, {extra(19)}, {FEATURE, extra(26)}, REPLACED],
    ids=["feature", "extra", "both", "every-transcode"],
)
def test_whatever_the_library_lacks_of_the_disc_is_added(lacking):
    """The two are compared as they stand, whatever left the library with less:
    a disc filed before its extras were ripped, a filing stopped part way
    (`test_replacing` carries one out), or a person's deletion. What it has is
    weighed as ever, and what it lacks competes with nothing."""
    plan = express(library(without=lacking))
    assert plan.gate is Gate.AUTOMATIC
    assert deletions(plan, "movies/") == REPLACED - lacking
    moved = {op.target for op in plan.operations if isinstance(op, Rename)}
    assert moved == REPLACED | {extra(n) for n in (3, 11, 12, 20, 21, 22)}


def test_an_extra_the_job_has_no_copy_of_keeps_the_plan_in_review():
    filed = answer_to(VideoProperties, extra(19))
    plan = express(remade(filed, duration=100.0, video_duration=100.0))
    assert "no copy of: LOGICAL_VOLUME_ID_playlist_00019.mkv" in refused(plan)


def test_a_library_video_not_measured_keeps_the_plan_in_review():
    filed = answer_to(VideoProperties, extra(19))
    unread = filed.need.made(Unmeasured(error="ffprobe failed"))
    assert "no copy of: LOGICAL_VOLUME_ID_playlist_00019.mkv" in refused(
        express(unread)
    )


@pytest.mark.parametrize(
    "path",
    [
        f"{FILM}/The Polar Express (2004).en.srt",
        f"{FILM}/raw/ANOTHER_DISC {{dvd-0123456789abcdef}}/B1_t00.mkv",
        f"{DISC}/notes.txt",
        f"{FILM}/Other/poster.jpg",
    ],
)
def test_a_file_no_filing_writes_keeps_the_plan_in_review(path):
    assert path.rsplit("/", 1)[-1] in refused(express(library(path)))


def test_each_set_having_the_better_of_something_is_a_persons_to_decide():
    why = refused(express(encoded(extra(19), encoded="2027-01-01T00:00:00Z")))
    assert why.startswith(
        "the library's is the better of LOGICAL_VOLUME_ID_playlist_00019.mkv"
    )


def test_two_transcodes_not_told_apart_keep_the_plan_in_review():
    plan = express(encoded(extra(19), application=None))
    assert "is not told from it" in refused(plan)


def test_a_playlist_whose_tracks_arent_read_decides_nothing():
    recorded = cases.load(EXPRESS).evidence.answers
    (need,) = [
        n
        for n in recorded.needs
        if isinstance(n, PlaylistTracks) and n.playlist == "00000.mpls"
    ]
    why = refused(express(need.made(Unmeasured(error="mkvmerge failed"))))
    assert "the disc title's: mkvmerge failed" in why


def test_a_length_another_title_of_the_disc_has_says_not_which_it_is():
    """The Polar Express has two such pairs, 00017 and 00018 at 83.15 s among
    them: a filed copy of the one isn't replaced by a copy of the other."""
    structure = answer_to(DiscStructure, RAW)
    disc = structure.value.disc
    assert isinstance(disc, BlurayDisc)
    (nineteen,) = [p for p in disc.playlists if p.name == "00019.mpls"]
    alike = nineteen.model_copy(
        update={
            "name": "00050.mpls",
            "items": [PlayItem(clip="00050", start=0, end=1, whole=False)],
        }
    )
    again = disc.model_copy(update={"playlists": [*disc.playlists, alike]})
    why = refused(express(structure.need.made(Read(disc=again))))
    assert "could be of 00050.mpls too" in why


# --- Its backup ----------------------------------------------------------------


def filed_backup(digit: str = "0") -> list[Answer]:
    """The filed backup misread: a clip's bytes not the disc's, its length
    right, so its structure reads as before."""
    stream = answer_to(FolderHash, f"{DISC}/BDMV")
    (folder,) = library().value.folders
    disc = folder.folder(DISC)
    assert isinstance(disc, Folder)
    structure = answer_to(DiscStructure, RAW).value
    return [
        stream.need.made(Hash(sha256=digit * 64)),
        DiscStructure(disc.path, disc.contents).made(structure),
    ]


def test_a_filed_backup_not_the_same_is_replaced_by_one_checked():
    plan = express(*filed_backup())
    assert plan.gate is Gate.AUTOMATIC
    in_order(plan)
    (folder,) = library().value.folders
    disc = folder.folder(DISC)
    # Its every file but disc.json, which is written again, and every folder but
    # its own.
    assert deletions(plan, DISC) == set(disc.listing) - {DISC, f"{DISC}/disc.json"}
    moved = {op.target for op in plan.operations if isinstance(op, Rename)}
    assert {f"{DISC}/{top}" for top in ("BDMV", "CERTIFICATE", "MAKEMKV")} <= moved


def test_a_filed_backup_short_of_a_file_is_replaced_by_one_checked():
    """Its listing says it isn't the same, so neither is read."""
    short = library(without={f"{DISC}/BDMV/STREAM/00012.m2ts"})
    (folder,) = short.value.folders
    disc = folder.folder(DISC)
    structure = answer_to(DiscStructure, RAW).value
    plan = express(short, DiscStructure(disc.path, disc.contents).made(structure))
    assert plan.gate is Gate.AUTOMATIC
    assert f"{DISC}/BDMV" in {
        op.target for op in plan.operations if isinstance(op, Rename)
    }


def test_a_filed_backup_not_the_same_as_one_unchecked_is_a_persons_to_decide():
    why = refused(express(*filed_backup(), hashes="not_run"))
    assert "weren't checked against the disc's hashes" in why


def test_the_same_backup_unchecked_still_stays():
    """Neither is better for being checked: they are the same."""
    plan = express(hashes="not_run")
    assert plan.gate is Gate.AUTOMATIC
    assert not deletions(plan, DISC)


def test_a_filed_backup_not_told_to_be_of_the_disc_isnt_replaced():
    hashed, structure = filed_backup()
    need = structure.need
    assert isinstance(need, DiscStructure)
    unread = need.made(Read(disc=UnreadDisc(error="no .clpi")))
    assert "nor is it told to be of this disc" in refused(express(hashed, unread))


def test_a_backup_that_couldnt_be_read_whole_decides_nothing():
    stream = answer_to(FolderHash, f"{DISC}/BDMV")
    failed = stream.need.made(Unmeasured(error="I/O error"))
    assert "not compared: I/O error" in refused(express(failed))


def test_the_backups_are_read_only_once_the_transcodes_leave_a_winner():
    """They are tens of gigabytes: a plan already for review doesn't read
    them."""
    case = cases.load(EXPRESS)
    answer = encoded(extra(19), application=None)
    without = [n for n in case.evidence.answers.needs if isinstance(n, FolderHash)]
    # Of each backup's BDMV/ and MAKEMKV/; its CERTIFICATE/ is empty.
    assert len(without) == 4
    varied = cases.with_(case, answers=[answer], without=without)
    # Asked, one not recorded would raise.
    made, _ = Gatherer(Recording(varied).answerer()).settle(
        Evidence(varied.manifest, varied.analysis)
    )
    assert made.gate is Gate.REVIEW


# --- A DVD's image --------------------------------------------------------------

VON_RYAN = "dvd-image-film-rerip-identical"
RYAN = "movies/Von Ryan's Express (1965) {tmdb-21876}"


def von_ryan(
    *more: Answer, filed: str = "2026-12-20T00:00:00Z", image: Hash | None = None
) -> Plan:
    """*Von Ryan's Express* ripped again, its every transcode encoded again:
    the library's at `filed`, the job's on 12-23."""
    case = cases.load(VON_RYAN)
    recorded = case.evidence.answers
    packets = {
        n.path: recorded[n] for n in recorded.needs if isinstance(n, VideoPackets)
    }
    properties = {
        n.path: recorded[n] for n in recorded.needs if isinstance(n, VideoProperties)
    }

    every = [t for p in properties.values() for t in p.subtitles or []]

    def given(found: Properties, when: str) -> Properties:
        encoding = Encoding(
            matroska=True,
            width=720,
            height=300,
            frame_rate="24000/1001",
            bits=10,
            audio=[AudioTrack(codec="ac3", language="eng", channels=2, default=True)],
            application="HandBrake 1.11.2 2026070600",
            encoded=when,
        )
        # The MKVs' weren't listed when the case was recorded: any of the
        # transcodes'.
        subtitles = every if found.subtitles is None else found.subtitles
        return found.model_copy(update={"encoding": encoding, "subtitles": subtitles})

    answers: list[Answer] = []
    for need in recorded.needs:
        if isinstance(need, VideoProperties):
            answers.append(need.made(given(recorded[need], "2026-12-23T00:00:00Z")))
        if isinstance(need, VideoPackets) and need.path.startswith("movies/"):
            # The library's: of the job's the same streams were found in, and
            # its video then encoded otherwise.
            found = recorded[need]
            assert isinstance(found, Packets)
            (source,) = [
                path
                for path, theirs in packets.items()
                if path != need.path and found.same_as(theirs)
            ]
            key = (need.path, need.size, need.mtime)
            answers.append(VideoProperties(*key).made(given(properties[source], filed)))
            streams = [
                s.model_copy(update={"sha256": "0" * 64}) if s.kind == "video" else s
                for s in found.streams
            ]
            answers.append(need.made(Packets(streams=streams)))
        if (
            isinstance(need, FileHash)
            and need.path.startswith("movies/")
            and image is not None
        ):
            answers.append(need.made(image))
    return planned(case, *answers, *more)


def test_a_better_set_of_a_dvd_leaves_the_same_image_where_it_is():
    plan = von_ryan()
    assert plan.gate is Gate.AUTOMATIC
    gone = deletions(plan, "movies/")
    assert len(gone) == 7
    assert not [p for p in gone if "/raw/" in p]
    (record,) = [
        op
        for op in plan.operations
        if isinstance(op, Write) and op.sidecar is Sidecar.DISC_JSON
    ]
    assert record.replaces
    assert record.content is not None
    # The name it is kept under, the filed one's.
    assert record.content["raw"]["image"]["path"] == "VONRYANSEXPRESS_1.iso"


def test_two_images_of_a_disc_that_differ_are_a_persons_to_decide():
    """However the job's was checked: a DVD has no hashes to check by."""
    why = refused(von_ryan(image=Hash(sha256="0" * 64)))
    assert "one of the two was misread" in why


def test_a_disc_whose_image_is_gone_is_a_persons_to_decide():
    """The disc's folder is there without its image: a filing makes every
    folder before it moves the image in, so one stopped between leaves this for
    another rip of the disc to find; or a person deleted the image. The first's
    may still be in `import/`, which a plan doesn't look in."""
    image = (
        f"{RYAN}/raw/VONRYANSEXPRESS_1 {{thediscdb-A5C0272B986BA9D513FFDF4D22AC75A5}}"
        "/VONRYANSEXPRESS_1.iso"
    )
    why = refused(von_ryan(library(name=VON_RYAN, without={image})))
    assert "holds 0 images, not one" in why


def test_a_dvd_whose_filed_set_is_the_better_deletes_its_own():
    plan = von_ryan(filed="2027-01-01T00:00:00Z")
    assert plan.gate is Gate.AUTOMATIC
    assert {type(op) for op in plan.operations} == {DeleteFile, DeleteFolder}
    assert not deletions(plan, RYAN)
    assert {op.path for op in plan.operations} == set(
        cases.load(VON_RYAN).analysis.listing
    )


# --- A DVD's image over the MKVs filed of it ------------------------------------

OVER_MKVS = "dvd-image-film-rerip-over-mkvs"
RACE = "movies/The Great Race (1965) {tmdb-11575}"
MKVS = f"{RACE}/raw/THE_GREAT_RACE {{dvd-a494aa5091babe0b}}"
RACE_MKV = f"{MKVS}/THE GREAT RACE-A1_t00.mkv"
IMAGE_FOLDER = (
    f"{RACE}/raw/THE_GREAT_RACE {{thediscdb-7489592648B1C953CEDB3ABA672378BC}}"
)
RACE_RAW = f"{JOB}/raw/The-Great-Race"


def great_race(*answers: Answer) -> Plan:
    return planned(cases.load(OVER_MKVS), *answers)


def race_answer(kind: type[Measurement], path: str) -> Any:
    return answer_to(kind, path, OVER_MKVS)


def race_encoded(path: str, when: str) -> Answer:
    """A video alike in every rule but when it was encoded."""
    found = race_answer(VideoProperties, path)
    encoding = found.value.encoding
    return remade(found, encoding=encoding.model_copy(update={"encoded": when}))


def another_video(path: str) -> Answer:
    """A video's packets, those of its picture another's."""
    found = race_answer(VideoPackets, path)
    streams = [
        s.model_copy(update={"sha256": "0" * 64}) if s.kind == "video" else s
        for s in found.value.streams
    ]
    return found.need.made(Packets(streams=streams))


def test_an_image_replaces_the_filed_mkvs_it_holds():
    plan = great_race()
    assert plan.gate is Gate.AUTOMATIC
    in_order(plan, OVER_MKVS)
    assert deletions(plan, "movies/") == {
        f"{RACE}/The Great Race (1965).mkv",
        f"{RACE}/Other/THE_GREAT_RACE_B2_t01.mkv",
        MKVS,
        RACE_MKV,
        f"{MKVS}/THE GREAT RACE-B2_t01.mkv",
        f"{MKVS}/disc.json",
    }


def test_the_mkvs_go_only_once_the_image_and_its_record_are_there():
    """So a filing stopped at any point leaves a raw copy of the disc."""
    operations = great_race().operations
    first = min(
        i
        for i, op in enumerate(operations)
        if isinstance(op, DeleteFile) and op.path.startswith(f"{MKVS}/")
    )
    before = operations[:first]
    assert f"{IMAGE_FOLDER}/The-Great-Race.iso" in {
        op.target for op in before if isinstance(op, Rename)
    }
    assert f"{IMAGE_FOLDER}/disc.json" in {
        op.path for op in before if isinstance(op, Write)
    }


def test_an_mkv_whose_streams_differ_keeps_the_plan_in_review():
    """As long as the disc's, chapter for chapter, and another pressing's."""
    why = refused(great_race(another_video(RACE_MKV)))
    assert "THE GREAT RACE-A1_t00.mkv isn't the same" in why


def test_an_mkv_not_measured_keeps_the_plan_in_review():
    need = race_answer(VideoPackets, RACE_MKV).need
    why = refused(great_race(need.made(Unmeasured(error="the share went away"))))
    assert "not compared: the share went away" in why


def test_an_mkv_the_job_extracted_none_like_keeps_the_plan_in_review():
    found = race_answer(VideoProperties, RACE_MKV)
    why = refused(great_race(remade(found, duration=found.value.duration + 1)))
    assert "extracted nothing" in why
    assert "THE GREAT RACE-A1_t00.mkv" in why


def test_mkvs_none_of_the_jobs_length_are_another_discs():
    """Both raws are kept, a later tier's, so choose says nothing."""
    longer = [
        remade(found, duration=found.value.duration + 1)
        for path in (RACE_MKV, f"{MKVS}/THE GREAT RACE-B2_t01.mkv")
        for found in [race_answer(VideoProperties, path)]
    ]
    plan = great_race(*longer)
    assert plan.gate is Gate.REVIEW
    assert not deletions(plan, "movies/")
    assert Rule.CHOOSE not in {c.rule for c in plan.checks}


@pytest.mark.parametrize("missing", [1, None], ids=["short", "directory unread"])
def test_an_image_not_told_to_be_whole_replaces_no_mkv(missing):
    found = race_answer(DiscStructure, RACE_RAW)
    disc = found.value.disc.model_copy(update={"bytes_missing": missing})
    why = refused(great_race(found.need.made(Read(disc=disc))))
    assert "isn't told to be whole" in why


def test_a_better_filed_transcode_keeps_the_mkvs_too():
    why = refused(
        great_race(
            race_encoded(
                f"{RACE}/Other/THE_GREAT_RACE_B2_t01.mkv", "2027-01-01T00:00:00Z"
            )
        )
    )
    assert "the library's is the better of THE_GREAT_RACE_B2_t01.mkv" in why


@pytest.mark.parametrize(
    "path",
    [f"{MKVS}/notes.txt", f"{MKVS}/The-Great-Race.iso", f"{MKVS}/more/disc.json"],
)
def test_a_file_no_filing_writes_beside_the_mkvs_keeps_the_plan_in_review(path):
    why = refused(great_race(library(path, name=OVER_MKVS)))
    assert "holds what the job has no copy of" in why


def test_the_mkvs_are_read_whole_only_once_the_transcodes_leave_a_winner():
    case = cases.load(OVER_MKVS)
    without = [
        n
        for n in case.evidence.answers.needs
        if isinstance(n, VideoPackets) and ("/raw/" in n.path)
    ]
    # Each filed MKV, and the one extracted as long as it.
    assert len(without) == 4
    better = race_encoded(
        f"{RACE}/Other/THE_GREAT_RACE_B2_t01.mkv", "2027-01-01T00:00:00Z"
    )
    varied = cases.with_(case, answers=[better], without=without)
    # Asked, one not recorded would raise.
    made, _ = Gatherer(Recording(varied).answerer()).settle(
        Evidence(varied.manifest, varied.analysis)
    )
    assert made.gate is Gate.REVIEW
