"""Which of two transcodes of one disc title is the better (*Confidence*,
which transcode is the film, in the design).

Both are of one title of one disc, so of one source: the raw title's tracks
say what each kept of it. The rules are in order, and each decides only
where the ones before it found the two alike:

1. Every stream equal: the same copy, and the one filed stays.
2. The higher-resolution source. Both are of one disc here, so this never
   decides.
3. Matroska over a container that can't carry the identity and subtitle
   flags reelbarrow writes.
4. The source's tracks kept, each at its channels. A downmix of a track
   isn't another track. Each keeping something the other lacks: undecided.
5. The default audio: the source's own default track, at its full channels.
6. More bits a sample, where their frames are of one size and rate. Where
   they aren't, this doesn't decide, and the next rule does.
7. The newer HandBrake. Anything else having written either: undecided.
8. The newer encode.

Neither size nor bitrate is ever compared, and no rule knows a preset, whose
choices are the deployment's. Undecided is an answer, and sends the plan to
review.
"""

import re
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from reelbarrow.analyse import (
    AudioTrack,
    Encoding,
    Properties,
    SubtitleTrack,
    Tracks,
    Unmeasured,
    Video,
)

# The subtitles HandBrake writes from the closed captions inside a title's
# picture, which no list of the title's tracks shows. A disc's own subtitle
# tracks are pictures.
_CAPTIONS = "ass"


class Better(Enum):
    FILED = "filed"
    JOB = "job"
    # The same copy, every stream equal.
    SAME = "same"
    UNDECIDED = "undecided"


@dataclass(frozen=True)
class Verdict:
    better: Better
    # Why, for a person, the rule that decided it named.
    why: str


@dataclass(frozen=True)
class _Compared:
    """What of a video the rules read, once all of it is known to be
    measured."""

    encoding: Encoding
    subtitles: list[SubtitleTrack]

    @classmethod
    def of(cls, video: Properties) -> "_Compared | None":
        """None: measured before these were read, or they couldn't be."""
        if video.encoding is None or video.subtitles is None:
            return None
        return cls(video.encoding, video.subtitles)


def better(filed: Video, job: Video, source: Tracks | Unmeasured) -> Verdict:
    """Which of the library's transcode and the job's is the better, both
    made from the disc title whose tracks are `source`."""
    if (
        filed.packets is not None
        and job.packets is not None
        and filed.packets.same_as(job.packets)
    ):
        return Verdict(Better.SAME, "every stream's packets the same (rule 1)")
    theirs, ours = _Compared.of(filed), _Compared.of(job)
    if theirs is None or ours is None or isinstance(source, Unmeasured):
        unread = [
            f"{whose}: {video.encoding_unread or 'not measured'}"
            for whose, video, found in (
                ("the library's", filed, theirs),
                ("the job's", job, ours),
            )
            if found is None
        ]
        if isinstance(source, Unmeasured):
            unread.append(f"the disc title's: {source.error}")
        return Verdict(Better.UNDECIDED, f"not read, {'; '.join(unread)}")
    for rule in (_container, _tracks, _default, _picture, _handbrake, _date):
        verdict = rule(theirs, ours, source)
        if verdict is not None:
            return verdict
    return Verdict(Better.UNDECIDED, "alike by every rule, and not the same")


def _winner(*, filed: bool) -> Better:
    return Better.FILED if filed else Better.JOB


def _container(filed: _Compared, job: _Compared, _source: Tracks) -> Verdict | None:
    if filed.encoding.matroska == job.encoding.matroska:
        return None
    return Verdict(
        _winner(filed=filed.encoding.matroska),
        "only one is Matroska, which carries its identity (rule 3)",
    )


