"""Choose: a job whose every copy the library already holds, the same or
better, deletes its own and files nothing (`stages.choose`).

The fixture `dvd-image-film-rerip-identical` is a re-rip of a disc already
filed, *Von Ryan's Express*: every transcode's streams are the library's
copy's at the place it would be filed at, and its image is the library's
byte for byte. Planned, it deletes the job's files and changes nothing in
the library. Each test varies one answer, and the plan goes back to review
on `library`, as before choose: the library's copies are never deleted,
nor the job's unless every one is the same.

The fixture `dvd-film-rerip-bettered` is an older rip of a disc filed since,
*The Shack*: transcodes by an older preset and MKVs, where the library holds
the disc's image and a better transcode of each. Planned, it deletes the
job's files. Each test there breaks one thing the deletion rests on, and the
plan goes back to review, a `choose` check saying why.
"""

from typing import Any

import cases
import pytest

from reelbarrow.analyse import (
    DvdDisc,
    DvdTitle,
    Encoding,
    File,
    Folder,
    Hash,
    Probed,
    Read,
    StreamHash,
    Streams,
    Unmeasured,
    UnreadDisc,
)
from reelbarrow.answerers import Recording
from reelbarrow.gather import Gatherer
from reelbarrow.manifest import Disc
from reelbarrow.model import Answer, DeleteFile, DeleteFolder, Gate, Plan, Rule
from reelbarrow.needs import (
    DiscStructure,
    Evidence,
    FileHash,
    LibraryEntries,
    Measurement,
    StreamHashes,
    VideoProbe,
)

VON_RYAN = "dvd-image-film-rerip-identical"
FILM = "movies/Von Ryan's Express (1965) {tmdb-21876}"
FEATURE = f"{FILM}/Von Ryan's Express (1965).mkv"
IMAGE = (
    f"{FILM}/raw/VONRYANSEXPRESS_1 {{thediscdb-A5C0272B986BA9D513FFDF4D22AC75A5}}"
    "/VONRYANSEXPRESS_1.iso"
)


def planned(
    replaced: dict[str, Streams | Hash] | None = None,
    *,
    without: str | None = None,
) -> Plan:
    """The re-rip's plan from its own recorded answers, the measurement of
    each path named in `replaced` given otherwise, and the library's file
    at `without` gone from its answer."""
    replaced = replaced or {}
    case = cases.load(VON_RYAN)
    answers = []
    for answer in case.evidence.answers:
        need = answer.need
        if isinstance(need, StreamHashes | FileHash) and need.path in replaced:
            answers.append(need.made(replaced[need.path]))
        elif isinstance(need, LibraryEntries) and without is not None:
            folders = [
                f.model_copy(
                    update={"files": [x for x in f.files if x.path != without]}
                )
                for f in answer.value.folders
            ]
            answers.append(need.answered(folders))
    varied = cases.with_(case, answers=answers)
    made, _ = Gatherer(Recording(varied).answerer()).settle(
        Evidence(varied.manifest, varied.analysis)
    )
    return made


def _streams(digit: str) -> Streams:
    return Streams(streams=[StreamHash(kind="video", sha256=digit * 64)])


def test_a_rerip_whose_every_copy_is_filed_deletes_its_own_and_files_nothing():
    plan = planned()
    assert plan.gate is Gate.AUTOMATIC
    assert {op.op for op in plan.operations} == {"delete_file", "delete_folder"}
    # Nothing of the library's is touched.
    assert not [op for op in plan.operations if op.path.startswith("movies/")]
    deleted = [op.path for op in plan.operations if isinstance(op, DeleteFile)]
    # The seven transcodes, the image, and the seven MKVs MakeMKV extracted.
    assert len(deleted) == 15
    same = [c for c in plan.checks if c.rule is Rule.CHOOSE]
    assert len(same) == 8
    assert all(c.passed for c in same)
    (library,) = [c for c in plan.checks if c.rule is Rule.LIBRARY]
    assert library.passed
    assert Rule.IGNORE_MARKERS not in {c.rule for c in plan.checks}


def test_each_folder_is_deleted_after_every_file_in_it():
    """`rmdir` refuses a folder that holds anything, so a folder deleted
    before its files would stop the plan part way."""
    plan = planned()
    for index, op in enumerate(plan.operations):
        if isinstance(op, DeleteFolder):
            later = plan.operations[index + 1 :]
            assert not [o for o in later if o.path.startswith(f"{op.path}/")], op.path


def test_a_transcode_whose_streams_differ_keeps_the_plan_in_review():
    """Its video alone could be the same, as a preset changing only the
    audio would leave it: every stream is compared, so it isn't the same
    copy."""
    case = cases.load(VON_RYAN)
    (ours,) = [
        a.need
        for a in case.evidence.answers
        if isinstance(a.need, StreamHashes) and a.need.path.endswith("/title_2.mkv")
    ]
    plan = planned({ours.path: _streams("0")})
    assert plan.gate is Gate.REVIEW
    assert Rule.CHOOSE not in {c.rule for c in plan.checks}
    assert not any(
        isinstance(op, DeleteFile) and op.path == ours.path for op in plan.operations
    )


