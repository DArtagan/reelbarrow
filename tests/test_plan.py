"""The planner, held against the fixtures table's rows, one case at a time.

Cases are loaded by `cases.load`; each is named for what it holds:

- `dvd-film-raw-unrecorded`: a DVD film from before the raw copy's record,
  its completed folder holding the feature alone, and its raw copy the one
  MKV written while the job ran
"""

import re
from datetime import UTC, datetime

import cases
import pytest

from reelbarrow.analyse import (
    Analysis,
    DvdDisc,
    Measured,
    MeasuredFile,
    SubtitleTrack,
    UnreadDisc,
    Video,
)
from reelbarrow.case import Case
from reelbarrow.disc_record import DiscRecord
from reelbarrow.intake import FoundBy
from reelbarrow.manifest import IdentityReason, Manifest, State
from reelbarrow.model import (
    DeleteFolder,
    Edit,
    Gate,
    MakeFolder,
    Plan,
    Rename,
    Sidecar,
    SubtitleFlags,
    Write,
)
from reelbarrow.needs import DiscLabels, Evidence, LibraryEntries
from reelbarrow.plan import render
from reelbarrow.stages.lay_out import ARTWORK
from reelbarrow.thediscdb import Reply

FILM_ONLY = "dvd-film-raw-unrecorded"
COMPLETED = (
    "import/automatic-ripping-machine/completed/movies/"
    "Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969)"
)
RAW = "import/automatic-ripping-machine/raw/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies"
FOLDER = "movies/Monte Carlo or Bust! (1969) {tmdb-38792}"
# The feature's transcode, by its file name.
FEATURE = "Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969).mkv"
DISC = f"{FOLDER}/raw/THOSE_DARING_YOUNG_MEN {{dvd-ef68a3c769a42a4f}}"


def test_every_case_in_the_docstring_has_a_fixture():
    named = re.findall(r"^- `([a-z0-9-]+)`:", __doc__, re.MULTILINE)
    for case in named:
        assert cases.load(case)


@pytest.fixture
def case() -> Case:
    return cases.load(FILM_ONLY)


def planned(
    case: Case,
    manifest: Manifest | None = None,
    analysis: Analysis | Measured | None = None,
    tmdb: dict | None = None,
    library: cases.Library | None = None,
    thediscdb: Reply | None = None,
) -> Plan:
    """The case planned, with what is given in place of its own: its
    manifest, its analysis, TMDB's replies, TheDiscDB's reply, and the
    library."""
    answers = cases.tmdb_answers(tmdb or {})
    if thediscdb is not None:
        answers.append(DiscLabels(thediscdb.content_hash).answered(thediscdb.body))
    varied = cases.with_(case, manifest=manifest, analysis=analysis, answers=answers)
    return cases.plan(varied, library)


def failed(made: Plan) -> list[str]:
    return [check.rule for check in made.checks if not check.passed]


def test_the_film_files_automatically_with_its_raw_beside_it(case):
    """The fixtures table's row: automatic, the film under TMDB's name and id,
    its raw MKV in the disc's own folder of `raw/`, and the folders ARM left
    deleted once empty."""
    made = planned(case)

    assert made.gate is Gate.AUTOMATIC, render(made)
    renames = [
        (op.source, op.target) for op in made.operations if isinstance(op, Rename)
    ]
    assert renames == [
        (
            f"{COMPLETED}/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969).mkv",
            f"{FOLDER}/Monte Carlo or Bust! (1969).mkv",
        ),
        (f"{RAW}/B1_t00.mkv", f"{DISC}/B1_t00.mkv"),
    ]
    folders = [op.path for op in made.operations if isinstance(op, MakeFolder)]
    assert folders == [FOLDER, f"{FOLDER}/raw", DISC]
    deleted = [op.path for op in made.operations if isinstance(op, DeleteFolder)]
    assert deleted == [COMPLETED, RAW]


