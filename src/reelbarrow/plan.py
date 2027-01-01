"""The planner: one manifest's unit of work, through its stages, to a plan.

Steps 3-6 of *The service* in the design. They are built as far as two
cases:

- a film whose copies are its feature and its extras, its raw copy their
  MKVs or the disc's Blu-ray backup;
- a failed job that left no file, whose empty folders are leftovers;
- a failed job that left a raw copy alone, of a disc the library holds whole;
- a job none of whose files is on the share, which has nothing left to do.

Everything else plans for review, with the checks that say why, so no case
the rules don't yet cover can file itself.

The stages are in `reelbarrow.stages` (*The planner's structure*):
measure, join, identify, classify, corroborate, name, lay out, and gate.
This runs them in order, gives each what it reads, and gathers their checks
into the plan.

The planner reads its evidence (`reelbarrow.needs.Evidence`) and nothing
else: the manifest, its analysis (`reelbarrow.analyse`, the unit's
listing), and the needs answered, its measurements among them. A stage missing an answer returns a need, and the planner
returns the needs (`Needed`) for the gatherer to answer. It measures and
asks nothing itself, so a case's evidence plans exactly as the share and
the services did.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import assert_never

from reelbarrow.manifest import Manifest, State
from reelbarrow.model import (
    Check,
    DeleteFile,
    DeleteFolder,
    Edit,
    MakeFolder,
    Need,
    Operation,
    Plan,
    Rename,
    Rule,
    Write,
)
from reelbarrow.needs import Evidence, LibraryEntries
from reelbarrow.stages.choose import choose
from reelbarrow.stages.choose.failed import left_by_failure, weigh_failed
from reelbarrow.stages.choose.outcome import (
    Found,
    NotApplicable,
    NothingToAdd,
    Refused,
    Unanswered,
)
from reelbarrow.stages.classify import classify
from reelbarrow.stages.corroborate import corroborate
from reelbarrow.stages.gate import gate
from reelbarrow.stages.identify import identify
from reelbarrow.stages.join import join, nothing_to_file
from reelbarrow.stages.lay_out import lay_out, lay_out_leftovers
from reelbarrow.stages.measure import measure
from reelbarrow.stages.name import film_key, name
from reelbarrow.stages.nothing_left import nothing_left

# The order a plan lists its rules in, whichever stage made each.
_ORDER = {rule: place for place, rule in enumerate(Rule)}


@dataclass(frozen=True)
class Needed:
    """Planning stopped at a stage with needs the evidence doesn't answer.
    The gatherer answers them and plans again."""

    needs: frozenset[Need]

    def __post_init__(self) -> None:
        if not self.needs:
            raise ValueError("needed, and nothing named")


def plan(evidence: Evidence, movies: str = "movies") -> Plan | Needed:
    """Plan one manifest's unit of work from its evidence alone.

    The stages run in order on the manifest, its analysis, and the needs
    answered. The plan gathers their checks and their operations, and is
    gated automatic only where every check passed. What it was made from is
    `evidence`, which its case records.

    Planning stops at the first stage that has nothing to hand on, so a plan
    holds operations only where every stage made its part. It stops too at
    the first stage with needs the evidence doesn't answer, and returns
    them: nothing of a plan is made from a question unanswered. `movies` is
    the film library's folder, as `Settings.movies` names it."""
    job, analysis, answers = evidence.manifest, evidence.analysis, evidence.answers

    # Every measurement of the listing first, whatever reads it, so a case
    # holds them all wherever its plan stops.
    measuring = measure(analysis, answers)
    if measuring.needs:
        return Needed(measuring.needs)
    measured = measuring.value
    assert measured is not None

    # Nothing of the job's on the share: nothing to do, whatever its state.
    # Asked before its folders are taken for leftovers: an empty one can be a
    # later job's.
    left = nothing_left(job, measured, answers)
    if left is not None:
        if left.needs:
            return Needed(left.needs)
        return assemble(job, left.checks, [])

    # Nothing to file, so nothing to identify: TMDB isn't asked.
    empty = nothing_to_file(job, measured)
    if empty is not None:
        return assemble(job, empty.checks, lay_out_leftovers(empty.value))

    joined = join(job, measured, answers)
    if joined.needs:
        return Needed(joined.needs)
    found = joined.value
    assert found is not None
    checks = list(joined.checks)

    def stopped() -> Plan:
        """The plan where a stage has nothing to hand on: its checks, and
        no operations."""
        return assemble(job, checks, [])

    identified = identify(job.identity, answers)
    if identified.needs:
        return Needed(identified.needs)
    checks += identified.checks
    work = identified.value
    if work is None:
        return stopped()

    # A failed job that left a raw copy alone has nothing to classify or file:
    # only whether the library has its disc is left to ask.
    abandoned = left_by_failure(job, measured)
    if abandoned is not None:
        film = film_key(work.movie)
        if film.value is not None:
            asked = LibraryEntries.of(film.value)
            if asked not in answers:
                return Needed(frozenset({asked}))
            match weigh_failed(
                job, measured, abandoned, found.identity, answers[asked], answers
            ):
                case Unanswered(needs):
                    return Needed(needs)
                case Found(value, why):
                    # Join's checks are of a job with copies to file.
                    kept = [c for c in checks if c.rule not in _COPY_RULES]
                    return assemble(job, kept + film.checks + why, value.operations)
                case Refused(why):
                    checks += why
                case NotApplicable():
                    pass
                case outcome:
                    assert_never(outcome)

    classified = classify(found.copies, work.movie, found.titles_compared, answers)
    if classified.needs:
        return Needed(classified.needs)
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

    laid = lay_out(job, work.movie, named.value, found, answers, movies)
    if laid.needs:
        return Needed(laid.needs)
    operations = laid.value
    assert operations is not None
    checks += laid.checks

    # Where the library already holds the film, its copies are weighed
    # against the job's: every one already there, the same or better, the
    # job's are deleted and nothing is filed; or the job's, the better, replace
    # them.
    entry = answers[LibraryEntries.of(named.value.film)]
    if entry.held:
        match choose(job, operations, found, entry, answers):
            case Unanswered(needs):
                return Needed(needs)
            case Found(value, why):
                # Lay out's checks are of filing into a library without the film,
                # which this plan doesn't: they give way to choose's account.
                kept = [c for c in checks if c.rule not in _FILING_RULES]
                if isinstance(value, NothingToAdd):
                    kept = [_nothing_filed(job, value, c) for c in kept]
                return assemble(job, kept + why, value.operations)
            case Refused(why):
                checks += why
            case NotApplicable():
                # Lay out's own check of the library sends it to review.
                pass
            case outcome:
                assert_never(outcome)
    return assemble(job, checks, operations)


