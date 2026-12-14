"""The case folder, `REELBARROW_CASE_DIR`: a case for every plan made, in dry
run too, so the corpus `reelbarrow replay` plans again is kept from the first
plan on.

It is written wherever it is set, the video root included (Will,
2026-12-14), so this module writes outside the executor's `Writer`, and dry
run doesn't stop it: it holds reelbarrow's own account of its plans, never
the library. `tests/test_write_guard.py` allows this module and no other to
write there.

A case is `<folder>/<source>-<id>/reelbarrow-<hash>.json` (`path`). Its name
is its evidence's hash, so planning the same evidence again names the same
file, which is compared rather than written again. A file of other evidence
under the same name, or one that isn't a case, is never written over
(`SharedName`). A case's file is written twice at most: once when its plan
is made, and once when carrying the plan out changes the share, which also
changes the evidence the next plan of its manifest is made from, so that
plan has another name.
"""

import os
import uuid
from pathlib import Path

from pydantic import ValidationError

from reelbarrow.executor import Case, case_name

# A temporary file's prefix: hidden, and not a case's name.
TEMP_PREFIX = ".reelbarrow-writing-"


class SharedName(Exception):
    """A file at a case's name that isn't the same plan: a case of other
    evidence, one already carried out, or a file that isn't a case. The case
    isn't written, so none is lost unseen."""


def path(folder: Path, case: Case) -> Path:
    """Where the case folder keeps a case."""
    return folder / f"{case.source}-{case.id}" / case_name(case.hash)


def keep(folder: Path, case: Case) -> bool:
    """Write a case into the case folder: a plan just made, or, with its
    outcome, a plan just carried out, which replaces its plan's file.
    False where a plan made is there already, made again from the same
    evidence; SharedName where the file there is anything else."""
    target = path(folder, case)
    try:
        data = target.read_bytes()
    except FileNotFoundError:
        _write(target, case.to_bytes())
        return True
    try:
        found = Case.read(data)
    except ValidationError as error:
        raise SharedName(
            f"{target} can't be read as a case, so {case.source} {case.id}'s "
            f"isn't written: {error.error_count()} errors"
        ) from error
    if found.evidence != case.evidence:
        raise SharedName(
            f"{target} holds {found.source} {found.id}'s case, planned "
            f"{found.planned.isoformat()}, of other evidence under the same "
            f"name, so {case.source} {case.id}'s isn't written"
        )
    if found.result is not None:
        raise SharedName(f"{target} was carried out already, as {found.result}")
    if case.result is None:
        # The same plan, made again: planned at another time, or by another
        # version, neither of which is evidence.
        return False
    _write(target, case.to_bytes())
    return True


def _write(target: Path, content: bytes) -> None:
    """A temporary file in the same folder, renamed over the case's name, so
    a reader sees the old file or the new one, never part, and an
    interruption leaves the plan as it was."""
    os.makedirs(target.parent, exist_ok=True)
    temp = target.parent / f"{TEMP_PREFIX}{uuid.uuid4().hex}"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
    try:
        view = memoryview(content)
        while view:
            view = view[os.write(fd, view) :]
        os.fsync(fd)
        os.close(fd)
        fd = -1
        os.replace(temp, target)
    except BaseException:
        if fd >= 0:
            os.close(fd)
        os.unlink(temp)
        raise
