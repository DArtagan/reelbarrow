"""Replay: cases planned again on today's code, from their recorded inputs
alone, and compared with the plan each recorded or with a baseline's.

`reelbarrow replay` (`cli._replay`) uses it in four steps:

    files = case_files([Path("cases")])         # the case files to replay
    document = replay(files, Code.running())     # what `--json` writes
    print(render(document))                      # the report
    status = 1 if failed(document) else 0

`export(case, folder, video_root)` writes one case as a test fixture. It is
the one write replay makes, and it refuses a folder inside the video root.

A case is planned again exactly as the gatherer planned it (`replan`): by
the gatherer's loop, with the same answerers, each given a recording of
the case in place of its source. Each need is answered from the case:

- TMDB and TheDiscDB answer from the case's replies (`RecordedTmdb`,
  `RecordedTheDiscDb`).
- The library answers from the plan's basis (`RecordedLibrary`). It says
  which of its folders hold the film from `library.films`, and a path's
  state from `paths`. A path inside a folder recorded absent is absent.
  So is a path in a folder for the film where the library answered none.

A question the case can't answer raises `Unanswerable`, and replay reports
the case failed, naming what was asked. A rule that reads something no case
recorded shows up that way, never as a guess. Replay asks no provider and
reads and writes nothing on the share.

Two plans are compared as JSON (`compared`): checks are matched by rule and
path (`compare_checks`), operations by what each acts on
(`compare_operations`), and the basis by path (`compare_basis`). Only the
two plans being equal as canonical JSON makes a case `same`: matching
explains a difference and can't hide one. Each case is in one class
(`Verdict`). The report (`render`) is a view of the document `--json`
writes whole, and reads nothing else.
"""

import json
import re
import traceback
from collections import Counter, defaultdict, deque
from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path, PurePosixPath
from typing import Any

from pydantic import ValidationError

from reelbarrow import answerers
from reelbarrow import plan as planner
from reelbarrow.executor import Case
from reelbarrow.gather import Gatherer
from reelbarrow.library import holds_film
from reelbarrow.model import Basis, FilmFolders, Gate, PathState, Plan, Rule
from reelbarrow.needs import Evidence
from reelbarrow.thediscdb import Reply
from reelbarrow.tmdb.client import Recorded

# A case's file: in the case folder or a film's, by its hash, or a fixture's.
CASE_FILE = re.compile(r"reelbarrow-(?P<hash>[a-z2-7]{12})\.json")
FIXTURE_FILE = "reelbarrow.json"
# Above this many operations added, or removed, the report counts them by
# kind before listing them, and `--brief` keeps only the count.
MANY = 10


class Unanswerable(Exception):
    """A question the case holds no answer to, raised by `RecordedTmdb`,
    `RecordedTheDiscDb`, and `RecordedLibrary`.

    `service` is who was asked (`tmdb`, `thediscdb`, or `library`),
    `request` is what was asked, and `detail` says it in a sentence. The
    first two become the failure's `asked` in `--json`.
    """

    def __init__(self, service: str, request: str, detail: str) -> None:
        super().__init__(detail)
        self.service = service
        self.request = request
        self.detail = detail


class RecordedTmdb(Recorded):
    """TMDB for the planner, answering from a case's replies alone.

    Construct it with `case.replies.tmdb`, the replies keyed by request.
    A request it doesn't hold raises `Unanswerable`, since that is a gap in
    the case. It is not the `TmdbError` of `Recorded`, which marks a
    test's mistake.
    """

    def get(self, request: str) -> Mapping[str, Any]:
        if request not in self._replies:
            raise Unanswerable(
                "tmdb", request, f"TMDB {request} is not among the case's replies"
            )
        return super().get(request)


class RecordedTheDiscDb:
    """TheDiscDB for the planner, answering from a case's replies alone.

    Its client asks, and keys its reply, in capitals. A reply is given as
    it was kept, so join judges it as it did then. A disc the case holds no
    reply for raises `Unanswerable`.
    """

    def __init__(self, replies: Mapping[str, dict]) -> None:
        self._replies = {key.upper(): body for key, body in replies.items()}

    def reply(self, content_hash: str) -> Reply:
        asked = content_hash.upper()
        if asked not in self._replies:
            raise Unanswerable(
                "thediscdb",
                asked,
                f"TheDiscDB's reply for {asked} is not among the case's replies",
            )
        return Reply(asked, self._replies[asked])


# One of `RecordedLibrary`'s ways to answer a path's state: the state and
# the words for how it was answered, or None where this way can't.
type _Answer = tuple[PathState, str] | None