def test_its_sidecars_are_planned_and_disc_json_says_what_became_what(case):
    made = planned(case)

    writes = {op.path: op for op in made.operations if isinstance(op, Write)}
    assert writes[f"{FOLDER}/movie.nfo"].sidecar is Sidecar.MOVIE_NFO
    assert writes[f"{FOLDER}/movie.nfo"].content == {
        "tmdb_id": 38792,
        "imdb_id": "tt0064688",
    }
    for name in ARTWORK:
        assert writes[f"{FOLDER}/{name}"].sidecar is Sidecar.ARTWORK
    for marker in (".ignore", ".nomedia"):
        assert writes[f"{FOLDER}/raw/{marker}"].sidecar is Sidecar.IGNORE_MARKER
        assert writes[f"{FOLDER}/raw/{marker}"].content is None
    assert writes[f"{DISC}/disc.json"].content == {
        "schema": 1,
        "from": {
            "source": "arm",
            "id": "34-178993082181",
            "manifest_sha256": case.manifest.sha256,
        },
        "films": [{"tmdb_id": 38792, "imdb_id": "tt0064688"}],
        "disc": {
            "type": "dvd",
            "label": "THOSE_DARING_YOUNG_MEN",
            "crc64": "ef68a3c769a42a4f",
        },
        # The copy was never checked, so the record has no checks.
        "raw": {"form": "mkv-titles"},
        # Paired by content, with no disc number: the job predates the record.
        "titles": [
            {
                "extracted": {"path": "B1_t00.mkv"},
                "transcode": {"path": "../../Monte Carlo or Bust! (1969).mkv"},
            }
        ],
    }
    DiscRecord.model_validate(writes[f"{DISC}/disc.json"].content)


def test_the_feature_is_tagged_with_its_identity_where_arm_left_it(case):
    made = planned(case)
    (edit,) = [op for op in made.operations if isinstance(op, Edit)]

    assert edit == made.operations[0]
    assert edit.path == (
        f"{COMPLETED}/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969).mkv"
    )
    assert edit.title == "Monte Carlo or Bust!"
    (film,) = edit.tags
    assert (film.level, film.type) == (50, "MOVIE")
    assert film.simple == {
        "TITLE": "Monte Carlo or Bust!",
        "DATE_RELEASED": "1969-04-28",
        "IMDB": "tt0064688",
        "TMDB": "movie/38792",
    }


def edit(*targets: tuple[int, str], subtitles: tuple[int, ...] = ()) -> dict:
    return {
        "op": "edit",
        "path": "x.mkv",
        "reason": "",
        "title": "x",
        "tags": [
            {"level": level, "type": type, "simple": {}} for level, type in targets
        ],
        "subtitles": [
            {"track": track, "forced": False, "reason": ""} for track in subtitles
        ],
    }


def test_an_edit_names_each_level_and_type_once():
    Edit.model_validate(edit((70, "COLLECTION"), (50, "EPISODE")))
    for twice in ([(50, "MOVIE"), (50, "EPISODE")], [(50, "X"), (70, "X")]):
        with pytest.raises(ValueError, match="each level and type"):
            Edit.model_validate(edit(*twice))


def test_an_edit_names_each_subtitle_track_once():
    Edit.model_validate(edit((50, "MOVIE"), subtitles=(1, 2)))
    with pytest.raises(ValueError, match="each subtitle track"):
        Edit.model_validate(edit((50, "MOVIE"), subtitles=(1, 1)))


def test_the_rendered_plan_shows_each_tag_and_flag(case):
    text = render(planned(case))
    assert f"  edit         {COMPLETED}/" in text
    assert "               segment title  Monte Carlo or Bust!" in text
    assert "               50 MOVIE\n" in text
    assert "                 TMDB           movie/38792" in text
    assert "               subtitle s1    not forced\n" in text
    assert "                 a full track, forced: 1,790 events, 14.3 a minute" in text


# Subtitle flags: a full track forced is forced no longer; a forced-only one
# is left as it is.


# A subtitle track, and its events.
type Counted = tuple[SubtitleTrack, int]


def with_subtitles(case: Case, *tracks: Counted | None) -> Measured:
    """The case's analysis measured, its feature's subtitles as given;
    None: not counted."""
    measured = case.measured
    completed = measured.completed
    (feature,) = completed.files
    given = [one for one in tracks if one is not None]
    events = [None] if tracks == (None,) else [events for _, events in given]
    listed = [track for track, _ in given] or [subtitle(0)[0]] * len(events)
    video = feature.video.model_copy(
        update={"subtitles": listed, "packets": cases.packets("0", events)}
    )
    feature = feature.model_copy(update={"video": video})
    return measured.model_copy(
        update={"completed": completed.model_copy(update={"files": [feature]})}
    )


def subtitle(events: int, *, forced: bool = True, default: bool = False) -> Counted:
    track = SubtitleTrack(
        codec="dvd_subtitle", language="eng", default=default, forced=forced
    )
    return track, events


