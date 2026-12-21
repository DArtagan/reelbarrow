import argparse
import json
import logging
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Callable, Iterator

    from reelbarrow.answerers import Measurer, Measuring
    from reelbarrow.case import Case
    from reelbarrow.case_folder import CaseFolder
    from reelbarrow.config import Settings
    from reelbarrow.executor import Report
    from reelbarrow.interfaces import TheDiscDb, Tmdb
    from reelbarrow.model import Plan
    from reelbarrow.needs import Measurement


def main() -> None:
    parser = argparse.ArgumentParser(prog="reelbarrow")
    commands = parser.add_subparsers(dest="command", required=True)

    export = commands.add_parser(
        "arm-export-manifests",
        help="copy ARM's jobs out of its database as manifests, on an interval",
    )
    export.add_argument("--db", type=Path, required=True, help="ARM's arm.db")
    # Required, as no default is right everywhere and a wrong one makes
    # plausible paths rather than failing.
    export.add_argument(
        "--arm-path",
        required=True,
        action="append",
        metavar="ARM=SHARE",
        help="a folder as ARM's container mounts it and as its path on the "
        "share, e.g. /root/video=import/automatic-ripping-machine; again for "
        "each folder ARM's older jobs recorded paths in",
    )
    export.add_argument(
        "--arm-timezone",
        default="Etc/UTC",
        help="the IANA time zone ARM's container runs in (default: Etc/UTC, "
        "ARM's image's)",
    )
    export.add_argument(
        "--out",
        type=Path,
        help="the manifest folder (default: REELBARROW_MANIFEST_DIR)",
    )
    export.add_argument(
        "--interval", type=float, default=30.0, help="seconds between passes"
    )
    export.add_argument(
        "--timeout",
        type=float,
        default=5.0,
        help="seconds a pass waits on ARM's write lock before trying next time",
    )
    export.add_argument("--once", action="store_true", help="one pass, then exit")

    analyse_command = commands.add_parser(
        "analyse",
        help="measure the files a manifest's job holds, and print them as JSON",
    )
    analyse_command.add_argument("manifest", type=Path)

    plan_command = commands.add_parser(
        "plan",
        help="plan and gate manifests, printing each plan; changes nothing on the "
        "library, and keeps each plan's case where REELBARROW_CASE_DIR is set",
    )
    plan_command.add_argument(
        "path",
        type=Path,
        nargs="?",
        help="a manifest, or a folder of them (default: REELBARROW_MANIFEST_DIR)",
    )
    plan_command.add_argument("--json", action="store_true", help="each plan as JSON")

    file_command = commands.add_parser(
        "file",
        help="plan manifests as `plan` does, and carry out each automatic plan; "
        "in dry run every change is refused and reported",
    )
    file_command.add_argument(
        "path",
        type=Path,
        nargs="?",
        help="a manifest, or a folder of them (default: REELBARROW_MANIFEST_DIR)",
    )
    file_command.add_argument(
        "--json", action="store_true", help="each plan and its report as JSON"
    )

    replay_command = commands.add_parser(
        "replay",
        help="plan cases again from their recorded inputs on this code, and "
        "report what changed; asks no provider, and reads and writes nothing on "
        "the share",
    )
    replay_command.add_argument(
        "path",
        type=Path,
        nargs="*",
        help="a case file, or a folder searched for them (default: "
        "REELBARROW_CASE_DIR)",
    )
    replay_command.add_argument(
        "--baseline",
        type=Path,
        metavar="FILE",
        help="compare with the plans of an earlier `replay --json` run of the "
        "same cases, matched by hash, rather than each case's recorded plan",
    )
    replay_command.add_argument(
        "--json", action="store_true", help="the whole comparison, as JSON"
    )
    replay_command.add_argument(
        "--all", action="store_true", help="list the cases that came out same too"
    )
    replay_command.add_argument(
        "--brief",
        action="store_true",
        help="count many operations added or removed, without listing them",
    )
    replay_command.add_argument(
        "--export",
        type=Path,
        metavar="DIR",
        help="write the one case given as a fixture in DIR, outside the video "
        "root: reelbarrow.json and plan.txt",
    )

    args = parser.parse_args()
    if args.command == "arm-export-manifests":
        from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

        from reelbarrow.config import Settings
        from reelbarrow.exporter import ArmPaths, Exporter

        settings = Settings()
        try:
            root = ArmPaths.parse(args.arm_path)
            zone = ZoneInfo(args.arm_timezone)
        except (ValueError, ZoneInfoNotFoundError) as error:
            parser.error(str(error))
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
        )
        out = args.out or settings.manifest_folder
        exporter = Exporter(
            db=args.db, out=out, root=root, zone=zone, timeout=args.timeout
        )
        if args.once:
            raise SystemExit(0 if exporter.run_pass() else 1)
        exporter.run(args.interval)
    elif args.command == "analyse":
        raise SystemExit(_analyse(args.manifest))
    elif args.command == "plan":
        raise SystemExit(_plan(args.path, args.json))
    elif args.command == "file":
        raise SystemExit(_file(args.path, args.json))
    elif args.command == "replay":
        raise SystemExit(_replay(args))


