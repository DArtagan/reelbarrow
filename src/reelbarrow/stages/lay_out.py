"""Lay out: the film's name, and the operations that file it, in the
executor's order.

The feature's edit, then folders with `raw/`'s ignore markers, then renames,
then sidecars, then leftovers (*Target layout*, in the design); their
targets, stat'd in the library; and where the filing's record goes.
"""

from dataclasses import dataclass
from pathlib import PurePosixPath

from reelbarrow import disc_record, names
from reelbarrow.analyse import File, Folder
from reelbarrow.disc_record import (
    DiscRecord,
    FiledFrom,
    FiledRaw,
    FiledRef,
    FiledTitle,
    Film,
)

# Stat'd while laying out, until the gatherer reads the library's paths as a
# need: the one interface this stage imports, which
# `tests/test_planner_imports.py` names.
from reelbarrow.interfaces import Library
from reelbarrow.manifest import Manifest, RawForm
from reelbarrow.model import (
    DeleteFolder,
    Edit,
    MakeFolder,
    Operation,
    PathState,
    Rename,
    Rule,
    Sidecar,
    Step,
    TargetTags,
    Write,
)
from reelbarrow.stages import Checks, minutes
from reelbarrow.stages.classify import Feature
from reelbarrow.stages.join import DiscIdentity, Leftovers
from reelbarrow.tmdb import Movie

# Kodi's names, which every player that reads artwork reads (*Sidecars and
# embedded metadata*). Each is written where TMDB or fanart.tv has it.
ARTWORK = (
    "poster.jpg",
    "fanart.jpg",
    "clearlogo.png",
    "clearart.png",
    "landscape.jpg",
    "disc.png",
)
# Kept out of Jellyfin's and Kodi's scans; the library's .plexignore covers
# Plex's.
IGNORE_MARKERS = (".ignore", ".nomedia")


@dataclass(frozen=True)
class Layout:
    operations: list[Operation]
    # Where the executor writes the filing's record; None: nowhere.
    record: str | None
    # Every library path the operations write, as the library has it now.
    paths: list[PathState]


def lay_out(
    job: Manifest,
    movie: Movie,
    feature: Feature,
    completed: Folder | None,
    raw_source: list[File],
    identity: DiscIdentity | None,
    manifest_sha256: str,
    library: Library,
    movies: str,
) -> Step[Layout]:
    """`raw_source` is the feature's raw MKVs, which are filed only under a
    disc's `identity`; without one they are left where they are."""
    check = Checks()
    empty = Layout(operations=[], record=None, paths=[])
    if movie.year is None:
        return Step(empty)
    title = names.fold(movie.title)
    try:
        if not title.strip(". "):
            raise names.UnwritableName(
                f"nothing of {movie.title!r} can be written to the share"
            )
        film = names.component(f"{title} ({movie.year})")
    except names.UnwritableName as error:
        check(Rule.NAME, False, str(error))
        return Step(empty, check.checks)
    check(Rule.NAME, True, f"{film!r}, from TMDB's {movie.title!r}")
    operations, targets, record = _operations(
        job,
        movie,
        film,
        movies,
        completed,
        feature,
        raw_source if identity is not None else [],
        identity,
        manifest_sha256,
    )
    unmarked = unmarked_raw(operations)
    check(
        Rule.IGNORE_MARKERS,
        not unmarked,
        "every raw/ filed into has .ignore before anything moves in"
        if not unmarked
        else f"raw/ without .ignore first: {', '.join(unmarked)}",
    )
    states = [library.stat(path) for path in targets]
    there = [state.path for state in states if state.present]
    filed = _already_filed(library, film, movie.id)
    check(
        Rule.LIBRARY,
        not there and not filed,
        f"already there: {', '.join(there)}"
        if there
        else (
            f"the library already holds {film} or TMDB {movie.id}"
            if filed
            else f"{film} isn't in the library"
        ),
    )
    return Step(
        Layout(operations=operations, record=record, paths=states), check.checks
    )