def _tracks(filed: _Compared, job: _Compared, source: Tracks) -> Verdict | None:
    ours, theirs = _kept(job, source), _kept(filed, source)
    if ours is None or theirs is None:
        whose = "the job's" if ours is None else "the library's"
        return Verdict(
            Better.UNDECIDED, f"{whose} has a track its disc title doesn't (rule 4)"
        )
    more = [name for name in theirs if theirs[name] > ours[name]]
    fewer = [name for name in theirs if theirs[name] < ours[name]]
    if more and fewer:
        return Verdict(
            Better.UNDECIDED,
            f"the library's keeps more of {' and '.join(more)}, and the job's more of "
            f"{' and '.join(fewer)} (rule 4)",
        )
    if not more and not fewer:
        return None
    said = "; ".join(
        f"{name}: {_amount(theirs[name])} in the library's, "
        f"{_amount(ours[name])} in the job's"
        for name in more or fewer
    )
    return Verdict(_winner(filed=bool(more)), f"{said} (rule 4)")


# A subtitle track kept, among what is counted in channels for audio.
_WHOLE = "kept"
type _Amount = tuple[int, str]


def _amount(kept: _Amount) -> str:
    count, unit = kept
    if unit == _WHOLE:
        return "not kept" if not count else f"{count} kept"
    return _channels(count) if count else "not kept"


def _channels(count: int) -> str:
    return {1: "mono", 2: "stereo", 6: "5.1", 7: "6.1", 8: "7.1"}.get(
        count, f"{count} channels"
    )


def _kept(video: _Compared, source: Tracks) -> dict[str, _Amount] | None:
    """Each of the source's tracks by a name for it, and how much of it the
    transcode keeps: an audio track's channels, how many of the subtitle
    tracks of one language and codec, and whether the picture's closed
    captions. None: the transcode has a track that can't be one of the
    source's."""
    aligned = _aligned(video.encoding.audio, source.audio)
    if aligned is None:
        return None
    kept: dict[str, _Amount] = {}
    for at, track in enumerate(source.audio):
        mine = [
            video.encoding.audio[i].channels
            for i, found in enumerate(aligned)
            if found == at
        ]
        name = f"audio {at + 1} ({_language(track.language)} "
        name += f"{_channels(track.channels)})"
        kept[name] = (max(mine, default=0), "channels")
    ours = Counter((_language(t.language), t.codec) for t in video.subtitles)
    theirs = Counter((_language(t.language), t.codec) for t in source.subtitles)
    beside = set(ours) - set(theirs)
    if any(codec != _CAPTIONS for _, codec in beside):
        return None
    kept["closed captions"] = (int(bool(beside)), _WHOLE)
    for (language, codec), count in theirs.items():
        # Past the source's count is a second copy of one: a forced track
        # picked out of a full one, which adds nothing kept.
        kept[f"{language} {codec} subtitles"] = (
            min(count, ours[language, codec]),
            _WHOLE,
        )
    return kept


def _language(language: str | None) -> str:
    return language or "und"


def _aligned(
    tracks: Sequence[AudioTrack], source: Sequence[AudioTrack]
) -> list[int] | None:
    """The source track each audio track was made from, by its place; None
    where one can't be of any.

    A track is of its source's language and no more channels than it has.
    HandBrake writes a language's tracks in the source's order, and a downmix
    beside the track it is of, so within a language the places never go
    back. So a stereo track ahead of the 5.1 is the 5.1's downmix, and not
    the stereo commentary after it. Of what is left possible, the tracks
    are taken to keep the most of the source's."""
    out = [0] * len(tracks)
    for language in {_language(t.language) for t in tracks}:
        mine = [i for i, t in enumerate(tracks) if _language(t.language) == language]
        theirs = [i for i, t in enumerate(source) if _language(t.language) == language]
        found = _in_order(
            [tracks[i].channels for i in mine], [source[i].channels for i in theirs]
        )
        if found is None:
            return None
        for i, place in zip(mine, found, strict=True):
            out[i] = theirs[place]
    return out


def _in_order(ours: Sequence[int], theirs: Sequence[int]) -> tuple[int, ...] | None:
    """For each of `ours`, by its channels, a place in `theirs` with as many
    or more, never going back: of all such, the one covering the most
    places, and then the most channels."""
    # The best assignment so far ending at each place, and its score.
    best: dict[int, tuple[tuple[int, int], tuple[int, ...]]] = {-1: ((0, 0), ())}
    for channels in ours:
        reached: dict[int, tuple[tuple[int, int], tuple[int, ...]]] = {}
        for last, ((covered, total), places) in best.items():
            for place in range(max(last, 0), len(theirs)):
                if theirs[place] < channels:
                    continue
                score = (covered + (place != last), total + channels)
                if place == last:
                    # A second track of one source track: its most channels
                    # count once.
                    before = max(
                        c for c, p in zip(ours, places, strict=False) if p == place
                    )
                    score = (covered, total + max(0, channels - before))
                if place not in reached or score > reached[place][0]:
                    reached[place] = (score, (*places, place))
        best = reached
    if not best:
        return None
    return max(best.values())[1]