# The checks lay out makes of what filing writes into the library, as though
# none of the film were there.
_FILING_RULES = frozenset({Rule.IGNORE_MARKERS, Rule.LIBRARY})


# The checks join makes of a job's copies, and of the state a job with any to
# file is in: a failed job that left a raw copy alone has none.
_COPY_RULES = frozenset(
    {
        Rule.STATE,
        Rule.COMPLETED_FOLDER,
        Rule.RAW_COPY,
        Rule.RAW_FOLDER,
        Rule.PAIRING,
    }
)


def _nothing_filed(job: Manifest, deletion: NothingToAdd, check: Check) -> Check:
    """A check as it stands for a plan that files nothing. The stages before
    choose make theirs without knowing whether anything is filed. One that
    failed over how to file a copy would hold its job in review for a question
    the copy's deletion doesn't raise:

    - that the job failed is no reason to keep what the library has as good or
      better;
    - which of a whole and its parts to file, which a job from before titles were
      compared always fails;
    - whether a subtitle track is rightly forced, of a transcode to be deleted;
    - which disc it is, where the library's copy was found by what it holds.

    No other failed check is changed."""
    if check.passed:
        return check
    match check.rule:
        case Rule.STATE if job.state is State.FAILED:
            detail = "the job failed, and nothing of it is filed"
        case Rule.WHOLES_AND_PARTS:
            detail = "nothing is filed, so there is no whole or part to keep"
        case Rule.SUBTITLES:
            detail = f"nothing is filed, so no flag is set: {check.detail}"
        case Rule.DISC_IDENTITY if deletion.by_contents:
            detail = f"{check.detail}: nothing is filed under it, and none is needed"
        case _:
            return check
    return Check(rule=check.rule, path=check.path, passed=True, detail=detail)


def assemble(job: Manifest, checks: list[Check], operations: list[Operation]) -> Plan:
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
                lines.append(
                    f"  {'rewrite' if op.replaces else 'write  '}      {op.path}"
                )
            case DeleteFile() | DeleteFolder():
                lines.append(f"  delete       {op.path}")
        lines.append(f"               {op.reason}")
    return "\n".join(lines)
