"""Choose, library-reconciliation's first tier: a job whose every copy the
library already holds, file for file the same, deletes its own and files
nothing (`stages.choose`).

The fixture `dvd-image-film-rerip-identical` is a re-rip of a disc already
filed, *Von Ryan's Express*: every transcode's streams are the library's
copy's at the place it would be filed at, and its image is the library's
byte for byte. Planned, it deletes the job's files and changes nothing in
the library. Each test varies one answer, and the plan goes back to review
on `library`, as before choose: the library's copies are never deleted,
nor the job's unless every one is the same.
"""

import cases
import pytest

from reelbarrow.analyse import FileBytes, StreamHash, Streams
from reelbarrow.answerers import Recording
from reelbarrow.gather import Gatherer
from reelbarrow.model import DeleteFile, DeleteFolder, Gate, Plan, Rule
from reelbarrow.needs import Evidence, FileHash, LibraryEntries, StreamHashes

VON_RYAN = "dvd-image-film-rerip-identical"
FILM = "movies/Von Ryan's Express (1965) {tmdb-21876}"
FEATURE = f"{FILM}/Von Ryan's Express (1965).mkv"
IMAGE = (
    f"{FILM}/raw/VONRYANSEXPRESS_1 {{thediscdb-A5C0272B986BA9D513FFDF4D22AC75A5}}"
    "/VONRYANSEXPRESS_1.iso"
)


def planned(
    replaced: dict[str, Streams | FileBytes] | None = None,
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
    identical = [c for c in plan.checks if c.rule is Rule.IDENTICAL]
    assert len(identical) == 8
    assert all(c.passed for c in identical)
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
    assert Rule.IDENTICAL not in {c.rule for c in plan.checks}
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
    plan = planned({ours.path: FileBytes(sha256="0" * 64)})
    assert plan.gate is Gate.REVIEW


@pytest.mark.parametrize("missing", [FEATURE, IMAGE])
def test_a_place_the_library_doesnt_fill_keeps_the_plan_in_review(missing):
    plan = planned(without=missing)
    assert plan.gate is Gate.REVIEW
    assert [c.rule for c in plan.checks if not c.passed] == [Rule.LIBRARY]
