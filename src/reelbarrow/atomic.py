"""A file replaced whole, for the writers that keep a folder of their own
outside the executor's `Writer`: the manifest exporter's `--out`, and the
case folder (`tests/test_write_guard.py` names them).

`Writer.write` isn't this. It writes only under the video root, never over a
file, and is refused in dry run. These writers replace a file a reader may be
reading, and write in dry run too.
"""

import os
import uuid
from pathlib import Path

# Hidden, and matching neither a manifest's nor a case's glob, so a scanner
# never picks up a file that is still being written.
TEMP_PREFIX = ".reelbarrow-"
TEMP_SUFFIX = ".tmp"


def write_atomically(folder: Path, name: str, content: bytes) -> None:
    """Replace `folder/name` with `content` so that a reader sees the old file
    or the new one, never part of either, and an interruption leaves the old.

    The temporary file is created with mode 0666 less the umask, as an ordinary
    file would be, rather than tempfile's 0600, which a reader running as
    another user couldn't open.
    """
    temp = folder / f"{TEMP_PREFIX}{name}.{uuid.uuid4().hex}{TEMP_SUFFIX}"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(content)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temp, folder / name)
    except BaseException:
        temp.unlink(missing_ok=True)
        raise


def remove_stale_temporaries(folder: Path) -> None:
    """Remove temporary files a killed writer left behind. Only this
    module's own, by their prefix and suffix."""
    for temp in folder.glob(f"{TEMP_PREFIX}*{TEMP_SUFFIX}"):
        temp.unlink(missing_ok=True)
