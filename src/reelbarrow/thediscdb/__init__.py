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

from pydantic import BaseModel, ConfigDict


class TheDiscDbError(Exception):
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
    # Whole seconds: TheDiscDB keeps `H:MM:SS`.
    seconds: int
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
    seconds: int


def agreed(found: list[ReleaseRecord]) -> dict[str, Label]:
    """Each entry's label, by its source, where every release record
    labelling it gives the same name, type and length; a disagreement
    leaves it out, and reelbarrow's naming gives that extra its fallback
    name."""
    labels: dict[str, set[tuple[str, str, int]]] = {}
    for record in found:
        for entry in record.entries:
            if entry.name and entry.type:
                labels.setdefault(entry.source, set()).add(
                    (entry.name, entry.type, entry.seconds)
                )
    return {
        source: Label(name=name, type=type_, seconds=seconds)
        for source, values in labels.items()
        if len(values) == 1
        for name, type_, seconds in values
    }