class RecordedLibrary:
    """The library for the planner, answering from a plan's basis alone.

    Construct it with the basis of the plan the case recorded and the film
    library's folder (`Settings.movies`), whose paths the basis is written
    in. A question the basis can't answer raises `Unanswerable`. After
    planning, `answered_by` maps each path whose state was asked to the
    words for how it was answered, which `--json` reports.
    """

    def __init__(self, basis: Basis, movies: str) -> None:
        self._states = {state.path: state for state in basis.paths}
        self._films = basis.library.films if basis.library is not None else []
        self._movies = PurePosixPath(movies)
        self.answered_by: dict[str, str] = {}

    def film_folders(self, name: str, tmdb_id: int) -> FilmFolders:
        """The library's recorded answer for this film, by its `Title (Year)`
        name and TMDB id together. Raises `Unanswerable` if the basis holds
        no answer for exactly that pair."""
        for answer in self._films:
            if (answer.name, answer.tmdb_id) == (name, tmdb_id):
                return answer
        raise Unanswerable(
            "library",
            f"film folders for {name}, TMDB {tmdb_id}",
            f"the library's folders for {name} or TMDB {tmdb_id} are not among "
            "the case's answers",
        )

    def stat(self, path: str) -> PathState:
        """A path's state, by the first way the basis can answer it:

        - the path's own recorded state;
        - absent, inside a folder recorded absent;
        - absent, in a folder for a film the library answered no folders
          for, since it holds no such folder.

        Raises `Unanswerable` where none can.
        """
        for way in (self._recorded, self._inside_absent, self._in_film_without_any):
            answer = way(path)
            if answer is not None:
                state, how = answer
                self.answered_by[path] = how
                return state
        raise Unanswerable(
            "library", f"state of {path}", f"{path} is not among the case's paths"
        )

    def _recorded(self, path: str) -> _Answer:
        """The path's own state, as the basis recorded it."""
        state = self._states.get(path)
        return None if state is None else (state, "recorded")

    def _inside_absent(self, path: str) -> _Answer:
        """Absent, where a folder holding the path was recorded absent."""
        for folder in PurePosixPath(path).parents:
            state = self._states.get(str(folder))
            if state is not None and not state.present:
                return _absent(path), f"inside {folder}, recorded absent"
        return None

    def _in_film_without_any(self, path: str) -> _Answer:
        """Absent, where the path's top folder under the film library is
        one for a film the library answered no folders for."""
        under = PurePosixPath(path)
        if under == self._movies or not under.is_relative_to(self._movies):
            return None
        top = under.relative_to(self._movies).parts[0]
        for answer in self._films:
            if not answer.folders and holds_film(top, answer.name, answer.tmdb_id):
                how = f"a folder for {answer.name}, of which the library answered none"
                return _absent(path), how
        return None


def _absent(path: str) -> PathState:
    """A path's state when it isn't there."""
    return PathState(path=path, present=False)


def replan(case: Case, movies: str = "movies") -> tuple[Plan, dict[str, str]]:
    """Plan `case` again on today's code, from its recorded inputs alone.

    `movies` is the film library's folder, as `Settings.movies` names it.
    Returns the plan made and `RecordedLibrary.answered_by`, which maps
    each path whose state was asked to how it was answered. Raises
    `Unanswerable` for a question the case can't answer. Whatever else the
    planner raises is passed on.
    """
    library = RecordedLibrary(case.plan.basis, movies)
    recorded = answerers.sources(
        RecordedTmdb(case.replies.tmdb),
        RecordedTheDiscDb(case.replies.thediscdb),
        library,
    )
    gathered = Gatherer(recorded, movies).plan(Evidence(case.manifest, case.analysis))
    return gathered.planned.plan, library.answered_by


# --- Comparing two plans ---------------------------------------------------


def canonical(document: Any) -> str:
    """`document` as canonical JSON (sorted keys, no spaces), so two
    documents are equal exactly when their canonical strings are."""
    return json.dumps(document, sort_keys=True, separators=(",", ":"))


def normalised(document: dict) -> dict:
    """A plan's JSON written by other code (a baseline's), as today's
    `Plan` writes it. A field the old code didn't write takes its default,
    so it isn't reported as a difference. A plan today's code can't read,
    such as one naming a retired rule, is returned unchanged and compared
    as written."""
    try:
        return Plan.model_validate(document, extra="ignore").to_json()
    except ValidationError:
        return document


class Change(StrEnum):
    """How one part of a plan differs between the old plan and the new.
    It is the `change` of each check, operation, and basis path in
    `--json`, and the basis's `manifest_sha256` and `library`."""

    SAME = "same"
    CHANGED = "changed"
    ADDED = "added"
    REMOVED = "removed"


def _change(old: Any, new: Any) -> Change:
    """The change from `old` to `new`, where None is a side that lacks it."""
    if old is None:
        return Change.ADDED
    if new is None:
        return Change.REMOVED
    return Change.SAME if old == new else Change.CHANGED


def _fields(old: dict, new: dict, skip: Iterable[str] = ()) -> list[str]:
    """The keys whose values differ between `old` and `new`, sorted, other
    than those in `skip`. A key one side lacks differs if the other's
    value isn't None."""
    keys = (old.keys() | new.keys()) - set(skip)
    return sorted(key for key in keys if old.get(key) != new.get(key))


def _matched(
    old: Sequence[dict], new: Sequence[dict], key: Callable[[dict], Hashable]
) -> dict[int, int]:
    """Pair the items of two lists that `key` makes equal.

    Returns a map from each matched index in `new` to its index in `old`.
    An item of `new` takes the first unmatched item of `old` with its key,
    so several items with one key pair in order. Items left out of the map
    are unmatched.
    """
    waiting: defaultdict[Hashable, deque[int]] = defaultdict(deque)
    for index, item in enumerate(old):
        waiting[key(item)].append(index)
    return {
        index: waiting[key(item)].popleft()
        for index, item in enumerate(new)
        if waiting[key(item)]
    }


def _entry(
    old: dict | None,
    new: dict | None,
    matched_by: str | None,
    skip: Iterable[str] = (),
    placed: dict | None = None,
) -> dict:
    """One entry of a comparison, as `--json` writes it, for a check or an
    operation.

    Pass both sides for a matched pair: its `change` is `changed` if any
    field outside `skip` differs, and `same` otherwise. Pass None for the
    missing side of an unmatched item, which is `added` or `removed`.
    `matched_by` gives the words for how the pair was matched (None for an
    unmatched item). `placed` holds an operation's `position` and `moved`,
    which go before the two sides.
    """
    if old is None or new is None:
        change, fields = _change(old, new), []
    else:
        fields = _fields(old, new, skip)
        change = Change.CHANGED if fields else Change.SAME
    return {
        "change": change,
        "matched_by": matched_by,
        "fields": fields,
        **(placed or {}),
        "old": old,
        "new": new,
    }


