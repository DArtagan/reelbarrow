"""The planner's stages on their own, each given only what it reads (*The
planner's structure*, in the design). The rules themselves are held through
the whole planner in `test_plan.py`; these hold what each stage takes and
returns, and how the planner puts their checks together."""

import json
from datetime import UTC, datetime
from pathlib import Path

import cases
import pytest

from reelbarrow.analyse import File, Video
from reelbarrow.model import Basis, BlurayPlaylist, Check, Gate, Role, Rule
from reelbarrow.needs import (
    Answers,
    DiscLabels,
    Evidence,
    LibraryFolders,
    LibraryPath,
    TmdbFind,
    TmdbMovie,
    WrongAnswer,
)
from reelbarrow.plan import Needed, Planned, assemble, plan
from reelbarrow.stages.classify import Classified, classify
from reelbarrow.stages.corroborate import corroborate
from reelbarrow.stages.gate import gate
from reelbarrow.stages.identify import identify
from reelbarrow.stages.join import Copy, DiscIdentity, join, label_for
from reelbarrow.thediscdb import agreed
from reelbarrow.thediscdb import client as thediscdb
from reelbarrow.tmdb import Movie


@pytest.fixture
def case() -> cases.Case:
    return cases.load("dvd-film-raw-unrecorded")


def rules(checks: list[Check]) -> list[Rule]:
    return [check.rule for check in checks]


def answered(case: cases.Case) -> Answers:
    """Every need the case's plan has, answered from its recording: TMDB's
    replies, TheDiscDB's, and an empty library."""
    return case.gathered().evidence.answers


def test_join_reads_the_manifest_and_its_analysis_alone(case):
    joined = join(case.manifest, case.analysis, Answers())
    assert joined.needs == frozenset()
    found = joined.value
    assert found is not None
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


def test_join_needs_theDiscDBs_reply_for_a_content_hash():
    case = cases.load("bluray-film-extras-labelled")
    content_hash = next(iter(case.thediscdb_replies))
    joined = join(case.manifest, case.analysis, Answers())
    assert joined.value is None
    assert joined.needs == frozenset({DiscLabels(content_hash)})
    again = join(case.manifest, case.analysis, answered(case))
    assert again.needs == frozenset()
    assert again.value is not None
    assert again.value.records


def test_identify_needs_tmdbs_films_then_the_films_record(case):
    identity = case.manifest.identity
    first = identify(identity, Answers())
    assert first.value is None
    assert first.needs == frozenset({TmdbFind("tt0064688")})
    find = TmdbFind("tt0064688")
    found = Answers([find.answered(case.tmdb_replies["find/tt0064688"])])
    second = identify(identity, found)
    assert second.needs == frozenset({TmdbMovie(38792)})
    # The checks made before the need are kept with it.
    assert rules(second.checks) == [Rule.KIND, Rule.IDENTIFIED, Rule.TMDB]


def test_identify_reads_arms_identity_and_tmdb(case):
    identified = identify(case.manifest.identity, answered(case))
    assert identified.needs == frozenset()
    assert identified.value is not None
    assert identified.value.movie.id == 38792
    assert all(check.passed for check in identified.checks)


def test_identify_without_an_identity_finds_no_work(case):
    identified = identify(None, Answers())
    assert identified.value is None
    assert rules(identified.checks) == [Rule.KIND]


def test_classify_finds_the_feature(case):
    found = join(case.manifest, case.analysis, Answers()).value
    assert found is not None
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
    made = case.plan()
    order = list(Rule)
    assert rules(made.checks) == sorted(rules(made.checks), key=order.index)


def test_checks_made_in_any_order_are_listed_in_the_rules_order(case):
    """Every rule, its checks made in reverse, comes out in `Rule`'s order."""
    made = [Check(rule=rule, passed=True, detail="") for rule in reversed(Rule)]
    basis = Basis(manifest_sha256="", paths=[])
    assembled = assemble(case.manifest, made, operations=[], basis=basis)
    assert rules(assembled.checks) == list(Rule)