def subtitle_flags(made: Plan) -> list[SubtitleFlags]:
    edit = made.operations[0]
    assert isinstance(edit, Edit)
    return edit.subtitles


def test_job_34s_captions_are_forced_no_longer(case):
    made = planned(case)
    assert made.gate is Gate.AUTOMATIC
    (flags,) = subtitle_flags(made)
    assert (flags.track, flags.forced) == (1, False)
    assert made.operations[0].reason == (
        "the feature's identity and its subtitles' flags, inside the file"
    )
    (check,) = [c for c in made.checks if c.rule == "subtitles"]
    assert check.path == f"{COMPLETED}/{FEATURE}"
    assert (
        check.detail
        == "s1 eng subrip, 1,790 events, 14.3 a minute: a full track, forced"
    )


def test_a_forced_only_track_is_left_as_it_is_beside_a_full_one(case):
    """Shrek the Third's: one event, forced, before a full track forced."""
    analysis = with_subtitles(
        case, subtitle(1), subtitle(1092, default=True), subtitle(971, forced=False)
    )
    made = planned(case, analysis=analysis)
    assert made.gate is Gate.AUTOMATIC
    assert [(f.track, f.forced) for f in subtitle_flags(made)] == [(2, False)]


# Over a feature 124.799 minutes long.
@pytest.mark.parametrize(
    ("events", "gate", "cleared"),
    [
        (624, Gate.AUTOMATIC, [1]),  # 5.0001 a minute
        (623, Gate.REVIEW, []),  # 4.992
        (125, Gate.REVIEW, []),  # 1.0016
        (124, Gate.AUTOMATIC, []),  # 0.9936
    ],
)
def test_five_and_one_a_minute_are_the_edges(case, events, gate, cleared):
    made = planned(case, analysis=with_subtitles(case, subtitle(events)))
    assert made.gate is gate
    assert [f.track for f in subtitle_flags(made)] == cleared
    if gate is Gate.REVIEW:
        assert failed(made) == ["subtitles"]


def test_a_track_not_forced_is_not_judged(case):
    """Default alone is right for a full track, and no rate is asked of one."""
    tracks = (subtitle(375, forced=False, default=True),)
    made = planned(case, analysis=with_subtitles(case, *tracks))
    assert made.gate is Gate.AUTOMATIC
    assert subtitle_flags(made) == []
    assert made.operations[0].reason == "the feature's identity, inside the file"
    (check,) = [c for c in made.checks if c.rule == "subtitles"]
    assert check.detail == "1 subtitle track, none forced"


def test_subtitles_not_counted_are_reviewed(case):
    made = planned(case, analysis=with_subtitles(case, None))
    assert failed(made) == ["subtitles"]


def test_a_feature_that_isnt_matroska_is_reviewed(case):
    measured = case.measured
    completed = measured.completed
    (feature,) = completed.files
    mp4 = feature.model_copy(
        update={"path": feature.path.removesuffix(".mkv") + ".mp4"}
    )
    analysis = measured.model_copy(
        update={"completed": completed.model_copy(update={"files": [mp4]})}
    )
    assert failed(planned(case, analysis=analysis)) == ["matroska"]


def test_operations_run_the_edit_folders_and_renames_then_sidecars_then_leftovers(
    case,
):
    operations = planned(case).operations
    kinds = [type(op) for op in operations]
    # raw/'s ignore markers are written among the folders, before any move.
    markers = [
        i
        for i, op in enumerate(operations)
        if isinstance(op, Write) and op.sidecar is Sidecar.IGNORE_MARKER
    ]
    first_rename = kinds.index(Rename)
    assert markers
    assert max(markers) < first_rename
    rest = [k for i, k in enumerate(kinds) if i not in markers]
    first_write = rest.index(Write)
    first_delete = rest.index(DeleteFolder)
    assert rest[0] is Edit
    assert all(k in (MakeFolder, Rename) for k in rest[1:first_write])
    assert all(k is Write for k in rest[first_write:first_delete])
    assert all(k is DeleteFolder for k in rest[first_delete:])