def _check_key(check: dict) -> tuple:
    """What a check is matched by: its rule and its path."""
    return check["rule"], check.get("path")


def compare_checks(old: Sequence[dict], new: Sequence[dict]) -> list[dict]:
    """Compare two plans' `checks`, as JSON, and return one `_entry` for
    each check of either plan.

    Checks are matched by rule and path. Where a plan holds two with the
    same rule and path, they pair in order: a plan written before checks
    had paths can hold several checks of one rule. The new plan's checks
    come first, in its order, then those only the old plan held.
    """
    pairs = _matched(old, new, _check_key)
    used = set(pairs.values())
    skip = ("rule", "path")
    return [
        _entry(old[pairs[index]], check, _check_matched_by(check), skip)
        if index in pairs
        else _entry(None, check, None, skip)
        for index, check in enumerate(new)
    ] + [
        _entry(check, None, None, skip)
        for index, check in enumerate(old)
        if index not in used
    ]


def _check_matched_by(check: dict) -> str:
    """The words for how a matched check was matched, for `--json`."""
    return "rule and path" if check.get("path") else "rule"


def _identity(op: dict) -> tuple[tuple, str]:
    """An operation's identity for matching, and the words for it.

    Returns the key two operations are matched by and a description of
    that key for `--json`'s `matched_by`. A rename is matched by its
    source, a write by its sidecar and then the artwork's kind or the
    file's name, and any other operation by its path.
    """
    kind = op.get("op")
    if kind == "rename":
        return (kind, op.get("source")), "source"
    if kind == "write":
        content = op.get("content")
        if isinstance(content, dict) and "kind" in content:
            return (kind, op.get("sidecar"), content["kind"]), "sidecar and kind"
        name = PurePosixPath(op.get("path", "")).name
        return (kind, op.get("sidecar"), name), "sidecar and name"
    return (kind, op.get("path")), "path"


def compare_operations(old: Sequence[dict], new: Sequence[dict]) -> list[dict]:
    """Compare two plans' `operations`, as JSON, and return one `_entry`
    for each operation of either plan.

    Operations are matched by what each acts on (`_identity`). Where
    exactly one operation of a kind is left unmatched on each side, the two
    are matched as one changed. Each entry also has its 1-based `position`
    in each plan and whether it `moved`: matched, but outside the longest
    run of operations that kept their order. The new plan's operations come
    first, in its order, then those only the old plan held.
    """
    by_identity = _matched(old, new, lambda op: _identity(op)[0])
    pairs = {
        index: (old_index, _identity(new[index])[1])
        for index, old_index in by_identity.items()
    } | {
        index: (old_index, "only one left of its kind")
        for index, old_index in _one_left_of_a_kind(
            old, new, by_identity.values(), by_identity.keys()
        ).items()
    }
    used = {old_index for old_index, _ in pairs.values()}
    kept = _in_order(sorted((o, n) for n, (o, _) in pairs.items()))

    def placed(at_old: int | None, at_new: int | None) -> dict:
        # An entry's `position` and `moved`, from its 0-based indexes.
        return {
            "position": {
                "old": None if at_old is None else at_old + 1,
                "new": None if at_new is None else at_new + 1,
            },
            "moved": at_old is not None
            and at_new is not None
            and (at_old, at_new) not in kept,
        }

    def from_new(index: int, op: dict) -> dict:
        # The entry for the new plan's operation at `index`.
        if index not in pairs:
            return _entry(None, op, None, placed=placed(None, index))
        old_index, matched_by = pairs[index]
        return _entry(old[old_index], op, matched_by, placed=placed(old_index, index))

    return [from_new(index, op) for index, op in enumerate(new)] + [
        _entry(op, None, None, placed=placed(index, None))
        for index, op in enumerate(old)
        if index not in used
    ]


def _one_left_of_a_kind(
    old: Sequence[dict],
    new: Sequence[dict],
    used_old: Iterable[int],
    used_new: Iterable[int],
) -> dict[int, int]:
    """Pair the operations left unmatched that are the only one of their
    kind (`op`) left on each side.

    `used_old` and `used_new` are the indexes matched already. Returns a
    map from each paired index in `new` to its index in `old`.
    """

    def left(ops: Sequence[dict], used: Iterable[int]) -> dict[Any, list[int]]:
        # The indexes of the operations not yet matched, by kind.
        taken = set(used)
        by_kind: defaultdict[Any, list[int]] = defaultdict(list)
        for index, op in enumerate(ops):
            if index not in taken:
                by_kind[op.get("op")].append(index)
        return by_kind

    old_left, new_left = left(old, used_old), left(new, used_new)
    return {
        indexes[0]: old_left[kind][0]
        for kind, indexes in new_left.items()
        if len(indexes) == 1 and len(old_left.get(kind, [])) == 1
    }


def _in_order(pairs: Sequence[tuple[int, int]]) -> set[tuple[int, int]]:
    """The matched operations that kept their order.

    `pairs` are `(old index, new index)` pairs, sorted by old index. Returns
    the longest run of them whose new indexes also rise. Where several runs
    are longest, it returns the one that ends earliest and is built of the
    earliest pairs, so the same two plans always give the same run.
    """
    if not pairs:
        return set()
    length = [1] * len(pairs)
    before: list[int | None] = [None] * len(pairs)
    for i, (_, new) in enumerate(pairs):
        for j in range(i):
            if pairs[j][1] < new and length[j] + 1 > length[i]:
                length[i], before[i] = length[j] + 1, j
    end: int | None = length.index(max(length))
    run = set()
    while end is not None:
        run.add(pairs[end])
        end = before[end]
    return run


