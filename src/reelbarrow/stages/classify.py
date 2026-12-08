"""Classify: what each copy is to the work.

So far the feature alone: the one copy within 3% of TMDB's runtime, which
must be Matroska to carry its identity, and whose forced subtitle tracks are
judged full or forced-only. Any other copy is a title not yet classified,
which sends the plan to review: a copy no rule claims is never an extra by
default (*The planner's structure*, in the design).
"""

from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow.model import Rule, Step, SubtitleFlags
from reelbarrow.stages import Checks, minutes
from reelbarrow.stages.join import Copy
from reelbarrow.tmdb import Movie

# A film's feature is the one title within this fraction of TMDB's runtime
# (*Confidence*, this disc is film X). A starting point: the evaluation sets it.
RUNTIME_TOLERANCE = 0.03
# Subtitle events a minute (*Subtitle flags*): a full track at least this
# many, a forced-only one at most the other. The full tracks of four DVD
# transcodes ran 7.5 to 16.7 and Shrek the Third's forced-only track 0.01
# (E44). A forced track between the two goes to review.
FULL_SUBTITLES = 5.0
FORCED_ONLY_SUBTITLES = 1.0


@dataclass(frozen=True)
class Feature:
    """The copy that is the film, and its subtitle tracks' flags as they are
    to be."""

    copy: Copy
    subtitles: list[SubtitleFlags]


def classify(copies: list[Copy], movie: Movie) -> Step[Feature | None]:
    check = Checks()
    if not movie.runtime:
        return Step(None)
    runtime = movie.runtime * 60
    measured = [c for c in copies if c.transcode.video is not None]

    def off(copy: Copy) -> float:
        assert copy.transcode.video is not None
        return copy.transcode.video.duration / runtime - 1

    near = [c for c in measured if abs(off(c)) <= RUNTIME_TOLERANCE]
    lengths = ", ".join(
        f"{c.name} {minutes(c.transcode.video.duration)} ({off(c):+.1%})"
        for c in measured
        if c.transcode.video is not None
    )
    if not check(
        Rule.RUNTIME,
        len(near) == 1,
        f"{len(near)} of {lengths or 'no titles'} within"
        f" {RUNTIME_TOLERANCE:.0%} of TMDB's {movie.runtime} min",
    ):
        return Step(None, check.checks)
    (feature,) = near
    rest = [c.name for c in copies if c is not feature]
    check(
        Rule.EXTRAS,
        not rest,
        "the feature alone"
        if not rest
        else f"other titles, not yet classified: {', '.join(rest)}",
    )
    suffix = PurePosixPath(feature.transcode.path).suffix
    check(
        Rule.MATROSKA,
        suffix.lower() == ".mkv",
        f"{feature.name} is Matroska, so it can carry its identity"
        if suffix.lower() == ".mkv"
        else f"{feature.name} is {suffix or 'of no type'}, which isn't tagged",
    )
    return Step(Feature(feature, _subtitles(feature, check)), check.checks)


def _subtitles(feature: Copy, check: Checks) -> list[SubtitleFlags]:
    """The feature's forced subtitle tracks that are full ones, to be forced
    no longer (*Subtitle flags*). A full track's events run through the film,
    where a forced-only track holds the few lines a viewer needs whatever
    they chose. Only a forced track is judged, and one whose events fall
    between the two rates sends the plan to review."""
    video = feature.transcode.video
    if video is None or video.subtitles is None:
        check(Rule.SUBTITLES, False, f"{feature.name}'s subtitles weren't counted")
        return []
    length = video.duration / 60
    flags: list[SubtitleFlags] = []
    judged: list[str] = []
    unsure = False
    for number, track in enumerate(video.subtitles, 1):
        if not track.forced:
            continue
        rate = track.events / length if length else 0.0
        measured = f"{track.events:,} events, {rate:.1f} a minute"
        what = f"s{number} {track.language or 'und'} {track.codec or '?'}, {measured}"
        if rate >= FULL_SUBTITLES:
            flags.append(
                SubtitleFlags(
                    track=number,
                    forced=False,
                    reason=f"a full track, forced: {measured}",
                )
            )
            judged.append(f"{what}: a full track, forced")
        elif rate <= FORCED_ONLY_SUBTITLES:
            judged.append(f"{what}: forced-only, left as it is")
        else:
            unsure = True
            judged.append(
                f"{what}: neither {FULL_SUBTITLES:g} a minute or more, as a full"
                f" track has, nor {FORCED_ONLY_SUBTITLES:g} or fewer"
            )
    count = len(video.subtitles)
    check(
        Rule.SUBTITLES,
        not unsure,
        "; ".join(judged)
        if judged
        else f"{count} subtitle track{'' if count == 1 else 's'}, none forced",
    )
    return flags
