"""The library as it stands on the share: the client behind
`interfaces.Library`, which reads and never writes."""

import os
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from reelbarrow.manifest import ShareRef
from reelbarrow.model import PathState


class ShareLibrary:
    """The library as it stands on the share."""

    def __init__(self, video_root: Path, movies: str) -> None:
        self.video_root = video_root
        self.movies = movies

    def movie_folders(self) -> list[str]:
        top = ShareRef(path=self.movies).resolve(self.video_root)
        return sorted(p.name for p in top.iterdir() if p.is_dir())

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
