"""A film's extras: the folder each files into, its extra name, and its tags.

An extra name comes from the TheDiscDB label of the entry matching its disc
title, where there is one, otherwise from the fallback (*Extras*, in the
design). Plex and Jellyfin show an extra's file name, not its Matroska
segment title or tags, so the file name is the name a person sees; the
tags carry the unfolded name and the film's ids for other readers.

Which disc titles are extras, and pairing each with its raw copy, are the
planner's; this names the extras it is given, all of one disc at once, since
a name repeated on the disc and two names that meet are only seen together.
"""

import math
import re
from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow import names
from reelbarrow.analysis.dvd import SCALE
from reelbarrow.analysis.dvd import Title as DvdTitle
from reelbarrow.model import TargetTags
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
# A type that says the disc title is no extra: a second film, or another version of
# the feature (case 6). The planner found an extra, so the two disagree.
NOT_AN_EXTRA = frozenset({"MainMovie", "Episode"})
# TheDiscDB keeps whole seconds, cut rather than rounded: Dredd's 00452.mpls
# plays 867.909 s and is 0:14:27 there. So a disc title agrees when its length,
# cut the same way, is within a second.
LENGTH_TOLERANCE = 1

# An extra type's word at a name's end, which the folder already says (Will,
# 2026-12-03: "stripping the category from the filename is okay because the
# file has been placed into its category directory"). Jellyfin cuts some of
# these from a name itself (`CleanStrings` in its NamingOptions), so dropping
# them first has both servers show the same name.
_TYPE_WORD = re.compile(
    r"[\s._-]+(trailers?|samples?|featurettes?|deleted[\s._-]*scenes?|scenes?"
    r"|clips?|interviews?|shorts?|extras?|other|behind[\s._-]*the[\s._-]*scenes"
    r"|deleted)$",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Extra:
    """One disc title the planner files as an extra, by what is known of it.

    Its number is the disc's own where known, `disc_title` or `playlist`, else
    `extracted`, the MKV MakeMKV made of it. `seconds` is its length as
    TheDiscDB counts it (`dvd_seconds`, or a Blu-ray playlist's), and `clips`
    a Blu-ray playlist's clips, which find an entry TheDiscDB lists by clip.
    """

    disc_title: int | None = None
    playlist: str | None = None
    extracted: str | None = None
    seconds: float | None = None
    clips: tuple[str, ...] = ()

    @property
    def number(self) -> str:
        """The disc title's number, named for its numbering."""
        if self.disc_title is not None:
            return f"disc_title_{self.disc_title}"
        if self.playlist is not None:
            return f"playlist_{PurePosixPath(self.playlist).stem}"
        if self.extracted is not None:
            # MakeMKV's `<its name for the disc>-<segment>_t<NN>`: the part
            # after the last `-` is its numbering, and follows the label.
            return PurePosixPath(self.extracted).stem.rsplit("-", 1)[-1]
        raise ValueError("an extra is known by its disc number or its MKV")


@dataclass(frozen=True)
class Named:
    extra: Extra
    folder: str
    # The file's name without its extension.
    stem: str
    # The Matroska segment title, which equals the level-50 TITLE tag.
    segment_title: str
    tags: list[TargetTags]
    # TheDiscDB's label it was named by; None for the fallback.
    label: Label | None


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


def _listed(extra: Extra, labels: dict[str, Label]) -> Label | None:
    """The label of the entry listing an extra's disc title by number: a DVD
    title number, else a Blu-ray playlist, else the one clip it plays."""
    if extra.disc_title is not None:
        # TheDiscDB numbers a DVD's titles `01`, `02`.
        by_number = {int(s): label for s, label in labels.items() if s.isdigit()}
        return by_number.get(extra.disc_title)
    if extra.playlist is None:
        return None
    # The playlist's own entry first: a clip it plays may also be listed, as
    # something else. A playlist of several clips is none of them.
    if extra.playlist.lower() in labels:
        return labels[extra.playlist.lower()]
    if len(extra.clips) == 1:
        return labels.get(f"{extra.clips[0]}.m2ts".lower())
    return None


def label_for(extra: Extra, labels: dict[str, Label]) -> Label | None:
    """The TheDiscDB label for an extra: the entry matching its disc title in
    number and in length."""
    label = _listed(extra, labels)
    if label is None or extra.seconds is None:
        return None
    if abs(label.seconds - math.floor(extra.seconds)) > LENGTH_TOLERANCE:
        return None
    return label


def _without_type_word(name: str) -> str:
    shorter = _TYPE_WORD.sub("", name).rstrip(" ._-")
    return shorter or name


def name_extras(
    movie: Movie,
    volume_label: str | None,
    extras: list[Extra],
    labels: dict[str, Label] | None,
    taken: frozenset[str] = frozenset(),
) -> Naming:
    """Name one disc's extras. `labels` are the disc's TheDiscDB labels, by
    entry source, as its release records agree; None when it isn't known;
    `taken` the paths, from the film's folder, already filed there, as a
    second disc's are."""
    disc_label = names.component(volume_label or "DISC")
    conflicts: list[str] = []
    chosen: list[tuple[Extra, Label | None]] = []
    for extra in extras:
        found = label_for(extra, labels or {})
        if found is not None and found.type in NOT_AN_EXTRA:
            conflicts.append(
                f"{extra.number}: TheDiscDB calls it {found.type} "
                f"{found.name!r}, and it was found to be an extra"
            )
            found = None
        chosen.append((extra, found))

    # A TheDiscDB label's name repeated on the disc takes each disc title's
    # number.
    stems: dict[str, int] = {}
    for _, found in chosen:
        if found is not None:
            stem = _without_type_word(names.fold(found.name))
            stems[stem.lower()] = stems.get(stem.lower(), 0) + 1

    named = []
    for extra, found in chosen:
        if found is not None:
            folder = FOLDERS.get(found.type, OTHER)
            stem = _without_type_word(names.fold(found.name))
            if stems[stem.lower()] > 1:
                stem = f"{stem} ({extra.number})"
            segment_title = found.name
        else:
            folder = OTHER
            stem = f"{disc_label}_{extra.number}"
            segment_title = stem
        stem = names.component(stem)
        named.append(
            Named(
                extra=extra,
                folder=folder,
                stem=stem,
                segment_title=segment_title,
                tags=extra_tags(movie, segment_title, found),
                label=found,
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
