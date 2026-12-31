"""Which of two transcodes of one disc title is the better, rule by rule
(`stages.choose.transcodes`). The planner's `test_choose` holds what a plan
does with it."""

from typing import Any

import cases
import pytest
from hypothesis import given
from hypothesis import strategies as st

from reelbarrow.analyse import (
    AudioTrack,
    Encoding,
    SubtitleTrack,
    Tracks,
    Unmeasured,
    Video,
)
from reelbarrow.stages.choose.transcodes import Better, _in_order, better


def audio(*tracks: str) -> list[AudioTrack]:
    """`eng6*`: English, six channels, the default."""
    return [
        AudioTrack(
            codec="opus",
            language=None if t[:3] == "und" else t[:3],
            channels=int(t[3]),
            default=t.endswith("*"),
        )
        for t in tracks
    ]


def encoding(*tracks: str, subtitles: tuple[str, ...] = ("eng",), **given) -> Video:
    """A video of these tracks, alike in everything else but as `given`."""
    fields: dict[str, Any] = {
        "matroska": True,
        "width": 720,
        "height": 362,
        "frame_rate": "24000/1001",
        "bits": 10,
        "application": "HandBrake 1.11.2 2026070600",
        "encoded": "2026-12-17T05:43:23Z",
    }
    return Video(
        duration=7939.965,
        chapters=[],
        subtitles=[
            SubtitleTrack(codec="dvd_subtitle", language=s, default=False, forced=False)
            for s in subtitles
        ],
        encoding=Encoding(audio=audio(*tracks), **fields | given),
    )


def hashed(video: Video, digit: str) -> Video:
    return video.model_copy(update={"packets": cases.packets(digit)})


OLDER: dict[str, Any] = {"encoded": "2026-10-12T07:05:56Z"}


def tracks(source: Video) -> Tracks:
    """The disc title's, as those of a video that has them all."""
    assert source.encoding is not None
    assert source.subtitles is not None
    return Tracks(audio=source.encoding.audio, subtitles=source.subtitles)


def weigh(filed: Video, job: Video, source: Video) -> tuple[Better, str]:
    """The verdict, both ways round: which file is the library's changes who
    wins, never which."""

    one, other = hashed(filed, "a"), hashed(job, "b")
    title = tracks(source)
    verdict, turned = better(one, other, title), better(other, one, title)
    swapped = {Better.FILED: Better.JOB, Better.JOB: Better.FILED}
    assert turned.better is swapped.get(verdict.better, verdict.better)
    return verdict.better, verdict.why


def test_the_same_streams_are_the_same_copy_whatever_else():
    filed = hashed(encoding("eng6*", **OLDER), "a")
    job = hashed(encoding("eng6*"), "a")
    assert better(filed, job, tracks(encoding("eng6*"))).better is Better.SAME


def test_a_container_that_carries_the_identity_wins_before_its_tracks():
    filed = encoding("eng2*", matroska=False)
    found, why = weigh(filed, encoding("eng2*", **OLDER), encoding("eng6*"))
    assert (found, "rule 3" in why) == (Better.JOB, True)


# The Shack's (jobs 127 and 52): the older preset folds the Spanish 5.1 to
# stereo, and puts a downmix of the English ahead of it.
SHACK = ("eng6*", "spa6", "eng2", "eng2")


def test_more_channels_of_a_track_the_source_has_wins():
    job = encoding("eng2*", "eng6", "spa2", "eng2", "eng2", **OLDER)
    found, why = weigh(encoding(*SHACK), job, encoding(*SHACK))
    assert found is Better.FILED
    assert why == (
        "audio 2 (spa 5.1): 5.1 in the library's, stereo in the job's (rule 4)"
    )


def test_a_downmix_isnt_taken_for_a_commentary_the_other_lacks():
    """A stereo track ahead of the 5.1 is its downmix, so a copy with it and
    no commentary keeps less than one with the commentary: taken for it, a
    copy holding the only commentary could be deleted."""
    source = encoding("eng6*", "eng2")
    downmix, commentary = encoding("eng2", "eng6*"), encoding("eng6*", "eng2", **OLDER)
    found, why = weigh(downmix, commentary, source)
    assert found is Better.JOB
    assert why.startswith("audio 2 (eng stereo): not kept in the library's")


def test_a_subtitle_track_kept_wins():
    filed = encoding("eng6*", subtitles=("eng", "spa"), **OLDER)
    source = encoding("eng6*", subtitles=("eng", "spa"))
    found, why = weigh(filed, encoding("eng6*"), source)
    assert found is Better.FILED
    assert "spa dvd_subtitle subtitles: 1 kept in the library's, not kept" in why


def test_a_second_copy_of_a_subtitle_track_keeps_nothing_more():
    twice = encoding("eng6*", subtitles=("eng", "eng"), **OLDER)
    found, why = weigh(encoding("eng6*"), twice, encoding("eng6*"))
    assert (found, "rule 8" in why) == (Better.FILED, True)


def test_each_keeping_something_the_other_lacks_is_undecided():
    source = encoding("eng6*", "spa6")
    found, why = weigh(encoding("eng6*", "spa2"), encoding("eng2*", "spa6"), source)
    assert found is Better.UNDECIDED
    assert "rule 4" in why


@pytest.mark.parametrize("track", ["fre2", "eng8"])
def test_a_track_the_disc_title_doesnt_have_is_undecided(track):
    """Another language, or more channels than any of the title's: not made
    from it as far as can be told."""
    found, _ = weigh(
        encoding("eng6*"), encoding("eng6*", track), encoding("eng6*", "eng2")
    )
    assert found is Better.UNDECIDED


