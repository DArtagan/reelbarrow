"""Every measurement a stage reads is one the planner asks before it plans.

The planner asks every measurement of a case's analysis first
(`needs.measurements`), so a case holds them all whichever stage its plan
stops at, and a rule added later finds them recorded. "Every" is
mechanical: each kind of measurement says which entries it is asked of
(`Measurement.asked_of`). These tests hold the two together: a stage that
read a measurement no kind asks would plan from something no case records.

The exceptions are what a stage asks of what it has found. A kind asked
by stages alone (`ASKED_BY_STAGES`) is asked of nothing up front: how much
audio a long title shares with the feature, which exists only once
classify has found the feature, and a file's bytes hashed whole. And
choose asks the listing's own kinds of the library's files, which are in
no job's listing, to weigh the job's copies against them.
"""

import json
from typing import get_args

import cases
import pytest

from reelbarrow.analyse import Video
from reelbarrow.case import Case
from reelbarrow.manifest import State
from reelbarrow.model import Answer, Need
from reelbarrow.needs import (
    ASKED_BY_STAGES,
    COUNTED,
    MEASUREMENTS,
    AnyNeed,
    Counted,
    LibraryEntries,
    Measurement,
    VideoPackets,
    measurements,
)
from reelbarrow.stages.measure import measure


class Watched:
    """Answers, recording every need read."""

    def __init__(self, answers) -> None:
        self._answers = answers
        self.read: set[Need] = set()

    def __contains__(self, need: Need) -> bool:
        return need in self._answers

    def __getitem__(self, need: Need):
        self.read.add(need)
        return self._answers[need]

    def missing(self, needs):
        return self._answers.missing(needs)


@pytest.mark.parametrize("name", cases.names())
def test_every_measurement_read_is_asked_up_front(name):
    case = cases.load(name)
    asked = measurements(case.analysis)
    watched = Watched(case.evidence.answers)
    measuring = measure(case.analysis, watched)  # ty: ignore[invalid-argument-type]
    assert measuring.value is not None
    read = {need for need in watched.read if isinstance(need, Measurement)}
    assert read == asked


@pytest.mark.parametrize("name", cases.names())
def test_every_case_holds_every_measurement_of_its_listing(name):
    """And no other, but the packets of the MKVs a DVD's image was extracted to,
    which choose alone asks, to compare the library's with."""
    case = cases.load(name)
    analysis = case.analysis
    listed = [f.path for f in [analysis.completed, *analysis.raw] if f is not None]
    recorded = {
        a.need
        for a in case.answers
        if isinstance(a.need, Measurement)
        and not isinstance(a.need, ASKED_BY_STAGES)
        and any(
            a.need.at == folder or a.need.at.startswith(f"{folder}/")
            for folder in listed
        )
    }
    asked = measurements(analysis)
    assert recorded >= asked
    raw = {f.path for folder in analysis.raw for f in folder.files}
    assert all(isinstance(n, VideoPackets) and n.path in raw for n in recorded - asked)


def test_every_kind_of_measurement_is_asked():
    """A kind added to the case's needs is asked of a listing too, or by
    a stage, and not both."""
    (union, _) = get_args(AnyNeed)
    kinds = {kind for kind in get_args(union) if issubclass(kind, Measurement)}
    assert kinds == set(MEASUREMENTS) | set(ASKED_BY_STAGES)
    assert not set(MEASUREMENTS) & set(ASKED_BY_STAGES)


def test_the_report_counts_every_word_a_measurement_is_counted_as():
    """`COUNTED`, the order the reports count in, is every value of
    `Counted`, so a kind counted as a new word can't go uncounted."""
    assert set(COUNTED) == set(get_args(Counted.__value__))
    assert {kind.counted_as for kind in (*MEASUREMENTS, *ASKED_BY_STAGES)} <= set(
        COUNTED
    )


@pytest.mark.parametrize("name", cases.names())
def test_a_kind_a_stage_asks_is_asked_of_no_listing(name):
    case = cases.load(name)
    for kind in ASKED_BY_STAGES:
        assert list(kind.asked_of(case.analysis)) == []


@pytest.mark.parametrize("name", cases.names())
def test_split_and_measure_are_inverses(name):
    """A case's analysis measured, taken apart into its analysis and its
    measurements, and measured again, is what it was: so a test varying
    `Case.measured` varies exactly the case's measurements."""
    from reelbarrow.needs import Answers

    case = cases.load(name)
    analysis, answers = cases.split(case.measured, 1)
    again = measure(analysis, Answers(answers)).value
    assert again == case.measured
    assert analysis == case.analysis


def _library_asked(old: Case) -> Case:
    """A failed job's old case, given that the library held nothing of its film,
    which wasn't asked then."""
    if old.manifest.state is not State.FAILED:
        return old
    asked = LibraryEntries("Field of Dreams (1989)", 2323)
    return cases.with_(old, answers=[asked.answered([])])


