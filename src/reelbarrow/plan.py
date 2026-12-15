"""The planner: one manifest's unit of work, through its stages, to a plan.

Steps 3-6 of *The service* in the design. They are built as far as two
cases:

- a film whose copies are its feature and its extras, its raw copy their
  MKVs or the disc's Blu-ray backup;
- a failed job that left no file, whose empty folders are leftovers.

Everything else plans for review, with the checks that say why, so no case
the rules don't yet cover can file itself.

The stages are in `reelbarrow.stages` (*The planner's structure*): join,
identify, classify, corroborate, name, lay out, and gate. This runs them in
order, gives each what it reads, and gathers their checks into the plan.

The planner reads its evidence (`reelbarrow.needs.Evidence`) and nothing
else: the manifest, its analysis (`reelbarrow.analyse`), and the needs
answered. A stage missing an answer returns a need, and the planner
returns the needs (`Needed`) for the gatherer to answer. It measures and
asks nothing itself, so a case's evidence plans exactly as the share and
the services did.
"""

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass

from reelbarrow.manifest import Manifest
from reelbarrow.model import (
    Basis,
    Check,
    DeleteFile,
    DeleteFolder,
    Edit,
    LibraryAnswers,
    MakeFolder,
    Need,
    Operation,
    PathState,
    Plan,
    Rename,
    Rule,
    Write,
)
from reelbarrow.needs import Evidence
from reelbarrow.stages.classify import classify
from reelbarrow.stages.corroborate import corroborate
from reelbarrow.stages.gate import gate
from reelbarrow.stages.identify import identify
from reelbarrow.stages.join import Joined, join, nothing_to_file
from reelbarrow.stages.lay_out import lay_out, lay_out_leftovers
from reelbarrow.stages.name import name

# The order a plan lists its rules in, whichever stage made each.
_ORDER = {rule: place for place, rule in enumerate(Rule)}


