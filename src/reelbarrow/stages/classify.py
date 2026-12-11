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
  copies, since a whole is of two parts or more. Or every copy is paired
  with a Blu-ray playlist and no two play any of the same clip, so none can
  be a whole and another its part (Will, 2026-12-11: *"keep it simple with
  the overlap plan for now"*). Where two do, which to keep is a decision
  left to hard-movie-cases, and the plan goes to review.
- **Another cut, or another work.** The copy is shorter than a feature
  film's 40 minutes. Fingerprints would tell a longer one apart, and aren't
  measured yet.
- **An episode.** The work is a film.

What a copy filed becomes, its edit included, is name's.
"""

from dataclasses import dataclass

from reelbarrow.model import BlurayPlaylist, Role, Rule, Step
from reelbarrow.stages import Checks, minutes
from reelbarrow.stages.join import Copy
from reelbarrow.tmdb import Movie

# A film's feature is the one title within this fraction of TMDB's runtime
# (*Confidence*, this disc is film X). A starting point: the evaluation sets it.
RUNTIME_TOLERANCE = 0.03
# A feature film runs more than 40 minutes, by the Academy's, the AFI's, and
# the BFI's definitions. A copy that long beside the feature could be another
# cut of it (case 5) or another film (case 6), which only fingerprints tell
# from an extra; one shorter is neither.
FEATURE_LENGTH = 40 * 60


@dataclass(frozen=True)
class Classified:
    """A copy and its role."""

    copy: Copy
    role: Role


def classify(
    copies: list[Copy], movie: Movie, titles_compared: bool
) -> Step[list[Classified]]:
    """Every copy's role, or none where the feature isn't found.
    `titles_compared` is join's: the manifest's titles were compared for
    wholes and parts, so a third copy can be an extra."""
    check = Checks()
    if not movie.runtime:
        return Step([])
    runtime = movie.runtime * 60

    def off(copy: Copy) -> float:
        return copy.video.duration / runtime - 1

    near = [c for c in copies if abs(off(c)) <= RUNTIME_TOLERANCE]
    lengths = ", ".join(
        f"{c.name} {minutes(c.video.duration)} ({off(c):+.1%})" for c in copies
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
    elif not check.take(_extras(feature, rest, titles_compared)):
        # Unclassified, so not filed: nothing of theirs is planned.
        rest = []

    classified = [Classified(feature, Role.FEATURE)]
    classified += [Classified(copy, Role.EXTRA) for copy in rest]
    return Step(classified, check.checks)


def _extras(feature: Copy, rest: list[Copy], titles_compared: bool) -> Step[bool]:
    """Whether every copy beside the feature is an extra, by elimination."""
    check = Checks()
    copies = [feature, *rest]
    no_md5 = [c.name for c in copies if c.video.md5 is None]
    by_md5: dict[str, list[str]] = {}
    for c in copies:
        if c.video.md5 is not None:
            by_md5.setdefault(c.video.md5, []).append(c.name)
    alike = sorted(" and ".join(names) for names in by_md5.values() if len(names) > 1)
    long = [
        f"{c.name} {minutes(c.video.duration)}"
        for c in rest
        if c.video.duration >= FEATURE_LENGTH
    ]
    apart = _apart(copies)
    wholes_known = titles_compared or len(copies) < 3 or apart is True
    why = []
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
            + (f" and {apart} play the same clips" if isinstance(apart, str) else "")
        )
    if long:
        why.append(
            f"as long as a film, so perhaps another cut or another work: "
            f"{', '.join(long)}"
        )
    if why:
        return Step(check(Rule.EXTRAS, False, "; ".join(why)), check.checks)
    found = ", ".join(f"{c.name} {minutes(c.video.duration)}" for c in rest)
    passed = check(
        Rule.EXTRAS,
        True,
        f"{found}: extras, as no two titles' video is identical, "
        + (
            "the manifest's titles were compared for wholes and parts"
            if titles_compared
            else "too few for a whole and its parts"
            if len(copies) < 3
            else "no two titles play the same clip"
        )
        + f", and none is as long as a film's {FEATURE_LENGTH // 60} min",
    )
    return Step(passed, check.checks)


def _apart(copies: list[Copy]) -> bool | str | None:
    """Whether the copies' disc titles share nothing on the disc: True where
    every one is a Blu-ray playlist whose play items are known and no two
    play any of the same clip; the first two that do, named, where they do;
    None where what each plays isn't known, as an MKV's isn't."""
    titles = [c.title for c in copies]
    playlists = [t for t in titles if isinstance(t, BlurayPlaylist) and t.plays]
    if len(playlists) != len(titles):
        return None
    for i, one in enumerate(playlists):
        for other in playlists[i + 1 :]:
            if one.shares_with(other):
                return f"{one.filename} and {other.filename}"
    return True