def test_an_image_whose_bytes_differ_keeps_the_plan_in_review():
    case = cases.load(VON_RYAN)
    (ours,) = [
        a.need
        for a in case.evidence.answers
        if isinstance(a.need, FileHash) and not a.need.path.startswith("movies/")
    ]
    plan = planned({ours.path: Hash(sha256="0" * 64)})
    assert plan.gate is Gate.REVIEW


@pytest.mark.parametrize("missing", [FEATURE, IMAGE])
def test_a_place_the_library_doesnt_fill_keeps_the_plan_in_review(missing):
    plan = planned(without=missing)
    assert plan.gate is Gate.REVIEW
    assert [c.rule for c in plan.checks if not c.passed] == [Rule.LIBRARY]


SHACK = "dvd-film-rerip-bettered"
SHACK_FILM = "movies/The Shack (2017) {tmdb-345938}"
SHACK_FEATURE = f"{SHACK_FILM}/The Shack (2017).mkv"
COMPLETED = "import/automatic-ripping-machine/completed/movies/The-Shack (2017)"
RAW = "import/automatic-ripping-machine/raw/The-Shack"


def answer_to(kind: type[Measurement], path: str) -> Any:
    """The recorded answer to a kind of measurement of what is at `path`, or
    begins with it."""
    recorded = cases.load(SHACK).evidence.answers
    (need,) = [
        n
        for n in recorded.needs
        if isinstance(n, Measurement) and type(n) is kind and n.at.startswith(path)
    ]
    return recorded.answer(need)


def bettered(*answers: Answer, crc64: str | None = "0d78cf8a3efbe30f") -> Plan:
    """The older rip's plan from its recorded answers, `answers` in place of
    those to the same needs, and its disc's CRC64 as given."""
    case = cases.load(SHACK)
    disc = Disc.model_validate(
        case.manifest.disc.model_dump(exclude_unset=True) | {"crc64": crc64}
    )
    manifest = case.manifest.model_copy(update={"disc": disc})
    varied = cases.with_(case, manifest=manifest, answers=answers)
    made, _ = Gatherer(Recording(varied).answerer()).settle(
        Evidence(varied.manifest, varied.analysis)
    )
    return made


def remade(answer: Answer, **changed) -> Answer:
    """A measurement's answer, fields of what it measured changed."""
    need = answer.need
    assert isinstance(need, Measurement)
    return need.made(answer.value.model_copy(update=changed))


def refused(plan: Plan) -> str:
    """Why choose left the plan for review: it deletes nothing, and one
    `choose` check says why."""
    assert plan.gate is Gate.REVIEW
    assert not [op for op in plan.operations if isinstance(op, DeleteFile)]
    assert Rule.LIBRARY in {c.rule for c in plan.checks if not c.passed}
    (why,) = [c.detail for c in plan.checks if c.rule is Rule.CHOOSE]
    return why


def test_a_rerip_bettered_by_the_library_deletes_its_own_and_files_nothing():
    plan = bettered()
    assert plan.gate is Gate.AUTOMATIC
    assert {op.op for op in plan.operations} == {"delete_file", "delete_folder"}
    case = cases.load(SHACK)
    # Every path of the job's, and no other.
    assert {op.path for op in plan.operations} == set(case.analysis.listing)
    assert all(op.path.startswith((COMPLETED, RAW)) for op in plan.operations)
    for index, op in enumerate(plan.operations):
        if isinstance(op, DeleteFolder):
            later = plan.operations[index + 1 :]
            assert not [o for o in later if o.path.startswith(f"{op.path}/")], op.path


def disc(**changed) -> Answer:
    """The library's image's disc, fields of it changed."""
    structure = answer_to(DiscStructure, SHACK_FILM)
    found = structure.value.disc
    assert isinstance(found, DvdDisc)
    return structure.need.made(Read(disc=found.model_copy(update=changed)))


def titles() -> list[DvdTitle]:
    return answer_to(DiscStructure, SHACK_FILM).value.disc.titles


def test_an_image_of_another_disc_holds_nothing_of_the_jobs():
    """However alike their titles: a widescreen and a full-screen pressing of
    one edit have the same."""
    assert "no whole image of this disc" in refused(bettered(disc(crc64="0" * 16)))


def test_a_job_with_no_crc64_is_told_from_no_disc():
    plan = bettered(crc64=None)
    assert plan.gate is Gate.REVIEW
    assert not [op for op in plan.operations if isinstance(op, DeleteFile)]


def test_an_image_cut_short_holds_nothing_for_sure():
    assert "ends 1 bytes short" in refused(bettered(disc(bytes_missing=1)))


@pytest.mark.parametrize(
    ("unread", "why"),
    [
        ({"directory_unread": "no UDF"}, "no UDF"),
        # A case from before it was measured.
        ({}, "its directory not measured"),
    ],
)
def test_an_image_whose_directory_isnt_read_is_no_image(unread, why):
    given = disc(crc64=None, bytes_missing=None, **unread)
    assert f"not read: {why}" in refused(bettered(given))


