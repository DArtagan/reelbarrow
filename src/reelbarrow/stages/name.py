"""Name: each kept copy's place in the film's folder and what is set inside
it, one namer for each role (*The planner's structure*, in the design).

The feature takes the film's name, folded from TMDB's. An extra takes the
name `reelbarrow.extras` gives it (by its TheDiscDB label or by the
fallback), in its extra type's folder (*Extras*). Every extra of the disc is
named at once: a name repeated on the disc, or two names that meet, are only
seen together.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow import extras, names
from reelbarrow.model import Check, FilmKey, Role, Rule, Step, SubtitleFlags, TargetTags
from reelbarrow.stages import Checks
from reelbarrow.stages.classify import Classified
from reelbarrow.stages.join import Copy
from reelbarrow.tmdb import Movie

# Subtitle events a minute (*Subtitle flags*): a full track at least this
# many, a forced-only one at most the other. The full tracks of four DVD
# transcodes ran 7.5 to 16.7 and Shrek the Third's forced-only track 0.01
# (E44). A forced track between the two goes to review.
FULL_SUBTITLES = 5.0
FORCED_ONLY_SUBTITLES = 1.0


@dataclass(frozen=True)
class Placement:
    """One copy, where it is filed and what it is given inside."""

    copy: Copy
    role: Role
    # From the film's folder.
    path: str
    # The Matroska segment title, and the tags, set by the copy's edit.
    title: str
    tags: list[TargetTags]
    subtitles: list[SubtitleFlags]
    # TheDiscDB's label it was named by, for a person: None for the fallback.
    label: str | None = None


@dataclass(frozen=True)
class Placed:
    # Whose folder they are placed in; its feature takes its name.
    film: FilmKey
    placements: list[Placement]


def film_key(movie: Movie) -> Step[FilmKey | None]:
    """The film as the library knows it, its name folded from TMDB's; None
    where it can't have one."""
    check = Checks()
    if movie.year is None:
        return Step(None)
    title = names.fold(movie.title)
    try:
        if not title.strip(". "):
            raise names.UnwritableName(
                f"nothing of {movie.title!r} can be written to the share"
            )
        film = FilmKey(names.component(f"{title} ({movie.year})"), movie.id)
    except names.UnwritableName as error:
        check(Rule.NAME, False, str(error))
        return Step(None, check.checks)
    check(Rule.NAME, True, f"{film.name!r}, from TMDB's {movie.title!r}")
    return Step(film, check.checks)


def name(
    classified: list[Classified], movie: Movie, volume_label: str | None
) -> Step[Placed | None]:
    check = Checks()
    film = check.take(film_key(movie))
    if film is None:
        return Step(None, check.checks)

    # Each copy filed is edited: it must be Matroska to carry its identity,
    # and its forced subtitle tracks are judged (*Subtitle flags*).
    for one in classified:
        check.extend(_matroska(one.copy))
    subtitles = {one.copy.name: check.take(_subtitles(one.copy)) for one in classified}

    placements = []
    for one in classified:
        if one.role is not Role.FEATURE:
            continue
        path = f"{film.name}{_suffix(one.copy)}"
        check(Rule.NAME, True, path, path=one.copy.transcode.path)
        placements.append(
            Placement(
                copy=one.copy,
                role=one.role,
                path=path,
                title=movie.title,
                tags=feature_tags(movie),
                subtitles=subtitles[one.copy.name],
            )
        )
    found = [one for one in classified if one.role is Role.EXTRA]
    if found:
        placements += check.take(_extras(found, movie, volume_label, subtitles))
    return Step(Placed(film=film, placements=placements), check.checks)