def compare_basis(
    old: dict, new: dict, answered_by: dict[str, str] | None = None
) -> dict:
    """Compare two plans' `basis`, as JSON.

    Returns the change to the manifest's hash, the change to the library's
    answer (`not recorded` if neither plan holds one), and an entry for
    each path of either basis, matched by path. `answered_by` is
    `replan`'s, and gives each new path's `answered_by`. A path it doesn't
    name was answered as `recorded`.
    """
    answered_by = answered_by or {}
    old_paths = {state["path"]: state for state in old.get("paths", [])}
    new_paths = {state["path"]: state for state in new.get("paths", [])}
    # New paths in their order, then those only the old plan held.
    every = dict.fromkeys([*new_paths, *old_paths])
    old_library, new_library = old.get("library"), new.get("library")
    return {
        "manifest_sha256": Change.SAME
        if old.get("manifest_sha256") == new.get("manifest_sha256")
        else Change.CHANGED,
        "library": "not recorded"
        if old_library is None and new_library is None
        else _change(old_library, new_library),
        "paths": [
            {
                "change": _change(old_paths.get(path), new_paths.get(path)),
                "old": old_paths.get(path),
                "new": new_paths.get(path),
                "answered_by": answered_by.get(path, "recorded")
                if path in new_paths
                else None,
            }
            for path in every
        ],
    }


# --- Cases and their classes -----------------------------------------------


class Verdict(StrEnum):
    """A replayed case's class, its `verdict` in `--json`.

    Each case is in exactly one. `failed` is decided first (by `replay_one`,
    when a case can't be planned again), then the rest in the order
    `verdict` tests them, so the counts add up to the cases replayed.
    """

    FAILED = "failed"
    TO_AUTOMATIC = "to_automatic"
    FROM_AUTOMATIC = "from_automatic"
    CHANGED = "changed"
    SAME = "same"
    NEW = "new"


# Every class, in the order the report counts them, with its words there.
COUNTED = {
    Verdict.TO_AUTOMATIC: "gate to automatic",
    Verdict.FROM_AUTOMATIC: "gate from automatic",
    Verdict.CHANGED: "plan changed",
    Verdict.SAME: "same",
    Verdict.FAILED: "failed",
    Verdict.NEW: "new",
}


def verdict(old: dict | None, new: dict) -> Verdict:
    """The class of a case planned again, from the old plan's JSON and the
    new's, where `old` is None if a baseline doesn't hold the case."""
    if old is None:
        return Verdict.NEW
    if canonical(old) == canonical(new):
        return Verdict.SAME
    automatic = Gate.AUTOMATIC.value
    if old.get("gate") != automatic and new.get("gate") == automatic:
        return Verdict.TO_AUTOMATIC
    if old.get("gate") == automatic and new.get("gate") != automatic:
        return Verdict.FROM_AUTOMATIC
    return Verdict.CHANGED


def case_files(paths: Iterable[Path]) -> list[Path]:
    """The case files to replay, from the paths given on the command line.

    A file is taken as it is, whatever its name. A folder is searched
    through for case files: `reelbarrow-<hash>.json`, and a fixture's
    `reelbarrow.json`. Each folder's are sorted by path.
    """
    found: list[Path] = []
    for path in paths:
        if path.is_dir():
            found += sorted(
                p
                for p in path.rglob("*.json")
                if CASE_FILE.fullmatch(p.name) or p.name == FIXTURE_FILE
            )
        else:
            found.append(path)
    return found


def _time(when: datetime | None) -> str | None:
    """A time as the report writes it, in UTC to the second."""
    if when is None:
        return None
    return when.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


class _Failed(Exception):
    """A case that couldn't be planned again. Raised inside `replay_one`,
    which reports `error` (built by `_error`) as the case's failure."""

    def __init__(self, error: dict) -> None:
        super().__init__(error["detail"])
        self.error = error


def replay_one(
    file: Path, baseline: dict[str, dict] | None = None, movies: str = "movies"
) -> dict:
    """Plan the case in `file` again and compare it, giving one entry of
    the document's `cases`.

    With no `baseline`, the new plan is compared with the plan the case
    recorded. Otherwise `baseline` maps each case's hash to its entry from
    an earlier run, whose new plan is compared with. `movies` is the film
    library's folder. A case that can't be read or planned again is not
    raised: it is returned with the verdict `failed` and an `error`.
    """
    named = CASE_FILE.fullmatch(file.name)
    result: dict[str, Any] = {
        "source": None,
        "id": None,
        "hash": named["hash"] if named else None,
        "file": str(file),
        "verdict": Verdict.FAILED.value,
        "written": None,
        "inputs": None,
        "gate": None,
        "checks": [],
        "operations": [],
        "basis": None,
        "plans": {"old": None, "new": None},
        "error": None,
    }
    try:
        case = _read(file)
        # Replay takes a file's name as its identity, never computing it
        # again; a fixture's file has no hash in its name.
        result |= _described(case, result["hash"] or case.hash)
        made, answered_by = _replanned(case, movies)
    except _Failed as failure:
        return result | {"error": failure.error}
    old = _old_plan(case, result["hash"], baseline)
    return result | compared(old, made.to_json(), answered_by)


def _read(file: Path) -> Case:
    """The case in `file`. Raises `_Failed` if it can't be read or isn't a
    case."""
    try:
        return Case.read(file.read_bytes())
    except OSError as error:
        raise _Failed(_error("unreadable", str(error))) from error
    except ValidationError as error:
        raise _Failed(_error("unreadable", _invalid(error))) from error