def _replay(args: argparse.Namespace) -> int:
    """Run `reelbarrow replay` and return its exit status:

    - 2 where the arguments can't be used: no path and no
      `REELBARROW_CASE_DIR`, `--export` given other than one case, or a
      baseline that can't be read;
    - 1 where the run fails (`replay.failed`), or the export can't be
      written;
    - 0 otherwise.
    """
    from pydantic import ValidationError

    from reelbarrow import replay
    from reelbarrow.case import Case
    from reelbarrow.config import Settings

    settings = Settings()
    paths = args.path
    if not paths:
        if settings.case_folder is None:
            return _missing("REELBARROW_CASE_DIR")
        paths = [settings.case_folder]
    files = replay.case_files(paths)
    if args.export is not None:
        if len(files) != 1:
            print(
                f"reelbarrow: --export takes one case, and {len(files)} were given",
                file=sys.stderr,
            )
            return 2
        try:
            case = Case.read(files[0].read_bytes())
            written = replay.export(case, args.export, settings.video_root)
        except (OSError, ValidationError, replay.Refused) as error:
            print(f"reelbarrow: {error}", file=sys.stderr)
            return 1
        for path in written:
            print(path)
        return 0
    baseline = None
    if args.baseline is not None:
        try:
            baseline = json.loads(args.baseline.read_text())
        except (OSError, ValueError) as error:
            print(f"reelbarrow: the baseline: {error}", file=sys.stderr)
            return 2
    document = replay.replay(
        files,
        replay.Code.running(),
        baseline=baseline,
        baseline_file=args.baseline,
        movies=settings.movies,
    )
    if args.json:
        print(json.dumps(document, indent=2, ensure_ascii=False))
    else:
        print(replay.render(document, everything=args.all, brief=args.brief))
    return 1 if replay.failed(document) else 0


def _analyse(path: Path) -> int:
    """Print one manifest's files, listed and every measurement of them made,
    as the planner's stages read it. Reuses no earlier case."""
    from reelbarrow import intake
    from reelbarrow.analyse.measure import listing
    from reelbarrow.answerers import Measurer
    from reelbarrow.config import Settings
    from reelbarrow.needs import Answers, measurements
    from reelbarrow.stages.measure import measure

    settings = Settings()
    job = intake.read(path)
    index = intake.RawIndex(settings.video_root, settings.arm_raw)
    listed = listing(job, settings.video_root, index)
    answers = Answers(Measurer(settings.video_root).answer(measurements(listed)))
    measured = measure(listed, answers).value
    assert measured is not None
    print(json.dumps(measured.to_json(), indent=2, ensure_ascii=False))
    return 0


def _case_folder(settings: "Settings") -> "CaseFolder | None":
    """The case folder `REELBARROW_CASE_DIR` names; None where it is
    unset, which keeps no case but the one a filing writes into the
    library (`executor.film_folder`)."""
    from reelbarrow.case_folder import CaseFolder

    if settings.case_folder is None:
        return None
    return CaseFolder(settings.case_folder)