def test_an_image_whose_disc_isnt_read_is_no_image():
    need = answer_to(DiscStructure, SHACK_FILM).need
    unread = need.made(Read(disc=UnreadDisc(error="neither UDF nor ISO 9660")))
    assert "not read: neither UDF nor ISO 9660" in refused(bettered(unread))


def test_an_mkv_the_image_has_no_title_for_stays():
    without = [t for t in titles() if t.disc_title != 21]
    why = refused(bettered(disc(titles=without)))
    assert "D1_t04.mkv fits none of the image's titles" in why


def test_an_mkv_two_different_titles_could_be_stays():
    """The Shack's image lists its film three times, in three title sets of
    one place, so any of them holds it. Were they in three places, or in
    places not known, which one the MKV is of couldn't be told."""
    film = [t for t in titles() if t.cells[0].vts in (15, 16, 17)]
    assert len({t.start for t in film}) == 1
    for start in (lambda vts: vts * 1_000_000, lambda _: None):
        apart = [
            t.model_copy(update={"start": start(t.cells[0].vts)}) if t.cells else t
            for t in titles()
        ]
        why = refused(bettered(disc(titles=apart)))
        assert "E1_t00.mkv fits 3 places of the image that differ" in why


def test_an_images_titles_unread_hold_nothing():
    given = disc(titles=None, titles_unread="lsdvd failed")
    assert "titles not read: lsdvd failed" in refused(bettered(given))


def test_a_transcode_the_library_lacks_stays():
    probe = answer_to(VideoProbe, SHACK_FEATURE)
    plan = bettered(remade(probe, duration=probe.value.duration - 1))
    assert refused(plan) == "the library has no transcode of its length and chapters"


def test_a_library_video_that_could_be_two_of_the_jobs_is_neithers():
    """Two titles of one length: the library's one transcode is of one of
    them, and the other's would be lost."""
    extra = answer_to(VideoProbe, f"{SHACK_FILM}/Other/_THE_SHACK__disc_title_8.")
    other = answer_to(VideoProbe, f"{SHACK_FILM}/Other/_THE_SHACK__disc_title_7.")
    assert isinstance(other.value, Probed)
    plan = bettered(remade(extra, duration=other.value.duration))
    assert plan.gate is Gate.REVIEW
    assert not [op for op in plan.operations if isinstance(op, DeleteFile)]
    why = " ".join(c.detail for c in plan.checks if c.rule is Rule.CHOOSE)
    assert "each match its length and chapters" in why


def encoded_otherwise(**changed) -> Answer:
    """The probe of one of the job's extras, how it is encoded changed."""
    ours = answer_to(VideoProbe, f"{COMPLETED}/extras/title_1.mkv")
    encoding = ours.value.encoding
    assert isinstance(encoding, Encoding)
    return remade(ours, encoding=encoding.model_copy(update=changed))


def test_a_transcode_better_than_the_librarys_stays_and_so_does_every_other():
    plan = bettered(encoded_otherwise(encoded="2027-01-01T00:00:00Z"))
    why = refused(plan)
    assert "disc_title_7.mkv is the lesser" in why
    assert "rule 8" in why


def test_a_transcode_not_told_from_the_librarys_stays():
    plan = bettered(encoded_otherwise(application=None))
    assert "not told from it" in refused(plan)


def test_a_library_transcode_not_measured_betters_nothing():
    theirs = answer_to(StreamHashes, SHACK_FEATURE)
    unread = theirs.need.made(Unmeasured(error="ffmpeg failed"))
    assert "not measured: ffmpeg failed" in refused(bettered(unread))


def test_a_library_transcode_whose_encoding_isnt_read_betters_nothing():
    theirs = answer_to(VideoProbe, SHACK_FEATURE)
    unread = remade(theirs, encoding=None, encoding_unread="no channels")
    assert "the library's: no channels" in refused(bettered(unread))


def test_a_film_held_in_a_folder_of_another_name_is_a_later_tiers():
    """A 2024 entry's: the fold renames it (situation 9)."""
    entries = next(
        a
        for a in cases.load(SHACK).evidence.answers
        if isinstance(a.need, LibraryEntries)
    )
    (folder,) = entries.value.folders
    old = "movies/The Shack (2017)"

    def moved(path: str) -> str:
        return path.replace(SHACK_FILM, old, 1)

    renamed = Folder(
        path=old,
        mtime=folder.mtime,
        folders=[f.model_copy(update={"path": moved(f.path)}) for f in folder.folders],
        files=[
            File(path=moved(f.path), mtime=f.mtime, size=f.size) for f in folder.files
        ],
    )
    assert "isn't the one a filing would make" in refused(
        bettered(entries.need.answered([renamed]))
    )


def test_nothing_of_the_library_is_measured_where_it_doesnt_hold_the_film():
    evidence = cases.settled(cases.load(SHACK))
    measured = [n for n in evidence.answers.needs if isinstance(n, Measurement)]
    assert measured
    assert not [n for n in measured if n.at.startswith("movies/")]