def _described(case: Case, named: str) -> dict:
    """What a case says of itself, for its entry: who wrote it and when,
    whether it was carried out, and how many replies it holds. `named` is
    the hash the entry is known by."""
    return {
        "source": case.source,
        "id": case.id,
        "hash": named,
        "written": {
            "version": case.version,
            "planned": _time(case.planned),
            "carried_out": None
            if case.result is None
            else {
                "result": case.result.value,
                "started": _time(case.started),
                "finished": _time(case.finished),
            },
        },
        "inputs": {
            "replies": {
                "tmdb": len(case.replies.tmdb),
                "thediscdb": len(case.replies.thediscdb),
            }
        },
    }


def _replanned(case: Case, movies: str) -> tuple[Plan, dict[str, str]]:
    """`replan`, with any failure raised as `_Failed`: `unanswerable` for
    a question the case can't answer, `planner_error` for anything else."""
    try:
        return replan(case, movies)
    except Unanswerable as error:
        asked = {"service": error.service, "request": error.request}
        raise _Failed(_error("unanswerable", error.detail, asked=asked)) from error
    except Exception as error:
        # Any failure of the planner is reported, and the rest replayed.
        raise _Failed(
            _error(
                "planner_error",
                f"{type(error).__name__}: {error}",
                trace="".join(traceback.format_exception(error)),
            )
        ) from error


def _old_plan(case: Case, named: str, baseline: dict[str, dict] | None) -> dict | None:
    """The JSON of the plan to compare with: the case's own plan, or with
    a baseline, that case's new plan there (found by `named`, its hash).
    Returns None if the baseline doesn't hold the case."""
    if baseline is None:
        return case.plan.to_json()
    planned = baseline.get(named, {}).get("plans", {}).get("new")
    return None if planned is None else normalised(planned)


def compared(
    old: dict | None, new: dict, answered_by: dict[str, str] | None = None
) -> dict:
    """Compare an old plan's JSON with a new one's, as one case's entry
    reports it.

    Returns the two plans, the case's `verdict`, and its `gate` on each
    side. Where there is an old plan, it also returns the comparison of
    their `checks`, `operations`, and `basis`. `old` is None for a case a
    baseline doesn't hold. `answered_by` is `replan`'s.
    """
    differences = (
        {}
        if old is None
        else {
            "checks": compare_checks(old.get("checks", []), new["checks"]),
            "operations": compare_operations(
                old.get("operations", []), new["operations"]
            ),
            "basis": compare_basis(old.get("basis", {}), new["basis"], answered_by),
        }
    )
    return {
        "plans": {"old": old, "new": new},
        "verdict": verdict(old, new).value,
        "gate": {"old": None if old is None else old.get("gate"), "new": new["gate"]},
        **differences,
    }


def _invalid(error: ValidationError) -> str:
    """Why a file isn't a case, in one line: the first validation error,
    and how many more there are."""
    first = error.errors()[0]
    where = ".".join(str(part) for part in first["loc"]) or "the document"
    count = error.error_count()
    more = f", and {count - 1} more" if count > 1 else ""
    return f"not a case: {where}: {first['msg']}{more}"


def _error(
    kind: str, detail: str, asked: dict | None = None, trace: str | None = None
) -> dict:
    """A failed case's `error`, as `--json` writes it. `kind` is
    `unreadable`, `unanswerable`, or `planner_error`."""
    return {"kind": kind, "asked": asked, "detail": detail, "traceback": trace}


@dataclass(frozen=True)
class Code:
    """The code a replay runs on, which the report's header names.

    `version` is reelbarrow's version, and `commit` is the short commit of
    the checkout it runs from (None where it isn't run from a checkout).
    `Code.running()` gives the code running now. A test passes fixed values,
    so the report doesn't change with the checkout.
    """

    version: str
    commit: str | None

    @classmethod
    def running(cls) -> "Code":
        """The code running now: the installed package's version, or
        `unknown`, and the commit of the checkout this module is in."""
        try:
            installed = version("reelbarrow")
        except PackageNotFoundError:
            installed = "unknown"
        return cls(installed, checkout_commit(Path(__file__).resolve().parents[2]))


def checkout_commit(root: Path) -> str | None:
    """The short commit checked out at `root`, or None if `root` isn't a
    checkout.

    It reads `.git` directly, without running git. It follows a
    worktree's `.git` file, a branch's ref, and `packed-refs`.
    """
    dot_git = root / ".git"
    try:
        if dot_git.is_file():
            pointer = dot_git.read_text().strip()
            git_dir = (root / pointer.removeprefix("gitdir:").strip()).resolve()
        else:
            git_dir = dot_git
        head = (git_dir / "HEAD").read_text().strip()
        if not head.startswith("ref:"):
            return head[:7]
        ref = head.removeprefix("ref:").strip()
        common = git_dir
        if (git_dir / "commondir").is_file():
            common = (git_dir / (git_dir / "commondir").read_text().strip()).resolve()
        for folder in (git_dir, common):
            if (folder / ref).is_file():
                return (folder / ref).read_text().strip()[:7]
        packed = common / "packed-refs"
        if packed.is_file():
            for line in packed.read_text().splitlines():
                sha, _, name = line.partition(" ")
                if name == ref:
                    return sha[:7]
    except OSError:
        return None
    return None