def _missing(*names: str) -> int:
    for name in names:
        print(f"reelbarrow: {name} is not set", file=sys.stderr)
    return 2


@dataclass(frozen=True)
class Planned:
    """One manifest planned, as its case, the TMDB client that recorded its
    replies, and what planning it measured. Filing's sidecars ask that
    client again."""

    case: "Case"
    tmdb: "Tmdb"
    measuring: "Measuring"

    @property
    def plan(self) -> "Plan":
        return self.case.plan


@dataclass(frozen=True)
class Unplanned:
    """One manifest that couldn't be planned, and why: unreadable, or a
    service that didn't answer."""

    name: str
    reason: str


@dataclass(frozen=True)
class Running:
    """A job still running, whose manifest isn't planned until it ends."""

    name: str


def _planned(
    settings: "Settings",
    tmdb: "Callable[[], Tmdb]",
    thediscdb: "TheDiscDb",
    path: Path | None,
    measurer: "Measurer",
) -> "Iterator[Planned | Unplanned | Running]":
    """Gather and plan each manifest at `path` (by default, every one in the
    manifest folder). Gathering lists the manifest's files, then plans
    them, answering what the planner needs from TMDB, TheDiscDB, the
    library, and the measurements until it needs nothing
    (`gather.Gatherer`). A measurement is answered from the manifest's earlier
    cases where its file is unchanged, and by `measurer` otherwise.

    A job still running is left until it ends. A manifest that can't be read
    is left unplanned, as are one whose files the share refuses to measure,
    one whose service doesn't answer, and one the planner doesn't settle
    on: what a plan is made from is never a guess. The other manifests are planned regardless. A refusal is an
    `OSError` the analysis doesn't record: a recorded folder the share won't
    say the state of is recorded (`Analysis.unreadable`) and sent to review,
    but one refused part way through a walk is not.
    `tmdb` makes a client for each manifest, so what one records is its own
    replies."""
    from datetime import UTC, datetime

    from pydantic import ValidationError

    from reelbarrow import answerers, intake
    from reelbarrow.analyse.measure import listing
    from reelbarrow.answerers import EarlierCases, Measuring
    from reelbarrow.case import Case
    from reelbarrow.gather import Gatherer, Unsettled
    from reelbarrow.library import ShareLibrary
    from reelbarrow.manifest import State
    from reelbarrow.model import ServiceError
    from reelbarrow.needs import Evidence

    index = intake.RawIndex(settings.video_root, settings.arm_raw)
    library = ShareLibrary(settings.video_root, settings.movies)
    folder = _case_folder(settings)
    for manifest_path in intake.manifest_paths(path or settings.manifest_folder):
        try:
            job = intake.read(manifest_path)
        except (OSError, ValidationError) as error:
            yield Unplanned(manifest_path.name, f"unreadable: {error}")
            continue
        if job.state is State.RUNNING:
            yield Running(str(job.unit))
            continue
        unit_tmdb = tmdb()
        try:
            analysis = listing(job, settings.video_root, index)
        except OSError as error:
            yield Unplanned(str(job.unit), f"unmeasured: {error}")
            continue
        measuring = Measuring(EarlierCases(folder, job.unit), measurer)
        gatherer = Gatherer(
            answerers.live(unit_tmdb, thediscdb, library, folder, measuring),
            settings.movies,
        )
        try:
            made, evidence = gatherer.settle(Evidence(job, analysis))
        except OSError as error:
            yield Unplanned(str(job.unit), f"unmeasured: {error}")
            continue
        except ServiceError as error:
            yield Unplanned(str(job.unit), str(error))
            continue
        except Unsettled as error:
            yield Unplanned(str(job.unit), f"the planner: {error}")
            continue
        yield Planned(
            Case.made(made, evidence, datetime.now(UTC)), unit_tmdb, measuring
        )


