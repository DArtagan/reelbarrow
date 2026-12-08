"""The planner: one manifest's unit of work, through its stages, to a plan.

Steps 3-6 of *The service* in the design, built as far as a film whose
copies are its feature and its extras, whose raw copy is their MKVs or the
disc's Blu-ray backup, and a failed job that left no file, whose empty
folders are leftovers. Everything else plans for review, with the checks
that say why, so no case the rules don't yet cover can file itself.

The stages are in `reelbarrow.stages` (*The planner's structure*): join,
identify, classify, corroborate, name, lay out and gate. This runs them in
order, each given what it reads, and gathers their checks into the plan. The
planner reads the manifest, its analysis (`reelbarrow.analyse`), TheDiscDB's
reply for the disc, and the library, and measures nothing itself, so a
fixture plans exactly as the share does.
"""

import hashlib
import json
from collections.abc import Mapping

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
    Plan,
    Rename,
    Rule,
    Write,
)
from reelbarrow.stages.classify import classify
from reelbarrow.stages.corroborate import corroborate
from reelbarrow.stages.gate import gate
from reelbarrow.stages.identify import identify
from reelbarrow.stages.join import join, nothing_to_file
from reelbarrow.stages.lay_out import lay_out, lay_out_leftovers
from reelbarrow.stages.name import name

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
    thediscdb: Mapping[str, dict] | None = None,
) -> Plan:
    """`thediscdb` is TheDiscDB's reply for the disc, by content hash, as
    the gatherer asked it before planning (`stages.join.content_hash` says
    which); a disc with a content hash TheDiscDB wasn't asked about goes to
    review."""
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
    joined = join(job, analysis, thediscdb or {})
    checks += joined.checks
    found = joined.value
    basis = Basis(manifest_sha256=sha256, paths=list(found.paths))
    if found.thediscdb:
        basis = basis.model_copy(update={"thediscdb": found.thediscdb})

    identified = identify(job.identity, tmdb)
    checks += identified.checks
    work = identified.value
    if work is None:
        return assemble(job, checks, operations=[], record=None, basis=basis)

    titles_compared = job.raw is not None and bool(job.raw.titles_compared)
    classified = classify(found.copies, work.movie, titles_compared)
    checks += classified.checks
    if not classified.value:
        return assemble(job, checks, operations=[], record=None, basis=basis)

    corroborated = corroborate(classified.value, work.movie, found.records)
    checks += corroborated.checks

    volume_label = job.disc.label if job.disc is not None else None
    named = name(corroborated.value, work.movie, volume_label)
    checks += named.checks
    if named.value is None:
        return assemble(job, checks, operations=[], record=None, basis=basis)

    laid = lay_out(job, work.movie, named.value, found, sha256, library, movies)
    checks += laid.checks
    basis = basis.model_copy(update={"paths": basis.paths + laid.value.paths})
    return assemble(
        job,
        checks,
        operations=laid.value.operations,
        record=laid.value.record,
        basis=basis,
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
