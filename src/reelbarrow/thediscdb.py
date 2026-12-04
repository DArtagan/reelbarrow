"""TheDiscDB, for what a disc's titles are: each one's name and kind.

TheDiscDB (<https://thediscdb.com>) maps a disc, by its content hash, to its
titles, a community's labelling of each (*Extras*, in the design). It is asked
through its GraphQL for every record holding a hash: one pressing can be
sold in several releases, each recorded by its own contributor, and its
REST lookup answers only the first. A title takes a name only where the
records that label it agree (Will, 2026-12-03: *"Take titles that are agreed
upon across matching records, fallback for the rest."*).

Only the content hash is sent. A reply is trimmed to what naming reads, in
TheDiscDB's own shape, so a recording replays exactly what the service
parsed. `python -m reelbarrow.thediscdb <content hash>` prints one.
"""

import json
import sys
from collections.abc import Mapping
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, ConfigDict

API = "https://thediscdb.com/graphql"

# Every record holding the hash: each media item with a release with a disc of
# it, and of those releases' discs only what naming reads.
QUERY = """
query ByHash($hash: String!) {
  mediaItems(
    where: { releases: { some: { discs: { some: { contentHash: { eq: $hash } } } } } }
  ) {
    nodes {
      title
      year
      externalids { tmdb imdb }
      releases {
        slug
        discs {
          slug
          contentHash
          titles { sourceFile duration item { title type } }
        }
      }
    }
  }
}
"""


class TheDiscDbError(Exception):
    """TheDiscDB could not be asked, or gave a reply that isn't understood."""


class Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Item(Model):
    title: str | None = None
    type: str | None = None


class Title(Model):
    """One of a disc's titles as one record has it."""

    # A DVD's title number (`01`), a Blu-ray playlist (`00083.mpls`), or a
    # Blu-ray clip (`00086.m2ts`).
    source: str
    # Whole seconds: TheDiscDB keeps `H:MM:SS`.
    seconds: int
    # Null: nobody labelled it.
    name: str | None
    type: str | None


class Record(Model):
    """One release's record of the disc."""

    release: str
    disc: str
    film: str
    year: int | None
    tmdb: str | None
    imdb: str | None
    titles: list[Title]


def _seconds(duration: str) -> int:
    hours, minutes, seconds = (int(part) for part in duration.split(":"))
    return hours * 3600 + minutes * 60 + seconds


def _trim(reply: Mapping[str, Any], content_hash: str) -> dict:
    """The reply as asked, keeping only discs of the hash and labelled titles'
    fields, so a recording is small and holds nothing naming doesn't read."""
    nodes = []
    for item in reply["data"]["mediaItems"]["nodes"]:
        releases = []
        for release in item.get("releases") or []:
            discs = [
                {
                    "slug": disc.get("slug"),
                    "contentHash": disc["contentHash"],
                    "titles": [
                        {
                            "sourceFile": title.get("sourceFile"),
                            "duration": title.get("duration"),
                            "item": title.get("item"),
                        }
                        for title in disc.get("titles") or []
                    ],
                }
                for disc in release.get("discs") or []
                if (disc.get("contentHash") or "").upper() == content_hash
            ]
            if discs:
                releases.append({"slug": release.get("slug"), "discs": discs})
        nodes.append(
            {
                "title": item.get("title"),
                "year": item.get("year"),
                "externalids": item.get("externalids"),
                "releases": releases,
            }
        )
    return {"data": {"mediaItems": {"nodes": nodes}}}


def records(reply: Mapping[str, Any]) -> list[Record]:
    """Each release's record of the disc in a trimmed reply."""
    out = []
    for item in reply["data"]["mediaItems"]["nodes"]:
        ids = item.get("externalids") or {}
        for release in item["releases"]:
            for disc in release["discs"]:
                titles = []
                for title in disc["titles"]:
                    source = title.get("sourceFile")
                    if not source or not title.get("duration"):
                        continue
                    labelled = Item.model_validate(title.get("item") or {})
                    titles.append(
                        Title(
                            source=source.lower(),
                            seconds=_seconds(title["duration"]),
                            name=labelled.title,
                            type=labelled.type,
                        )
                    )
                out.append(
                    Record(
                        release=release.get("slug") or "",
                        disc=disc.get("slug") or "",
                        film=item.get("title") or "",
                        year=item.get("year"),
                        tmdb=ids.get("tmdb"),
                        imdb=ids.get("imdb"),
                        titles=titles,
                    )
                )
    return out


class Label(Model):
    """What the records agree a title is."""

    name: str
    type: str
    seconds: int


def agreed(found: list[Record]) -> dict[str, Label]:
    """Each title's label, by its source, where every record labelling it
    gives the same name, type and length; any disagreement leaves it out,
    and it falls back (*Decisions*, in the extras spec)."""
    labels: dict[str, set[tuple[str, str, int]]] = {}
    for record in found:
        for title in record.titles:
            if title.name and title.type:
                labels.setdefault(title.source, set()).add(
                    (title.name, title.type, title.seconds)
                )
    return {
        source: Label(name=name, type=type_, seconds=seconds)
        for source, values in labels.items()
        if len(values) == 1
        for name, type_, seconds in values
    }


class TheDiscDb(Protocol):
    recorded: dict[str, dict]

    def disc(self, content_hash: str) -> list[Record]:
        """Every record of the disc with this content hash; none if unknown."""
        ...


class Replies:
    """TheDiscDB's replies, by content hash, parsed one way."""

    def __init__(self) -> None:
        self.recorded: dict[str, dict] = {}

    def get(self, content_hash: str) -> Mapping[str, Any]:
        raise NotImplementedError

    def disc(self, content_hash: str) -> list[Record]:
        content_hash = content_hash.upper()
        try:
            reply = _trim(self.get(content_hash), content_hash)
            self.recorded[content_hash] = reply
            return records(reply)
        except (ValueError, KeyError, TypeError) as error:
            raise TheDiscDbError(
                f"TheDiscDB's reply for {content_hash} not understood: {error}"
            ) from error


class Client(Replies):
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        super().__init__()
        self._http = httpx.Client(
            headers={"Content-Type": "application/json"},
            timeout=90.0,
            transport=transport,
        )

    def get(self, content_hash: str) -> Mapping[str, Any]:
        body = {"query": QUERY, "variables": {"hash": content_hash}}
        try:
            response = self._http.post(API, json=body)
        except httpx.HTTPError as error:
            raise TheDiscDbError(f"TheDiscDB, {content_hash}: {error}") from error
        if response.status_code != 200:
            raise TheDiscDbError(
                f"TheDiscDB, {content_hash}: HTTP {response.status_code}"
            )
        try:
            reply = response.json()
        except ValueError as error:
            raise TheDiscDbError(f"TheDiscDB, {content_hash}: not JSON") from error
        if reply.get("errors"):
            raise TheDiscDbError(f"TheDiscDB, {content_hash}: {reply['errors']}")
        return reply


class Recorded(Replies):
    """Replays a recording; a hash it doesn't hold is a test's mistake."""

    def __init__(self, replies: Mapping[str, dict]) -> None:
        super().__init__()
        self._replies = dict(replies)

    def get(self, content_hash: str) -> Mapping[str, Any]:
        if content_hash not in self._replies:
            raise TheDiscDbError(f"no recorded reply for {content_hash}")
        return self._replies[content_hash]


if __name__ == "__main__":
    (content_hash,) = sys.argv[1:]
    client = Client()
    client.disc(content_hash)
    print(json.dumps(client.recorded, indent=2))
