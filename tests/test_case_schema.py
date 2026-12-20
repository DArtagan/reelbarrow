"""`docs/case.schema.json` documents what a case records, every answer in
the form its need reads, so the schema and the reader can't differ.

A case's `answers` are read through each need (`Need.read`), and the schema
types each kind's `given` from the same declaration (`Need.given_form`).
These hold the two together: every case validates against the schema, a
wrong answer fails both, and every kind of need declares its form.
"""

import json
from pathlib import Path
from typing import get_args

import cases
import pytest
from jsonschema import Draft202012Validator
from jsonschema.protocols import Validator

from reelbarrow.case import Case, case_schema
from reelbarrow.needs import KINDS, AnyNeed, ServiceReply, WrongAnswer

# The corpora pulled from the service's case folder, where a checkout has
# them (`docs/replay.md`, *Capturing*): every case reelbarrow wrote. A
# worktree reaches the main checkout's, a folder or two up, as replay's
# practices do.
CAPTURES = next(
    (
        found
        for parent in Path(__file__).parents
        if any((found := parent / "captures").glob("corpus-*"))
    ),
    None,
)


@pytest.fixture(scope="module")
def validator() -> Validator:
    schema = case_schema()
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


def errors(validator: Validator, document: dict) -> list[str]:
    return [
        f"{'/'.join(map(str, error.absolute_path))}: {error.message[:200]}"
        for error in validator.iter_errors(document)
    ]


@pytest.mark.parametrize("name", cases.names())
def test_every_fixture_is_a_case_the_schema_describes(validator, name):
    document = json.loads(cases.load(name).to_bytes())
    assert errors(validator, document) == []


def test_every_kind_of_need_declares_its_answers_form():
    (union, _) = get_args(AnyNeed)
    assert get_args(union) == KINDS
    for kind in KINDS:
        assert "given_form" in vars(kind) or issubclass(kind, ServiceReply), kind


@pytest.mark.parametrize(
    ("kind", "wrong"),
    [
        ("subtitle_tracks", {"measure_version": 1, "measured": {"subtitles": [{}]}}),
        ("video_probe", {"measure_version": "1", "measured": {"error": "x"}}),
        ("video_md5", {"measured": {"md5": "0" * 32}}),
        ("disc_structure", {"measure_version": 1, "measured": {"kind": "vhs"}}),
        ("library_path", {"present": "yes"}),
        ("library_folders", {"folders": [1]}),
        ("carried_out", [{"hash": "a"}]),
    ],
)
def test_an_answer_not_of_its_needs_form_fails_both(validator, kind, wrong):
    """The schema refuses what the reader refuses: one form, declared once."""
    case = cases.load("bluray-film-backup-recorded-afterwards")
    if kind == "carried_out":
        case = cases.load("failed-before-any-folder")
    document = json.loads(case.to_bytes())
    (answer,) = [a for a in document["answers"] if a["need"]["kind"] == kind][:1]
    answer["given"] = wrong
    assert errors(validator, document)
    with pytest.raises(WrongAnswer):
        Case.read(json.dumps(document)).evidence  # noqa: B018


def test_a_service_reply_is_documented_as_its_own_json(validator):
    """TMDB's and TheDiscDB's replies are theirs, trimmed: any JSON."""
    schema = case_schema()["$defs"]
    assert schema["TmdbMovieAnswer"]["properties"]["given"] == {
        "$ref": "#/$defs/JsonValue"
    }


def corpus_cases() -> list[Path]:
    if CAPTURES is None:
        return []
    return sorted(CAPTURES.glob("corpus-*/*/reelbarrow-*.json"))


@pytest.mark.skipif(not corpus_cases(), reason="no corpus in captures/")
def test_every_corpus_case_read_is_one_the_schema_describes(validator):
    """A case of schema 2, read through its upgrade, is one of schema 3.
    A corpus of an older schema is history (`docs/replay.md`), and no
    reelbarrow reads it."""
    failures = {}
    for path in corpus_cases():
        data = path.read_bytes()
        if json.loads(data).get("schema") not in (2, 3):
            continue
        document = json.loads(Case.read(data).to_bytes())
        if found := errors(validator, document):
            failures[str(path)] = found[:3]
    assert failures == {}
