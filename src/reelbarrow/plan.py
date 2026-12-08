"""The planner: one manifest's unit of work, through its stages, to a plan.

Steps 3-6 of *The service* in the design, built as far as a film whose
completed folder holds its feature alone, and whose raw copy is that title's
MKV, and a failed job that left no file, whose empty folders are
leftovers. Everything else plans for review, with the checks that say why,
so no case the rules don't yet cover can file itself.

The stages are in `reelbarrow.stages` (*The planner's structure*): join,
identify, classify, lay out and gate. This runs them in order, each given
what it reads, and gathers their checks into the plan. The planner reads
the manifest, its analysis (`reelbarrow.analyse`) and the library, and
measures nothing itself, so a fixture plans exactly as the share does.
"""

import hashlib
import json

from reelbarrow.analyse import Analysis, File

# Asked while planning, until the gatherer asks them before it: the
# interfaces the planner imports, which `tests/test_planner_imports.py` names.
from reelbarrow.interfaces import Library, Tmdb
from reelbarrow.manifest import Manifest
from reelbarrow.model import (
    Basis,
    Check,
    DeleteFolder,
    Edit,
    MakeFolder,
    Operation,
    Plan,
    Rename,
    Rule,
    Write,
)
from reelbarrow.stages.classify import classify
from reelbarrow.stages.gate import gate
from reelbarrow.stages.identify import identify
from reelbarrow.stages.join import DiscIdentity, join, nothing_to_file, source
from reelbarrow.stages.lay_out import lay_out, lay_out_leftovers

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
) -> Plan:
    # The basis's, and disc.json's `from`, so one hash of the manifest.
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

    checks: list[Check] = []
    joined = join(job, analysis)
    checks += joined.checks
    found = joined.value

    identified = identify(job.identity, tmdb)
    checks += identified.checks
    work = identified.value

    feature = None
    if work is not None:
        classified = classify(found.copies, work.movie)
        checks += classified.checks
        feature = classified.value

    # Checked whether or not the disc is known, so a review shows the raw
    # copy's checks too. Its folder in the library is named by the disc's
    # identity, though, so without one its moves aren't planned.
    raw_source: list[File] = []
    if found.raw is not None and feature is not None:
        paired = source(found.raw, feature.copy)
        checks += paired.checks
        raw_source = paired.value

    operations: list[Operation] = []
    record: str | None = None
    paths = list(found.paths)
    if work is not None and feature is not None:
        identity = found.identity
        laid = lay_out(
            job,
            work.movie,
            feature,
            found.completed,
            raw_source,
            identity if isinstance(identity, DiscIdentity) else None,
            sha256,
            library,
            movies,
        )
        checks += laid.checks
        operations = laid.value.operations
        record = laid.value.record
        paths += laid.value.paths

    return assemble(
        job,
        checks,
        operations=operations,
        record=record,
        basis=Basis(manifest_sha256=sha256, paths=paths),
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
            case DeleteFolder():
                lines.append(f"  delete       {op.path}")
        lines.append(f"               {op.reason}")
    return "\n".join(lines)