def replay(
    files: Sequence[Path],
    code: Code,
    baseline: dict | None = None,
    baseline_file: Path | None = None,
    movies: str = "movies",
) -> dict:
    """Plan every case file again and compare each, giving the document
    `--json` writes and `render` reports.

    `files` are the case files to replay (`case_files`), and `code` is the
    code they are replayed on. With no `baseline`, each case is compared
    with the plan it recorded. Otherwise `baseline` is the document of an
    earlier `replay --json` run, and each case is compared with the plan
    that run made of it, matched by hash. `baseline_file` is where it was
    read from, which the document names. `movies` is the film library's
    folder. A case that fails is reported, and the others are replayed.
    """
    by_hash = None
    against: Any = "recorded"
    if baseline is not None:
        by_hash = {case["hash"]: case for case in baseline.get("cases", [])}
        against = {
            "baseline": str(baseline_file),
            "version": baseline.get("version"),
            "commit": baseline.get("commit"),
        }
    cases = [replay_one(file, by_hash, movies) for file in files]
    counts = Counter(case["verdict"] for case in cases)
    return {
        "version": code.version,
        "commit": code.commit,
        "against": against,
        "counts": {verdict.value: counts[verdict.value] for verdict in COUNTED},
        "cases": cases,
    }


def failed(document: dict) -> bool:
    """Whether the run in `document` fails, which makes the command exit 1.
    It fails if any case newly reaches the automatic gate, which a person
    must check, or any case couldn't be planned again."""
    counts = document["counts"]
    return bool(counts[Verdict.TO_AUTOMATIC] or counts[Verdict.FAILED])


# --- The report --------------------------------------------------------------

# Every detail starts in this column; a label is padded to reach it.
COLUMN = 24
ARROW = " " * (COLUMN - 3) + "→  "


def render(document: dict, *, everything: bool = False, brief: bool = False) -> str:
    """The report of a `replay` document, as text.

    It starts with the count of each class. Then there is a block for each
    case whose plan changed, and the failed cases come last. `everything`
    (`--all`) adds blocks for the cases that are `same` or `new`. `brief`
    (`--brief`) counts many operations added or removed without listing
    them.
    """
    cases = document["cases"]
    lines = [_header(document, len(cases))]
    shown = [Verdict.TO_AUTOMATIC, Verdict.FROM_AUTOMATIC, Verdict.CHANGED]
    shown_counts = [*shown, Verdict.SAME, Verdict.FAILED]
    if document["against"] != "recorded":
        shown_counts.append(Verdict.NEW)
    lines += [f"  {COUNTED[v]:<22} {document['counts'][v.value]}" for v in shown_counts]
    if everything:
        shown += [Verdict.SAME, Verdict.NEW]
    for wanted in shown:
        for case in cases:
            if case["verdict"] == wanted.value:
                lines += ["", *_block(case, brief=brief)]
    failures = [case for case in cases if case["verdict"] == Verdict.FAILED.value]
    if failures:
        lines += ["", "failed"]
        width = max(len(_name(case)) for case in failures)
        for case in failures:
            error = case["error"]
            lines.append(
                f"  {_name(case):<{width}}   {error['kind']}: {error['detail']}"
            )
            lines.append(f"  {'':<{width}}   {case['file']}")
    return "\n".join(lines)


def _header(document: dict, count: int) -> str:
    """The report's first line: how many cases, the code they were
    replayed on, and what they were compared with."""
    code = f"reelbarrow {document['version']}"
    if document["commit"]:
        code += f" (checkout {document['commit']})"
    against = document["against"]
    if against == "recorded":
        compared = "against each case's recorded plan"
    else:
        made_by = f"reelbarrow {against['version']}"
        if against["commit"]:
            made_by += f", checkout {against['commit']}"
        compared = f"against {against['baseline']} ({made_by})"
    return f"replay: {count} case{'' if count == 1 else 's'} on {code}, {compared}"


def _name(case: dict) -> str:
    """A case's name in the report: its source and id, or its file's name
    where it couldn't be read."""
    if case["source"] is None:
        return Path(case["file"]).name
    return f"{case['source']} {case['id']}"


def _block(case: dict, *, brief: bool) -> list[str]:
    """A case's lines in the report: a title naming its gates and class,
    its file, and who wrote it. Unless it is `same` or `new`, they are
    followed by the checks and operations that changed."""
    gate = case["gate"]
    verdict = Verdict(case["verdict"])
    if verdict is Verdict.NEW:
        title = f"new, {gate['new']}"
    elif verdict is Verdict.SAME:
        title = f"{gate['old']} → {gate['new']}, same"
    elif verdict is Verdict.CHANGED:
        title = f"{gate['old']} → {gate['new']}, plan changed"
    else:
        title = f"{gate['old']} → {gate['new']}"
    lines = [f"{_name(case)}  {title}", f"  {'from':<12}  {case['file']}"]
    written = case["written"]
    carried_out = written["carried_out"]
    if carried_out is None:
        how = f"planned {written['planned']}, not carried out"
    else:
        how = f"carried out {carried_out['started']}, {carried_out['result']}"
    lines.append(f"  {'written by':<12}  {written['version']}, {how}")
    if verdict in (Verdict.SAME, Verdict.NEW):
        return lines
    checks = _checks(case["checks"])
    if checks:
        lines += ["", "  checks", *checks]
    operations = _operations(case["operations"], case["basis"], brief=brief)
    if operations:
        lines += ["", *operations]
    return lines


def _passed_word(passed: Any) -> str:
    """A check's result as the report writes it."""
    return "ok" if passed else "FAIL"