def _kept(
    settings: "Settings", planned: Planned | Unplanned | Running
) -> Planned | Unplanned | Running:
    """Write a plan's case into the case folder, where one is set, before
    the plan is printed or carried out. A file of other evidence at its
    case's name leaves the unit unplanned, naming both, so no case is lost
    unseen and none is carried out unkept."""
    from reelbarrow.case_folder import SharedName

    folder = _case_folder(settings)
    if folder is None or not isinstance(planned, Planned):
        return planned
    try:
        folder.keep(planned.case)
    except SharedName as error:
        return Unplanned(str(planned.case.unit), str(error))
    return planned


def _not_planned(outcome: Unplanned | Running, as_json: bool) -> bool:
    """Say why a manifest has no plan; True where that is a failure."""
    if isinstance(outcome, Running):
        if not as_json:
            print(f"{outcome.name}: running, not planned yet\n")
        return False
    print(f"{outcome.name}: {outcome.reason}", file=sys.stderr)
    return True


def _plan(path: Path | None, as_json: bool) -> int:
    from reelbarrow import plan
    from reelbarrow.answerers import Measurer
    from reelbarrow.config import Settings
    from reelbarrow.thediscdb.client import Client as TheDiscDbClient
    from reelbarrow.tmdb.client import Client

    settings = Settings()
    if settings.tmdb_token is None:
        return _missing("REELBARROW_TMDB_TOKEN")
    token = settings.tmdb_token.get_secret_value()
    failed = False
    plans = []
    left = NothingLeftTally()
    measured = MeasuredTally()
    measurer = Measurer(settings.video_root)
    for made in _planned(
        settings, lambda: Client(token), TheDiscDbClient(), path, measurer
    ):
        outcome = _kept(settings, made)
        if not isinstance(outcome, Planned):
            failed = _not_planned(outcome, as_json) or failed
            continue
        line = measured.counted(outcome.measuring)
        if as_json:
            plans.append(
                {**outcome.plan.to_json(), "measured": _measured(outcome.measuring)}
            )
        elif not left.counted(outcome.case):
            text = plan.render(outcome.plan)
            print(text + (f"\n  {line}" if line else "") + "\n")
        elif line:
            print(f"{outcome.plan.source} {outcome.plan.id}: nothing left")
            print(f"  {line}\n")
    if as_json:
        print(json.dumps(plans, indent=2, ensure_ascii=False))
    else:
        if nothing := left.line():
            print(nothing)
        if total := measured.total(measurer.read):
            print(total)
    return 1 if failed else 0


