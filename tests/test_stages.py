"""The planner's stages on their own, each given only what it reads (*The
planner's structure*, in the design). The rules themselves are held through
the whole planner in `test_plan.py`; these hold what each stage takes and
returns, and how the planner puts their checks together."""

import cases
import pytest

from reelbarrow.model import Basis, Check, Gate, Role, Rule
from reelbarrow.plan import assemble, plan
from reelbarrow.stages.classify import classify
from reelbarrow.stages.gate import gate
from reelbarrow.stages.identify import identify
from reelbarrow.stages.join import DiscIdentity, join


@pytest.fixture
def case() -> cases.Case:
    return cases.load("dvd-film-raw-unrecorded")


def rules(checks: list[Check]) -> list[Rule]:
    return [check.rule for check in checks]


def test_join_reads_the_manifest_and_its_analysis_alone(case):
    joined = join(case.manifest, case.analysis, {})
    found = joined.value
    assert [copy.name for copy in found.copies] == [
        "Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969).mkv"
    ]
    assert found.raw is not None
    assert [f.name for f in found.raw.files] == ["B1_t00.mkv"]
    assert isinstance(found.identity, DiscIdentity)
    assert rules(joined.checks) == [
        Rule.STATE,
        Rule.RECORDED_PATHS,
        Rule.COMPLETED_FOLDER,
        Rule.DISC_IDENTITY,
        Rule.RAW_COPY,
        Rule.RAW_FOLDER,
        Rule.PAIRING,
    ]
    # Each copy paired with its source as it is joined.
    (copy,) = found.copies
    assert copy.source is not None
    assert copy.source.name == "B1_t00.mkv"
    assert found.paired


def test_identify_reads_arms_identity_and_tmdb(case):
    identified = identify(case.manifest.identity, case.tmdb)
    assert identified.value is not None
    assert identified.value.movie.id == 38792
    assert all(check.passed for check in identified.checks)


def test_identify_without_an_identity_finds_no_work(case):
    identified = identify(None, case.tmdb)
    assert identified.value is None
    assert rules(identified.checks) == [Rule.KIND]


def test_classify_finds_the_feature(case):
    found = join(case.manifest, case.analysis, {}).value
    movie = case.tmdb.movie(38792)
    classified = classify(found.copies, movie, titles_compared=False)
    ((feature, role),) = [(c.copy, c.role) for c in classified.value]
    assert feature is found.copies[0]
    assert role is Role.FEATURE


def test_one_failed_check_gates_the_whole_plan_for_review():
    passed = Check(rule=Rule.STATE, passed=True, detail="")
    failed = Check(rule=Rule.LIBRARY, passed=False, detail="")
    assert gate([passed]) is Gate.AUTOMATIC
    assert gate([passed, failed]) is Gate.REVIEW


def test_a_plan_lists_its_checks_in_the_rules_order(case):
    """Whichever stage made a check, it takes its place in `Rule`'s order,
    so a plan reads the same however the stages are arranged."""
    from reelbarrow.tmdb.client import Recorded

    made = plan(
        case.manifest, case.analysis, Recorded(case.tmdb_replies), cases.Library()
    )
    order = list(Rule)
    assert rules(made.checks) == sorted(rules(made.checks), key=order.index)


def test_checks_made_in_any_order_are_listed_in_the_rules_order(case):
    """Every rule, its checks made in reverse, comes out in `Rule`'s order."""
    made = [Check(rule=rule, passed=True, detail="") for rule in reversed(Rule)]
    basis = Basis(manifest_sha256="", paths=[])
    assembled = assemble(case.manifest, made, operations=[], record=None, basis=basis)
    assert rules(assembled.checks) == list(Rule)
