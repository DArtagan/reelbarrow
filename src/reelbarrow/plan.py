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

The planner reads the manifest, its analysis (`reelbarrow.analyse`),
TheDiscDB's reply for the disc, and the library. It measures nothing
itself, so a fixture plans exactly as the share does.
"""

import hashlib
import json
from collections.abc import Sequence

from reelbarrow.analyse import Analysis

# Asked while planning, until the gatherer asks them before it: the
# interfaces the planner imports, which `tests/test_planner_imports.py` names.
from reelbarrow.interfaces import Library, Tmdb
from reelbarrow.manifest import Manifest
from reelbarrow.model import (
    Basis,
    Check,
    DeleteFile,
    DeleteFolder,
    Edit,
    MakeFolder,
    Operation,
    PathState,
    Plan,
    Rename,
    Rule,
    Write,
)
from reelbarrow.stages.classify import classify
from reelbarrow.stages.corroborate import corroborate
from reelbarrow.stages.gate import gate
from reelbarrow.stages.identify import identify
from reelbarrow.stages.join import Joined, join, nothing_to_file
from reelbarrow.stages.lay_out import lay_out, lay_out_leftovers
from reelbarrow.stages.name import name
from reelbarrow.thediscdb import Reply

# The order a plan lists its rules in, whichever stage made each.
_ORDER = {rule: place for place, rule in enumerate(Rule)}


def manifest_sha256(job: Manifest) -> str:
    """Of its content, not its bytes, so a copy reformatted is the same."""
    canonical = json.dumps(job.to_json(), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode()).hexdigest()


def plan(
    job: Manifest,
    analysis: Analysis,
    tmdb: Tmdb,
    library: Library,
    movies: str = "movies",
    thediscdb: Reply | None = None,
) -> Plan:
    """Plan one manifest's unit of work.

    The stages run in order on the manifest, its analysis, and TheDiscDB's
    reply for its disc. The plan gathers their checks, their operations, and
    what it was made from. It is gated automatic only where every check
    passed.

    Planning stops at the first stage that has nothing to hand on, so a plan
    holds operations only where every stage made its part. `thediscdb` is
    None where the gatherer didn't ask; a disc with a content hash goes to
    review for that."""
    sha256 = manifest_sha256(job)

    # Nothing to file, so nothing to identify: TMDB isn't asked.
    empty = nothing_to_file(job, analysis)
    if empty is not None:
        layout = lay_out_leftovers(empty.value)
        return assemble(
            job,
            empty.checks,
            operations=layout.operations,
            record=None,
            basis=Basis(manifest_sha256=sha256, paths=empty.value.paths),
        )

    joined = join(job, analysis, thediscdb)
    found = joined.value
    checks = list(joined.checks)

    def stopped() -> Plan:
        """The plan where a stage has nothing to hand on: its checks, no
        operations, and the paths join read."""
        return assemble(
            job, checks, operations=[], record=None, basis=_basis(sha256, found)
        )

    identified = identify(job.identity, tmdb)
    checks += identified.checks
    work = identified.value
    if work is None:
        return stopped()

    titles_compared = job.raw is not None and bool(job.raw.titles_compared)
    classified = classify(found.copies, work.movie, titles_compared)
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

    laid = lay_out(job, work.movie, named.value, found, sha256, library, movies)
    checks += laid.checks
    return assemble(
        job,
        checks,
        operations=laid.value.operations,
        record=laid.value.record,
        basis=_basis(sha256, found, written=laid.value.paths),
    )


def _basis(sha256: str, found: Joined, written: Sequence[PathState] = ()) -> Basis:
    """What a plan was made from, which the executor compares before it
    changes anything:

    - the manifest;
    - every path join read;
    - TheDiscDB's reply;
    - every library path lay out writes, renames onto, or deletes (only a
      plan that reached lay out has these).
    """
    return Basis(
        manifest_sha256=sha256,
        paths=[*found.paths, *written],
        thediscdb={} if found.thediscdb is None else found.thediscdb.to_json(),
    )


def assemble(
    job: Manifest,
    checks: list[Check],
    *,
    operations: list[Operation],
    record: str | None,
    basis: Basis,
) -> Plan:
    """The plan from what the stages made: its checks in `Rule`'s order,
    whichever stage made each, and its gate from them."""
    checks = sorted(checks, key=lambda check: _ORDER[check.rule])
    return Plan(
        source=job.source,
        id=job.id,
        gate=gate(checks),
        checks=checks,
        operations=operations,
        record=record,
        basis=basis,
    )


def render(plan: Plan) -> str:
    """A plan as a person reads it."""
    lines = [f"{plan.source} {plan.id}: {plan.gate}"]
    lines += [
        f"  {'ok  ' if check.passed else 'FAIL'} {check.rule}: {check.detail}"
        for check in plan.checks
    ]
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