def _default(filed: _Compared, job: _Compared, source: Tracks) -> Verdict | None:
    wanted = source.default_audio
    theirs, ours = filed.encoding.default_audio, job.encoding.default_audio
    if wanted is None or theirs is None or ours is None:
        # Silent, or both short of the same tracks, as rule 4 found them.
        return None
    kept = _keeps_default(filed.encoding, source)
    if kept == _keeps_default(job.encoding, source):
        return None
    worse = ours if kept else theirs
    whose, other = (
        ("the job's", "the library's") if kept else ("the library's", "the job's")
    )
    return Verdict(
        _winner(filed=kept),
        f"{whose} default audio is {_named(worse)}, {other} the disc title's own "
        f"{_named(wanted)} (rule 5)",
    )


def _named(track: AudioTrack) -> str:
    return f"{_language(track.language)} {_channels(track.channels)}"


def _keeps_default(encoding: Encoding, source: Tracks) -> bool:
    """Whether its default audio is the source's own default track at its
    full channels."""
    track, wanted = encoding.default_audio, source.default_audio
    aligned = _aligned(encoding.audio, source.audio)
    assert track is not None
    assert wanted is not None
    assert aligned is not None
    return (
        source.audio[aligned[encoding.audio.index(track)]] is wanted
        and track.channels == wanted.channels
    )


def _picture(filed: _Compared, job: _Compared, _source: Tracks) -> Verdict | None:
    theirs, ours = filed.encoding, job.encoding
    if theirs.bits == ours.bits or not theirs.same_picture(ours):
        return None
    return Verdict(
        _winner(filed=theirs.bits > ours.bits),
        f"{theirs.bits} bits a sample in the library's, {ours.bits} in the job's "
        "(rule 6)",
    )


_HANDBRAKE = re.compile(r"^HandBrake (\d+(?:\.\d+)*)\b")


def _handbrake(filed: _Compared, job: _Compared, _source: Tracks) -> Verdict | None:
    theirs, ours = _version(filed.encoding), _version(job.encoding)
    if theirs is None or ours is None:
        return Verdict(
            Better.UNDECIDED,
            f"written by {filed.encoding.application or 'no recorded application'}, and the "
            f"job's by {job.encoding.application or 'no recorded application'} (rule 7)",
        )
    if theirs == ours:
        return None
    return Verdict(
        _winner(filed=theirs > ours),
        f"HandBrake {_dotted(theirs)} in the library's, {_dotted(ours)} in the "
        "job's (rule 7)",
    )


def _version(encoding: Encoding) -> tuple[int, ...] | None:
    found = _HANDBRAKE.match(encoding.application or "")
    return tuple(int(part) for part in found[1].split(".")) if found else None


def _dotted(version: tuple[int, ...]) -> str:
    return ".".join(str(part) for part in version)


def _date(filed: _Compared, job: _Compared, _source: Tracks) -> Verdict | None:
    theirs, ours = filed.encoding, job.encoding
    if theirs.encoded is None or ours.encoded is None:
        return Verdict(Better.UNDECIDED, "one doesn't say when it was encoded (rule 8)")
    if theirs.encoded == ours.encoded:
        return None
    alike = (
        "alike in tracks, picture, and HandBrake"
        if theirs.same_picture(ours)
        else "alike in tracks and HandBrake"
    )
    # One form, in UTC, so the later sorts after.
    return Verdict(
        _winner(filed=theirs.encoded > ours.encoded),
        f"{alike}; encoded {theirs.encoded[:10]} in "
        f"the library's, {ours.encoded[:10]} in the job's (rule 8)",
    )