def lay_out_leftovers(leftovers: Leftovers) -> Layout:
    """A failed job's empty folders, each deleted, deepest first. There is
    nothing filed, so no library path and no place for a record: the report
    is the account."""
    operations: list[Operation] = [
        DeleteFolder(
            path=path,
            reason="the failed job's folder, empty"
            if path == folder.path
            else "inside the failed job's folder, empty",
        )
        for folder in leftovers.folders
        for path in _deepest_first(folder)
    ]
    return Layout(operations=operations, record=None, paths=[])


def unmarked_raw(operations: list[Operation]) -> list[str]:
    """Each `raw/` a rename moves into before its `.ignore` is written.

    Jellyfin keeps what it has indexed: a raw MKV it scanned without `.ignore`
    stayed a film after the marker came, through rescans and its library
    recreated (E52). So the marker is written before the first file moves
    in, and a plan that wouldn't do so isn't carried out."""
    marked: set[str] = set()
    unmarked: list[str] = []
    for op in operations:
        if isinstance(op, Write) and PurePosixPath(op.path).name == ".ignore":
            marked.add(str(PurePosixPath(op.path).parent))
        elif isinstance(op, Rename):
            parts = PurePosixPath(op.target).parts
            if "raw" in parts:
                raw = str(PurePosixPath(*parts[: parts.index("raw") + 1]))
                if raw not in marked and raw not in unmarked:
                    unmarked.append(raw)
    return unmarked


def _already_filed(library: Library, film: str, tmdb_id: int) -> bool:
    """A folder for this film by its name or its TMDB id: filing into it is
    case 9, folding, which isn't planned yet."""
    tag = f"{{tmdb-{tmdb_id}}}"
    return any(
        name == film or name.startswith(f"{film} {{") or name.endswith(tag)
        for name in library.movie_folders()
    )


