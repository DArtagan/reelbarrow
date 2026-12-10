"""A film's extras: the folder each files into, its extra name, and its tags.

An extra name comes from the TheDiscDB label of the entry matching its disc
title, where there is one, otherwise from the fallback (*Extras*, in the
design). Plex and Jellyfin show an extra's file name, not its Matroska
segment title or tags, so the file name is the name a person sees; the
tags carry the unfolded name and the film's ids for other readers.

Which disc titles are extras, pairing each with its raw copy, and finding
each one's label are the planner's: join finds the label, and corroborate
holds it against the extra's role. This names the extras it is given, all of
one disc at once, since a name repeated on the disc and two names that meet
are only seen together.
"""

import math
import re
from dataclasses import dataclass

from reelbarrow import names
from reelbarrow.analysis.dvd import SCALE
from reelbarrow.analysis.dvd import Title as DvdTitle
from reelbarrow.model import DiscTitle, TargetTags
from reelbarrow.thediscdb import Label
from reelbarrow.tmdb import Movie

# TheDiscDB's types and the extra type folder each files into (Will,
# 2026-12-03).
# `Extra`, its generic type, and `Music` file as featurettes: `Other` shows as
# "other" in Plex and "Unknown" in Jellyfin, the least a person can be told,
# and is kept for what nothing is known of.
FOLDERS = {
    "Featurette": "Featurettes",
    "Extra": "Featurettes",
    "Music": "Featurettes",
    "DeletedScene": "Deleted Scenes",
    "Trailer": "Trailers",
    "Interview": "Interviews",
    "Scene": "Scenes",
    "Short": "Shorts",
}
OTHER = "Other"

# An extra type's word at a name's end, which the folder already says (Will,
# 2026-12-03: "stripping the category from the filename is okay because the
# file has been placed into its category directory"). Jellyfin cuts some of
# these from a name itself (`CleanStrings` in its NamingOptions), so dropping
# them first has both servers show the same name.
# Matched from the name's start too, so a name that is nothing but a type of
# two words, "Deleted Scenes", is all of it and kept, not cut to "Deleted".
_TYPE_WORD = re.compile(
    r"(?:^|[\s._-]+)(trailers?|samples?|featurettes?|deleted[\s._-]*scenes?|scenes?"
    r"|clips?|interviews?|shorts?|extras?|other|behind[\s._-]*the[\s._-]*scenes"
    r"|deleted)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Extra:
    """One disc title the planner files as an extra, and the TheDiscDB label
    join found for it; None where there is none, or where corroborate found
    it calls the title something no extra is."""

    title: DiscTitle
    label: Label | None = None


@dataclass(frozen=True)
class Named:
    extra: Extra
    folder: str
    # The file's name without its extension.
    stem: str
    # The Matroska segment title, which equals the level-50 TITLE tag.
    segment_title: str
    tags: list[TargetTags]

    @property
    def label(self) -> Label | None:
        """TheDiscDB's label it was named by; None for the fallback."""
        return self.extra.label


@dataclass(frozen=True)
class Naming:
    named: list[Named]
    # Why the plan goes to review, if it does; the names are given regardless.
    conflicts: list[str]


def dvd_seconds(title: DvdTitle) -> int:
    """A DVD disc title's length as MakeMKV, and so TheDiscDB, gives it: each
    cell's whole seconds of the IFO's clock, summed (E33). On The Princess
    Bride's image it gives TheDiscDB's lengths exactly, the feature's 23 s
    short of what plays."""
    scale = SCALE[title.fps]
    return sum(math.floor(cell.seconds / scale + 1e-9) for cell in title.cells)


def _without_type_word(name: str) -> str:
    shorter = _TYPE_WORD.sub("", name).rstrip(" ._-")
    return shorter or name


def name_extras(
    movie: Movie,
    volume_label: str | None,
    extras: list[Extra],
    taken: frozenset[str] = frozenset(),
) -> Naming:
    """Name one disc's extras, each by its label where it has one. `taken`
    is the paths, from the film's folder, already filed there, as a second
    disc's are.

    Raises `names.UnwritableName` for a name nothing of which the share can
    hold."""
    disc_label = names.component(volume_label or "DISC")
    conflicts: list[str] = []

    # A TheDiscDB label's name repeated on the disc takes each disc title's
    # number.
    stems: dict[str, int] = {}
    for extra in extras:
        if extra.label is not None:
            stem = _without_type_word(names.fold(extra.label.name))
            stems[stem.lower()] = stems.get(stem.lower(), 0) + 1

    named = []
    for extra in extras:
        found = extra.label
        if found is not None:
            folder = FOLDERS.get(found.type, OTHER)
            stem = _without_type_word(names.fold(found.name))
            if stems[stem.lower()] > 1:
                stem = f"{stem} ({extra.title.number})"
            segment_title = found.name
        else:
            folder = OTHER
            stem = f"{disc_label}_{extra.title.number}"
            segment_title = stem
        stem = names.component(stem)
        named.append(
            Named(
                extra=extra,
                folder=folder,
                stem=stem,
                segment_title=segment_title,
                tags=extra_tags(movie, segment_title, found),
            )
        )

    # Two names that meet, on this disc or with one filed before.
    paths: dict[str, Named] = {}
    for one in named:
        path = f"{one.folder}/{one.stem}".lower()
        if path in paths or path in {p.lower() for p in taken}:
            conflicts.append(f"{one.folder}/{one.stem}: two extras by one name")
        paths[path] = one
    return Naming(named=named, conflicts=conflicts)


def extra_tags(movie: Movie, name: str, label: Label | None) -> list[TargetTags]:
    """An extra's tags (Will, 2026-12-03): its film at 70, COLLECTION, as an
    episode carries its show, so the film's ids are never read as the
    extra's own; the extra at 50, MOVIE, its extra name and, where a
    TheDiscDB label gave it, the label's type."""
    film = {"TITLE": movie.title}
    if movie.imdb_id:
        film["IMDB"] = movie.imdb_id
    film["TMDB"] = f"movie/{movie.id}"
    own = {"TITLE": name}
    if label is not None:
        own["CONTENT_TYPE"] = label.type
    return [
        TargetTags(level=70, type="COLLECTION", simple=film),
        TargetTags(level=50, type="MOVIE", simple=own),
    ]
