"""The case: everything about one unit of work, in one file named
`reelbarrow-<hash>.json` (*What a case holds*, step 7 of *The service*, in
the design).

It is the record every part reads or writes: the gatherer makes it once a
plan is made (`reelbarrow.gather`), the case folder keeps it
(`reelbarrow.case_dir`), the executor carries its plan out and writes it
into the film's folder (`reelbarrow.executor`), and replay plans it again
(`reelbarrow.replay`). So it lives apart from all of them, and holds no
behaviour but its own: its name, its hash, and reading and writing itself.

`python -m reelbarrow.case` writes its schema, `docs/case.schema.json`.
"""

import base64
import hashlib
import json
from datetime import datetime
from enum import StrEnum
from importlib.metadata import version
from pathlib import Path
from typing import Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_serializer,
    model_validator,
)

from reelbarrow.analyse import Analysis
from reelbarrow.manifest import Manifest
from reelbarrow.model import Plan
from reelbarrow.needs import Evidence


class Outcome(StrEnum):
    DONE = "done"
    # Dry run: not attempted.
    REFUSED = "refused"
    FAILED = "failed"
    # A step before it failed.
    NOT_RUN = "not_run"
    # Nothing to do: an artwork neither provider has.
    SKIPPED = "skipped"


class Result(StrEnum):
    FILED = "filed"
    # Dry run: every change refused, the share as it was.
    DRY_RUN = "dry_run"
    # An operation failed part way; each step says whether it was done.
    INCOMPLETE = "incomplete"
    # Nothing done, and the manifest is to be planned again.
    BASIS_CHANGED = "basis_changed"
    # A sidecar couldn't be rendered, so nothing was done.
    NOT_RENDERED = "not_rendered"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Step(Model):
    step: str
    path: str | None = Field(
        description="What it acted on: an operation's `path`, or a rename's "
        "`source`, so a step lines up with its operation and the checks "
        "about that path; the case's file; the folder Plex scans. Null: "
        "about the plan as a whole, as the basis is."
    )
    outcome: Outcome
    detail: str


class Replies(Model):
    """The replies the planner was given, trimmed, by service and then by
    request, as the unit's clients recorded them by the time the plan was
    made: its evidence, and nothing else. A need answered later is one more
    entry of this kind."""

    tmdb: dict[str, dict] = Field(default_factory=dict)
    thediscdb: dict[str, dict] = Field(
        default_factory=dict,
        description="TheDiscDB's reply for the disc, by content hash. Empty: "
        "not asked, the disc having no content hash.",
    )


class SidecarReplies(Model):
    """What the sidecars asked while the plan was carried out, beyond the
    plan's evidence, trimmed and by request: part of carrying it out, so
    never hashed."""

    tmdb: dict[str, dict] = Field(
        default_factory=dict,
        description="TMDB's replies the planner wasn't given: a film's "
        "credits and images.",
    )
    fanart: dict[str, dict] = Field(default_factory=dict)


# The bits of a case's SHA-256 its name keeps: 12 characters of base32,
# 5 bits each. Two of 100,000 cases share a name about 1 in 230 million
# times, so a name can be compared across a whole corpus, not only within
# one job's cases.
CASE_HASH_BITS = 60