def _check_lines(entry: dict) -> list[str]:
    """One check that isn't the same, from its `compare_checks` entry: an
    added or removed one in a line, or a changed one's result, detail, and
    each other field that changed, old → new."""
    change = entry["change"]
    old, new = entry["old"], entry["new"]
    if change in (Change.ADDED, Change.REMOVED):
        check = new if change == Change.ADDED else old
        mark = "+" if change == Change.ADDED else "-"
        detail = check["detail"] if check["passed"] else f"FAIL  {check['detail']}"
        return [f"    {mark} {_rule(check):<16}  {detail}"]
    rule = _rule(new)
    lines = []
    if "passed" in entry["fields"]:
        turned = f"{_passed_word(old['passed'])} → {_passed_word(new['passed'])}"
        lines.append(f"      {rule:<16}  {turned}")
        lines.append(f"{'':<{COLUMN}}{old['detail']}")
    else:
        lines.append(f"      {rule:<16}  {old['detail']}")
    if old["detail"] != new["detail"]:
        lines.append(f"{ARROW}{new['detail']}")
    lines += [
        f"        {field:<14}  {_value(old.get(field))}\n{ARROW}{_value(new.get(field))}"
        for field in entry["fields"]
        if field not in ("passed", "detail")
    ]
    return lines


def _rule(check: dict) -> str:
    """A check's rule, as text."""
    return str(check["rule"])


def _signature(entries: Sequence[dict]) -> tuple:
    """How a path's checks changed, without the path: two paths with one
    signature changed alike, and the report names the second in a line."""
    return tuple(
        (
            _rule(e["new"] or e["old"]),
            e["change"],
            (e["old"] or {}).get("passed"),
            (e["new"] or {}).get("passed"),
            tuple(e["fields"]),
        )
        for e in entries
    )


def _first(entries: Sequence[dict], path: str) -> tuple[int, int]:
    """A sort key that places a path's group of checks as `plan.grouped`
    does: by the path's first check other than `extra` in `entries`. An
    `extra` check is made for extras alone, so placing by it would put
    every extra before the feature."""
    indexes = [
        (i, (e["new"] or e["old"])["rule"])
        for i, e in enumerate(entries)
        if (e["new"] or e["old"]).get("path") == path
    ]
    others = [i for i, rule in indexes if rule != Rule.EXTRA.value]
    return (0, others[0]) if others else (1, indexes[0][0])


def _checks(entries: Sequence[dict]) -> list[str]:
    """The report's lines for the checks that changed, from
    `compare_checks`'s entries.

    Checks about the whole plan come first, then a group for each path.
    Where several paths' checks changed alike, the first is printed in
    full and one line names the rest.
    """
    changed = [e for e in entries if e["change"] != Change.SAME]
    order = {rule.value: place for place, rule in enumerate(Rule)}

    def place(entry: dict) -> tuple[int, int]:
        # A check's place in its group: by rule, a removed one first.
        check = entry["new"] or entry["old"]
        return (order.get(_rule(check), len(order)), entry["change"] != Change.REMOVED)

    whole: list[dict] = []
    groups: dict[str, list[dict]] = {}
    for entry in changed:
        check = entry["new"] or entry["old"]
        path = check.get("path")
        if path is None:
            whole.append(entry)
        else:
            groups.setdefault(path, []).append(entry)
    lines = []
    for entry in sorted(whole, key=place):
        lines += _check_lines(entry)
    alike: dict[tuple, list[str]] = {}
    for path in sorted(groups, key=lambda p: _first(changed, p)):
        group = groups[path]
        alike.setdefault(_signature(sorted(group, key=place)), []).append(path)
    for signature, paths in alike.items():
        first, *rest = paths
        lines.append(f"    {first}")
        for entry in sorted(groups[first], key=place):
            lines += _check_lines(entry)
        if rest:
            rules = {rule for rule, *_ in signature}
            what = f"{next(iter(rules))} checks" if len(rules) == 1 else "checks"
            names = ", ".join(PurePosixPath(p).name for p in rest)
            copies = "copy's" if len(rest) == 1 else "copies'"
            lines.append(
                f"    ({len(rest)} more {copies} {what} changed alike: {names})"
            )
    return lines


# Each kind of operation's words, singular and plural, in the order the
# report counts them, so two runs read alike.
_KIND = {
    "edit": ("edit", "edits"),
    "rename": ("rename", "renames"),
    "make_folder": ("make folder", "make folders"),
    "write": ("write", "writes"),
    "delete_file": ("delete", "deletes"),
    "delete_folder": ("delete", "deletes"),
}
_UNKNOWN_KIND = ("?", "?")


def _label(op: dict) -> str:
    """What an operation does, as the report labels it: `write` names the
    file written, and the two deletes say what they delete."""
    kind = op.get("op", "?")
    if kind == "write":
        return f"write {PurePosixPath(op.get('path', '')).name}"
    if kind in ("delete_file", "delete_folder"):
        return kind.replace("_", " ")
    return _KIND.get(kind, (kind, kind))[0]


def _subject_field(op: dict) -> str:
    """The field naming what an operation acts on, which the report prints
    beside its label."""
    return "source" if op.get("op") == "rename" else "path"


def _value(value: Any) -> str:
    """A field's value in the report: a string as it is, anything else as
    JSON on one line."""
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(", ", ": "))


def _ordinal(n: int) -> str:
    """`n` as an English ordinal: 1st, 2nd, 11th, 23rd."""  # codespell:ignore nd
    suffix = (
        "th"
        if 10 <= n % 100 <= 20
        else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")  # codespell:ignore nd
    )
    return f"{n}{suffix}"


def _counted(entries: Sequence[dict], side: str) -> str:
    """Operations counted by kind, as a phrase: `3 edits, 1 rename`.

    `entries` are `compare_operations` entries, and `side` (`old` or `new`)
    is the side whose operation is counted. Kinds are listed in `_KIND`'s
    order, then any it doesn't know.
    """
    kinds = Counter(_KIND.get(e[side].get("op"), _UNKNOWN_KIND) for e in entries)
    order = [*dict.fromkeys(_KIND.values()), _UNKNOWN_KIND]
    return ", ".join(
        f"{kinds[words]} {words[0] if kinds[words] == 1 else words[1]}"
        for words in order
        if kinds[words]
    )


