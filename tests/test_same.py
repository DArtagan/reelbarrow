"""Whether two files or folders are the same (`stages.choose.same`), and the
outcomes a rule of choose's ends in (`stages.choose.outcome`).

A copy is deleted for being the same as one kept, so what is held here is that
nothing but two equal measurements says so.
"""

from datetime import UTC, datetime

import cases
import pytest

from reelbarrow.analyse import File, Hash, Unmeasured
from reelbarrow.model import Check, Rule
from reelbarrow.needs import Answers, FileHash, FolderHash, VideoPackets
from reelbarrow.stages.choose.outcome import Refused, Unanswered, refused
from reelbarrow.stages.choose.same import Different, Same, Unknown, compare, sides

WHEN = datetime(2026, 12, 31, tzinfo=UTC)


def file(path: str) -> File:
    return File(path=path, mtime=WHEN, size=1)


FILM, FILED = file("import/film.mkv"), file("movies/film.mkv")
IMAGE, FILED_IMAGE = file("import/disc.iso"), file("movies/disc.iso")
VIDEOS = sides(FILM, FILED)
IMAGES = sides(IMAGE, FILED_IMAGE)
FOLDERS = (
    FolderHash("import/BDMV", "contents"),
    FolderHash("movies/BDMV", "contents"),
)


def digest(digit: str) -> Hash:
    return Hash(sha256=digit * 64)


def test_two_videos_are_compared_by_their_packets_and_else_by_bytes():
    """Filing edits a video's tags, so its bytes never match the job's."""
    assert sides(FILM, FILED) == (VideoPackets.of(FILM), VideoPackets.of(FILED))
    assert sides(IMAGE, FILED_IMAGE) == (FileHash.of(IMAGE), FileHash.of(FILED_IMAGE))
    assert sides(FILM, FILED_IMAGE) == (FileHash.of(FILM), FileHash.of(FILED_IMAGE))


@pytest.mark.parametrize(
    ("pair", "one", "another"),
    [
        (VIDEOS, cases.packets("a"), cases.packets("b")),
        (IMAGES, digest("a"), digest("b")),
        (FOLDERS, digest("a"), digest("b")),
    ],
    ids=["videos", "files", "folders"],
)
def test_two_are_the_same_only_where_both_are_measured_and_equal(pair, one, another):
    ours, theirs = pair
    unread = Unmeasured(error="the share went away")

    def compared(left, right):
        return compare([pair], Answers([ours.made(left), theirs.made(right)]))

    assert compared(one, one) == [Same()]
    assert compared(one, another) == [Different()]
    assert compared(unread, one) == [Unknown(ours.at, "the share went away")]
    assert compared(one, unread) == [Unknown(theirs.at, "the share went away")]
    # Two that failed alike are equal, and say nothing of the files.
    assert compared(unread, unread) == [Unknown(ours.at, "the share went away")]


def test_each_pair_is_compared_in_its_order():
    answers = Answers(
        [
            IMAGES[0].made(digest("a")),
            IMAGES[1].made(digest("b")),
            *(side.made(digest("a")) for side in FOLDERS),
        ]
    )
    assert compare([IMAGES, FOLDERS], answers) == [Different(), Same()]


def test_every_measurement_not_answered_is_asked_at_once():
    answers = Answers([IMAGES[0].made(digest("a"))])
    asked = compare([IMAGES, FOLDERS], answers)
    assert asked == Unanswered(frozenset({IMAGES[1], *FOLDERS}))


def test_a_refusal_says_why():
    """One with no failed check would leave the plan automatic, or for review
    with nothing to say of it."""
    assert refused("why", "import/film.mkv").checks == [
        Check(rule=Rule.CHOOSE, path="import/film.mkv", passed=False, detail="why")
    ]
    with pytest.raises(ValueError, match="not every check a failed one"):
        Refused([])
    with pytest.raises(ValueError, match="not every check a failed one"):
        Refused([Check(rule=Rule.CHOOSE, path=None, passed=True, detail="held")])


def test_an_outcome_unanswered_names_its_needs():
    with pytest.raises(ValueError, match="no need named"):
        Unanswered(frozenset())
