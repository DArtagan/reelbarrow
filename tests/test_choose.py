"""Choose, library-reconciliation's first tier: a job whose every copy the
library already holds, file for file the same, deletes its own and files
nothing (`stages.choose`).

The fixture `dvd-image-film-rerip-identical` is *Von Ryan's Express*
job 153, a re-rip of the disc job 145 filed: every transcode's streams
equal the library's copy at the place it would be filed at, and its image
equals the library's byte for byte (2026-12-23). Planned, it deletes the
job's files and changes nothing in the library. Each test varies one
answer, and the plan goes back to review on `library`, as before choose:
the library's copies are never deleted, nor the job's unless every one is
the same.
"""

import cases
import pytest

from reelbarrow.analyse import Folder, Md5, Sha256
from reelbarrow.model import DeleteFile, DeleteFolder, Gate, Plan, Rule
from reelbarrow.needs import FileSha256, LibraryListing, StreamsMd5

VON_RYAN = "dvd-image-film-rerip-identical"
FILM = "movies/Von Ryan's Express (1965) {tmdb-21876}"
FEATURE = f"{FILM}/Von Ryan's Express (1965).mkv"
IMAGE = (
    f"{FILM}/raw/VONRYANSEXPRESS_1 {{thediscdb-A5C0272B986BA9D513FFDF4D22AC75A5}}"
    "/VONRYANSEXPRESS_1.iso"
)


def planned(**replaced) -> Plan:
    """Job 153's plan, the answers named in `replaced` (a need's path, or
    `listing`) given otherwise."""
    case = cases.load(VON_RYAN)
    answers = []
    for answer in case.evidence.answers:
        need = answer.need
        if isinstance(need, LibraryListing) and "listing" in replaced:
            answers.append(need.answered(replaced["listing"]))
        elif isinstance(need, StreamsMd5 | FileSha256) and need.path in replaced:
            answers.append(need.made(replaced[need.path]))
    varied = cases.with_(case, answers=answers)
    return cases.plan(varied, _Recorded(varied))


class _Recorded:
    """The library as the case recorded it: choose asks its listing, which
    the test varies through the answers; lay out's paths and folders as
    recorded."""

    def __init__(self, case) -> None:
        self._answers = case.evidence.answers

    def _find(self, kind, **fields):
        for answer in self._answers:
            if isinstance(answer.need, kind) and all(
                getattr(answer.need, k) == v for k, v in fields.items()
            ):
                return answer.value
        raise KeyError(fields)

    def film_folders(self, name, tmdb_id):
        from reelbarrow.needs import LibraryFolders

        return self._find(LibraryFolders, name=name, tmdb_id=tmdb_id)

    def stat(self, path):
        from reelbarrow.needs import LibraryPath

        return self._find(LibraryPath, path=path)

    def listing(self, path):
        return self._find(LibraryListing, path=path)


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
    """Its video alone could match, as a preset changing only the audio
    would leave it: every stream is compared, so it isn't the same copy."""
    case = cases.load(VON_RYAN)
    (ours,) = [
        a.need
        for a in case.evidence.answers
        if isinstance(a.need, StreamsMd5) and a.need.path.endswith("/title_2.mkv")
    ]
    plan = planned(**{ours.path: Md5(md5="0" * 32)})
    assert plan.gate is Gate.REVIEW
    assert Rule.IDENTICAL not in {c.rule for c in plan.checks}
    assert not any(
        op.op.startswith("delete") and op.path == ours.path for op in plan.operations
    )


def test_an_image_whose_bytes_differ_keeps_the_plan_in_review():
    case = cases.load(VON_RYAN)
    (ours,) = [
        a.need
        for a in case.evidence.answers
        if isinstance(a.need, FileSha256) and not a.need.path.startswith("movies/")
    ]
    plan = planned(**{ours.path: Sha256(sha256="0" * 64)})
    assert plan.gate is Gate.REVIEW


@pytest.mark.parametrize("missing", [FEATURE, IMAGE])
def test_a_place_the_library_doesnt_fill_keeps_the_plan_in_review(missing):
    case = cases.load(VON_RYAN)
    (listing,) = [
        a.value for a in case.evidence.answers if isinstance(a.need, LibraryListing)
    ]
    assert isinstance(listing, Folder)
    fewer = listing.model_copy(
        update={"files": [f for f in listing.files if f.path != missing]}
    )
    plan = planned(listing=fewer)
    assert plan.gate is Gate.REVIEW
    assert [c.rule for c in plan.checks if not c.passed] == [Rule.LIBRARY]
