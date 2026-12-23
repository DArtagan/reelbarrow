"""The library as it stands on the share: the client behind
`interfaces.Library`, which reads and never writes."""

import os
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from reelbarrow import intake
from reelbarrow.analyse import Entry, File, Folder
from reelbarrow.manifest import ShareRef
from reelbarrow.model import FilmFolders, PathState


def holds_film(folder: str, name: str, tmdb_id: int) -> bool:
    """Whether a film library's folder, by its name, holds this film: named
    for it, with or without an id in braces, or tagged with its TMDB id.
    Filing into such a folder is situation 9, folding, which isn't planned
    yet."""
    return (
        folder == name
        or folder.startswith(f"{name} {{")
        or folder.endswith(f"{{tmdb-{tmdb_id}}}")
    )


def film_folders(
    movies: str, folders: Iterable[str], name: str, tmdb_id: int
) -> FilmFolders:
    """The answer to which of `folders`, the film library's folders by name,
    hold this film: each as a share path."""
    return FilmFolders(
        name=name,
        tmdb_id=tmdb_id,
        folders=[
            str(PurePosixPath(movies) / folder)
            for folder in sorted(folders)
            if holds_film(folder, name, tmdb_id)
        ],
    )


class ShareLibrary:
    """The library as it stands on the share."""

    def __init__(self, video_root: Path, movies: str) -> None:
        self.video_root = video_root
        self.movies = movies

    def film_folders(self, name: str, tmdb_id: int) -> FilmFolders:
        top = ShareRef(path=self.movies).resolve(self.video_root)
        folders = [p.name for p in top.iterdir() if p.is_dir()]
        return film_folders(self.movies, folders, name, tmdb_id)

    def listing(self, path: str) -> Folder | None:
        """A library folder and everything under it, as intake walks a
        job's folders: each entry's size and time, no media read. None
        where it isn't there."""
        resolved = ShareRef(path=path).resolve(self.video_root)
        try:
            top = os.stat(resolved, follow_symlinks=False)
        except FileNotFoundError:
            return None
        folders: list[Entry] = []
        files: list[File] = []
        for share, found, is_folder in intake.walk(self.video_root, path):
            when = datetime.fromtimestamp(found.st_mtime, UTC)
            if is_folder:
                folders.append(Entry(path=share, mtime=when))
            else:
                files.append(File(path=share, mtime=when, size=found.st_size))
        return Folder(
            path=path,
            mtime=datetime.fromtimestamp(top.st_mtime, UTC),
            folders=folders,
            files=files,
        )

    def stat(self, path: str) -> PathState:
        try:
            stat = os.stat(self.video_root / PurePosixPath(path), follow_symlinks=False)
        except FileNotFoundError:
            return PathState(path=path, present=False)
        return PathState(
            path=path,
            present=True,
            size=stat.st_size,
            mtime=datetime.fromtimestamp(stat.st_mtime, UTC),
        )
