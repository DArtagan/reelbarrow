"""TheDiscDB's client: asking it over HTTP, trimming its replies, and
replaying a recording of them.

It is asked through its GraphQL for every release record holding a hash:
one pressing can be sold in several releases, each recorded by its own
contributor, and its REST lookup answers only the first.

Only the content hash is sent. A reply is trimmed to what naming reads, in
TheDiscDB's own shape and field names, so a recording replays exactly what
the service parsed. `python -m reelbarrow.thediscdb.client <content hash>`
prints one.
"""

import json
import sys
from collections.abc import Mapping
from typing import Any

import httpx

from reelbarrow.run_cache import cached_per_run
from reelbarrow.thediscdb import Reply, TheDiscDbError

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


def _trim(reply: Mapping[str, Any], content_hash: str) -> dict:
    """The reply as asked, keeping only discs of the hash and each entry's
    fields naming reads, so a recording is small. The reply's own field
    names are kept, a recording being the reply as it came."""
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
                            "sourceFile": entry.get("sourceFile"),
                            "duration": entry.get("duration"),
                            "item": entry.get("item"),
                        }
                        for entry in disc.get("titles") or []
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


class Replies:
    """TheDiscDB's replies, by content hash, trimmed one way."""

    def get(self, content_hash: str) -> Mapping[str, Any]:
        raise NotImplementedError

    def reply(self, content_hash: str) -> Reply:
        """TheDiscDB's reply for a content hash, trimmed, checked to be one
        the planner reads: a reply not understood is TheDiscDB failing, not
        an answer."""
        content_hash = content_hash.upper()
        try:
            reply = Reply(content_hash, _trim(self.get(content_hash), content_hash))
            reply.records()
        except (ValueError, KeyError, TypeError) as error:
            raise TheDiscDbError(
                f"TheDiscDB's reply for {content_hash} not understood: {error}"
            ) from error
        return reply

    def trimmed(self, content_hash: str) -> dict:
        """TheDiscDB's reply for a content hash, trimmed, as a case records
        it."""
        return self.reply(content_hash).body


class Client(Replies):
    def __init__(self, transport: httpx.BaseTransport | None = None) -> None:
        self._http = httpx.Client(
            headers={"Content-Type": "application/json"},
            timeout=90.0,
            transport=transport,
        )

    @cached_per_run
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
        self._replies = dict(replies)

    def get(self, content_hash: str) -> Mapping[str, Any]:
        if content_hash not in self._replies:
            raise TheDiscDbError(f"no recorded reply for {content_hash}")
        return self._replies[content_hash]


if __name__ == "__main__":
    (content_hash,) = sys.argv[1:]
    print(json.dumps(Client().reply(content_hash).to_json(), indent=2))