def _file(path: Path | None, as_json: bool) -> int:
    from reelbarrow import answerers, executor, fanart, plan, sidecars
    from reelbarrow.answerers import Measurer
    from reelbarrow.config import Settings
    from reelbarrow.library import ShareLibrary
    from reelbarrow.model import Gate
    from reelbarrow.plex import Plex
    from reelbarrow.thediscdb.client import Client as TheDiscDbClient
    from reelbarrow.tmdb.client import Client

    settings = Settings()
    missing = [
        name
        for name, value in [
            ("REELBARROW_TMDB_TOKEN", settings.tmdb_token),
            ("REELBARROW_FANART_KEY", settings.fanart_key),
        ]
        if value is None
    ]
    # Only a live run scans, and a filing Plex never sees would go unnoticed.
    if not settings.dry_run:
        missing += [
            name
            for name, value in [
                ("REELBARROW_PLEX_URL", settings.plex_url),
                ("REELBARROW_PLEX_TOKEN", settings.plex_token),
                ("REELBARROW_PLEX_PATHS", settings.plex_paths),
            ]
            if not value
        ]
    if missing:
        return _missing(*missing)
    assert settings.tmdb_token is not None
    assert settings.fanart_key is not None
    token = settings.tmdb_token.get_secret_value()
    fanart_key = settings.fanart_key.get_secret_value()
    images = sidecars.HttpImages()
    plex = None
    if settings.plex_url is not None and settings.plex_token is not None:
        plex = Plex(
            str(settings.plex_url),
            settings.plex_token.get_secret_value(),
            settings.plex_paths,
        )
    # Every need a plan recorded, asked again before it is filed, of the
    # sources it was planned with. TMDB's and TheDiscDB's answers are
    # cached for the run (`cached_per_run`), and so are the measurements
    # this run made, so the library is asked again, and each measurement
    # answered from an earlier case is made afresh, in dry run too.
    measurer = Measurer(settings.video_root)
    checking = Measurer(settings.video_root)
    carrying_out = executor.Executor(
        writer=executor.Writer(settings.video_root, dry_run=settings.dry_run),
        libraries=[settings.movies],
        plex=plex,
        answerer=answerers.live(
            Client(token),
            TheDiscDbClient(),
            ShareLibrary(settings.video_root, settings.movies),
            _case_folder(settings),
            checking,
        ),
        measurer=checking,
    )
    if not as_json:
        print(
            "Dry run: every change is refused.\n"
            if settings.dry_run
            else "Filing is live.\n"
        )
    failed = False
    documents = []
    left = NothingLeftTally()
    measured = MeasuredTally()
    for planned in _planned(
        settings, lambda: Client(token), TheDiscDbClient(), path, measurer
    ):
        outcome = _kept(settings, planned)
        if not isinstance(outcome, Planned):
            failed = _not_planned(outcome, as_json) or failed
            continue
        made = outcome.plan
        report = None
        kept = None
        line = measured.counted(outcome.measuring)
        before = len(checking.read)
        # Nothing left has nothing to do: counted, and never carried out.
        if made.nothing_left:
            left.counted(outcome.case)
            if as_json:
                documents.append(
                    {
                        "plan": made.to_json(),
                        "report": None,
                        "case_kept": None,
                        "measured": _measured(outcome.measuring),
                        "measured_again": [],
                    }
                )
            elif line:
                print(f"{made.source} {made.id}: nothing left\n  {line}\n")
            continue
        if made.gate is Gate.AUTOMATIC:
            sources = sidecars.Sources(
                tmdb=outcome.tmdb, fanart=fanart.Client(fanart_key), images=images
            )
            report = carrying_out.carry_out(outcome.case, sources)
            failed = failed or not report.succeeded
            kept, error = _carried_out(settings, report)
            if error is not None:
                print(f"{made.source} {made.id}: {error}", file=sys.stderr)
                failed = True
        again = sorted(
            {path for need in checking.read[before:] for path in _read_paths(need)}
        )
        if as_json:
            documents.append(
                {
                    "plan": made.to_json(),
                    "report": report.to_json() if report is not None else None,
                    "case_kept": kept,
                    "measured": _measured(outcome.measuring),
                    "measured_again": again,
                }
            )
        elif report is None:
            print(plan.render(made))
            if line:
                print(f"  {line}")
            print(f"  left for {made.gate}\n")
        else:
            text = executor.render_report(report)
            last = _no_case_kept(settings, made, report)
            lines = [text, *(f"  {extra}" for extra in (line, last) if extra)]
            print("\n".join(lines) + "\n")
    if as_json:
        print(json.dumps(documents, indent=2, ensure_ascii=False))
    else:
        if nothing := left.line():
            print(nothing)
        if total := measured.total(measurer.read, checking.read):
            print(total)
    return 1 if failed else 0


class NothingLeftTally:
    """The run's nothing-left plans, by why: listed apart from the plans
    that do something, in one line at the end, so the finished don't bury
    the rest. `--json` gives each in full instead."""

    def __init__(self) -> None:
        self._units: dict[str, list[str]] = {"filed": [], "gone": []}

    def counted(self, case: "Case") -> bool:
        """Count `case`'s plan where it is nothing left; whether it was."""
        why = case.left
        if why is None:
            return False
        self._units[why.value].append(f"{case.source} {case.id.split('-')[0]}")
        return True

    def line(self) -> str | None:
        """`Nothing left: 12 filed (arm 25, arm 29, …), 31 gone (…).`,
        or None where there were none."""
        parts = [
            f"{len(units)} {why} ({', '.join(units)})"
            for why, units in self._units.items()
            if units
        ]
        return f"Nothing left: {', '.join(parts)}." if parts else None


def _measured(measuring: "Measuring") -> dict[str, str]:
    """Each path planning measured, and why no earlier case answered it,
    as `--json` gives them."""
    return {path: why.name.lower() for path, why in sorted(measuring.measured.items())}


