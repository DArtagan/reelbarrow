"""The planner's stages on their own, each given only what it reads (*The
planner's structure*, in the design). The rules themselves are held through
the whole planner in `test_plan.py`; these hold what each stage takes and
returns, and how the planner puts their checks together."""

import cases
import pytest

from reelbarrow.model import Check, Gate, Rule
from reelbarrow.plan import plan
from reelbarrow.stages.classify import classify
from reelbarrow.stages.gate import gate
from reelbarrow.stages.identify import identify
from reelbarrow.stages.join import DiscIdentity, join, source


@pytest.fixture
def case() -> cases.Case:
    return cases.load("dvd-film-raw-unrecorded")


def rules(checks: list[Check]) -> list[Rule]:
    return [check.rule for check in checks]


def test_join_reads_the_manifest_and_its_analysis_alone(case):
    joined = join(case.manifest, case.analysis)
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
    ]


def test_identify_reads_arms_identity_and_tmdb(case):
    identified = identify(case.manifest.identity, case.tmdb)
    assert identified.value is not None
    assert identified.value.movie.id == 38792
    assert all(check.passed for check in identified.checks)


def test_identify_without_an_identity_finds_no_work(case):
    identified = identify(None, case.tmdb)
    assert identified.value is None
    assert rules(identified.checks) == [Rule.KIND]


def test_classify_finds_the_feature_and_its_raw_source(case):
    found = join(case.manifest, case.analysis).value
    movie = case.tmdb.movie(38792)
    classified = classify(found.copies, movie)
    assert classified.value is not None
    assert classified.value.copy is found.copies[0]
    assert found.raw is not None
    paired = source(found.raw, classified.value.copy)
    assert [f.name for f in paired.value] == ["B1_t00.mkv"]
    assert rules(paired.checks) == [Rule.PAIRING]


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
    # Job 34 passes every rule there is but leftovers, a failed job's.
    assert rules(made.checks) == [rule for rule in order if rule is not Rule.LEFTOVERS]