def _operations(
    entries: Sequence[dict], basis: dict | None, *, brief: bool
) -> list[str]:
    """The report's lines for the operations that changed, from
    `compare_operations`'s entries and `compare_basis`'s result.

    More than `MANY` added, or removed, are counted by kind first. Then come
    the lines for each operation that isn't the same, those moved, and a
    line for the basis. With `brief`, the operations counted are left out.
    Returns no lines if nothing changed.
    """
    removed = [e for e in entries if e["change"] == Change.REMOVED]
    added = [e for e in entries if e["change"] == Change.ADDED]
    old_count = sum(e["old"] is not None for e in entries)
    new_count = sum(e["new"] is not None for e in entries)
    counts = [
        f"{len(some)} of {total} {said}: {_counted(some, side)}"
        for some, total, said, side in (
            (removed, old_count, "no longer planned", "old"),
            (added, new_count, "newly planned", "new"),
        )
        if len(some) > MANY
    ]
    counted = {
        change
        for change, some in ((Change.REMOVED, removed), (Change.ADDED, added))
        if len(some) > MANY
    }
    hidden = {Change.SAME} | (counted if brief else set())
    said = _basis_line(basis) if basis is not None else ""
    body = [
        *(
            line
            for entry in entries
            if entry["change"] not in hidden
            for line in _operation_lines(entry)
        ),
        *_moved_lines([e for e in entries if e["moved"]]),
        *([f"      {'basis':<16}  {said}"] if said else []),
    ]
    if not body and not counts:
        return []
    if not counts:
        return ["  operations", *body]
    first, *rest = counts
    return [
        f"  {'operations':<{COLUMN - 2}}{first}",
        *(f"{'':<{COLUMN}}{line}" for line in rest),
        *body,
    ]


def _operation_lines(entry: dict) -> list[str]:
    """One operation that isn't the same, from its `compare_operations`
    entry: an added or removed one in a line, or a changed one's label,
    what it acts on, and each field that changed, old → new."""
    change = entry["change"]
    if change in (Change.ADDED, Change.REMOVED):
        op = entry["new"] if change == Change.ADDED else entry["old"]
        mark = "+" if change == Change.ADDED else "-"
        return [f"    {mark} {_label(op):<16}  {op.get(_subject_field(op))}"]
    old, new = entry["old"], entry["new"]
    subject = _subject_field(old)
    lines = [f"      {_label(old):<16}  {old.get(subject)}"]
    if subject in entry["fields"]:
        lines.append(f"{ARROW}{new.get(subject)}")
    for field in entry["fields"]:
        if field != subject:
            lines.append(f"        {field:<14}  {_value(old.get(field))}")
            lines.append(f"{ARROW}{_value(new.get(field))}")
    return lines


def _moved_lines(moved: Sequence[dict]) -> list[str]:
    """The report's lines for the operations moved: each with its old and
    new place, under one `order` label."""
    named = [
        f"{_label(e['new']).split(' ')[0]} {e['new'].get(_subject_field(e['new']))}"
        for e in moved
    ]
    width = max((len(name) for name in named), default=0)
    return [
        f"      {'order' if index == 0 else '':<16}  {name:<{width}}  "
        f"{_ordinal(entry['position']['old'])} → {_ordinal(entry['position']['new'])}"
        for index, (entry, name) in enumerate(zip(moved, named, strict=True))
    ]


def _basis_line(basis: dict) -> str:
    """What changed in the basis, in one line, from `compare_basis`'s
    result: `the manifest's hash changed; 2 paths added, 1 changed`. Empty
    if nothing did."""
    parts = []
    if basis["manifest_sha256"] != Change.SAME:
        parts.append("the manifest's hash changed")
    if basis["library"] not in (Change.SAME, "not recorded"):
        parts.append(f"the library's answer {basis['library']}")
    counts = Counter(p["change"] for p in basis["paths"])
    changes = [
        (counts[change], change.value)
        for change in (Change.ADDED, Change.REMOVED, Change.CHANGED)
        if counts[change]
    ]
    if changes:
        # "1 path added" alone, else "paths" after the first count.
        noun = "path" if changes == [(1, changes[0][1])] else "paths"
        (count, word), *rest = changes
        parts.append(
            ", ".join([f"{count} {noun} {word}", *(f"{n} {w}" for n, w in rest)])
        )
    return "; ".join(parts)


# --- Export ---------------------------------------------------------------


class Refused(Exception):
    """Raised by `export` for a folder inside the video root, which the
    write guard's rule forbids it to write in."""


def export(case: Case, folder: Path, video_root: Path) -> list[Path]:
    """Write `case` as a test fixture in `folder`, made if it doesn't exist.

    It writes two files and returns their paths:

    - `reelbarrow.json`, the case without `result`, `started`, `finished`,
      and `steps`. Its `sidecar_replies` stay, so a test can carry the plan
      out.
    - `plan.txt`, its plan as `plan.render` prints it.

    Raises `Refused` if `folder` is `video_root` or inside it.
    """
    target = folder.resolve()
    root = video_root.resolve()
    if target == root or target.is_relative_to(root):
        raise Refused(f"{folder} is inside the video root, {video_root}")
    planned = case.model_copy(
        update={"result": None, "started": None, "finished": None, "steps": None}
    )
    target.mkdir(parents=True, exist_ok=True)
    written = [target / FIXTURE_FILE, target / "plan.txt"]
    written[0].write_bytes(planned.to_bytes())
    written[1].write_text(planner.render(case.plan) + "\n")
    return written
