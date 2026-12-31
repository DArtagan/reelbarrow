"""Files' bytes, hashed whole: what makes two raw copies interchangeable.

Two images of one disc are the same copy only where every byte is: a
content hash is of the sizes alone (`content_hash`), so it can't tell one
image read cleanly from another with a sector misread. ARM's rips of one
disc give the same image byte for byte (E73, in the design), so a re-rip's
image is found equal to a filed one by this, and the filed one stays.

A Blu-ray backup is a folder of files, hashed as one (`folder_hash`). The
disc's own hash table, which MakeMKV keeps in `MAKEMKV/AACS/`, can't check a
backup once it is made: it is of the encrypted clips, and the backup's are
decrypted. So a filed backup is known good by being the same, byte for byte,
as one MakeMKV checked as it copied.
"""

import hashlib
import json
from collections.abc import Iterable
from pathlib import Path

from reelbarrow.analysis.tools import AnalysisError

# Read in large pieces: an image is several gigabytes, on a share over SMB.
CHUNK = 8 << 20


def file_hash(path: Path) -> str:
    """The SHA-256 of `path`'s bytes. Reads the whole file. A read that
    fails part way is the file's, an `AnalysisError`, so its unit goes to
    review rather than the run stopping."""
    digest = hashlib.sha256()
    try:
        with path.open("rb") as file:
            while piece := file.read(CHUNK):
                digest.update(piece)
    except OSError as error:
        raise AnalysisError(f"{path.name} couldn't be read whole: {error}") from error
    return digest.hexdigest()


def folder_hash(root: Path, files: Iterable[str]) -> str:
    """One SHA-256 over `files`, each by its path from `root` and its bytes:
    equal, two folders hold the same files under the same names. Reads every
    file whole."""
    hashed = [[name, file_hash(root / name)] for name in sorted(files)]
    canonical = json.dumps(hashed, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode()).hexdigest()
