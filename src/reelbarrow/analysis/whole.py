"""A file's bytes, hashed whole: what makes two raw images interchangeable.

Two images of one disc are the same copy only where every byte is: a
content hash is of the sizes alone (`content_hash`), so it can't tell one
image read cleanly from another with a sector misread. ARM's rips of one
disc give the same image byte for byte (*Pinky and the Brain* D2, jobs 76,
77, and 90; *Von Ryan's Express*, jobs 145 and 153), so a re-rip's image is
found equal to a filed one by this, and the filed one stays.
"""

import hashlib
from pathlib import Path

from reelbarrow.analysis.tools import AnalysisError

# Read in large pieces: an image is several gigabytes, on a share over SMB.
CHUNK = 8 << 20


def sha256(path: Path) -> str:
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