def test_a_subtitle_the_disc_title_doesnt_have_is_undecided():
    other = encoding("eng6*", subtitles=("fre",))
    assert weigh(encoding("eng6*"), other, encoding("eng6*"))[0] is Better.UNDECIDED


def test_the_source_s_default_at_its_full_channels_wins():
    # True Crime's (jobs 135 and 69), the newer by date losing here.
    filed = encoding("eng6*", **OLDER)
    found, why = weigh(filed, encoding("eng2*", "eng6"), encoding("eng6*"))
    assert found is Better.FILED
    assert why == (
        "the job's default audio is eng stereo, the library's the disc title's own "
        "eng 5.1 (rule 5)"
    )


def test_a_stereo_track_doubled_is_decided_by_the_date():
    # Every stereo extra of the three jobs: its one track written twice.
    job = encoding("eng2*", "eng2", **OLDER)
    found, why = weigh(encoding("eng2*"), job, encoding("eng2*"))
    assert (found, "rule 8" in why) == (Better.FILED, True)


def test_more_bits_a_sample_wins():
    filed = encoding("eng6*", **OLDER)
    found, why = weigh(filed, encoding("eng6*", bits=8), encoding("eng6*"))
    assert (found, "rule 6" in why) == (Better.FILED, True)


@pytest.mark.parametrize(
    "other", [{"width": 480}, {"height": 360}, {"frame_rate": "30000/1001"}]
)
def test_pictures_of_another_size_or_rate_are_left_to_the_next_rules(other):
    """Bits a sample aren't compared between them, and nor does their
    differing send the two to review: HandBrake's version and the date
    decide, as between any two."""
    filed, source = encoding("eng6*"), encoding("eng6*")
    found, why = weigh(filed, encoding("eng6*", bits=12, **OLDER, **other), source)
    assert found is Better.FILED
    assert why.startswith("alike in tracks and HandBrake; encoded")


def test_the_newer_handbrake_wins_by_its_number():
    filed = encoding("eng6*", application="HandBrake 1.11.2 2026070600", **OLDER)
    job = encoding("eng6*", application="HandBrake 1.9.10 2027010100")
    found, why = weigh(filed, job, encoding("eng6*"))
    assert found is Better.FILED
    assert why == "HandBrake 1.11.2 in the library's, 1.9.10 in the job's (rule 7)"


@pytest.mark.parametrize("application", [None, "mkvmerge v104.0"])
def test_another_writer_than_handbrake_is_undecided(application):
    other = encoding("eng6*", application=application, **OLDER)
    assert weigh(encoding("eng6*"), other, encoding("eng6*"))[0] is Better.UNDECIDED


@pytest.mark.parametrize("encoded", [None, "2026-12-17T05:43:23Z"])
def test_no_date_or_the_same_one_is_undecided(encoded):
    other = encoding("eng6*", encoded=encoded)
    assert weigh(encoding("eng6*"), other, encoding("eng6*"))[0] is Better.UNDECIDED


@pytest.mark.parametrize("unread", ["encoding", "subtitles"])
def test_one_not_read_is_undecided(unread):
    """A case from before they were measured says so, and picks neither."""
    video = encoding("eng6*")
    other = video.model_copy(update={unread: None})
    found, why = weigh(video, other, video)
    assert (found, why.startswith("not read")) == (Better.UNDECIDED, True)


def test_two_not_hashed_arent_the_same_copy():
    video = encoding("eng6*")
    assert better(video, video, tracks(video)).better is Better.UNDECIDED


def test_a_disc_title_whose_tracks_arent_read_is_undecided():
    filed, job = hashed(encoding("eng6*"), "a"), hashed(encoding("eng2*"), "b")
    verdict = better(filed, job, Unmeasured(error="no such playlist"))
    assert verdict.better is Better.UNDECIDED
    assert verdict.why == "not read, the disc title's: no such playlist"


def captioned(video: Video) -> Video:
    """With the text track HandBrake writes from the picture's captions."""
    assert video.subtitles is not None
    text = SubtitleTrack(codec="ass", language="eng", default=False, forced=False)
    return video.model_copy(update={"subtitles": [*video.subtitles, text]})


def test_closed_captions_are_the_pictures_and_no_list_of_its_tracks_has_them():
    """The Polar Express's extras (jobs 25 and 134): both transcodes have
    them, and the playlist lists none."""
    filed, job = captioned(encoding("eng2*", **OLDER)), captioned(encoding("eng2*"))
    found, why = weigh(filed, job, encoding("eng2*"))
    assert (found, "rule 8" in why) == (Better.JOB, True)
    # And one that keeps them has more than one that doesn't.
    found, why = weigh(filed, encoding("eng2*"), encoding("eng2*"))
    assert found is Better.FILED
    assert "closed captions: 1 kept in the library's, not kept" in why


CHANNELS = st.lists(st.sampled_from([1, 2, 6, 8]), max_size=5)


@given(ours=CHANNELS, theirs=CHANNELS)
def test_tracks_are_placed_as_trying_every_placing_would(ours, theirs):
    """Against every way to place them, tried: in order, none given more
    channels than its source has, and of those the most of the source's
    tracks, then the most channels of each."""
    from itertools import combinations_with_replacement

    def score(places):
        kept: dict[int, int] = {}
        for channels, place in zip(ours, places, strict=True):
            kept[place] = max(kept.get(place, 0), channels)
        return len(kept), sum(kept.values())

    ways = [
        places
        for places in combinations_with_replacement(range(len(theirs)), len(ours))
        if all(theirs[p] >= c for p, c in zip(places, ours, strict=True))
    ]
    found = _in_order(ours, theirs)
    if not ways:
        assert found is None
    else:
        assert found in ways
        assert score(found) == max(score(places) for places in ways)