def _extras(
    found: list[Classified],
    movie: Movie,
    volume_label: str | None,
    subtitles: dict[str, list[SubtitleFlags]],
) -> Step[list[Placement]]:
    check = Checks()
    unnumbered = [one for one in found if one.copy.title is None]
    for one in unnumbered:
        check(
            Rule.NAME,
            False,
            "no disc title to name it by, as it isn't paired",
            path=one.copy.transcode.path,
        )
    if unnumbered:
        return Step([], check.checks)
    given = [
        extras.Extra(one.copy.title, one.copy.label)
        for one in found
        if one.copy.title is not None
    ]
    naming = extras.name_extras(movie, volume_label, given)
    if naming.unwritable:
        for index, why in naming.unwritable.items():
            check(Rule.NAME, False, why, path=found[index].copy.transcode.path)
        return Step([], check.checks)
    placements = [
        Placement(
            copy=one.copy,
            role=one.role,
            path=f"{named.folder}/{named.stem}{_suffix(one.copy)}",
            title=named.segment_title,
            tags=named.tags,
            subtitles=subtitles[one.copy.name],
            label=None
            if named.label is None
            else f"TheDiscDB's {named.label.type} {named.label.name!r}",
        )
        for one, named in zip(found, naming.named, strict=True)
    ]
    for index, placement in enumerate(placements):
        conflict = naming.conflicts.get(index)
        if conflict is None:
            check(
                Rule.NAME,
                True,
                f"{placement.path}, "
                + (
                    f"by {placement.label}"
                    if placement.label
                    else "by its disc title's number"
                ),
                path=placement.copy.transcode.path,
            )
            continue
        met = [f"{placements[other].copy.name} is named" for other in conflict.others]
        if conflict.filed:
            met.append("one filed is named")
        check(
            Rule.NAME,
            False,
            f"{placement.path}, as {' and '.join(met)}: two extras by one name",
            path=placement.copy.transcode.path,
        )
    return Step(placements, check.checks)


def _suffix(copy: Copy) -> str:
    return PurePosixPath(copy.transcode.path).suffix


def feature_tags(movie: Movie) -> list[TargetTags]:
    """A feature's tags, by Matroska's tagging specification, all about the
    film: its title, its release date, and both ids. TMDB's id is prefixed by
    its kind, as the specification requires.

    The title is TMDB's, not the folder's name for the film: a tag holds any
    Unicode, where a name on the share is folded to ASCII."""
    simple = {"TITLE": movie.title}
    if movie.release_date:
        simple["DATE_RELEASED"] = movie.release_date
    if movie.imdb_id:
        simple["IMDB"] = movie.imdb_id
    simple["TMDB"] = f"movie/{movie.id}"
    return [TargetTags(level=50, type="MOVIE", simple=simple)]


def _matroska(copy: Copy) -> list[Check]:
    check = Checks()
    suffix = _suffix(copy)
    check(
        Rule.MATROSKA,
        suffix.lower() == ".mkv",
        "Matroska, so it can carry its identity"
        if suffix.lower() == ".mkv"
        else f"{suffix or 'of no type'}, which isn't tagged",
        path=copy.transcode.path,
    )
    return check.checks


def _subtitles(copy: Copy) -> Step[list[SubtitleFlags]]:
    """A copy's forced subtitle tracks that are full ones, to be forced no
    longer (*Subtitle flags*). A full track's events run through the film,
    where a forced-only track holds the few lines a viewer needs whatever
    they chose. Only a forced track is judged, and one whose events fall
    between the two rates sends the plan to review. ARM forced a DVD's
    extras' full tracks as it did its feature's, so every copy filed is
    judged, its check naming it."""
    check = Checks()
    path = copy.transcode.path
    counted = copy.video.subtitle_events
    if counted is None:
        check(Rule.SUBTITLES, False, "its subtitles weren't counted", path=path)
        return Step([], check.checks)
    length = copy.video.duration / 60
    flags: list[SubtitleFlags] = []
    judged: list[str] = []
    unsure = False
    for number, (track, events) in enumerate(counted, 1):
        if not track.forced:
            continue
        rate = events / length if length else 0.0
        measured = f"{events:,} events, {rate:.1f} a minute"
        what = f"s{number} {track.language or 'und'} {track.codec or '?'}, {measured}"
        if rate >= FULL_SUBTITLES:
            flags.append(
                SubtitleFlags(
                    track=number,
                    forced=False,
                    reason=f"a full track, forced: {measured}",
                )
            )
            judged.append(f"{what}: a full track, forced")
        elif rate <= FORCED_ONLY_SUBTITLES:
            judged.append(f"{what}: forced-only, left as it is")
        else:
            unsure = True
            judged.append(
                f"{what}: neither {FULL_SUBTITLES:g} a minute or more, as a full"
                f" track has, nor {FORCED_ONLY_SUBTITLES:g} or fewer"
            )
    count = len(counted)
    check(
        Rule.SUBTITLES,
        not unsure,
        "; ".join(judged)
        if judged
        else f"{count} subtitle track{'' if count == 1 else 's'}, none forced",
        path=path,
    )
    return Step(flags, check.checks)
