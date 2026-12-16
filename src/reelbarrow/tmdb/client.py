"""TMDB's client: asking it over HTTP, trimming its replies, and replaying a
recording of them.

Only the fields a rule or a sidecar reads are kept from TMDB's replies, and a
fixture records those replies in TMDB's own shape, trimmed, so the tests
replay exactly what the service would have parsed. `python -m
reelbarrow.tmdb.client <imdb_id>` prints such a recording, made with the token
in the environment.
"""

import json
import sys
from collections.abc import Callable, Mapping
from typing import Any

import httpx
from pydantic import BaseModel

from reelbarrow.run_cache import cached_per_run
from reelbarrow.tmdb import (
    CAST,
    DIRECTING,
    WRITING,
    Credits,
    Details,
    Image,
    Images,
    Movie,
    TmdbError,
    find_request,
    movie_ids,
    movie_request,
)

API = "https://api.themoviedb.org/3"
# Titles as an English-language library names them, whatever the environment.
LANGUAGE = "en-US"
# Images in English or with no language, the textless backdrops among them.
IMAGE_LANGUAGES = "en,null"

# What is kept of each reply, so a recording holds what a rule reads.
_FIND_FIELDS = ("id",)
_MOVIE_FIELDS = tuple(Details.model_fields)
_NAMED_FIELDS = ("genres", "production_companies", "production_countries")
_IMAGE_FIELDS = tuple(Image.model_fields)


def _trim_find(reply: Mapping[str, Any]) -> dict:
    return {
        "movie_results": [
            {k: r[k] for k in _FIND_FIELDS if k in r}
            for r in reply.get("movie_results", [])
        ]
    }


def _trim_movie(reply: Mapping[str, Any]) -> dict:
    kept = {k: reply[k] for k in _MOVIE_FIELDS if k in reply}
    for field in _NAMED_FIELDS:
        if isinstance(kept.get(field), list):
            kept[field] = [{"name": item["name"]} for item in kept[field]]
    return kept


def _trim_credits(reply: Mapping[str, Any]) -> dict:
    cast = sorted(reply.get("cast", []), key=lambda member: member["order"])[:CAST]
    return {
        "cast": [
            {k: member[k] for k in ("name", "character", "order") if k in member}
            for member in cast
        ],
        "crew": [
            {"name": member["name"], "job": member["job"]}
            for member in reply.get("crew", [])
            if member.get("job") in DIRECTING | WRITING
        ],
    }


def _trim_images(reply: Mapping[str, Any]) -> dict:
    return {
        kind: [
            {k: image[k] for k in _IMAGE_FIELDS if k in image}
            for image in reply.get(kind, [])
        ]
        for kind in Images.model_fields
    }


def _trim(request: str) -> Callable[[Mapping[str, Any]], dict]:
    """How a request's reply is trimmed, by its kind."""
    if request.startswith("find/"):
        return _trim_find
    if request.endswith("/credits"):
        return _trim_credits
    if request.endswith("/images"):
        return _trim_images
    return _trim_movie


class Replies:
    """TMDB's replies, by the request that gave each: trimmed, recorded,
    and parsed one way."""

    def __init__(self) -> None:
        self.recorded: dict[str, dict] = {}

    def get(self, request: str) -> Mapping[str, Any]:
        raise NotImplementedError

    def trimmed(self, request: str) -> dict:
        """TMDB's reply to `request`, trimmed, as a case records it; asked
        once, and recorded."""
        if request not in self.recorded:
            try:
                self.recorded[request] = _trim(request)(self.get(request))
            except (ValueError, KeyError, TypeError) as error:
                raise TmdbError(f"TMDB's {request} not understood: {error}") from error
        return self.recorded[request]

    def movie_ids_for_imdb(self, imdb_id: str) -> list[int]:
        return movie_ids(self.trimmed(find_request(imdb_id)))

    def movie(self, tmdb_id: int) -> Movie:
        return Movie.model_validate(self.details(tmdb_id).model_dump())

    def details(self, tmdb_id: int) -> Details:
        return self._parsed(movie_request(tmdb_id), Details)

    def credits(self, tmdb_id: int) -> Credits:
        return self._parsed(f"{movie_request(tmdb_id)}/credits", Credits)

    def images(self, tmdb_id: int) -> Images:
        return self._parsed(f"{movie_request(tmdb_id)}/images", Images)

    def _parsed[T: BaseModel](self, request: str, model: type[T]) -> T:
        reply = self.trimmed(request)
        try:
            return model.model_validate(reply)
        except (ValueError, KeyError, TypeError) as error:
            raise TmdbError(f"TMDB's {request} not understood: {error}") from error


class Client(Replies):
    def __init__(
        self, token: str, transport: httpx.BaseTransport | None = None
    ) -> None:
        super().__init__()
        self._http = httpx.Client(
            base_url=API,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            params={"language": LANGUAGE},
            timeout=30.0,
            transport=transport,
        )

    @cached_per_run
    def get(self, request: str) -> Mapping[str, Any]:
        params = {}
        if request.startswith("find/"):
            params["external_source"] = "imdb_id"
        if request.endswith("/images"):
            params["include_image_language"] = IMAGE_LANGUAGES
        try:
            response = self._http.get(f"/{request}", params=params)
        except httpx.HTTPError as error:
            raise TmdbError(f"TMDB's {request}: {error}") from error
        if response.status_code != 200:
            # The status alone: TMDB's message for a bad token can echo it.
            raise TmdbError(f"TMDB's {request}: HTTP {response.status_code}")
        try:
            return response.json()
        except ValueError as error:
            raise TmdbError(f"TMDB's {request} is not JSON") from error


class Recorded(Replies):
    """Replays a recording; a request it doesn't hold is a test's mistake."""

    def __init__(self, replies: Mapping[str, dict]) -> None:
        super().__init__()
        self._replies = dict(replies)

    def get(self, request: str) -> Mapping[str, Any]:
        if request not in self._replies:
            raise TmdbError(f"no recorded reply to {request}")
        return self._replies[request]


def record(client: Replies, imdb_id: str) -> dict[str, dict]:
    """Ask what identify and the sidecars ask for one film, and return the
    replies."""
    for tmdb_id in client.movie_ids_for_imdb(imdb_id):
        client.details(tmdb_id)
        client.credits(tmdb_id)
        client.images(tmdb_id)
    return dict(sorted(client.recorded.items()))


if __name__ == "__main__":
    from reelbarrow.config import Settings

    token = Settings().tmdb_token
    if token is None:
        raise SystemExit("REELBARROW_TMDB_TOKEN is not set")
    (imdb_id,) = sys.argv[1:]
    replies = record(Client(token.get_secret_value()), imdb_id)
    print(json.dumps(replies, indent=2))
