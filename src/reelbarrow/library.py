"""The library as it stands on the share: the client behind
`interfaces.Library`, which reads and never writes."""

from pathlib import Path

from reelbarrow.analyse import Folder, measure
from reelbarrow.manifest import ShareRef
from reelbarrow.model import FilmKey


class ShareLibrary:
    """The library as it stands on the share."""

    def __init__(self, video_root: Path, movies: str) -> None:
        self.video_root = video_root
        self.movies = movies

    def entries(self, key: FilmKey) -> list[Folder]:
        """Every folder of the film library holding the film
        (`FilmKey.matches`), each walked as a job's folders are
        (`analyse.measure.folder`): its entries' sizes and times, no media
        read. In order by path; usually none."""
        top = ShareRef(path=self.movies).resolve(self.video_root)
        names = sorted(p.name for p in top.iterdir() if p.is_dir())
        return [
            measure.folder(self.video_root, f"{self.movies}/{name}")
            for name in names
            if key.matches(name)
        ]