class MeasuredTally:
    """What the run measured: a line under each plan that read the share,
    and the run's total at the end. A run that reads nothing prints
    neither: most runs, which find nothing new, stay as short as their
    plans."""

    def __init__(self) -> None:
        self._asked: dict[str, str] = {}

    def counted(self, measuring: "Measuring") -> str | None:
        """Count one manifest's measuring; its line, `measured 3 of 7 videos:
        2 new, 1 changed since its last case`, or None where it measured
        nothing."""
        from reelbarrow.needs import COUNTED

        self._asked |= measuring.asked
        if not measuring.measured:
            return None
        parts = []
        for kind in COUNTED:
            asked = [p for p, k in measuring.asked.items() if k == kind]
            read = [p for p in measuring.measured if measuring.asked[p] == kind]
            if read:
                parts.append(f"{len(read)} of {_count(len(asked), kind)}")
        whys: dict[str, int] = {}
        for why in measuring.measured.values():
            whys[why.value] = whys.get(why.value, 0) + 1
        reasons = ", ".join(f"{n} {why}" for why, n in whys.items())
        return f"measured  {' and '.join(parts)}: {reasons}"

    def total(
        self, read: "list[Measurement]", again: "list[Measurement] | None" = None
    ) -> str | None:
        """The run's last line: `Measured 3 of 412 videos and 0 of 57
        discs, and 4 again before filing; the rest from earlier cases.`
        None where the run read nothing of the share."""
        from reelbarrow.needs import COUNTED

        if not read and not again:
            return None
        counts = []
        reused = False
        for kind in COUNTED:
            asked = sum(1 for k in self._asked.values() if k == kind)
            made = len({n.counted for n in read if n.counted_as == kind})
            reused = reused or made < asked
            if asked or kind != "audio comparison":
                counts.append(f"{made} of {_count(asked, kind)}")
        checked = {n.counted for n in again or []}
        line = f"Measured {' and '.join(counts)}"
        if checked:
            line += f", and {len(checked)} again before filing"
        return line + ("; the rest from earlier cases." if reused else ".")


def _read_paths(need: "Measurement") -> list[str]:
    """The share paths a measurement reads: each file it is keyed by, or
    the folder it measures."""
    return [path for path, _, _ in need.files] or [need.at]


def _count(n: int, kind: str) -> str:
    return f"{n} {kind}{'' if n == 1 else 's'}"


def _carried_out(
    settings: "Settings", report: "Report"
) -> tuple[str | None, str | None]:
    """Rewrite the case folder's file with what carrying the plan out did,
    where it changed the share and a case folder is set: its path, or why it
    couldn't be kept."""
    from reelbarrow.case_folder import SharedName

    folder = _case_folder(settings)
    if folder is None or report.case is None:
        return None, None
    try:
        folder.keep(report.case)
        return str(folder.path(report.case)), None
    except (SharedName, OSError) as error:
        return None, f"its case isn't kept: {error}"


def _no_case_kept(settings: "Settings", made: "Plan", report: "Report") -> str | None:
    """A report's last line, where its plan deletes and files nothing and no
    case folder is set: setting one is the one way to keep a deletion's
    case."""
    from reelbarrow.case import Outcome, Result
    from reelbarrow.executor import film_folder
    from reelbarrow.model import DeleteFolder

    if settings.case_folder is not None or film_folder(made, [settings.movies]):
        return None
    if report.result in (Result.BASIS_CHANGED, Result.NOT_CHECKED, Result.NOT_RENDERED):
        return None
    unset = "(REELBARROW_CASE_DIR unset)"
    if settings.dry_run:
        count = sum(isinstance(op, DeleteFolder) for op in made.operations)
        return f"would delete {_folders(count)}; no case would be kept {unset}"
    count = sum(
        step.step == "delete_folder" and step.outcome is Outcome.DONE
        for step in report.steps
    )
    return f"deleted {_folders(count)}; no case kept {unset}"


def _folders(count: int) -> str:
    return f"{count} folder" + ("" if count == 1 else "s")