def test_a_case_of_schema_2_reads_through_its_upgrades(fixtures):
    """Its measurements become answers at `measure_version` 0, which no
    run reuses, but its video MD5s, which a SHA-256 can't be made from; it
    keeps the name its file has; and replayed, it names the streams'
    hashes it lacks rather than guess them."""
    from reelbarrow import replay
    from reelbarrow.answerers import Unanswerable

    for path in sorted((fixtures / "case-schema-2").glob("*.json")):
        old = Case.read(path.read_bytes())
        current = cases.load(path.stem)
        assert old.hash != current.hash
        # Named as its file was, by its evidence as it was written.
        assert old.schema_ == 5
        assert old.hash == _schema_2_name(path)
        versions = {
            answer.need.version(answer.given)
            for answer in old.evidence.answers
            if isinstance(answer.need, Measurement)
        }
        assert versions <= {0}
        assert not [a for a in old.answers if a.need.kind == "video_packets"]
        if any(f.is_video for f in old.analysis.completed.files):
            with pytest.raises(Unanswerable, match="video packets"):
                replay.replan(old)
        else:
            # A failed job's: no transcode, nothing to hash.
            assert replay.replan(_library_asked(old)) == old.plan


def test_a_case_of_schema_4_reads_through_its_upgrade(fixtures):
    """Its subtitle tracks go to the video's properties, and each one's
    events to its packets, at the version they were measured; it keeps the name its
    file has, and replays the same. What wasn't measured then stays unsaid."""
    from reelbarrow import replay
    from reelbarrow.analyse import MEASURE_VERSION

    for path in sorted((fixtures / "case-schema-4").glob("*.json")):
        document = json.loads(path.read_bytes())
        old = Case.read(path.read_bytes())
        assert old.schema_ == 5
        # Schemas 2 to 4 name a case alike.
        assert old.hash == _schema_2_name(path)
        assert replay.replan(_library_asked(old)) == old.plan
        versions = {
            a.need.version(a.given)
            for a in old.evidence.answers
            if isinstance(a.need, Measurement)
        }
        assert versions
        assert MEASURE_VERSION not in versions
        tracks = {
            a["need"]["path"]: a["given"]["measured"]["subtitles"]
            for a in document["answers"]
            if a["need"]["kind"] == "subtitle_tracks"
        }
        videos = {
            f.path: f.video
            for folder in [old.measured.completed, *old.measured.raw]
            if folder is not None
            for f in folder.files
            if f.video is not None
        }
        for at, listed in tracks.items():
            video = videos[at]
            assert isinstance(video, Video)
            assert [
                {**track.model_dump(), "events": count}
                for track, count in video.subtitle_events or []
            ] == listed
            assert video.encoding is None


def test_a_case_of_schema_1_reads_through_its_upgrades(fixtures):
    """The filing of a film from before the case folder kept filings, the
    one case of schema 1 still read: through each upgrade to today's, its
    replies and its plan's basis become answers to their needs, it keeps
    the name its file has, its outcome is kept, and it plans as it did."""
    from reelbarrow import replay
    from reelbarrow.answerers import Unanswerable
    from reelbarrow.needs import LibraryEntries, TmdbFind, TmdbMovie

    path = fixtures / "case-schema-1" / "dvd-film-raw-unrecorded-filed.json"
    old = Case.read(path.read_bytes())
    assert old.schema_ == 5
    # Its name in the library: reelbarrow-aiunsasalzap.json.
    assert old.hash == "aiunsasalzap"
    assert old.result == "filed"
    assert old.finished is not None
    kinds = {type(answer.need) for answer in old.evidence.answers}
    assert {TmdbFind, TmdbMovie, LibraryEntries} <= kinds
    # The library held none of the film when it was planned.
    (entry,) = [
        answer.value
        for answer in old.evidence.answers
        if isinstance(answer.need, LibraryEntries)
    ]
    assert not entry.held
    # It took no video MD5 then, and has no packets now.
    with pytest.raises(Unanswerable, match="video packets"):
        replay.replan(old)


def _schema_2_name(path) -> str:
    """The name schema 2 gave a case: the hash of its file's evidence as
    written."""
    import base64
    import hashlib
    import json

    from reelbarrow.manifest import Manifest

    document = json.loads(path.read_text())
    hashed = {
        "manifest_sha256": Manifest.model_validate(document["manifest"]).sha256,
        "analysis": document["analysis"],
        "answers": document["answers"],
    }
    canonical = json.dumps(
        hashed, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    )
    digest = hashlib.sha256(canonical.encode()).digest()
    return base64.b32encode(digest[:10]).decode()[:12].lower()


def test_an_upgraded_case_varied_takes_a_name_of_its_own():
    """The name an upgrade keeps is its evidence's as written: a copy with
    other evidence is another case, named by its own hash."""
    from reelbarrow.case import _hashed

    path = cases.FIXTURES / "case-schema-2" / "dvd-film-raw-unrecorded.json"
    old = Case.read(path.read_bytes())
    varied = cases.with_(old, answers=[_any_answer(old)])
    assert varied.hash == _hashed(varied.hashed)
    assert varied.hash != old.hash


def _any_answer(case: Case) -> Answer:
    from reelbarrow.needs import TmdbFind

    return TmdbFind("tt1").answered({"movie_results": []})
