"""Identify: the work a disc holds, through TMDB.

So far a film: ARM's IMDb id, where ARM looked it up or a person set it,
taken to TMDB's one film for it. Whether the disc is that film is
classify's runtime check (*Confidence*, this disc is film X).
"""

from dataclasses import dataclass

# Asked while identifying, until the gatherer asks TMDB before planning: the
# one interface this stage imports, which `tests/test_planner_imports.py`
# names.
from reelbarrow.interfaces import Tmdb
from reelbarrow.manifest import Identity, IdentityReason
from reelbarrow.model import Rule, Step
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


def identify(identity: Identity | None, tmdb: Tmdb) -> Step[Work | None]:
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
    ids = tmdb.movie_ids_for_imdb(imdb.value)
    if not check(
        Rule.TMDB,
        len(ids) == 1,
        f"TMDB has {len(ids)} films for {imdb.value}"
        if len(ids) != 1
        else f"{imdb.value} is TMDB {ids[0]}",
    ):
        return Step(None, check.checks)
    movie = tmdb.movie(ids[0])
    check(
        Rule.TMDB_RECORD,
        bool(movie.runtime) and movie.year is not None,
        f"{movie.title!r}, {movie.year}, {movie.runtime} min",
    )
    return Step(Work(movie), check.checks)