class Case(Model):
    """Everything about one unit of work, in one file named
    `reelbarrow-<hash>.json`: what the planner was given, the plan it made,
    and, once the plan is carried out, what that did."""

    # Why it holds what it does, where it is written, and how it is named are
    # the design's (*What a case holds*, step 7 of *The service*): the
    # docstring above is the schema's description, for a reader of the file.

    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        populate_by_name=True,
        title="reelbarrow case",
    )

    schema_: Literal[1] = Field(alias="schema", default=1)
    source: str
    id: str
    version: str = Field(description="reelbarrow's, that planned it.")
    planned: AwareDatetime
    manifest: Manifest = Field(description="As it was when it was planned.")
    analysis: Analysis = Field(description="`reelbarrow analyse`'s document.")
    replies: Replies = Field(
        description="TMDB's and TheDiscDB's, trimmed, as the planner was "
        "given them: its evidence, which the hash covers."
    )
    plan: Plan
    # What carrying the plan out did: the outcome, never hashed. Left out:
    # not carried out.
    result: Literal[Result.FILED, Result.INCOMPLETE] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    started: AwareDatetime | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    finished: AwareDatetime | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    steps: list[Step] | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
        description="Each operation, in the plan's order. Left out, with "
        "the rest of the outcome: the plan wasn't carried out.",
    )
    sidecar_replies: SidecarReplies | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
        description="What the sidecars asked while the plan was carried out. "
        "Left out: not carried out. A fixture keeps them without the rest of "
        "the outcome, so a test can carry its plan out.",
    )

    @model_validator(mode="after")
    def _carried_out_whole(self) -> Self:
        outcome = (self.result, self.started, self.finished, self.steps)
        if any(part is None for part in outcome) and any(
            part is not None for part in outcome
        ):
            raise ValueError("result, started, finished, and steps go together")
        # A fixture keeps what the sidecars asked, so its plan can be carried
        # out in a test, without the rest of an outcome; a case carried out
        # always has them.
        if self.result is not None and self.sidecar_replies is None:
            raise ValueError("a case carried out keeps its sidecar_replies")
        asked_twice = self.sidecar_replies and (
            self.sidecar_replies.tmdb.keys() & self.replies.tmdb.keys()
        )
        if asked_twice:
            raise ValueError(f"{sorted(asked_twice)} are the plan's evidence")
        for given in (self.manifest, self.analysis, self.plan):
            if (given.source, given.id) != (self.source, self.id):
                raise ValueError(f"{given.id}'s {type(given).__name__}")
        return self

    @field_serializer("manifest")
    def _manifest(self, manifest: Manifest) -> dict:
        # Its own form, which leaves out what was never recorded.
        return manifest.to_json()

    @property
    def evidence(self) -> Evidence:
        """What the planner starts from: the manifest and the analysis, no
        need answered yet. Its recorded answers are `answerers.Recording`'s,
        so planning this with them makes the case's plan again."""
        return Evidence(self.manifest, self.analysis)

    @property
    def hashed(self) -> dict:
        """What its hash covers, as JSON: every answer the planner had, each
        counted once. That is the analysis, the replies it was given, and
        the plan's basis, which holds the rest (the manifest's own hash, the
        library's answer, and every path's state). The manifest is the
        basis's `manifest_sha256`, and the unit's `source` and `id` are the
        analysis's. Never the outcome, `planned`, or `version`."""
        return {
            "analysis": self.analysis.to_json(),
            "replies": self.replies.model_dump(mode="json"),
            "basis": self.plan.basis.model_dump(mode="json"),
        }

    @property
    def hash(self) -> str:
        """Its name's hash: the first 60 bits of the SHA-256 of `hashed`,
        as canonical JSON, in 12 characters of lowercase base32.
        Lowercase alone, since the share is SMB's, which takes two names
        differing only in case for one.

        Planning the same evidence again gives the same hash, a case carried
        out keeps the name it was planned under, and any case's name is
        computed again from its own contents."""
        canonical = json.dumps(
            self.hashed,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        digest = hashlib.sha256(canonical.encode()).digest()
        # Base32 turns each 5 bytes into 8 characters, each of 5 bits, so
        # the first 10 bytes give 16, and the first 12 of those are the
        # first 60 bits.
        characters = CASE_HASH_BITS // 5
        return base64.b32encode(digest[:10]).decode()[:characters].lower()

    @classmethod
    def made(cls, plan: Plan, evidence: Evidence, planned: datetime) -> "Case":
        """A plan just made, as its case: `evidence` is what it was made
        from. The services' replies among its answers are the case's
        `replies`, and the library's are in the plan's basis already."""
        answers = evidence.answers
        return cls(
            source=plan.source,
            id=plan.id,
            version=version("reelbarrow"),
            planned=planned,
            manifest=evidence.manifest,
            analysis=evidence.analysis,
            replies=Replies(
                tmdb=dict(sorted(answers.replies("tmdb").items())),
                thediscdb=dict(sorted(answers.replies("thediscdb").items())),
            ),
            plan=plan,
        )

    @classmethod
    def read(cls, data: bytes | str) -> "Case":
        """A case as written by any reelbarrow of its `schema`: fields this
        one doesn't know are ignored, so a newer writer's case loads."""
        return cls.model_validate_json(data, extra="ignore")

    def to_bytes(self) -> bytes:
        return (
            self.model_dump_json(by_alias=True, indent=2, ensure_ascii=False) + "\n"
        ).encode()


def case_name(hash: str) -> str:
    return f"reelbarrow-{hash}.json"


CASE_SCHEMA_FILE = Path(__file__).parents[2] / "docs" / "case.schema.json"


def case_schema() -> dict:
    """The case's JSON Schema, as `docs/case.schema.json` holds it: what a
    writer may produce, strictly. `python -m reelbarrow.case` writes it."""
    document = Case.model_json_schema(by_alias=True, mode="validation")
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://github.com/DArtagan/reelbarrow/blob/main/docs/case.schema.json",
        **document,
    }


if __name__ == "__main__":
    CASE_SCHEMA_FILE.write_text(json.dumps(case_schema(), indent=2) + "\n")
    print("docs/case.schema.json")
