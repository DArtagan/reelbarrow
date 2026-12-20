"""Lay out: the operations that file what name placed, in the executor's
order (*Target layout*, in the design): each copy's edit, then the folders
with `raw/`'s ignore markers, then the renames, the sidecars, and the
leftovers.

It needs the library's state of every path the operations write, and its
folders for the film, which the case records with the rest of the
evidence, and the executor asks again before filing.
"""

from pathlib import PurePosixPath

from reelbarrow import disc_record, names
from reelbarrow.analyse import Folder
from reelbarrow.disc_record import (
    DiscRecord,
    FiledFrom,
    FiledRaw,
    FiledRef,
    FiledTitle,
    Film,
)
from reelbarrow.manifest import Disc, Manifest, RawForm, TitleReason
from reelbarrow.model import (
    DeleteFile,
    DeleteFolder,
    Edit,
    MakeFolder,
    Operation,
    Rename,
    Role,
    Rule,
    Sidecar,
    Step,
    Write,
)
from reelbarrow.needs import Answers, LibraryFolders, LibraryPath
from reelbarrow.stages import Checks, minutes
from reelbarrow.stages.join import (
    EXTRACTED,
    STAMP,
    DiscIdentity,
    Joined,
    Leftovers,
    RawCopy,
)
from reelbarrow.stages.name import Placed, Placement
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


def lay_out(
    job: Manifest,
    movie: Movie,
    placed: Placed,
    joined: Joined,
    answers: Answers,
    movies: str,
) -> Step[list[Operation] | None]:
    """The raw copy is filed only under a disc's identity, with every copy
    paired with its disc title and placed; otherwise it is left where it
    is, and the checks that failed say why.

    Needs the state of every library path the operations write, and the
    library's folders for the film, all at once; None until they are
    answered."""
    operations, targets = _operations(job, movie, placed, joined, movies)
    film = placed.film
    folders = LibraryFolders(film, movie.id)
    paths = [LibraryPath(path) for path in targets]
    missing = answers.missing(frozenset([folders, *paths]))
    if missing:
        return Step(None, needs=missing)
    check = Checks()
    for raw, marked in ignore_markers(operations).items():
        check(
            Rule.IGNORE_MARKERS,
            marked,
            ".ignore written before anything moves in"
            if marked
            else "something moves in before .ignore is written",
            path=raw,
        )
    states = [answers[path] for path in paths]
    there = [state.path for state in states if state.present]
    answer = answers[folders]
    check(
        Rule.LIBRARY,
        not there and not answer.folders,
        f"already there: {', '.join(there)}"
        if there
        else (
            f"the library already holds {film} or TMDB {movie.id}: "
            + ", ".join(answer.folders)
            if answer.folders
            else f"{film} isn't in the library"
        ),
    )
    return Step(operations, check.checks)


def lay_out_leftovers(leftovers: Leftovers) -> list[Operation]:
    """A failed job's empty folders, each deleted, deepest first. There is
    nothing filed, so no library path and no place in the library for a
    case."""
    return [
        DeleteFolder(
            path=path,
            reason="the failed job's folder, empty"
            if path == folder.path
            else "inside the failed job's folder, empty",
        )
        for folder in leftovers.folders
        for path in _deepest_first(folder)
    ]


def ignore_markers(operations: list[Operation]) -> dict[str, bool]:
    """Each `raw/` a rename moves into, and whether its `.ignore` is written
    before the first rename into it.

    Jellyfin keeps what it has indexed: a raw MKV it scanned without `.ignore`
    stayed a film after the marker came, through rescans and its library
    recreated (E52). So the marker is written before the first file moves
    in, and a plan that wouldn't do so isn't carried out."""
    marked: set[str] = set()
    found: dict[str, bool] = {}
    for op in operations:
        if isinstance(op, Write) and PurePosixPath(op.path).name == ".ignore":
            marked.add(str(PurePosixPath(op.path).parent))
        elif isinstance(op, Rename):
            parts = PurePosixPath(op.target).parts
            if "raw" in parts:
                raw = str(PurePosixPath(*parts[: parts.index("raw") + 1]))
                found.setdefault(raw, raw in marked)
    return found