def manifest_sha256(job: Manifest) -> str:
    """Of its content, not its bytes, so a copy reformatted is the same."""
    canonical = json.dumps(job.to_json(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


@dataclass(frozen=True)
class Planned:
    """Planning's end: a plan, needing nothing more."""

    plan: Plan


@dataclass(frozen=True)
class Needed:
    """Planning stopped at a stage with needs the evidence doesn't answer.
    The gatherer answers them and plans again."""

    needs: frozenset[Need]

    def __post_init__(self) -> None:
        if not self.needs:
            raise ValueError("needed, and nothing named")


type Outcome = Planned | Needed


def plan(evidence: Evidence, movies: str = "movies") -> Outcome:
    """Plan one manifest's unit of work from its evidence alone.

    The stages run in order on the manifest, its analysis, and the needs
    answered. The plan gathers their checks, their operations, and what it
    was made from. It is gated automatic only where every check passed.

    Planning stops at the first stage that has nothing to hand on, so a plan
    holds operations only where every stage made its part. It stops too at
    the first stage with needs the evidence doesn't answer, and returns
    them: nothing of a plan is made from a question unanswered. `movies` is
    the film library's folder, as `Settings.movies` names it."""
    job, analysis, answers = evidence.manifest, evidence.analysis, evidence.answers
    sha256 = manifest_sha256(job)

    # Nothing to file, so nothing to identify: TMDB isn't asked.
    empty = nothing_to_file(job, analysis)
    if empty is not None:
        layout = lay_out_leftovers(empty.value)
        return Planned(
            assemble(
                job,
                empty.checks,
                operations=layout.operations,
                basis=Basis(manifest_sha256=sha256, paths=empty.value.paths),
            )
        )

    joined = join(job, analysis, answers)
    if joined.needs:
        return Needed(joined.needs)
    found = joined.value
    assert found is not None
    checks = list(joined.checks)

    def stopped() -> Planned:
        """The plan where a stage has nothing to hand on: its checks, no
        operations, and the paths join read."""
        return Planned(
            assemble(job, checks, operations=[], basis=_basis(sha256, found))
        )

    identified = identify(job.identity, answers)
    if identified.needs:
        return Needed(identified.needs)
    checks += identified.checks
    work = identified.value
    if work is None:
        return stopped()

    classified = classify(found.copies, work.movie, found.titles_compared)
    checks += classified.checks
    if not classified.value:
        return stopped()

    corroborated = corroborate(classified.value, work.movie, found.records)
    checks += corroborated.checks

    volume_label = job.disc.label if job.disc is not None else None
    named = name(corroborated.value, work.movie, volume_label)
    checks += named.checks
    if named.value is None:
        return stopped()

    laid = lay_out(job, work.movie, named.value, found, sha256, answers, movies)
    if laid.needs:
        return Needed(laid.needs)
    layout = laid.value
    assert layout is not None
    checks += laid.checks
    return Planned(
        assemble(
            job,
            checks,
            operations=layout.operations,
            basis=_basis(sha256, found, written=layout.paths, library=layout.library),
        )
    )


def _basis(
    sha256: str,
    found: Joined,
    written: Sequence[PathState] = (),
    library: LibraryAnswers | None = None,
) -> Basis:
    """What a plan was made from, which the executor compares before it
    changes anything:

    - the manifest;
    - every path join read;
    - every library path lay out writes, renames onto, or deletes, and the
      library's answer to which of its folders hold the film (only a plan
      that reached lay out has these).
    """
    return Basis(
        manifest_sha256=sha256,
        paths=[*found.paths, *written],
        library=library,
    )


def assemble(
    job: Manifest,
    checks: list[Check],
    *,
    operations: list[Operation],
    basis: Basis,
) -> Plan:
    """The plan from what the stages made, and its gate from its checks.

    The stages make their checks as they run, in the stages' order. Here
    they are sorted into `Rule`'s order, the order the plan's JSON keeps,
    whichever stage made each, so moving a check between stages changes
    no plan. The sort is stable, so checks of one rule keep the order they
    were made in. `render` prints the same checks grouped by path
    (`grouped`), for a person, and changes nothing in the plan."""
    checks = sorted(checks, key=lambda check: _ORDER[check.rule])
    made: set[tuple[Rule, str | None]] = set()
    for check in checks:
        if (check.rule, check.path) in made:
            # Replay and the review UI line a check up by these two, so two
            # alike would be told apart by nothing.
            raise ValueError(f"two {check.rule} checks of {check.path or 'the plan'}")
        made.add((check.rule, check.path))
    return Plan(
        source=job.source,
        id=job.id,
        gate=gate(checks),
        checks=checks,
        operations=operations,
        basis=basis,
    )


def grouped(checks: Sequence[Check]) -> list[tuple[str | None, list[Check]]]:
    """A plan's checks as they are printed: those about the whole plan
    first, then a group for each path, each keeping `Rule`'s order within.

    The groups go in the order each path first appears among the checks,
    leaving out `extra` in deciding it. `extra` is the one rule made for
    extras and never for the feature, and it comes before `labels` in
    `Rule`, as classify comes before corroborate. Counted, it would put
    every extra before the feature. So the completed folder comes first,
    then the feature, then each extra, then the raw copy's folders. A path
    whose only check is `extra` follows the rest, in its order."""
    whole = [check for check in checks if check.path is None]
    by_path: dict[str, list[Check]] = {}
    for check in checks:
        if check.path is not None:
            by_path.setdefault(check.path, []).append(check)

    def place(path: str) -> tuple[int, int]:
        indexes = [i for i, c in enumerate(checks) if c.path == path]
        others = [i for i in indexes if checks[i].rule is not Rule.EXTRA]
        return (0, others[0]) if others else (1, indexes[0])

    groups: list[tuple[str | None, list[Check]]] = [(None, whole)] if whole else []
    groups += [(path, by_path[path]) for path in sorted(by_path, key=place)]
    return groups


def render_checks(checks: Sequence[Check], indent: str = "  ") -> list[str]:
    """Checks as `grouped` orders them, each path in full above its own.
    Every detail starts in one column."""
    groups = grouped(checks)
    width = max(
        (len(c.rule) + (0 if path is None else 2) for path, cs in groups for c in cs),
        default=0,
    )
    lines = []
    for path, group in groups:
        inner = indent if path is None else indent + "  "
        pad = width - (0 if path is None else 2)
        if path is not None:
            lines.append(f"{indent}{path}")
        lines += [
            f"{inner}{'ok  ' if c.passed else 'FAIL'} {c.rule:<{pad}}  {c.detail}"
            for c in group
        ]
    return lines


def render(plan: Plan) -> str:
    """A plan as a person reads it."""
    lines = [f"{plan.source} {plan.id}: {plan.gate}"]
    lines += render_checks(plan.checks)
    for op in plan.operations:
        match op:
            case Edit():
                lines.append(f"  edit         {op.path}")
                lines.append(f"               {op.reason}")
                lines.append(f"               {'segment title':<14} {op.title}")
                for target in op.tags:
                    lines.append(f"               {target.level} {target.type}")
                    lines += [
                        f"                 {name:<14} {value}"
                        for name, value in target.simple.items()
                    ]
                for track in op.subtitles:
                    forced = "forced" if track.forced else "not forced"
                    lines.append(
                        f"               {f'subtitle s{track.track}':<14} {forced}"
                    )
                    lines.append(f"                 {track.reason}")
                continue
            case MakeFolder():
                lines.append(f"  make folder  {op.path}")
            case Rename():
                lines.append(f"  rename       {op.source}")
                lines.append(f"           to  {op.target}")
            case Write():
                lines.append(f"  write        {op.path}")
            case DeleteFile() | DeleteFolder():
                lines.append(f"  delete       {op.path}")
        lines.append(f"               {op.reason}")
    return "\n".join(lines)
