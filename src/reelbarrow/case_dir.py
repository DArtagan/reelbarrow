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
file. A file of other evidence under the same name, or one that isn't a
case, is never written over (`SharedName`).

The same evidence planned again is written again only where its plan
differs: a release whose rules plan it otherwise. So a case not carried
out always holds the latest code's plan of its evidence, with the version
and time that made it, and replay and a person read what today's code
decides, not what an older one did. Planned again alike, it is left as it
was.

Once carried out, a case is never written again: carrying its plan out
changes the share, and so the evidence the next plan of its manifest is
made from, which has another name.
"""

import os
from pathlib import Path

from pydantic import ValidationError

from reelbarrow.atomic import write_atomically
from reelbarrow.case import Case, case_name
from reelbarrow.model import ServiceError


class SharedName(Exception):
    """A file at a case's name that isn't the same plan: a case of other
    evidence, one already carried out, or a file that isn't a case. The case
    isn't written, so none is lost unseen."""


def path(folder: Path, case: Case) -> Path:
    """Where the case folder keeps a case."""
    return unit(folder, case.source, case.id) / case_name(case.hash)


def unit(folder: Path, source: str, id: str) -> Path:
    """The case folder's folder for one manifest's unit: its cases, by
    hash."""
    return folder / f"{source}-{id}"


class Unreadable(ServiceError):
    """The case folder couldn't be read, or holds a file that isn't what
    its name says. Not an answer, as a service that doesn't answer isn't:
    the manifest is left unplanned, and the next run asks again."""


def carried_out(folder: Path, source: str, id: str) -> list[Case]:
    """Every case of the unit whose plan was carried out, as the case folder
    holds them, in order by name. None where the unit has no folder.

    Each file's case is read whole and named by its own hash: a file whose
    contents don't match its name isn't taken for that case."""
    found = []
    try:
        files = sorted(unit(folder, source, id).glob("reelbarrow-*.json"))
        for file in files:
            case = _read(file)
            if case.result is not None:
                found.append(case)
    except OSError as error:
        raise Unreadable(f"the case folder, {source} {id}: {error}") from error
    return found


def filed(folder: Path, hash: str) -> Case:
    """The case named `hash` in `folder`, a unit's folder of cases, carried
    out. Raises `Unreadable` where there is none, it wasn't carried out, or
    its contents aren't its name's."""
    file = folder / case_name(hash)
    try:
        case = _read(file)
    except OSError as error:
        raise Unreadable(f"the filing's case {file}: {error}") from error
    if case.result is None:
        raise Unreadable(f"{file} wasn't carried out")
    return case


def _read(file: Path) -> Case:
    """The case in `file`, which must be named by its own hash."""
    try:
        case = Case.read(file.read_bytes())
    except ValidationError as error:
        raise Unreadable(
            f"{file} isn't a case: {error.error_count()} errors"
        ) from error
    if file.name != case_name(case.hash):
        raise Unreadable(f"{file} holds the case {case_name(case.hash)}")
    return case


def keep(folder: Path, case: Case) -> bool:
    """Write a case into the case folder: a plan just made, or, with its
    outcome, a plan just carried out, which replaces its plan's file.
    A plan made again from the same evidence replaces the file only where
    the plan differs. False where nothing was written; SharedName where
    the file there is anything else."""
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
    if found.hashed != case.hashed:
        raise SharedName(
            f"{target} holds {found.source} {found.id}'s case, planned "
            f"{found.planned.isoformat()}, of other evidence under the same "
            f"name, so {case.source} {case.id}'s isn't written"
        )
    if found.result is not None:
        raise SharedName(f"{target} was carried out already, as {found.result}")
    if case.result is None and case.plan == found.plan:
        # The same plan, made again: planned at another time, or by another
        # version, neither of which changes what it decided.
        return False
    _write(target, case.to_bytes())
    return True


def _write(target: Path, content: bytes) -> None:
    """Atomically, so an interruption leaves the plan's file as it was."""
    os.makedirs(target.parent, exist_ok=True)
    write_atomically(target.parent, target.name, content)