def test_corroborate_reviews_an_extra_theDiscDB_calls_the_film():
    """Dredd's Blu-ray holds the film twice, `00801.mpls` in 2D and
    `00800.mpls` in 3D, and TheDiscDB labels both `MainMovie`. One taken as
    the feature leaves the other an extra by elimination, which TheDiscDB
    says is another version of the film, or a second film: never a
    featurette to file by its name. The label is dropped, so a review shows
    the fallback name it would have."""
    fixture = Path(__file__).parent / "fixtures" / "thediscdb" / "dredd-bluray.json"
    replies = json.loads(fixture.read_text())
    (content_hash,) = replies
    records = thediscdb.Recorded(replies).reply(content_hash).records()
    labels = agreed(records)
    film = Movie(id=49049, title="Dredd", release_date="2012-09-07")

    def copy(playlist: str) -> Copy:
        title = BlurayPlaylist(playlist, 5751.788)
        found = label_for(title, labels)
        assert found is not None
        video = Video(duration=5751.7, chapters=[])
        return Copy(
            transcode=File(
                path=f"completed/{playlist}.mkv",
                mtime=datetime(2026, 1, 1, tzinfo=UTC),
                size=1,
                video=video,
            ),
            video=video,
            title=title,
            label=found[1],
            label_entry=found[0],
        )

    classified = [
        Classified(copy("00801.mpls"), Role.FEATURE),
        Classified(copy("00800.mpls"), Role.EXTRA),
    ]
    corroborated = corroborate(classified, film, records)
    (labels_check,) = [c for c in corroborated.checks if not c.passed]
    assert labels_check.rule is Rule.LABELS
    assert labels_check.path == "completed/00800.mpls.mkv"
    assert labels_check.detail == (
        "found to be the extra, and is MainMovie 'Dredd (3D)' for 00800.mpls"
    )
    feature, extra = corroborated.value
    assert feature.copy.label is not None
    assert extra.copy.label is None


def test_a_rule_and_a_path_are_made_once_in_a_plan(case):
    """Replay and the review UI line a check up by its rule and path."""
    twice = [Check(rule=Rule.NAME, path="a.mkv", passed=True, detail="")] * 2
    basis = Basis(manifest_sha256="", paths=[])
    with pytest.raises(ValueError, match=r"two name checks of a\.mkv"):
        assemble(case.manifest, twice, operations=[], basis=basis)


@pytest.mark.parametrize("name", cases.names())
def test_every_fixtures_plan_makes_each_rule_and_path_once(name):
    """Each case's own plan, as its tests plan it, is made at all: `assemble`
    refuses one that repeats a rule and path."""
    made = cases.load(name).plan()
    pairs = [(c.rule, c.path) for c in made.checks]
    assert len(pairs) == len(set(pairs))


def test_lay_out_needs_every_target_and_the_films_folders_at_once(case):
    """The library is asked once, for everything lay out writes, rather
    than a path at a time."""
    found = answered(case)
    without_library = Answers(
        answer
        for answer in found
        if not isinstance(answer.need, LibraryPath | LibraryFolders)
    )
    needed = plan(Evidence(case.manifest, case.analysis, without_library))
    assert isinstance(needed, Needed)
    folders = {n for n in needed.needs if isinstance(n, LibraryFolders)}
    paths = {n.path for n in needed.needs if isinstance(n, LibraryPath)}
    assert folders == {LibraryFolders("Monte Carlo or Bust! (1969)", 38792)}
    made = case.plan()
    written = {
        state.path for state in made.basis.paths if state.path.startswith("movies/")
    }
    assert paths == written


def test_planning_one_evidence_twice_plans_the_same(case):
    evidence = case.gathered().evidence
    first, second = plan(evidence), plan(evidence)
    assert isinstance(first, Planned)
    assert first == second


def test_the_answers_order_changes_no_plan(case):
    """Answers given in any order are the same evidence, and plan alike."""
    found = answered(case)
    backwards = Answers(reversed(list(found)))
    forwards = plan(Evidence(case.manifest, case.analysis, found))
    assert plan(Evidence(case.manifest, case.analysis, backwards)) == forwards


def test_an_answer_of_the_wrong_form_fails_where_it_is_made():
    """The need reads its answer as it makes it, so a bad answerer is
    caught at the answer, not at the first stage to read it."""
    with pytest.raises(WrongAnswer, match="TmdbFind"):
        TmdbFind("tt1").answered(["not", "a", "find", "reply"])


def test_an_answer_names_its_need_and_reads_as_the_need_says(case):
    find = TmdbFind("tt0064688")
    answer = find.answered(case.tmdb_replies["find/tt0064688"])
    assert answer.need == find
    assert answer.value == [38792]
    assert Answers([answer])[find] == [38792]