def test_a_raw_folder_without_its_ignore_marker_first_is_refused():
    from reelbarrow.stages.lay_out import ignore_markers

    move = Rename(source=f"{RAW}/B1_t00.mkv", target=f"{DISC}/B1_t00.mkv", reason="")
    marker = Write(
        path=f"{FOLDER}/raw/.ignore", sidecar=Sidecar.IGNORE_MARKER, reason=""
    )
    assert ignore_markers([marker, move]) == {f"{FOLDER}/raw": True}
    assert ignore_markers([move, marker]) == {f"{FOLDER}/raw": False}
    assert ignore_markers([move]) == {f"{FOLDER}/raw": False}
    # Nothing moved into raw/, so there is nothing to judge.
    assert ignore_markers([marker]) == {}


def test_the_evidence_holds_every_path_read_and_every_path_written(case):
    """What the executor checks again before filing: every path the
    analysis found, and what the library holds of the film, which says of
    every library path an operation writes that it isn't there."""
    made = planned(case)
    listed = case.analysis.listing
    (entry,) = [
        answer.value
        for answer in cases.settled(case).answers
        if isinstance(answer.need, LibraryEntries)
    ]
    assert not entry.held

    for file in case.analysis.completed.files + case.analysis.raw[0].files:
        assert listed[file.path] == (file.size, file.mtime)
    assert COMPLETED in listed
    assert RAW in listed
    for op in made.operations:
        target = op.target if isinstance(op, Rename) else op.path
        if isinstance(op, Edit):
            # Read and changed in place: the feature, where ARM left it.
            assert target in listed
        elif not isinstance(op, DeleteFolder):
            assert not entry.holds(target)
    assert re.fullmatch(r"[0-9a-f]{64}", case.manifest.sha256)


def test_a_plan_reads_back_as_written(case):
    made = planned(case)
    assert Plan.model_validate(made.to_json()) == made


def test_the_rendered_plan_names_its_gate_and_every_path(case):
    text = render(planned(case))
    assert text.startswith("arm 34-178993082181: automatic")
    assert f"{DISC}/disc.json" in text


# Each rule below, broken on its own, sends the whole plan to review.


def with_movie(case: Case, **fields) -> dict:
    replies = {k: dict(v) for k, v in cases.tmdb_replies(case).items()}
    replies["movie/38792"].update(fields)
    return {k: v for k, v in replies.items() if k.count("/") == 1}


def with_files(analysis: Measured, where: str, files: list[MeasuredFile]) -> Measured:
    if where == "completed":
        completed = analysis.completed.model_copy(update={"files": files})
        return analysis.model_copy(update={"completed": completed})
    raw = analysis.raw[0].model_copy(update={"files": files})
    return analysis.model_copy(update={"raw": [raw]})


def test_a_feature_beyond_three_percent_of_tmdbs_runtime_is_reviewed(case):
    # The Hallelujah Trail: 155.5 min on the disc, 165 min on TMDB, -5.7%.
    made = planned(case, tmdb=with_movie(case, runtime=132))
    assert made.gate is Gate.REVIEW
    assert failed(made) == ["runtime"]


@pytest.mark.parametrize(
    ("off", "gate"), [(0.0299, Gate.AUTOMATIC), (0.0301, Gate.REVIEW)]
)
def test_three_percent_is_the_edge(case, off, gate):
    measured = case.measured
    feature = measured.completed.files[0]
    longer = feature.model_copy(
        update={
            "video": feature.video.model_copy(update={"duration": 122 * 60 * (1 + off)})
        }
    )
    source = measured.raw[0].files[0]
    # Its stub chapter, no longer near the end, goes with the length.
    longer_source = source.model_copy(
        update={
            "video": Video(
                duration=longer.video.duration, chapters=source.video.chapters[:-1]
            )
        }
    )
    analysis = with_files(
        with_files(measured, "completed", [longer]), "raw", [longer_source]
    )
    assert planned(case, analysis=analysis).gate is gate


@pytest.mark.parametrize(
    "reason",
    [IdentityReason.COPIED_FROM_EARLIER_JOB, IdentityReason.NOT_IDENTIFIED],
)
def test_an_identity_arm_did_not_look_up_is_reviewed(case, reason):
    identity = case.manifest.identity
    imdb = identity.imdb_id.model_copy(update={"reason": reason})
    manifest = case.manifest.model_copy(
        update={"identity": identity.model_copy(update={"imdb_id": imdb})}
    )
    made = planned(case, manifest=manifest)
    assert made.gate is Gate.REVIEW
    assert failed(made) == ["identified"]


def test_an_imdb_id_tmdb_has_twice_is_reviewed(case):
    replies = {"find/tt0064688": {"movie_results": [{"id": 38792}, {"id": 1}]}}
    made = planned(case, tmdb=replies)
    assert failed(made) == ["tmdb"]


