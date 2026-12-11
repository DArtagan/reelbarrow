"""Classify: what each copy is to the work.

It follows the design's classify order (*The planner's structure*). The
feature is the one copy within 3% of TMDB's runtime. Every other copy is an
extra by elimination, once nothing earlier in the order can claim it. A copy
no rule claims is never an extra by default: where a rule that could claim it
can't be decided from what is measured, the plan goes to review.

What an extra must not be, and what rules each out here:

- **A duplicate.** Every copy's video MD5 is measured, and no two are equal.
  Two equal are one title twice, which choose decides between once it is
  built (*Confidence*, a file is a duplicate). Until then they go to review.
- **A whole or a part.** The manifest's titles were compared, so ARM skipped
  one side of each (*The raw copy's record*). Or there are fewer than three
  copies, since a whole is of two parts or more.
- **Another cut, or another work.** The copy is shorter than a feature
  film's 40 minutes. Fingerprints would tell a longer one apart, and aren't
  measured yet.
- **An episode.** The work is a film.

Each copy filed must be Matroska to carry its identity, and its forced
subtitle tracks are judged full or forced-only (*Subtitle flags*).
"""

from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow.model import Role, Rule, Step, SubtitleFlags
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
# A feature film runs more than 40 minutes, by the Academy's, the AFI's, and
# the BFI's definitions. A copy that long beside the feature could be another
# cut of it (case 5) or another film (case 6), which only fingerprints tell
# from an extra; one shorter is neither.
FEATURE_LENGTH = 40 * 60


@dataclass(frozen=True)
class Classified:
    """A copy, its role, and its subtitle tracks' flags as they are to be."""

    copy: Copy
    role: Role
    subtitles: list[SubtitleFlags]


def classify(
    copies: list[Copy], movie: Movie, titles_compared: bool
) -> Step[list[Classified]]:
    """Every copy's role, or none where the feature isn't found.
    `titles_compared` is the manifest's `raw.titles_compared`."""
    check = Checks()
    if not movie.runtime:
        return Step([])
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
        return Step([], check.checks)
    (feature,) = near
    rest = [c for c in copies if c is not feature]
    if not rest:
        check(Rule.EXTRAS, True, "the feature alone")
    elif not _extras(feature, rest, titles_compared, check):
        # Unclassified, so not filed: nothing of theirs is planned.
        rest = []

    _matroska(feature, rest, check)
    classified = [Classified(feature, Role.FEATURE, _subtitles(feature, check))]
    classified += [
        Classified(copy, Role.EXTRA, _subtitles(copy, check, extra=True))
        for copy in rest
    ]
    return Step(classified, check.checks)


def _extras(
    feature: Copy, rest: list[Copy], titles_compared: bool, check: Checks
) -> bool:
    """Whether every copy beside the feature is an extra, by elimination."""
    copies = [feature, *rest]
    unmeasured = [c.name for c in rest if c.transcode.video is None]
    lengths = {
        c.name: c.transcode.video.duration
        for c in copies
        if c.transcode.video is not None
    }
    no_md5 = [
        c.name
        for c in copies
        if c.transcode.video is not None and c.transcode.video.md5 is None
    ]
    by_md5: dict[str, list[str]] = {}
    for c in copies:
        if c.transcode.video is not None and c.transcode.video.md5 is not None:
            by_md5.setdefault(c.transcode.video.md5, []).append(c.name)
    alike = sorted(" and ".join(names) for names in by_md5.values() if len(names) > 1)
    long = [
        f"{c.name} {minutes(lengths[c.name])}"
        for c in rest
        if c.name in lengths and lengths[c.name] >= FEATURE_LENGTH
    ]
    wholes_known = titles_compared or len(copies) < 3
    why = []
    if unmeasured:
        why.append(f"not measured: {', '.join(unmeasured)}")
    if no_md5:
        why.append(
            f"no video MD5, so a duplicate can't be ruled out: {', '.join(no_md5)}"
        )
    if alike:
        why.append(f"one title twice, their video identical: {'; '.join(alike)}")
    if not wholes_known:
        why.append(
            f"{len(copies)} titles whose wholes and parts aren't known, as "
            "the manifest's titles weren't compared"
        )
    if long:
        why.append(
            f"as long as a film, so perhaps another cut or another work: "
            f"{', '.join(long)}"
        )
    if why:
        return check(Rule.EXTRAS, False, "; ".join(why))
    found = ", ".join(f"{c.name} {minutes(lengths[c.name])}" for c in rest)
    return check(
        Rule.EXTRAS,
        True,
        f"{found}: extras, as no two titles' video is identical, "
        + (
            "the manifest's titles were compared for wholes and parts"
            if titles_compared
            else "too few for a whole and its parts"
        )
        + f", and none is as long as a film's {FEATURE_LENGTH // 60} min",
    )


def _matroska(feature: Copy, rest: list[Copy], check: Checks) -> None:
    def suffix(copy: Copy) -> str:
        return PurePosixPath(copy.transcode.path).suffix

    check(
        Rule.MATROSKA,
        suffix(feature).lower() == ".mkv",
        f"{feature.name} is Matroska, so it can carry its identity"
        if suffix(feature).lower() == ".mkv"
        else f"{feature.name} is {suffix(feature) or 'of no type'}, which isn't tagged",
    )
    if not rest:
        return
    others = [c for c in rest if suffix(c).lower() != ".mkv"]
    check(
        Rule.MATROSKA,
        not others,
        "every extra is Matroska"
        if not others
        else ", ".join(
            f"{c.name} is {suffix(c) or 'of no type'}, which isn't tagged"
            for c in others
        ),
    )


def _subtitles(copy: Copy, check: Checks, extra: bool = False) -> list[SubtitleFlags]:
    """A copy's forced subtitle tracks that are full ones, to be forced no
    longer (*Subtitle flags*). A full track's events run through the film,
    where a forced-only track holds the few lines a viewer needs whatever
    they chose. Only a forced track is judged, and one whose events fall
    between the two rates sends the plan to review. ARM forced a DVD's
    extras' full tracks as it did its feature's, so an extra is judged too,
    its check naming it."""
    named = f"{copy.name}: " if extra else ""
    video = copy.transcode.video
    if video is None or video.subtitles is None:
        check(Rule.SUBTITLES, False, f"{copy.name}'s subtitles weren't counted")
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
        named
        + (
            "; ".join(judged)
            if judged
            else f"{count} subtitle track{'' if count == 1 else 's'}, none forced"
        ),
    )
    return flags
