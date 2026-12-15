"""TMDB, for what a film is called, how long it runs, and what its NFO and
artwork hold: its types, importable without its client.

Only the fields a rule or a sidecar reads are kept from TMDB's replies
(`reelbarrow.tmdb.client`), and a fixture records those replies in TMDB's own
shape, trimmed, so the tests replay exactly what the service would have
parsed.
"""

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ConfigDict

from reelbarrow.model import ServiceError

# What a film's NFO lists of its cast, in billing order.
CAST = 10
# The crew an NFO names: its <director> and its <credits>.
DIRECTING = frozenset({"Director"})
WRITING = frozenset({"Screenplay", "Writer", "Story", "Novel", "Author"})


class TmdbError(ServiceError):
    """TMDB could not be asked, or gave a reply that isn't understood."""


# The requests a reply is recorded under, as TMDB's API paths: in a case's
# `replies`, and as the planner's needs name them.
def find_request(imdb_id: str) -> str:
    return f"find/{imdb_id}"


def movie_request(tmdb_id: int) -> str:
    return f"movie/{tmdb_id}"


def movie_ids(find: Mapping[str, Any]) -> list[int]:
    """TMDB's ids of the films a `find` reply lists."""
    return [int(result["id"]) for result in find["movie_results"]]


class Movie(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    id: int
    title: str
    # YYYY-MM-DD, or empty when TMDB has none.
    release_date: str | None = None
    # Minutes. TMDB gives 0 for unknown.
    runtime: int | None = None
    imdb_id: str | None = None

    @property
    def year(self) -> int | None:
        date = self.release_date or ""
        return int(date[:4]) if date[:4].isdigit() else None


class Named(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    name: str


class Details(Movie):
    """What a film's NFO says of it, beyond what identifies it."""

    original_title: str | None = None
    overview: str | None = None
    tagline: str | None = None
    genres: list[Named] = []
    production_companies: list[Named] = []
    production_countries: list[Named] = []


class CastMember(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    name: str
    character: str | None = None
    order: int


class CrewMember(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    name: str
    job: str


class Credits(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    cast: list[CastMember] = []
    crew: list[CrewMember] = []


class Image(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    file_path: str
    # Null: no language, which for a backdrop means no text on it.
    iso_639_1: str | None = None
    vote_average: float = 0.0
    vote_count: int = 0


class Images(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)

    posters: list[Image] = []
    backdrops: list[Image] = []
    logos: list[Image] = []
