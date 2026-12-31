"""Classify: what each copy is to the work.

It follows the design's classify order (*The planner's structure*). The
feature is the one copy within 3% of TMDB's runtime. Every other copy is an
extra by elimination, once nothing earlier in the order can claim it. A copy
no rule claims is never an extra by default: where a rule that could claim it
can't be decided from what is measured, the plan goes to review.

What an extra must not be, and what rules each out here:

- **A duplicate.** Every copy's video stream is hashed, and no two are equal.
  Two equal are one title twice, which choose decides between once it is
  built (*Confidence*, a file is a duplicate). Until then they go to review.
- **A whole or a part.** No copy paired with a DVD image's title plays
  nearly all of another's cells: one that does is a whole kept beside its
  part, whatever the manifest says, and goes to review. ARM compares an
  image's titles as the disc plays them, and MakeMKV may then trim one to
  just the parts kept beside it, as Willy Wonka's (job 131) play-all was
  (a hard movie case). Then the manifest's titles were compared, so ARM
  skipped one side of each (*The raw copy's record*). Or there are fewer than three
  copies, since a whole is of two parts or more. Or every copy is paired
  with a Blu-ray playlist, or a DVD image's title, and no two play any of
  the same clip or cell, so none can be a whole and another its part (Will, 2026-12-11: *"keep it simple with
  the overlap plan for now"*). Where two do, which to keep is a decision
  left to hard-movie-cases, and the plan goes to review.
- **Another cut, or another work.** A copy shorter than a feature film's
  40 minutes is neither. One as long is compared with the feature by its
  audio (`needs.AudioOverlap` of the two, which classify asks once it
  has found the feature). Sharing 5% or more of it, the copy could be another cut, and
  goes to review: what an edition is called is for a later rule. Sharing
  less, it isn't the film, but it could be another film as well as an
  extra, and audio can't tell those apart: *The Rescuers Down Under*
  shares none of *The Rescuers*' audio, and Field of Dreams' documentary
  0.3% of the film's. So it is an extra only where a second signal
  agrees: TheDiscDB labels it, and not as a film or an episode.
- **An episode.** The work is a film.

What a copy filed becomes, its edit included, is name's.
"""

from dataclasses import dataclass

from reelbarrow.analyse import Overlap, Unmeasured
from reelbarrow.model import BlurayPlaylist, DvdTitle, Role, Rule, Step
from reelbarrow.needs import Answers, AudioOverlap
from reelbarrow.stages import Checks, minutes
from reelbarrow.stages.join import Copy
from reelbarrow.tmdb import Movie

# A film's feature is the one title within this fraction of TMDB's runtime
# (*Confidence*, this disc is film X). A starting point: the evaluation sets it.
RUNTIME_TOLERANCE = 0.03
# A feature film runs more than 40 minutes, by the Academy's, the AFI's, and
# the BFI's definitions. A copy that long beside the feature could be another
# cut of it (case 5) or another film (case 6), which its audio and a label
# tell from an extra; one shorter is neither.
FEATURE_LENGTH = 40 * 60
# A copy as long as a film sharing this share of its audio with the
# feature, or more, could be another cut of it. On the share's long titles
# (E67), audio of another work shares at most 1.2%: a making-of quoting
# 30 s of its film. Another cut shares 94.9% or more.
SHARED = 0.05
# TheDiscDB's types for what no extra is: a film, or a series' episode.
NOT_AN_EXTRA = frozenset({"MainMovie", "Episode"})
# One paired title holding this share of another's cells plays it, so the
# two are a whole and its part. On the share's DVD images every kept title
# that shares any sectors with another holds 97.8% or all of it, or under
# 0.1%: episodes that meet at a cell's edge (2026-12-20).
HELD = 0.95


@dataclass(frozen=True)
class Classified:
    """A copy and its role."""

    copy: Copy
    role: Role


def classify(
    copies: list[Copy], movie: Movie, titles_compared: bool, answers: Answers
) -> Step[list[Classified]]:
    """Every copy's role, or none where the feature isn't found.
    `titles_compared` is join's: the manifest's titles were compared for
    wholes and parts, so a third copy can be an extra. Once the feature is
    found, it needs the audio of each copy as long as a film compared with
    the feature's."""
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
    overlaps = {
        copy.name: AudioOverlap.of(copy.transcode, feature.transcode)
        for copy in rest
        if copy.video.duration >= FEATURE_LENGTH
    }
    needed = answers.missing(frozenset(overlaps.values()))
    if needed:
        return Step([], check.checks, needed)
    apart = check(Rule.WHOLES_AND_PARTS, *_wholes_and_parts(copies, titles_compared))
    extras = [
        check.take(
            _extra(
                copy,
                copies,
                answers[overlaps[copy.name]] if copy.name in overlaps else None,
            )
        )
        for copy in rest
    ]
    if not apart or not all(extras):
        # Unclassified, so not filed: nothing of theirs is planned.
        rest = []

    classified = [Classified(feature, Role.FEATURE)]
    classified += [Classified(copy, Role.EXTRA) for copy in rest]
    return Step(classified, check.checks)