def _operations(
    job: Manifest,
    movie: Movie,
    placed: Placed,
    joined: Joined,
    movies: str,
) -> tuple[list[Operation], list[str]]:
    """The operations, in the order the executor carries them out, and their
    target paths.

    Each copy is edited where ARM left it, before anything moves: an edit
    that fails or is interrupted can leave the file's own metadata damaged,
    never its streams, and there it stops the filing with the library
    untouched and the damage out of Plex's sight. Every folder is made before
    anything moves, so once anything has, the film's folder is there for the
    case, the account of what was done."""
    assert job.disc is not None
    folder = f"{movies}/{placed.film} {{tmdb-{movie.id}}}"
    placements = placed.placements
    edits: list[Operation] = [
        Edit(
            path=p.copy.transcode.path,
            reason=f"the {p.role}'s identity"
            + (" and its subtitles' flags" if p.subtitles else "")
            + ", inside the file",
            title=p.title,
            tags=p.tags,
            subtitles=p.subtitles,
        )
        for p in placements
    ]
    folders: list[Operation] = [
        MakeFolder(path=folder, reason=f"{movie.title}'s folder, TMDB {movie.id}"),
    ]
    folders += [
        MakeFolder(
            path=f"{folder}/{kind}",
            reason="extras of one extra type, where Plex and Jellyfin look for them",
        )
        for kind in dict.fromkeys(
            str(PurePosixPath(p.path).parent)
            for p in placements
            if p.role is Role.EXTRA
        )
    ]
    renames: list[Operation] = [
        Rename(
            source=p.copy.transcode.path,
            target=f"{folder}/{p.path}",
            reason=_why(p, movie),
        )
        for p in placements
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
    completed = joined.completed
    moved = {p.copy.transcode.path for p in placements}
    if completed is not None and {f.path for f in completed.files} == moved:
        leftovers += _emptied(completed, "the job's completed folder")

    identity = joined.identity
    raw = joined.raw
    every_copy = {c.transcode.path for c in joined.copies} == moved
    if (
        raw is not None
        and isinstance(identity, DiscIdentity)
        and joined.paired
        and every_copy
    ):
        label = names.component(job.disc.label or "DISC")
        raw_folder = f"{folder}/raw"
        disc = f"{raw_folder}/{label} {{{identity.folder_id}}}"
        folders += [
            MakeFolder(path=raw_folder, reason="raw copies, one folder for each disc"),
            # Before anything is moved in: Jellyfin keeps what it has indexed,
            # so a raw MKV it scans without .ignore stays a film (E52).
            *(
                Write(
                    path=f"{raw_folder}/{marker}",
                    sidecar=Sidecar.IGNORE_MARKER,
                    reason="keeps the raw copies out of players' scans",
                )
                for marker in IGNORE_MARKERS
            ),
            MakeFolder(path=disc, reason=f"disc {job.disc.label}, {identity.detail}"),
        ]
        if raw.form is RawForm.BLURAY_BACKUP:
            moves, titles, filed_raw, stamps = _backup(job, raw, disc, placements)
        elif raw.form is RawForm.DVD_IMAGE:
            moves, titles, filed_raw, stamps = _image(job, raw, disc, placements)
        else:
            moves, titles, filed_raw, stamps = _mkvs(disc, placements)
        renames += moves
        disc_json = DiscRecord(
            schema=1,
            from_=FiledFrom(source=job.source, id=job.id, manifest_sha256=job.sha256),
            films=[Film(tmdb_id=movie.id, imdb_id=movie.imdb_id)],
            disc=_disc(job, identity),
            raw=filed_raw,
            titles=titles,
        )
        sidecars.append(
            Write(
                path=f"{disc}/{disc_record.FILENAME}",
                sidecar=Sidecar.DISC_JSON,
                reason="the disc, the film, the job, and which raw title became "
                "which file",
                content=disc_json.to_json(),
            )
        )
        leftovers += stamps
        leftovers.append(
            DeleteFolder(path=raw.folder.path, reason="the job's raw folder, emptied")
        )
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
    return operations, targets


def _why(placement: Placement, movie: Movie) -> str:
    duration = minutes(placement.copy.video.duration)
    if placement.role is Role.FEATURE:
        return f"the feature: {duration} against TMDB's {movie.runtime} min"
    return f"an extra, {duration}, named by " + (
        placement.label or "its disc title's number, TheDiscDB labelling none"
    )


def _mkvs(
    disc: str, placements: list[Placement]
) -> tuple[list[Operation], list[FiledTitle], FiledRaw, list[Operation]]:
    """MKVs written while the job ran: each the source of one copy, moved
    into the disc's folder. Paired by content, so known by its MKV: a job
    from before the raw copy's record has no disc number for it."""
    moves: list[Operation] = []
    titles: list[FiledTitle] = []
    for p in placements:
        source = p.copy.source
        assert source is not None
        moves.append(
            Rename(
                source=source.path,
                target=f"{disc}/{source.name}",
                reason="the feature's source, written while the job ran"
                if p.role is Role.FEATURE
                else f"{p.copy.name}'s source, written while the job ran",
            )
        )
        titles.append(
            FiledTitle(
                extracted=FiledRef(path=source.name),
                transcode=FiledRef(path=f"../../{p.path}"),
            )
        )
    return moves, titles, FiledRaw(form=RawForm.MKV_TITLES), []


def _backup(
    job: Manifest, raw: RawCopy, disc: str, placements: list[Placement]
) -> tuple[list[Operation], list[FiledTitle], FiledRaw, list[Operation]]:
    """A Blu-ray backup filed whole (*Target layout*). Its folders move into
    the disc's folder. Its `arm-job.json` (the raw copy's record from before
    the manifest held it) is a leftover, since `disc.json` supersedes it.
    The titles are the manifest's, each transcode at the path it is filed
    at."""
    assert job.raw is not None
    assert job.titles is not None
    moves: list[Operation] = []
    stamps: list[Operation] = []
    for path in raw.top:
        name = PurePosixPath(path).name
        if name == STAMP:
            stamps.append(
                DeleteFile(
                    path=path,
                    reason="the raw copy's record from before the manifest held "
                    "it, which disc.json supersedes",
                )
            )
            continue
        moves.append(
            Rename(
                source=path,
                target=f"{disc}/{name}",
                reason={
                    "BDMV": "the disc's backup",
                    "MAKEMKV": "the disc's backup: what MakeMKV moved aside to "
                    "decrypt it",
                }.get(name, "the disc's backup: its certificates"),
            )
        )
    filed = {p.copy.transcode.path: f"../../{p.path}" for p in placements}
    titles = []
    for title in job.titles:
        recorded = title.model_dump(
            mode="json", exclude_unset=True, exclude={"extracted"}
        )
        if title.transcode is not None:
            recorded["transcode"] = {"path": filed[title.transcode.path]}
        titles.append(FiledTitle.model_validate(recorded))
    filed_raw = FiledRaw.model_validate(
        job.raw.model_dump(mode="json", exclude_unset=True, exclude={"folder", "image"})
    )
    return moves, titles, filed_raw, stamps


def _image(
    job: Manifest, raw: RawCopy, disc: str, placements: list[Placement]
) -> tuple[list[Operation], list[FiledTitle], FiledRaw, list[Operation]]:
    """A DVD image filed whole (*Target layout*): the image moves into the
    disc's folder. `titles/`, the MKVs MakeMKV extracted from it, is a
    leftover, since the image holds each of them (join's pairing says so of
    every one), and so is a stamp, which `disc.json` supersedes. The titles
    are the manifest's, each known by its `disc_title`, which opens it in
    the image, with no `extracted`, as `titles/` is gone."""
    assert job.raw is not None
    assert job.raw.image is not None
    assert job.titles is not None
    image = job.raw.image.path
    name = PurePosixPath(image).name
    moves: list[Operation] = [
        Rename(source=image, target=f"{disc}/{name}", reason="the disc's image")
    ]
    extracted = f"{raw.folder.path}/{EXTRACTED}"
    leftovers: list[Operation] = [
        DeleteFile(
            path=f.path,
            reason="a title MakeMKV extracted from the image, which holds it",
        )
        for f in raw.files
        if f.path.startswith(f"{extracted}/")
    ]
    leftovers += [
        DeleteFolder(
            path=path,
            reason="the titles MakeMKV extracted, emptied"
            if path == extracted
            else "inside the titles MakeMKV extracted, emptied",
        )
        for path in _deepest_first_under(raw.folder, extracted)
    ]
    leftovers += [
        DeleteFile(
            path=path,
            reason="the raw copy's record from before the manifest held it, "
            "which disc.json supersedes",
        )
        for path in raw.top
        if PurePosixPath(path).name == STAMP
    ]
    filed = {p.copy.transcode.path: f"../../{p.path}" for p in placements}
    titles = []
    for title in job.titles:
        recorded = title.model_dump(
            mode="json", exclude_unset=True, exclude={"extracted"}
        )
        if title.transcode is not None:
            recorded["transcode"] = {"path": filed[title.transcode.path]}
        elif "transcode" not in title.model_fields_set:
            # A title of stills, its absence unrecorded: pairing found it
            # one, and nothing else leaves a recorded title without either.
            recorded |= {"transcode": None, "reason": TitleReason.STILLS.value}
        titles.append(FiledTitle.model_validate(recorded))
    filed_raw = FiledRaw.model_validate(
        job.raw.model_dump(mode="json", exclude_unset=True, exclude={"folder"})
        | {"image": {"path": name}}
    )
    return moves, titles, filed_raw, leftovers


def _deepest_first_under(folder: Folder, top: str) -> list[str]:
    """`top`, a folder inside `folder`, and the folders under it, deepest
    first; none where `folder` holds no `top`."""
    if top not in {f.path for f in folder.folders}:
        return []
    under = [f.path for f in folder.folders if f.path.startswith(f"{top}/")]
    under.sort(key=lambda p: p.count("/"), reverse=True)
    return [*under, top]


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


def _disc(job: Manifest, identity: DiscIdentity) -> Disc:
    """The disc as `disc.json` records it: the manifest's, with the content
    hash it is filed under, which the raw copy may have given where the
    manifest recorded none. Built, not copied, so it is validated."""
    recorded = job.disc or Disc()
    fields = recorded.model_dump(exclude_unset=True)
    if identity.content_hash:
        fields["thediscdb_content_hash"] = identity.content_hash
    return Disc.model_validate(fields)
