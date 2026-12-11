"""TheDiscDB, for what each entry of a disc's listing there is: its name and
TheDiscDB type. Its types and the rule for agreeing labels, importable
without its client (`reelbarrow.thediscdb.client`).

TheDiscDB (<https://thediscdb.com>) lists a disc, by its content hash, entry
by entry, each a community's TheDiscDB label for it (*Extras*, in the
design). One pressing can be sold in several releases, each recorded by its
own contributor, so a disc can have several release records. An entry takes
a label only where the release records that label it agree (Will,
2026-12-03: *"Take titles that are agreed upon across matching records,
fallback for the rest."*).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from pydantic import BaseModel, ConfigDict

from reelbarrow.model import ServiceError


class TheDiscDbError(ServiceError):
    """TheDiscDB could not be asked, or gave a reply that isn't understood."""


class Model(BaseModel):
    model_config = ConfigDict(extra="ignore", frozen=True)


class Item(Model):
    title: str | None = None
    type: str | None = None


class Entry(Model):
    """One item of a release record's listing of a disc, keyed by its source.

    A source is a DVD title number (`01`), a Blu-ray playlist
    (`00083.mpls`), or a Blu-ray clip (`00086.m2ts`), which is no disc title:
    the planner reaches it through the one playlist that plays it alone.
    """

    source: str
    # Whole seconds, cut: TheDiscDB keeps `H:MM:SS`.
    duration: timedelta
    # Null: nobody labelled it.
    name: str | None
    type: str | None


class ReleaseRecord(Model):
    """One release's record of the disc."""

    release: str
    disc: str
    # The film's name and year, and its ids, as TheDiscDB has them.
    film: str
    year: int | None
    tmdb: str | None
    imdb: str | None
    entries: list[Entry]


class Label(Model):
    """TheDiscDB's name and type for one entry, as its release records
    agree."""

    name: str
    type: str
    duration: timedelta


def records(reply: Mapping[str, Any]) -> list[ReleaseRecord]:
    """Each release record of the disc in a reply as its client records it,
    trimmed: here, beside the types, so the planner reads a recorded reply
    without importing the client."""
    out = []
    for item in reply["data"]["mediaItems"]["nodes"]:
        ids = item.get("externalids") or {}
        for release in item["releases"]:
            for disc in release["discs"]:
                entries = []
                for entry in disc["titles"]:
                    source = entry.get("sourceFile")
                    if not source or not entry.get("duration"):
                        continue
                    labelled = Item.model_validate(entry.get("item") or {})
                    entries.append(
                        Entry(
                            source=source.lower(),
                            duration=entry["duration"],
                            name=labelled.title,
                            type=labelled.type,
                        )
                    )
                out.append(
                    ReleaseRecord(
                        release=release.get("slug") or "",
                        disc=disc.get("slug") or "",
                        film=item.get("title") or "",
                        year=item.get("year"),
                        tmdb=ids.get("tmdb"),
                        imdb=ids.get("imdb"),
                        entries=entries,
                    )
                )
    return out


@dataclass(frozen=True)
class Reply:
    """TheDiscDB's reply for one content hash, trimmed, as its client gives
    it and a plan's basis keeps it: `body` in TheDiscDB's own shape, so a
    recording replays exactly what was parsed."""

    content_hash: str
    body: dict

    def records(self) -> list[ReleaseRecord]:
        """Each release record of the disc; none where TheDiscDB doesn't
        know it. Raises ValueError, KeyError or TypeError for a body not
        shaped as asked."""
        return records(self.body)

    def to_json(self) -> dict[str, dict]:
        """As a plan's basis and a filing record hold it, by content hash."""
        return {self.content_hash: self.body}


def agreed(found: list[ReleaseRecord]) -> dict[str, Label]:
    """Each entry's label, by its source, where every release record that
    labels it agrees on its name, type, and length. A disagreement leaves the
    entry out, and reelbarrow's naming gives that extra its fallback name."""
    labels: dict[str, set[Label]] = {}
    for record in found:
        for entry in record.entries:
            if entry.name and entry.type:
                labels.setdefault(entry.source, set()).add(
                    Label(name=entry.name, type=entry.type, duration=entry.duration)
                )
    return {
        source: label
        for source, values in labels.items()
        if len(values) == 1
        for label in values
    }
