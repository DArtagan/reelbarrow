"""The case folder, `REELBARROW_CASE_DIR`: a case for every plan made, in dry
run too, so the corpus `reelbarrow replay` plans again is kept from the first
plan on.

It is written wherever it is set, the video root included (Will,
2026-12-14), so this module writes outside the executor's `Writer`, and dry
run doesn't stop it: it holds reelbarrow's own account of its plans, never
the library. `tests/test_write_guard.py` allows this module and no other to
write there.

A case is `<dir>/<source>-<id>/reelbarrow-<hash>.json`. Its name is its
evidence's hash, so planning the same evidence again names the same file,
which is compared rather than written again. A file of different evidence
under the same name is two cases sharing 60 bits of hash, and the plan's
case isn't written over it (`SharedName`). A case is rewritten once, when
its plan is carried out and changes the share, atomically, so an
interruption leaves the plan as it was.
"""

import os
import uuid
from pathlib import Path

from pydantic import ValidationError

from reelbarrow.executor import Case, case_name

# A temporary file's prefix: hidden, and not a case's name.
TEMP_PREFIX = ".reelbarrow-writing-"


class SharedName(Exception):
    """A file at a case's name holds other evidence, or can't be read as a
    case: the case isn't written, and no case is lost unseen."""


class CaseDir:
    def __init__(self, folder: Path) -> None:
        self.folder = folder

    def path(self, case: Case) -> Path:
        return self.folder / f"{case.source}-{case.id}" / case_name(case.hash)

    def _found(self, case: Case, path: Path) -> Case | None:
        """The case already at its name, if any; SharedName where it isn't
        this case's evidence."""
        try:
            data = path.read_bytes()
        except FileNotFoundError:
            return None
        try:
            found = Case.read(data)
        except ValidationError as error:
            raise SharedName(
                f"{path} can't be read as a case, so {case.source} {case.id}'s "
                f"isn't written: {error.error_count()} errors"
            ) from error
        if found.evidence() != case.evidence():
            raise SharedName(
                f"{path} holds {found.source} {found.id}'s case, planned "
                f"{found.planned.isoformat()}, of other evidence under the same "
                f"name, so {case.source} {case.id}'s isn't written"
            )
        return found

    def planned(self, case: Case) -> bool:
        """Keep a plan made; False where its case was already there, the same
        evidence planned before."""
        path = self.path(case)
        if self._found(case, path) is not None:
            return False
        self._write(path, case.to_bytes())
        return True

    def carried_out(self, case: Case) -> Path:
        """Rewrite a plan's case with what carrying it out did. A case
        already carried out is never rewritten: carrying a plan out changes
        the share, so the next plan of its manifest has another name."""
        path = self.path(case)
        found = self._found(case, path)
        if found is not None and found.result is not None:
            raise SharedName(f"{path} was carried out already, as {found.result}")
        self._write(path, case.to_bytes())
        return path

    def _write(self, path: Path, content: bytes) -> None:
        """A temporary file in the same folder, renamed over the case's
        name, so a reader sees the old file or the new one, never part."""
        os.makedirs(path.parent, exist_ok=True)
        temp = path.parent / f"{TEMP_PREFIX}{uuid.uuid4().hex}"
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        try:
            view = memoryview(content)
            while view:
                view = view[os.write(fd, view) :]
            os.fsync(fd)
            os.close(fd)
            fd = -1
            os.replace(temp, path)
        except BaseException:
            if fd >= 0:
                os.close(fd)
            os.unlink(temp)
            raise