def test_a_failed_job_is_reviewed(case):
    manifest = case.manifest.model_copy(update={"state": State.FAILED})
    assert "state" in failed(planned(case, manifest=manifest))


def test_an_extra_with_no_raw_source_is_reviewed_and_nothing_deleted(case):
    """A title beside the feature is an extra by elimination, and is named
    by its disc title, which its raw MKV gives it. With no MKV its source,
    it has no disc title and so no name, and the whole plan goes to review:
    one failed check holds every operation, the completed folder's deletion
    too. Each title is given its packets, which classify reads."""
    measured = case.measured
    feature = measured.completed.files[0]
    assert feature.video is not None
    feature = feature.model_copy(
        update={
            "video": feature.video.model_copy(
                update={"subtitles": [], "packets": cases.packets("0")}
            )
        }
    )
    extra = feature.model_copy(
        update={
            "path": f"{COMPLETED}/extras/title_2.mkv",
            "video": Video(
                duration=600.0,
                chapters=[],
                subtitles=[],
                packets=cases.packets("1"),
            ),
        }
    )
    made = planned(case, analysis=with_files(measured, "completed", [feature, extra]))
    # An extra by elimination, but no MKV is its source, so it has no disc
    # title to be named by.
    assert failed(made) == ["pairing", "name"]
    deleted = [op.path for op in made.operations if isinstance(op, DeleteFolder)]
    assert COMPLETED not in deleted


def test_a_raw_mkv_whose_chapters_differ_is_reviewed(case):
    measured = case.measured
    source = measured.raw[0].files[0]
    chapters = list(source.video.chapters)
    chapters[5] += 0.3
    moved = source.model_copy(
        update={"video": source.video.model_copy(update={"chapters": chapters})}
    )
    made = planned(case, analysis=with_files(measured, "raw", [moved]))
    assert failed(made) == ["pairing"]
    assert not any(
        isinstance(op, Rename) and op.source == source.path for op in made.operations
    )


def test_a_second_file_in_the_raw_folder_is_reviewed(case):
    measured = case.measured
    source = measured.raw[0].files[0]
    other = source.model_copy(update={"path": f"{RAW}/C1_t01.mkv"})
    made = planned(case, analysis=with_files(measured, "raw", [source, other]))
    assert made.gate is Gate.REVIEW


def test_no_raw_copy_found_is_reviewed(case):
    made = planned(case, analysis=case.measured.model_copy(update={"raw": []}))
    assert failed(made) == ["raw copy"]


def test_mkvs_written_into_two_folders_while_the_job_ran_are_reviewed(case):
    measured = case.measured
    second = measured.raw[0].model_copy(update={"path": f"{RAW}_2"})
    analysis = measured.model_copy(update={"raw": [measured.raw[0], second]})
    assert failed(planned(case, analysis=analysis)) == ["raw copy"]


def test_a_recorded_image_whose_folder_holds_mkvs_alone_is_reviewed(case):
    # Two rules, as before: `raw copy` judges the copy as recorded, whole by
    # its checks, which this one is; `raw folder` judges what the folder
    # holds, here MKVs and no image. A recorded image refused outright, as
    # this test once held, failed `raw copy`; one planned fails the rule
    # that finds what's wrong.
    raw = {
        "form": "dvd-image",
        "folder": {"path": RAW},
        "image": {"path": f"{RAW}/disc.iso"},
        "check": {"sizes": "passed", "hashes": "passed"},
        "problems": [],
    }
    manifest = Manifest.model_validate({**case.manifest.to_json(), "raw": raw})
    measured = case.measured
    found = measured.raw[0].model_copy(update={"found": FoundBy.RECORDED})
    analysis = measured.model_copy(update={"raw": [found]})
    assert failed(planned(case, manifest=manifest, analysis=analysis)) == ["raw folder"]


def test_a_dvd_without_its_crc64_is_reviewed_and_its_raw_copy_left(case):
    """The raw copy's folder in the library is named by the disc's CRC64,
    so without it nothing of the raw copy is planned."""
    disc = case.manifest.disc.model_copy(update={"crc64": None})
    made = planned(case, manifest=case.manifest.model_copy(update={"disc": disc}))
    assert failed(made) == ["disc identity"]
    assert made.gate is Gate.REVIEW
    # The raw copy is still checked, for the review to see.
    assert {"raw copy", "raw folder", "pairing"} <= {c.rule for c in made.checks}
    assert not any(RAW in op.source for op in made.operations if isinstance(op, Rename))