def _wholes_and_parts(copies: list[Copy], titles_compared: bool) -> tuple[bool, str]:
    """Whether this set of copies can hold a whole and its parts: not where
    the manifest's titles were compared, nor where there are too few, nor
    where no two play any of the same clip."""
    count = f"{len(copies)} title{'' if len(copies) == 1 else 's'}"
    held = _held(copies)
    if held:
        return False, "the transcodes of a whole and its parts: " + "; ".join(
            f"disc title {whole.number} plays {share:.0%} of {part.number}"
            for whole, part, share in held
        )
    if len(copies) < 3:
        return True, f"{count}, too few for a whole and its parts"
    if titles_compared:
        return True, "the manifest's titles were compared for wholes and parts"
    apart = _apart(copies)
    if isinstance(apart, tuple):
        return True, f"{count}, no two of which play the same {apart[1]}"
    return False, (
        f"{count}, and the manifest's titles weren't compared"
        + (f", and {apart}" if isinstance(apart, str) else "")
    )


def _held(copies: list[Copy]) -> list[tuple[DvdTitle, DvdTitle, float]]:
    """Each pair of copies' DVD titles where one plays `HELD` or more of the
    other's sectors: the whole, the part, and the share."""
    titles = [
        c.title for c in copies if isinstance(c.title, DvdTitle) and c.title.plays
    ]
    found = []
    for i, one in enumerate(titles):
        for other in titles[i + 1 :]:
            shared = one.sectors_shared(other)
            if not shared:
                continue
            whole, part = (one, other) if one.sectors >= other.sectors else (other, one)
            share = shared / part.sectors
            if share >= HELD:
                found.append((whole, part, share))
    return found


def _extra(
    copy: Copy, copies: list[Copy], overlap: Overlap | Unmeasured | None
) -> Step[bool]:
    """Whether a copy beside the feature is an extra, by elimination: its
    video unlike any other copy's, and shorter than a film, or as long and
    neither another cut nor another work. `overlap` is how much audio it
    shares with the feature, where it is as long as a film."""
    check = Checks()
    others = [c for c in copies if c is not copy]
    faults = []
    found = []
    mine = copy.video.packets
    if mine is None:
        faults.append("no video hash, so a duplicate can't be ruled out")
    else:
        unmeasured = [c.name for c in others if c.video.packets is None]
        if unmeasured:
            faults.append(
                f"no video hash for {', '.join(unmeasured)}, so a duplicate "
                "can't be ruled out"
            )
        alike = [
            c.name
            for c in others
            if c.video.packets is not None
            and c.video.packets.video.sha256 == mine.video.sha256
        ]
        if alike:
            faults.append(f"its video identical to {' and '.join(alike)}'s")
    length = minutes(copy.video.duration)
    if copy.video.duration < FEATURE_LENGTH:
        found.append(f"shorter than a film's {FEATURE_LENGTH // 60} min")
    else:
        assert overlap is not None
        judged, said = _long(copy, overlap)
        if judged:
            found.append(said)
        else:
            faults.append(f"{length}: {said}")
    passed = check(
        Rule.EXTRA,
        not faults,
        "; ".join(faults)
        if faults
        else f"{length}: its video unlike any other title's, and {found[0]}",
        path=copy.transcode.path,
    )
    return Step(passed, check.checks)


def _long(copy: Copy, overlap: Overlap | Unmeasured) -> tuple[bool, str]:
    """Whether a copy as long as a film is an extra, by its audio and its
    label, and why."""
    if isinstance(overlap, Unmeasured):
        return False, (
            "as long as a film, and its audio couldn't be compared with the "
            f"feature's: {overlap.error}"
        )
    share = f"{overlap.coverage:.1%}"
    shared = f"as long as a film, and {share} of its audio is in the feature's"
    if overlap.coverage >= SHARED:
        return False, f"{shared}: perhaps another cut, whose edition needs a name"
    shared += ", so it isn't another cut"
    label = copy.label
    if label is None:
        return False, f"{shared}, but it could be another film, and has no label"
    if label.type in NOT_AN_EXTRA:
        return False, f"{shared}, but TheDiscDB labels it {label.type}"
    return True, f"{shared}, and TheDiscDB labels it {label.type}"


def _apart(copies: list[Copy]) -> tuple[bool, str] | str | None:
    """Whether the copies' disc titles share nothing on the disc, where
    every one is a Blu-ray playlist, or every one a DVD image's title, and
    what each plays is known: True and what they don't share (a clip, a
    cell) where no two play any of the same; the first two that do, named,
    where they do. None where what each plays isn't known, as an MKV's
    isn't."""
    titles = [c.title for c in copies]
    playlists = [t for t in titles if isinstance(t, BlurayPlaylist) and t.plays]
    if len(playlists) == len(titles):
        for i, one in enumerate(playlists):
            for other in playlists[i + 1 :]:
                if one.shares_with(other):
                    return f"{one.filename} and {other.filename} play the same clips"
        return True, "clip"
    dvd = [t for t in titles if isinstance(t, DvdTitle) and t.plays]
    if len(dvd) == len(titles):
        for i, one in enumerate(dvd):
            for other in dvd[i + 1 :]:
                if one.shares_with(other):
                    return (
                        f"disc titles {one.number} and {other.number} play the "
                        "same cells"
                    )
        return True, "cell"
    return None
