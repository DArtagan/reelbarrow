"""Identify: the work a disc holds, through TMDB.

So far a film: ARM's IMDb id, where ARM looked it up or a person set it,
taken to TMDB's one film for it. Whether the disc is that film is
classify's runtime check (*Confidence*, this disc is film X).
"""

from dataclasses import dataclass

from reelbarrow.manifest import Identity, IdentityReason
from reelbarrow.model import Rule, Step
from reelbarrow.needs import Answers, TmdbFind, TmdbMovie
from reelbarrow.stages import Checks
from reelbarrow.tmdb import Movie

# Who identified the disc, for this disc is film X: ARM's own lookup, or a
# person in its UI. An identity ARM copied from another job by label is not
# an identification (*What ARM knows*).
IDENTIFIED_BY = frozenset({IdentityReason.LOOKUP, IdentityReason.SET_BY_PERSON})


@dataclass(frozen=True)
class Work:
    """A film the disc holds, as TMDB has it."""

    movie: Movie


def identify(identity: Identity | None, answers: Answers) -> Step[Work | None]:
    """The film ARM's identity names, as TMDB has it. Needs TMDB's films
    for the IMDb id, then TMDB's record of the one film."""
    check = Checks()
    if not check(
        Rule.KIND,
        identity is not None and identity.kind.value == "movie",
        f"ARM says {identity.kind.value}"
        if identity is not None
        else "the manifest records no identity",
    ):
        return Step(None, check.checks)
    assert identity is not None
    imdb = identity.imdb_id
    if not check(
        Rule.IDENTIFIED,
        bool(imdb.value) and imdb.reason in IDENTIFIED_BY,
        f"IMDb {imdb.value}, by {imdb.reason}"
        if imdb.value
        else f"no IMDb id ({imdb.reason})",
    ):
        return Step(None, check.checks)
    assert imdb.value is not None
    find = TmdbFind(imdb.value)
    if find not in answers:
        return Step(None, check.checks, frozenset({find}))
    ids = answers[find]
    if not check(
        Rule.TMDB,
        len(ids) == 1,
        f"TMDB has {len(ids)} films for {imdb.value}"
        if len(ids) != 1
        else f"{imdb.value} is TMDB {ids[0]}",
    ):
        return Step(None, check.checks)
    record = TmdbMovie(ids[0])
    if record not in answers:
        return Step(None, check.checks, frozenset({record}))
    movie = answers[record]
    check(
        Rule.TMDB_RECORD,
        bool(movie.runtime) and movie.year is not None,
        f"{movie.title!r}, {movie.year}, {movie.runtime} min",
    )
    return Step(Work(movie), check.checks)