HASH = "5D5FFEDB6C9BD3BFFA71032EA077FE0D"
HASHED = f"{FOLDER}/raw/THOSE_DARING_YOUNG_MEN {{thediscdb-{HASH}}}"


def with_hash(case, *, recorded=None, computed=None, error=None):
    """The case with a content hash as ripped, and one from its raw copy.
    The manifest is built as the exporter writes one, so a hash not recorded
    is left out, never null."""
    built = case.manifest.to_json()
    built["disc"].pop("thediscdb_content_hash", None)
    if recorded is not None:
        built["disc"]["thediscdb_content_hash"] = recorded
    manifest = Manifest.model_validate(built)
    raw_disc = (
        UnreadDisc(error=error)
        if error is not None
        else DvdDisc(content_hash=computed)
        if computed is not None
        else None
    )
    measured = case.measured
    folders = [f.model_copy(update={"disc": raw_disc}) for f in measured.raw]
    return manifest, measured.model_copy(update={"raw": folders})


def disc_folder(made: Plan) -> str:
    (path,) = [
        op.path
        for op in made.operations
        if isinstance(op, MakeFolder) and "/raw/" in op.path
    ]
    return path


def test_a_dvd_with_no_content_hash_is_filed_under_its_crc64(case):
    # MKVs alone, ripped before ARM recorded the hash.
    made = planned(case)
    assert disc_folder(made) == DISC
    assert "CRC64 ef68a3c769a42a4f" in next(
        c.detail for c in made.checks if c.rule == "disc identity"
    )


# TheDiscDB's reply for a disc it doesn't know.
UNKNOWN = Reply(HASH, {"data": {"mediaItems": {"nodes": []}}})


def test_a_content_hash_names_the_discs_folder_whatever_computed_it(case):
    for recorded, computed in ((HASH, None), (None, HASH), (HASH, HASH)):
        manifest, analysis = with_hash(case, recorded=recorded, computed=computed)
        made = planned(case, manifest=manifest, analysis=analysis, thediscdb=UNKNOWN)
        assert made.gate is Gate.AUTOMATIC, render(made)
        assert disc_folder(made) == HASHED
        disc_json = next(
            op.content
            for op in made.operations
            if isinstance(op, Write) and op.sidecar is Sidecar.DISC_JSON
        )
        assert disc_json is not None
        assert disc_json["disc"]["thediscdb_content_hash"] == HASH
        # ARM's CRC64 is kept beside it, as its own record.
        assert disc_json["disc"]["crc64"] == "ef68a3c769a42a4f"


def test_a_content_hash_needs_theDiscDBs_answer_before_any_plan(case):
    """Not asked is no answer: filing without it could name extras a later
    answer would have bettered. So the planner plans nothing until it is
    answered."""
    from reelbarrow.needs import Measurement
    from reelbarrow.plan import Needed, plan

    manifest, analysis = with_hash(case, recorded=HASH)
    varied = cases.with_(case, manifest=manifest, analysis=analysis)
    measured = [a for a in varied.evidence.answers if isinstance(a.need, Measurement)]
    evidence = Evidence(varied.manifest, varied.analysis).answered(measured)
    assert plan(evidence) == Needed(frozenset({DiscLabels(HASH)}))


def test_a_disc_with_no_content_hash_asks_theDiscDB_nothing(case):
    made = planned(case)
    assert failed(made) == []
    assert "thediscdb" not in [check.rule for check in made.checks]


def test_content_hashes_that_disagree_send_the_plan_to_review(case):
    other = "0123456789ABCDEF0123456789ABCDEF"
    manifest, analysis = with_hash(case, recorded=HASH, computed=other)
    # Unidentified, so TheDiscDB isn't asked.
    made = planned(case, manifest=manifest, analysis=analysis)
    assert failed(made) == ["disc identity"]
    assert not any("/raw/" in getattr(op, "path", "") for op in made.operations)


def test_a_raw_copy_that_couldnt_be_hashed_says_why_where_nothing_else_names_it(
    case,
):
    manifest, analysis = with_hash(case, error="Film.iso has neither UDF nor ISO 9660")
    disc = manifest.disc.model_copy(update={"crc64": None})
    made = planned(
        case,
        manifest=manifest.model_copy(update={"disc": disc}),
        analysis=analysis,
    )
    assert failed(made) == ["disc identity"]
    detail = next(c.detail for c in made.checks if c.rule == "disc identity")
    assert "neither UDF nor ISO 9660" in detail


