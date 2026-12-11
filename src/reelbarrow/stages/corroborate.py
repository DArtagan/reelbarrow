"""Corroborate: every role against its TheDiscDB label, both ways.

TheDiscDB's labels are a second, independent account of what each disc title
is (*Confidence*). Where they agree with classify, that is a passing check.
The plan goes to review where they don't:

- the feature, where TheDiscDB labels it something other than `MainMovie`;
- an extra, where TheDiscDB labels it `MainMovie` or `Episode`. That may be a
  second film (case 6) or another version of the feature, as Dredd's *Dredd
  (3D)* is beside *Dredd* (Will, 2026-12-03: *"Yes, that's a conflict and
  should be reviewed."*).

The release records' film is also held against TMDB's: a disc identified as
another film is case 7.

A copy without a label has nothing to corroborate it, and isn't checked: a
disc TheDiscDB doesn't know is an answer, which gives no labels.
"""

from dataclasses import replace

from reelbarrow.model import BlurayPlaylist, DiscTitle, Role, Rule, Step
from reelbarrow.stages import Checks
from reelbarrow.stages.classify import Classified
from reelbarrow.thediscdb import ReleaseRecord
from reelbarrow.tmdb import Movie

# TheDiscDB's types for what no extra is: a film, or a series' episode.
NOT_AN_EXTRA = frozenset({"MainMovie", "Episode"})
FEATURE = "MainMovie"


def corroborate(
    classified: list[Classified], movie: Movie, records: list[ReleaseRecord]
) -> Step[list[Classified]]:
    """Each role against its label. A label that disagrees is taken from its
    copy, so a review shows the name it would have without it."""
    check = Checks()
    films = {r.tmdb for r in records if r.tmdb}
    if films:
        check(
            Rule.LABELS,
            films == {str(movie.id)},
            f"TheDiscDB's release records are of TMDB {', '.join(sorted(films))}"
            + ("" if films == {str(movie.id)} else f", not {movie.id}"),
        )
    labelled = [c for c in classified if c.copy.label is not None]
    if not labelled:
        return Step(classified, check.checks)

    said: list[str] = []
    disagree = False
    out: list[Classified] = []
    for one in classified:
        copy = one.copy
        label = copy.label
        if label is None:
            said.append(f"{copy.name}, the {one.role}: no label")
            out.append(one)
            continue
        what = f"{label.type} {label.name!r} for {_entry(copy.title, copy.label_entry)}"
        agrees = (
            label.type == FEATURE
            if one.role is Role.FEATURE
            else label.type not in NOT_AN_EXTRA
        )
        if agrees:
            said.append(f"{copy.name}, the {one.role}: {what}")
            out.append(one)
        else:
            disagree = True
            said.append(f"{copy.name} was found to be the {one.role}, and is {what}")
            out.append(replace(one, copy=replace(copy, label=None, label_entry=None)))
    check(
        Rule.LABELS,
        not disagree,
        "TheDiscDB's labels: " + "; ".join(said),
    )
    return Step(out, check.checks)


def _entry(title: DiscTitle | None, entry: str | None) -> str:
    """The TheDiscDB entry a label came from, and, where it isn't the disc
    title's own, why it is the disc title's."""
    match title:
        case BlurayPlaylist(filename=filename, whole_clip=clip) if (
            entry is not None and entry != filename.lower()
        ):
            if clip is not None and entry == f"{clip}.m2ts".lower():
                return f"{entry}, the one clip {filename} plays"
            return f"{entry}, which plays as {filename} does"
        case _:
            return entry or "?"