def _operations(
    job: Manifest,
    movie: Movie,
    film: str,
    movies: str,
    completed: Folder | None,
    feature: Feature,
    raw_source: list[File],
    identity: DiscIdentity | None,
    manifest_sha256: str,
) -> tuple[list[Operation], list[str], str | None]:
    """The operations, in the order the executor carries them out; their
    target paths; and where the filing's record goes.

    The feature is edited where ARM left it, before anything moves: an edit
    that fails or is interrupted can leave the file's own metadata damaged,
    never its streams, and there it stops the filing with the library
    untouched and the damage out of Plex's sight. Every folder is made before
    anything moves, so once anything has, the disc's folder is there for the
    record of what was done."""
    assert job.disc is not None
    transcode = feature.copy.transcode
    folder = f"{movies}/{film} {{tmdb-{movie.id}}}"
    target = f"{folder}/{film}{PurePosixPath(transcode.path).suffix}"
    runtime = f"TMDB's {movie.runtime} min"
    filing_record = None
    edits: list[Operation] = [
        Edit(
            path=transcode.path,
            reason="the feature's identity"
            + (" and its subtitles' flags" if feature.subtitles else "")
            + ", inside the file",
            title=movie.title,
            tags=feature_tags(movie),
            subtitles=feature.subtitles,
        )
    ]
    folders: list[Operation] = [
        MakeFolder(path=folder, reason=f"{movie.title}'s folder, TMDB {movie.id}"),
    ]
    renames: list[Operation] = [
        Rename(
            source=transcode.path,
            target=target,
            reason=f"the feature: {minutes(transcode.video.duration)} against {runtime}"
            if transcode.video
            else "the feature",
        ),
    ]
    sidecars: list[Operation] = [
        Write(
            path=f"{folder}/movie.nfo",
            sidecar=Sidecar.MOVIE_NFO,
            reason="the identification, for players other than Plex",
            content={"tmdb_id": movie.id, "imdb_id": movie.imdb_id},
        ),
        *(
            Write(
                path=f"{folder}/{name}",
                sidecar=Sidecar.ARTWORK,
                reason="artwork, where TMDB or fanart.tv has it",
                content={"tmdb_id": movie.id, "kind": PurePosixPath(name).stem},
            )
            for name in ARTWORK
        ),
    ]
    # A folder is a leftover only once every file in it has moved.
    leftovers: list[Operation] = []
    if completed is not None and [f.path for f in completed.files] == [transcode.path]:
        leftovers += _emptied(completed, "the job's completed folder")
    if raw_source:
        assert identity is not None
        label = names.component(job.disc.label or "DVD")
        raw = f"{folder}/raw"
        disc = f"{raw}/{label} {{{identity.folder_id}}}"
        filing_record = f"{disc}/{record_name(job.source, job.id)}"
        folders += [
            MakeFolder(path=raw, reason="raw copies, one folder for each disc"),
            # Before anything is moved in: Jellyfin keeps what it has indexed,
            # so a raw MKV it scans without .ignore stays a film (E52).
            *(
                Write(
                    path=f"{raw}/{marker}",
                    sidecar=Sidecar.IGNORE_MARKER,
                    reason="keeps the raw copies out of players' scans",
                )
                for marker in IGNORE_MARKERS
            ),
            MakeFolder(path=disc, reason=f"disc {job.disc.label}, {identity.detail}"),
        ]
        # Paired by content, so known by its MKV: a job from before the raw
        # copy's record has no disc number for it.
        filed = [
            FiledTitle(
                extracted=FiledRef(path=source.name),
                transcode=FiledRef(path=f"../../{PurePosixPath(target).name}"),
            )
            for source in raw_source
        ]
        disc_json = DiscRecord(
            schema=1,
            from_=FiledFrom(
                source=job.source, id=job.id, manifest_sha256=manifest_sha256
            ),
            films=[Film(tmdb_id=movie.id, imdb_id=movie.imdb_id)],
            disc=identity.disc,
            raw=FiledRaw(form=RawForm.MKV_TITLES),
            titles=filed,
        )
        renames += [
            Rename(
                source=source.path,
                target=f"{disc}/{source.name}",
                reason="the feature's source, written while the job ran",
            )
            for source in raw_source
        ]
        sidecars.append(
            Write(
                path=f"{disc}/{disc_record.FILENAME}",
                sidecar=Sidecar.DISC_JSON,
                reason="the disc, the film, the job, and which raw title became "
                "which file",
                content=disc_json.to_json(),
            )
        )
        source_folder = PurePosixPath(raw_source[0].path).parent
        leftovers += [
            DeleteFolder(
                path=str(source_folder), reason="the job's raw folder, emptied"
            )
        ]
    operations = edits + folders + renames + sidecars + leftovers
    targets = [
        path
        for op in operations
        for path in (
            [op.path]
            if isinstance(op, MakeFolder | Write)
            else [op.target]
            if isinstance(op, Rename)
            else []
        )
    ]
    if filing_record is not None:
        targets.append(filing_record)
    return operations, targets, filing_record


def feature_tags(movie: Movie) -> list[TargetTags]:
    """A feature's tags, by Matroska's tagging specification, all about the
    film: its title, its release date, and both ids, TMDB's prefixed by its
    kind as the specification requires.

    The title is TMDB's, not the folder's name for the film: a tag holds any
    Unicode, where a name on the share is folded to ASCII."""
    simple = {"TITLE": movie.title}
    if movie.release_date:
        simple["DATE_RELEASED"] = movie.release_date
    if movie.imdb_id:
        simple["IMDB"] = movie.imdb_id
    simple["TMDB"] = f"movie/{movie.id}"
    return [TargetTags(level=50, type="MOVIE", simple=simple)]


def record_name(source: str, id: str) -> str:
    """The filing record's name: one a unit, so several units filed into one
    disc's folder never meet."""
    return f"filing-{source}-{id}.json"


def _emptied(folder: Folder, what: str) -> list[DeleteFolder]:
    """A folder the plan empties, and those under it, deepest first."""
    return [
        DeleteFolder(
            path=path,
            reason=f"{what}, emptied"
            if path == folder.path
            else f"inside {what}, emptied",
        )
        for path in _deepest_first(folder)
    ]


def _deepest_first(folder: Folder) -> list[str]:
    """A folder's path and those of the folders under it, deepest first, the
    order they can be removed in."""
    under = sorted(
        (f.path for f in folder.folders), key=lambda p: p.count("/"), reverse=True
    )
    return [*under, folder.path]