def test_a_path_the_manifest_records_and_the_share_lacks_is_reviewed(case):
    analysis = case.measured.model_copy(
        update={"completed": None, "missing": [COMPLETED]}
    )
    made = planned(case, analysis=analysis)
    assert {"recorded paths", "completed folder"} <= set(failed(made))


@pytest.mark.parametrize(
    "existing",
    [
        "Monte Carlo or Bust! (1969) {tmdb-38792}",
        "Monte Carlo or Bust! (1969)",
        "Those Daring Young Men (1969) {tmdb-38792}",
    ],
)
def test_a_film_already_in_the_library_is_reviewed(case, existing):
    library = cases.Library.with_folders(existing, "Dredd (2012)")
    made = planned(case, library=library)
    assert failed(made) == ["library"]
    # The library's answer, among the case's, holds only the film's folder.
    answers = cases.settled(case, library).answers
    entry = answers[LibraryEntries("Monte Carlo or Bust! (1969)", 38792)]
    assert [f.path for f in entry.folders] == [f"movies/{existing}"]


def test_a_plan_that_stops_before_lay_out_asks_the_library_nothing(case):
    varied = cases.with_(case, answers=cases.tmdb_answers(with_movie(case, runtime=60)))
    assert failed(cases.plan(varied)) == ["runtime"]
    asked = cases.settled(varied).answers
    assert not [a for a in asked if isinstance(a.need, LibraryEntries)]


def test_a_target_already_there_is_reviewed(case):
    when = datetime(2026, 1, 1, tzinfo=UTC)
    library = cases.Library.holding(f"{FOLDER}/poster.jpg", when=when)
    made = planned(case, library=library)
    assert failed(made) == ["library"]
    answers = cases.settled(case, library).answers
    entry = answers[LibraryEntries("Monte Carlo or Bust! (1969)", 38792)]
    assert entry.holds(f"{FOLDER}/poster.jpg")


def test_a_name_with_nothing_writable_is_reviewed(case):
    assert "name" in failed(planned(case, tmdb=with_movie(case, title="???")))


def test_names_are_folded_for_the_share(case):
    made = planned(case, tmdb=with_movie(case, title="Monte Carlo: or Bust\u2026"))
    assert made.gate is Gate.AUTOMATIC
    folder = next(op for op in made.operations if isinstance(op, MakeFolder))
    assert folder.path == "movies/Monte Carlo - or Bust... (1969) {tmdb-38792}"
    # Tags are UTF-8, so the film's own title goes in unfolded.
    edit = made.operations[0]
    assert isinstance(edit, Edit)
    assert edit.title == edit.tags[0].simple["TITLE"] == "Monte Carlo: or Bust\u2026"


def test_an_analysis_of_another_job_is_refused(case):
    """Evidence holds a manifest's own analysis, so no stage is handed
    another job's."""
    other = case.analysis.model_copy(update={"id": "35-178994616115"})
    with pytest.raises(ValueError, match="35-178994616115"):
        Evidence(case.manifest, other)


# The pairing rule, at its edges.


def video(duration: float, *chapters: float) -> Video:
    return Video(duration=duration, chapters=list(chapters))


def test_pairing_allows_a_quarter_second():
    assert video(100.0, 0, 50.0).is_source_of(video(100.25, 0, 50.25))[0]
    assert not video(100.0, 0, 50.0).is_source_of(video(100.26, 0, 50.0))[0]
    assert not video(100.0, 0, 50.0).is_source_of(video(100.0, 0, 50.26))[0]


def test_pairing_allows_the_stub_chapter_handbrake_drops():
    # 1.03 s before the end, and the transcode has one chapter fewer.
    assert video(100.0, 0, 50.0, 98.97).is_source_of(video(100.0, 0, 50.0))[0]
    assert not video(100.0, 0, 50.0, 98.4).is_source_of(video(100.0, 0, 50.0))[0]
    assert not video(100.0, 0, 50.0).is_source_of(video(100.0, 0, 50.0, 98.97))[0]


def test_an_mkv_without_chapters_has_one_at_zero():
    assert video(100.0).is_source_of(video(100.0, 0))[0]
