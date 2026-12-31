"""The planner's first films with extras, one by each naming (*Extras*, in
the design), and the rules that find, corroborate and file them.

Cases are loaded by `cases.load`; each is named for what it holds:

- `dvd-film-extra-raw-unrecorded`: a DVD film from before the raw copy's
  record, its feature and one extra, each paired with the MKV written while
  the job ran; no content hash, so TheDiscDB isn't asked, and the extra takes
  the fallback name from its MKV
- `bluray-film-extras-labelled`: a Blu-ray film whose titles were compared,
  its feature and eight extras named by TheDiscDB's labels, four of them by
  the one clip each playlist plays, its featurette play-all skipped for its
  labelled parts and its menu loop as short and unlabelled, its backup
  recorded and moved whole
- `bluray-film-backup-recorded-afterwards`: a Blu-ray film whose backup's
  record was written after its job, so its hash check's result was lost,
  in the folder another job's misidentification named; its titles not
  compared, but no two transcoded play the same clip; TheDiscDB doesn't
  know the disc, so its three extras take the fallback names, two of them
  play-alls of featurettes too short for ARM to transcode alone; one of
  them paired by its video's length, its audio running past it
"""

import json
import re
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

import cases
import pytest

from reelbarrow import replay
from reelbarrow.analyse import (
    Analysis,
    BlurayDisc,
    File,
    Measured,
    MeasuredFile,
    Overlap,
    RawDisc,
    Unmeasured,
    UnreadDisc,
)
from reelbarrow.answerers import Unanswerable
from reelbarrow.case import Case, Result, case_name
from reelbarrow.disc_record import DiscRecord
from reelbarrow.executor import Executor, Writer, film_folder
from reelbarrow.library import ShareLibrary
from reelbarrow.manifest import CheckState, Manifest
from reelbarrow.model import (
    Check,
    DeleteFile,
    DeleteFolder,
    Edit,
    Gate,
    Plan,
    Rename,
    Sidecar,
    Write,
)
from reelbarrow.needs import AudioOverlap, DiscLabels, LibraryEntries, TmdbMovie
from reelbarrow.plan import grouped, render
from reelbarrow.sidecars import MAGIC
from reelbarrow.stages.join import join
from reelbarrow.thediscdb import Reply

GREAT_RACE = "dvd-film-extra-raw-unrecorded"
DOWNTON = "bluray-film-extras-labelled"
POLAR = "bluray-film-backup-recorded-afterwards"
ARM = "import/automatic-ripping-machine"
HASH = "6586016A6669180E10B1667F1F636F18"

RACE = "movies/The Great Race (1965) {tmdb-11575}"
RACE_DISC = f"{RACE}/raw/THE_GREAT_RACE {{dvd-a494aa5091babe0b}}"
RACE_COMPLETED = f"{ARM}/completed/movies/The-Great-Race (1965)"
RACE_RAW = f"{ARM}/raw/The-Great-Race"

ABBEY = "movies/Downton Abbey (2019) {tmdb-535544}"
ABBEY_DISC = f"{ABBEY}/raw/DOWNTON_ABBEY {{thediscdb-{HASH}}}"
ABBEY_COMPLETED = f"{ARM}/completed/movies/Downton-Abbey (2019)"
ABBEY_RAW = f"{ARM}/raw/Downton-Abbey"

POLAR_HASH = "99A2FE4CD098CF02A7368BB007F882B1"
EXPRESS = "movies/The Polar Express (2004) {tmdb-5255}"
EXPRESS_DISC = f"{EXPRESS}/raw/LOGICAL_VOLUME_ID {{thediscdb-{POLAR_HASH}}}"
EXPRESS_COMPLETED = f"{ARM}/completed/movies/The-Polar-Express (2004)"
# Named by job 24's misidentification, before a person corrected the title.
EXPRESS_RAW = (
    f"{ARM}/raw/The-Adventures-of-Mary-Kate-and-Ashley--The-Case-of-the-Logical-i-Ranch"
)


def test_every_case_in_the_docstring_has_a_fixture():
    named = re.findall(r"^- `([a-z0-9-]+)`:", __doc__, re.MULTILINE)
    for case in named:
        assert cases.load(case)


def planned(
    case: Case,
    *,
    manifest: Manifest | None = None,
    analysis: Analysis | Measured | None = None,
    thediscdb: Reply | None = None,
    library=None,
) -> Plan:
    """The case planned, with what is given in place of its own: its
    manifest, its analysis, TheDiscDB's reply, and the library."""
    answers = (
        []
        if thediscdb is None
        else [DiscLabels(thediscdb.content_hash).answered(thediscdb.body)]
    )
    varied = cases.with_(case, manifest=manifest, analysis=analysis, answers=answers)
    return cases.plan(varied, library)


def failed(made: Plan) -> list[str]:
    """Each rule that failed, once, however many paths it failed for."""
    return list(dict.fromkeys(c.rule for c in made.checks if not c.passed))


def check_of(made: Plan, rule: str, path: str | None = None) -> Check:
    """The plan's one check of this rule and path."""
    (found,) = [c for c in made.checks if c.rule == rule and c.path == path]
    return found


def renames(made: Plan) -> list[tuple[str, str]]:
    return [(op.source, op.target) for op in made.operations if isinstance(op, Rename)]


def disc_json(made: Plan) -> dict:
    (content,) = [
        op.content
        for op in made.operations
        if isinstance(op, Write) and op.sidecar is Sidecar.DISC_JSON
    ]
    assert content is not None
    DiscRecord.model_validate(content)
    return content


def test_downtons_checks_are_printed_by_path_the_feature_before_its_extras():
    """`extra` is made for extras alone, and comes before `labels` in
    `Rule`: counted, it would put every extra before the feature."""
    made = planned(cases.load(DOWNTON))
    paths = [path for path, _ in grouped(made.checks)]
    extras = [f"{ABBEY_COMPLETED}/extras/title_{n}.mkv" for n in range(76, 84)]
    assert paths == [
        None,
        ABBEY_COMPLETED,
        f"{ABBEY_COMPLETED}/title_57.mkv",
        *extras,
        ABBEY_RAW,
        f"{ABBEY}/raw",
    ]


def test_every_check_about_one_copy_names_it():
    made = planned(cases.load(DOWNTON))
    copies = {f.path for f in cases.load(DOWNTON).measured.completed.files}
    for rule in ("labels", "matroska", "subtitles", "pairing"):
        assert {c.path for c in made.checks if c.rule == rule} >= copies - {None}
    assert {c.path for c in made.checks if c.rule == "extra"} == copies - {
        f"{ABBEY_COMPLETED}/title_57.mkv"
    }
    # The film's name, and each copy's.
    assert {c.path for c in made.checks if c.rule == "name"} == copies | {None}


# The Great Race: the fallback, from MakeMKV's numbering.


def test_the_great_race_files_with_its_extra_by_the_fallback():
    made = planned(cases.load(GREAT_RACE))

    assert made.gate is Gate.AUTOMATIC, render(made)
    assert renames(made) == [
        (
            f"{RACE_COMPLETED}/The-Great-Race (1965).mkv",
            f"{RACE}/The Great Race (1965).mkv",
        ),
        (
            f"{RACE_COMPLETED}/extras/title_2.mkv",
            f"{RACE}/Other/THE_GREAT_RACE_B2_t01.mkv",
        ),
        (
            f"{RACE_RAW}/THE GREAT RACE-A1_t00.mkv",
            f"{RACE_DISC}/THE GREAT RACE-A1_t00.mkv",
        ),
        (
            f"{RACE_RAW}/THE GREAT RACE-B2_t01.mkv",
            f"{RACE_DISC}/THE GREAT RACE-B2_t01.mkv",
        ),
    ]
    assert disc_json(made)["titles"] == [
        {
            "extracted": {"path": "THE GREAT RACE-A1_t00.mkv"},
            "transcode": {"path": "../../The Great Race (1965).mkv"},
        },
        {
            "extracted": {"path": "THE GREAT RACE-B2_t01.mkv"},
            "transcode": {"path": "../../Other/THE_GREAT_RACE_B2_t01.mkv"},
        },
    ]
    # No content hash, so TheDiscDB isn't asked.
    asked = cases.settled(cases.load(GREAT_RACE)).answers
    assert not [a for a in asked if isinstance(a.need, DiscLabels)]
    deleted = [op.path for op in made.operations if isinstance(op, DeleteFolder)]
    assert deleted == [f"{RACE_COMPLETED}/extras", RACE_COMPLETED, RACE_RAW]


def test_an_extras_tags_hold_its_film_and_its_fallback_name():
    made = planned(cases.load(GREAT_RACE))
    edit = next(
        op
        for op in made.operations
        if isinstance(op, Edit) and op.path.endswith("title_2.mkv")
    )
    assert edit.title == "THE_GREAT_RACE_B2_t01"
    assert [(t.level, t.type, t.simple) for t in edit.tags] == [
        (
            70,
            "COLLECTION",
            {"TITLE": "The Great Race", "IMDB": "tt0059243", "TMDB": "movie/11575"},
        ),
        (50, "MOVIE", {"TITLE": "THE_GREAT_RACE_B2_t01"}),
    ]


def with_completed(case: Case, *files: MeasuredFile) -> Measured:
    measured = case.measured
    completed = measured.completed
    assert completed is not None
    return measured.model_copy(
        update={"completed": completed.model_copy(update={"files": list(files)})}
    )


def test_an_extra_whose_mkv_isnt_its_source_is_reviewed_and_nothing_filed():
    case = cases.load(GREAT_RACE)
    feature, extra = case.measured.completed.files
    longer = extra.model_copy(
        update={"video": extra.video.model_copy(update={"duration": 930.0})}
    )
    made = planned(case, analysis=with_completed(case, feature, longer))
    assert made.gate is Gate.REVIEW
    assert "pairing" in failed(made)
    # The raw copy stays where it is, and so does the extra's folder.
    assert not any(
        RACE_RAW in op.source for op in made.operations if isinstance(op, Rename)
    )
    assert raw_left(made)


def raw_left(made: Plan) -> bool:
    """No disc's folder filed, and the raw copy left where it is."""
    return not any(
        isinstance(op, Write) and op.sidecar is Sidecar.DISC_JSON
        for op in made.operations
    ) and not any(
        isinstance(op, DeleteFolder) and op.path.startswith(RACE_RAW)
        for op in made.operations
    )


def test_a_title_as_long_as_a_film_is_compared_by_its_audio():
    """The Great Race's 15.5-minute extra made 45 minutes long: classify
    asks how much of its audio the feature shares before it decides,
    which the case never recorded."""
    case = cases.load(GREAT_RACE)
    feature, extra = case.measured.completed.files
    other = extra.model_copy(
        update={"video": extra.video.model_copy(update={"duration": 45 * 60.0})}
    )
    with pytest.raises(Unanswerable) as raised:
        planned(case, analysis=with_completed(case, feature, other))
    assert raised.value.request == (f"audio overlap of {feature.path} and {other.path}")


def test_an_audio_overlap_is_one_need_whichever_video_comes_first():
    """The comparison has no direction: two rules comparing the same
    files ask the one need, and its videos are in path order."""
    case = cases.load(GREAT_RACE)
    feature, extra = case.measured.completed.files
    forward, backward = AudioOverlap.of(feature, extra), AudioOverlap.of(extra, feature)
    assert forward == backward
    assert [video.path for video in forward.videos] == sorted(
        [feature.path, extra.path]
    )
    assert forward.paths == (feature.path, extra.path)


def test_an_audio_overlap_is_keyed_by_the_listing_not_the_measurements():
    """A file measured otherwise, its probe made again by newer code, is
    the same file: its comparison is the same need, and isn't measured
    again for it. Only the listing's path, size, and time key it."""
    case = cases.load(GREAT_RACE)
    feature, extra = case.measured.completed.files
    remeasured = extra.model_copy(
        update={"video": extra.video.model_copy(update={"duration": 1.0})}
    )
    assert AudioOverlap.of(feature, extra) == AudioOverlap.of(feature, remeasured)
    assert all(type(video) is File for video in AudioOverlap.of(feature, extra).videos)


def test_a_video_is_never_compared_with_itself():
    feature = cases.load(GREAT_RACE).measured.completed.files[0]
    with pytest.raises(ValueError, match="compared with itself"):
        AudioOverlap.of(feature, feature)


LONG = "bluray-film-long-extra-labelled"
MAKING_OF = (
    f"{ARM}/completed/movies/Everything-Everywhere-All-at-Once (2022)_179739224535"
    "/extras/title_17.mkv"
)


def overlapped(case: Case, given: Overlap | Unmeasured) -> Plan:
    """Everything Everywhere's case, its making-of's audio found to share
    `given` with the feature's."""
    (need,) = [a.need for a in case.answers if isinstance(a.need, AudioOverlap)]
    varied = cases.with_(case, answers=[need.made(given)])
    return cases.plan(varied)


def labelled(case: Case, kind: str | None) -> Case:
    """Everything Everywhere's case, TheDiscDB's label for the making-of's
    clip of another type, or gone."""
    (answer,) = [a for a in case.answers if isinstance(a.need, DiscLabels)]
    body = json.loads(json.dumps(answer.given))
    for title in body["data"]["mediaItems"]["nodes"][0]["releases"][0]["discs"][0][
        "titles"
    ]:
        if title["sourceFile"] == "02800.m2ts":
            title["item"] = None if kind is None else {**title["item"], "type": kind}
    return cases.with_(case, answers=[answer.need.answered(body)])


def test_a_long_extra_sharing_little_audio_and_labelled_is_filed():
    """Everything Everywhere's 40.8-minute making-of: 1.2% of its audio is
    the film's, 30 s it quotes, and TheDiscDB labels it an extra."""
    case = cases.load(LONG)
    assert case.plan.gate is Gate.AUTOMATIC
    extra = check_of(case.plan, "extra", MAKING_OF)
    assert extra.passed
    assert extra.detail == (
        "40.8 min: its video unlike any other title's, and as long as a film, "
        "and 1.2% of its audio is in the feature's, so it isn't another cut, "
        "and TheDiscDB labels it Extra"
    )
    assert any(
        isinstance(op, Rename) and op.source == MAKING_OF for op in case.plan.operations
    )


def test_a_long_title_sharing_its_audio_is_perhaps_another_cut():
    case = cases.load(LONG)
    made = overlapped(case, Overlap(windows=163, matched=9, coverage=0.0552))
    assert made.gate is Gate.REVIEW
    extra = check_of(made, "extra", MAKING_OF)
    assert not extra.passed
    assert extra.detail == (
        "40.8 min: as long as a film, and 5.5% of its audio is in the "
        "feature's: perhaps another cut, whose edition needs a name"
    )
    # Nothing of an unclassified title is planned.
    assert not any(
        isinstance(op, Rename) and op.source == MAKING_OF for op in made.operations
    )


def test_the_line_is_5_percent():
    case = cases.load(LONG)
    under = overlapped(case, Overlap(windows=163, matched=8, coverage=0.0499))
    at = overlapped(case, Overlap(windows=163, matched=8, coverage=0.05))
    assert (under.gate, at.gate) == (Gate.AUTOMATIC, Gate.REVIEW)


def test_a_long_title_sharing_no_audio_and_unlabelled_could_be_another_film():
    """As Field of Dreams' documentary and The Rescuers Down Under both
    are: audio alone can't tell an extra from a second film."""
    case = labelled(cases.load(LONG), None)
    made = cases.plan(case)
    assert made.gate is Gate.REVIEW
    extra = check_of(made, "extra", MAKING_OF)
    assert not extra.passed
    assert extra.detail == (
        "40.8 min: as long as a film, and 1.2% of its audio is in the "
        "feature's, so it isn't another cut, but it could be another film, "
        "and has no label"
    )


@pytest.mark.parametrize("kind", ["MainMovie", "Episode"])
def test_a_long_title_labelled_a_film_or_an_episode_isnt_an_extra(kind):
    case = labelled(cases.load(LONG), kind)
    made = cases.plan(case)
    assert made.gate is Gate.REVIEW
    extra = check_of(made, "extra", MAKING_OF)
    assert not extra.passed
    assert extra.detail.endswith(
        f"so it isn't another cut, but TheDiscDB labels it {kind}"
    )


def test_a_long_title_whose_audio_couldnt_be_compared_is_reviewed():
    case = cases.load(LONG)
    made = overlapped(case, Unmeasured(error="title_17.mkv has no audio stream"))
    assert made.gate is Gate.REVIEW
    assert check_of(made, "extra", MAKING_OF).detail == (
        "40.8 min: as long as a film, and its audio couldn't be compared with "
        "the feature's: title_17.mkv has no audio stream"
    )


def transcodes(case: Case) -> dict[str, MeasuredFile]:
    """The completed folder's transcodes, by file name."""
    return {PurePosixPath(f.path).name: f for f in case.measured.completed.files}


def test_two_titles_of_one_video_are_reviewed():
    """One title twice: which to keep is choose's, which isn't built."""
    case = cases.load(DOWNTON)
    files = transcodes(case)
    upstairs, recap = files["title_76.mkv"], files["title_83.mkv"]
    assert upstairs.video is not None
    assert recap.video is not None
    files["title_83.mkv"] = recap.model_copy(
        update={
            "video": recap.video.model_copy(update={"packets": upstairs.video.packets})
        }
    )
    made = planned(case, analysis=with_completed(case, *files.values()))
    # Each of the two is the other's duplicate, and fails for it.
    upstairs_check = check_of(made, "extra", upstairs.path)
    recap_check = check_of(made, "extra", recap.path)
    assert not upstairs_check.passed
    assert upstairs_check.detail == "its video identical to title_83.mkv's"
    assert recap_check.detail == "its video identical to title_76.mkv's"
    assert failed(made) == ["extra"]


def test_two_titles_of_one_length_but_not_one_video_are_extras():
    """Length was the stand-in for MD5; MD5 decides."""
    case = cases.load(DOWNTON)
    files = transcodes(case)
    upstairs, recap = files["title_76.mkv"], files["title_83.mkv"]
    assert upstairs.video is not None
    assert recap.video is not None
    files["title_83.mkv"] = recap.model_copy(
        update={
            "video": recap.video.model_copy(
                update={"duration": upstairs.video.duration}
            )
        }
    )
    made = planned(case, analysis=with_completed(case, *files.values()))
    assert made.gate is Gate.AUTOMATIC, render(made)


def test_a_title_whose_video_isnt_hashed_is_reviewed():
    """Stage by stage, a video whose streams weren't hashed: classify can't
    rule it out as another's duplicate, nor another as its."""
    from reelbarrow.stages.classify import classify

    case = cases.load(DOWNTON)
    evidence = cases.settled(case)
    joined = join(case.manifest, case.measured, evidence.answers).value
    recap = next(c for c in joined.copies if c.name == "title_83.mkv")
    unhashed = replace(recap, video=recap.video.model_copy(update={"packets": None}))
    copies = [unhashed if c is recap else c for c in joined.copies]
    movie = evidence.answers[TmdbMovie(535544)]
    step = classify(copies, movie, joined.titles_compared, evidence.answers)
    own = next(c for c in step.checks if c.path == recap.transcode.path)
    assert own.detail == "no video hash, so a duplicate can't be ruled out"
    upstairs = next(c for c in joined.copies if c.name == "title_76.mkv")
    other = next(c for c in step.checks if c.path == upstairs.transcode.path)
    assert other.detail == (
        "no video hash for title_83.mkv, so a duplicate can't be ruled out"
    )


def test_three_titles_whose_wholes_and_parts_arent_known_are_reviewed():
    """A whole and two parts, transcoded each, would otherwise file as three
    extras; the manifest's titles not compared, nothing says which."""
    case = cases.load(GREAT_RACE)
    feature, extra = case.measured.completed.files
    second = extra.model_copy(
        update={
            "path": f"{RACE_COMPLETED}/extras/title_3.mkv",
            "video": extra.video.model_copy(
                update={
                    "duration": 500.0,
                    "subtitles": [],
                    "packets": cases.packets("0"),
                }
            ),
        }
    )
    made = planned(case, analysis=with_completed(case, feature, extra, second))
    # Pairing fails too, as the third has no raw MKV.
    assert failed(made) == ["wholes and parts", "pairing"]
    assert check_of(made, "wholes and parts").detail == (
        "3 titles, and the manifest's titles weren't compared"
    )
    # Each extra is unlike the rest: what fails is the set.
    assert check_of(made, "extra", second.path).passed


def test_an_extras_forced_full_track_is_forced_no_longer():
    """ARM's DVD extras forced their full tracks as its features did."""
    case = cases.load(GREAT_RACE)
    feature, extra = case.measured.completed.files
    assert extra.video is not None
    assert extra.video.subtitles is not None
    tracks = list(extra.video.subtitles)
    tracks[0] = tracks[0].model_copy(update={"forced": True})
    forced = extra.model_copy(
        update={"video": extra.video.model_copy(update={"subtitles": tracks})}
    )
    made = planned(case, analysis=with_completed(case, feature, forced))
    assert made.gate is Gate.AUTOMATIC, render(made)
    edit = next(
        op
        for op in made.operations
        if isinstance(op, Edit) and op.path.endswith("title_2.mkv")
    )
    assert [(s.track, s.forced) for s in edit.subtitles] == [(1, False)]


def test_an_extra_that_isnt_matroska_is_reviewed():
    case = cases.load(GREAT_RACE)
    feature, extra = case.measured.completed.files
    mp4 = extra.model_copy(update={"path": extra.path.removesuffix(".mkv") + ".mp4"})
    made = planned(case, analysis=with_completed(case, feature, mp4))
    assert failed(made) == ["matroska"]


def test_a_video_that_couldnt_be_measured_is_reviewed_and_its_folder_kept():
    """No copy is made of it, so the completed folder isn't emptied by the
    plan: what it holds stays where it is, the folder with it."""
    case = cases.load(GREAT_RACE)
    feature, extra = case.measured.completed.files
    unread = MeasuredFile(
        path=extra.path,
        mtime=extra.mtime,
        size=extra.size,
        video=Unmeasured(error="ffprobe gives no duration"),
    )
    made = planned(case, analysis=with_completed(case, feature, unread))
    assert made.gate is Gate.REVIEW
    (folder,) = [c for c in made.checks if c.rule == "completed folder"]
    assert not folder.passed
    assert "not measured: title_2.mkv" in folder.detail
    deleted = [op.path for op in made.operations if isinstance(op, DeleteFolder)]
    assert RACE_COMPLETED not in deleted
    assert not any(
        isinstance(op, Rename) and op.source == unread.path for op in made.operations
    )


# Downton Abbey: TheDiscDB's labels, and a Blu-ray backup.


def test_downton_abbey_files_its_extras_by_theDiscDBs_labels():
    made = planned(cases.load(DOWNTON))

    assert made.gate is Gate.AUTOMATIC, render(made)
    assert renames(made) == [
        (f"{ABBEY_COMPLETED}/title_57.mkv", f"{ABBEY}/Downton Abbey (2019).mkv"),
        (
            f"{ABBEY_COMPLETED}/extras/title_76.mkv",
            f"{ABBEY}/Featurettes/Upstairs Cast.mkv",
        ),
        (
            f"{ABBEY_COMPLETED}/extras/title_77.mkv",
            f"{ABBEY}/Featurettes/Downstairs Cast.mkv",
        ),
        # Four short featurettes TheDiscDB labels by the clip each plays.
        (
            f"{ABBEY_COMPLETED}/extras/title_78.mkv",
            f"{ABBEY}/Featurettes/The Royal Visit.mkv",
        ),
        (
            f"{ABBEY_COMPLETED}/extras/title_79.mkv",
            f"{ABBEY}/Featurettes/True to the Twenties.mkv",
        ),
        # A type of two words, all of the name: kept whole.
        (
            f"{ABBEY_COMPLETED}/extras/title_80.mkv",
            f"{ABBEY}/Deleted Scenes/Deleted Scenes.mkv",
        ),
        (
            f"{ABBEY_COMPLETED}/extras/title_81.mkv",
            f"{ABBEY}/Featurettes/Welcome to Downton Abbey.mkv",
        ),
        (
            f"{ABBEY_COMPLETED}/extras/title_82.mkv",
            f"{ABBEY}/Featurettes/The Brilliance of Julian Fellowes.mkv",
        ),
        (
            f"{ABBEY_COMPLETED}/extras/title_83.mkv",
            f"{ABBEY}/Featurettes/'Downton Abbey' Series Recap.mkv",
        ),
        # The backup, moved whole: each folder at its top.
        (f"{ABBEY_RAW}/BDMV", f"{ABBEY_DISC}/BDMV"),
        (f"{ABBEY_RAW}/CERTIFICATE", f"{ABBEY_DISC}/CERTIFICATE"),
        (f"{ABBEY_RAW}/MAKEMKV", f"{ABBEY_DISC}/MAKEMKV"),
    ]
    # The record from before the manifest held it: disc.json supersedes it.
    (stamp,) = [op for op in made.operations if isinstance(op, DeleteFile)]
    assert stamp.path == f"{ABBEY_RAW}/arm-job.json"
    deleted = [op.path for op in made.operations if isinstance(op, DeleteFolder)]
    assert deleted == [f"{ABBEY_COMPLETED}/extras", ABBEY_COMPLETED, ABBEY_RAW]


# The Polar Express: a backup recorded afterwards, its titles not compared.


def test_the_polar_express_files_as_the_agreed_example():
    made = planned(cases.load(POLAR))

    assert made.gate is Gate.AUTOMATIC, render(made)
    assert renames(made) == [
        (
            f"{EXPRESS_COMPLETED}/The-Polar-Express (2004).mkv",
            f"{EXPRESS}/The Polar Express (2004).mkv",
        ),
        (
            f"{EXPRESS_COMPLETED}/extras/title_18.mkv",
            f"{EXPRESS}/Other/LOGICAL_VOLUME_ID_playlist_00019.mkv",
        ),
        # Two play-alls of featurettes too short for ARM to transcode
        # alone, so the only copies of them, kept whole.
        (
            f"{EXPRESS_COMPLETED}/extras/title_25.mkv",
            f"{EXPRESS}/Other/LOGICAL_VOLUME_ID_playlist_00026.mkv",
        ),
        (
            f"{EXPRESS_COMPLETED}/extras/title_26.mkv",
            f"{EXPRESS}/Other/LOGICAL_VOLUME_ID_playlist_00027.mkv",
        ),
        (f"{EXPRESS_RAW}/BDMV", f"{EXPRESS_DISC}/BDMV"),
        (f"{EXPRESS_RAW}/CERTIFICATE", f"{EXPRESS_DISC}/CERTIFICATE"),
        (f"{EXPRESS_RAW}/MAKEMKV", f"{EXPRESS_DISC}/MAKEMKV"),
    ]
    (stamp,) = [op for op in made.operations if isinstance(op, DeleteFile)]
    assert stamp.path == f"{EXPRESS_RAW}/arm-job.json"
    deleted = [op.path for op in made.operations if isinstance(op, DeleteFolder)]
    assert deleted == [f"{EXPRESS_COMPLETED}/extras", EXPRESS_COMPLETED, EXPRESS_RAW]
    # Its checks as the manifest has them, and nothing claimed it doesn't.
    raw = disc_json(made)["raw"]
    assert raw["check"] == {"sizes": "passed", "hashes": "not_run"}
    assert "titles_compared" not in raw


def test_the_polar_express_says_why_each_new_rule_passed():
    made = planned(cases.load(POLAR))
    detail: dict[str, str] = {}
    for check in made.checks:
        detail.setdefault(check.rule, check.detail)
    assert detail["raw copy"].endswith("the hash check's result not kept")
    assert detail["wholes and parts"] == (
        "4 titles, no two of which play the same clip"
    )
    title_26 = check_of(made, "pairing", f"{EXPRESS_COMPLETED}/extras/title_26.mkv")
    assert title_26.detail == (
        "00027.mpls's transcode: its video 528.012 s against "
        "528.060 s predicted, 0.048 s apart"
    )


def test_two_titles_playing_one_clip_are_reviewed():
    """Where two transcoded titles play the same clip, one may be a whole of
    which the other is a part, and which to keep isn't decided here."""
    case = cases.load(POLAR)
    (raw,) = case.measured.raw
    disc = raw.disc
    assert isinstance(disc, BlurayDisc)
    playlists = {p.name: p for p in disc.playlists}
    # 00019.mpls made to play one of 00027.mpls's clips as well.
    shared = playlists["00027.mpls"].items[0]
    one = playlists["00019.mpls"]
    playlists["00019.mpls"] = one.model_copy(update={"items": [*one.items, shared]})
    analysis = with_disc(
        case, disc.model_copy(update={"playlists": list(playlists.values())})
    )
    made = planned(case, analysis=analysis)
    assert failed(made) == ["wholes and parts"]
    assert check_of(made, "wholes and parts").detail == (
        "4 titles, and the manifest's titles weren't compared, and 00019.mpls "
        "and 00027.mpls play the same clips"
    )


def test_the_labels_tags_carry_its_name_unfolded_and_its_type():
    made = planned(cases.load(DOWNTON))
    edit = next(
        op
        for op in made.operations
        if isinstance(op, Edit) and op.path.endswith("title_83.mkv")
    )
    assert edit.title == '"Downton Abbey" Series Recap'
    assert edit.tags[1].simple == {
        "TITLE": '"Downton Abbey" Series Recap',
        "CONTENT_TYPE": "Featurette",
    }


def test_disc_json_is_the_manifests_raw_and_titles_as_filed():
    case = cases.load(DOWNTON)
    record = disc_json(planned(case))
    assert record["raw"] == {
        "form": "bluray-backup",
        "check": {"sizes": "passed", "hashes": "passed"},
        "problems": [],
        "titles_compared": True,
    }
    assert record["disc"]["thediscdb_content_hash"] == HASH
    transcodes = {
        t["playlist"]: t["transcode"]["path"]
        for t in record["titles"]
        if t["transcode"]
    }
    assert transcodes == {
        "00800.mpls": "../../Downton Abbey (2019).mkv",
        "01227.mpls": "../../Featurettes/Upstairs Cast.mkv",
        "01228.mpls": "../../Featurettes/Downstairs Cast.mkv",
        "01229.mpls": "../../Featurettes/The Royal Visit.mkv",
        "01230.mpls": "../../Featurettes/True to the Twenties.mkv",
        "01231.mpls": "../../Deleted Scenes/Deleted Scenes.mkv",
        "01232.mpls": "../../Featurettes/Welcome to Downton Abbey.mkv",
        "01233.mpls": "../../Featurettes/The Brilliance of Julian Fellowes.mkv",
        "01234.mpls": "../../Featurettes/'Downton Abbey' Series Recap.mkv",
    }
    # Every title, the skipped ones with their reasons, as the manifest has.
    assert len(record["titles"]) == len(case.manifest.titles or [])
    whole = next(t for t in record["titles"] if t["playlist"] == "01226.mpls")
    assert [p["playlist"] for p in whole["parts"]] == ["01227.mpls", "01228.mpls"]
    reasons = {t["playlist"]: t["reason"] for t in record["titles"]}
    # The menu loop: a clip it plays in five-second slices, labelled by none.
    assert [p for p, r in reasons.items() if r == "short_and_unlabelled"] == [
        "00010.mpls"
    ]


def test_the_feature_takes_the_label_of_the_playlist_that_plays_the_same():
    """TheDiscDB listed 00612.mpls, ARM transcoded 00800.mpls, and the two
    play the one clip between the same times (Will, 2026-12-07)."""
    labels = next(
        c.detail
        for c in planned(cases.load(DOWNTON)).checks
        if c.rule == "labels" and "MainMovie" in c.detail
    )
    assert "for 00612.mpls, which plays as 00800.mpls does" in labels


def with_disc(case: Case, disc: RawDisc) -> Measured:
    measured = case.measured
    (raw,) = measured.raw
    return measured.model_copy(update={"raw": [raw.model_copy(update={"disc": disc})]})


def test_a_playlist_playing_part_of_a_labelled_clip_isnt_that_extra():
    """TheDiscDB lists the series recap by its clip, `00357.m2ts`, and
    `01234.mpls` plays it whole. A playlist playing a stretch of a clip, as
    a menu loop does, plays something else: it takes the fallback name."""
    case = cases.load(DOWNTON)
    (raw,) = case.measured.raw
    assert isinstance(raw.disc, BlurayDisc)
    playlists = [
        p.model_copy(
            update={"items": [i.model_copy(update={"whole": False}) for i in p.items]}
        )
        if p.name == "01234.mpls"
        else p
        for p in raw.disc.playlists or []
    ]
    disc = raw.disc.model_copy(update={"playlists": playlists})
    made = planned(case, analysis=with_disc(case, disc))
    assert made.gate is Gate.AUTOMATIC, render(made)
    assert (
        f"{ABBEY_COMPLETED}/extras/title_83.mkv",
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01234.mkv",
    ) in renames(made)


def test_a_backup_that_couldnt_be_read_is_reviewed_saying_why():
    case = cases.load(DOWNTON)
    analysis = with_disc(
        case, UnreadDisc(error="01226.mpls plays clip 00351, which has no .clpi")
    )
    made = planned(case, analysis=analysis)
    assert made.gate is Gate.REVIEW
    assert any(
        "not read: 01226.mpls plays clip 00351" in c.detail
        for c in made.checks
        if not c.passed
    )


def body(case: Case) -> dict:
    """A copy of the body of the case's TheDiscDB reply, to change."""
    return cases.reply(case, DiscLabels(HASH))


def with_label(case: Case, source: str, item: dict | None) -> Reply:
    changed = body(case)
    (node,) = changed["data"]["mediaItems"]["nodes"]
    for title in node["releases"][0]["discs"][0]["titles"]:
        if title["sourceFile"] == source:
            title["item"] = item
    return Reply(HASH, changed)


@pytest.mark.parametrize(
    ("source", "item", "found"),
    [
        # An extra TheDiscDB calls a film: another version, or a second film.
        ("00357.m2ts", {"title": "Downton Abbey", "type": "MainMovie"}, "extra"),
        # The feature TheDiscDB calls a featurette.
        ("00612.mpls", {"title": "Making Of", "type": "Featurette"}, "feature"),
    ],
)
def test_a_role_its_label_contradicts_is_reviewed(source, item, found):
    case = cases.load(DOWNTON)
    made = planned(case, thediscdb=with_label(case, source, item))
    assert failed(made) == ["labels"]
    detail = next(c.detail for c in made.checks if c.rule == "labels" and not c.passed)
    assert detail.startswith(f"found to be the {found}, and is {item['type']}")


def test_twins_labelled_differently_give_no_label():
    case = cases.load(DOWNTON)
    reply = with_label(
        case, "00612.mpls", {"title": "Downton Abbey (2019)", "type": "MainMovie"}
    )
    # 00800.mpls itself listed, as something else: its own entry wins.
    (node,) = reply.body["data"]["mediaItems"]["nodes"]
    titles = node["releases"][0]["discs"][0]["titles"]
    titles.append(
        {
            "sourceFile": "00800.mpls",
            "duration": "2:01:43",
            "item": {"title": "X", "type": "Extra"},
        }
    )
    made = planned(case, thediscdb=reply)
    assert failed(made) == ["labels"]


def test_release_records_of_another_film_are_reviewed():
    case = cases.load(DOWNTON)
    changed = body(case)
    (node,) = changed["data"]["mediaItems"]["nodes"]
    node["externalids"]["tmdb"] = "1"
    made = planned(case, thediscdb=Reply(HASH, changed))
    assert failed(made) == ["labels"]


def test_a_disc_theDiscDB_doesnt_know_takes_the_fallback_names():
    case = cases.load(DOWNTON)
    unknown = Reply(HASH, {"data": {"mediaItems": {"nodes": []}}})
    made = planned(case, thediscdb=unknown)
    assert made.gate is Gate.AUTOMATIC, render(made)
    extras = [t for _, t in renames(made) if "/Other/" in t]
    assert extras == [
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01227.mkv",
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01228.mkv",
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01229.mkv",
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01230.mkv",
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01231.mkv",
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01232.mkv",
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01233.mkv",
        f"{ABBEY}/Other/DOWNTON_ABBEY_playlist_01234.mkv",
    ]


def with_raw(case: Case, **update) -> Manifest:
    raw = case.manifest.raw.model_copy(update=update)
    return case.manifest.model_copy(update={"raw": raw})


@pytest.mark.parametrize(
    ("sizes", "hashes"),
    [
        # A backup that never finished: neither check ran.
        (CheckState.NOT_RUN, CheckState.NOT_RUN),
        (CheckState.FAILED, CheckState.PASSED),
        (CheckState.PASSED, CheckState.FAILED),
    ],
)
def test_a_backup_not_whole_is_reviewed_and_left(sizes, hashes):
    case = cases.load(DOWNTON)
    check = case.manifest.raw.check.model_copy(
        update={"sizes": sizes, "hashes": hashes}
    )
    made = planned(case, manifest=with_raw(case, check=check))
    # Unpaired, the extras have no disc title to be named by.
    assert failed(made) == ["raw copy", "name"]
    # Each extra's name fails, and the film's and the feature's pass.
    assert {c.path for c in made.checks if c.rule == "name" and not c.passed} == {
        f"{ABBEY_COMPLETED}/extras/title_{n}.mkv" for n in range(76, 84)
    }
    assert not any(
        ABBEY_RAW in op.source for op in made.operations if isinstance(op, Rename)
    )


def test_a_backup_whose_hash_check_wasnt_kept_files():
    """A record written after its job has `hashes` `not_run` for good: its
    sizes passing is all that can still be known (Will, 2026-12-11)."""
    case = cases.load(DOWNTON)
    check = case.manifest.raw.check.model_copy(update={"hashes": CheckState.NOT_RUN})
    made = planned(case, manifest=with_raw(case, check=check))
    assert made.gate is Gate.AUTOMATIC, render(made)
    raw = next(c for c in made.checks if c.rule == "raw copy")
    assert raw.detail.endswith("hashes not_run, the hash check's result not kept")
    # Filed with its checks as they are, so a later copy checked whole can
    # be preferred.
    assert disc_json(made)["raw"]["check"] == {
        "sizes": "passed",
        "hashes": "not_run",
    }


def test_a_backup_holding_anything_unknown_is_reviewed():
    case = cases.load(DOWNTON)
    measured = case.measured
    (raw,) = measured.raw
    stray = raw.files[0].model_copy(
        update={"path": f"{ABBEY_RAW}/notes.txt", "video": None}
    )
    analysis = measured.model_copy(
        update={"raw": [raw.model_copy(update={"files": [*raw.files, stray]})]}
    )
    made = planned(case, analysis=analysis)
    assert failed(made) == ["raw folder", "name"]


def with_video(case: Case, name: str, **update) -> Measured:
    """The case's analysis, one transcode's measurements changed."""
    files = transcodes(case)
    one = files[name]
    assert one.video is not None
    files[name] = one.model_copy(update={"video": one.video.model_copy(update=update)})
    return with_completed(case, *files.values())


def test_a_transcode_not_its_playlists_length_is_reviewed():
    case = cases.load(DOWNTON)
    made = planned(
        case, analysis=with_video(case, "title_83.mkv", video_duration=609.0)
    )
    assert failed(made) == ["pairing", "name"]
    recap = f"{ABBEY_COMPLETED}/extras/title_83.mkv"
    detail = check_of(made, "pairing", recap).detail
    assert detail.startswith("01234.mpls's transcode: its video 609.000 s")


def test_a_transcode_pairs_by_its_video_not_its_audio():
    """A Matroska file is as long as its longest stream. Audio running past
    the video makes the file longer than HandBrake's predicted length, which
    is where the video stops, as job 25's `title_26.mkv` does."""
    case = cases.load(DOWNTON)
    made = planned(case, analysis=with_video(case, "title_83.mkv", duration=609.0))
    assert made.gate is Gate.AUTOMATIC, render(made)


def test_a_transcode_whose_video_isnt_measured_is_reviewed():
    case = cases.load(DOWNTON)
    made = planned(case, analysis=with_video(case, "title_83.mkv", video_duration=None))
    assert failed(made) == ["pairing", "name"]
    detail = check_of(made, "pairing", f"{ABBEY_COMPLETED}/extras/title_83.mkv").detail
    assert detail == "01234.mpls's transcode: its video stream's length isn't measured"


# Carried out, on a tree laid out as the share is.

NOW = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)


class Images:
    def fetch(self, url: str) -> bytes:
        return MAGIC[Path(url).suffix] + url.encode()


@pytest.fixture(autouse=True)
def edited(monkeypatch) -> list[str]:
    """The writer's edit, as `test_executor` stands it in: the case's files
    are sparse, with nothing for mkvpropedit to edit."""
    calls: list[str] = []

    def edit(self, path, title, tags, subtitles=()):
        self._refuse_in_dry_run()
        calls.append(path)
        return "read back"

    monkeypatch.setattr(Writer, "edit", edit)
    return calls


def tree(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("name", [GREAT_RACE, DOWNTON, POLAR])
def test_filed_live_the_library_is_the_examples(name, tmp_path, guarded, edited):
    case = cases.load(name)
    root = tmp_path / "video"
    cases.build(case, root)
    (root / "movies").mkdir()
    guarded(root)
    given = cases.made(case, ShareLibrary(root, "movies"))
    made = given.plan
    assert made.gate is Gate.AUTOMATIC
    before = tree(root)
    report = Executor(
        writer=Writer(root, dry_run=False),
        libraries=["movies"],
        plex=None,
        answerer=cases.checked(case, root),
        clock=lambda: NOW,
    ).carry_out(given, cases.sidecars(case, Images()))
    # Plex isn't configured here, so its scan alone fails.
    assert report.result is Result.FILED
    assert [s.step for s in report.steps if s.outcome == "failed"] == ["plex_scan"]

    after = tree(root)
    # Nothing of the job's is left in import/.
    assert not [p for p in after if p.startswith("import/")]
    assert len(edited) == len(case.analysis.completed.files)
    film = film_folder(made, ["movies"])
    assert film is not None
    (disc,) = [
        Path(op.path).parent
        for op in made.operations
        if isinstance(op, Write) and op.sidecar is Sidecar.DISC_JSON
    ]
    record = DiscRecord.model_validate_json((root / disc / "disc.json").read_bytes())
    for title in record.titles:
        if title.transcode is not None:
            assert (root / disc / title.transcode.path).is_file()
        if title.extracted is not None:
            assert (root / disc / title.extracted.path).is_file()
    (written,) = root.rglob("reelbarrow-*.json")
    assert written.parent == root / film
    filed = Case.read(written.read_bytes())
    # Named for what the plan was made from, its evidence as given, and the
    # sidecars' replies kept apart in the outcome.
    assert written.name == case_name(given.hash) == case_name(filed.hash)
    assert filed.answers == given.answers == case.answers
    assert filed.sidecar_replies is not None
    assert filed.sidecar_replies.tmdb
    assert filed.plan == made
    backups = {DOWNTON: (ABBEY_RAW, ABBEY_DISC), POLAR: (EXPRESS_RAW, EXPRESS_DISC)}
    if name in backups:
        raw, disc_folder = backups[name]
        # The backup, whole: every file of it, but the superseded record.
        moved = {
            p.removeprefix(f"{raw}/")
            for p in before
            if p.startswith(f"{raw}/") and not p.endswith("/arm-job.json")
        }
        assert {
            p.removeprefix(f"{disc_folder}/")
            for p in after
            if p.startswith(f"{disc_folder}/")
            and "/" in p.removeprefix(f"{disc_folder}/")
        } == moved
    if name == DOWNTON:
        assert (root / ABBEY / "Featurettes" / "Upstairs Cast.mkv").is_file()
    elif name == POLAR:
        assert (
            root / EXPRESS / "Other" / "LOGICAL_VOLUME_ID_playlist_00027.mkv"
        ).is_file()
    else:
        assert (root / RACE / "Other" / "THE_GREAT_RACE_B2_t01.mkv").is_file()


def test_a_stamp_changed_since_planning_is_left(tmp_path, guarded):
    case = cases.load(DOWNTON)
    root = tmp_path / "video"
    cases.build(case, root)
    (root / "movies").mkdir()
    guarded(root)
    given = cases.made(case, ShareLibrary(root, "movies"))
    (root / ABBEY_RAW / "arm-job.json").write_text("{}")
    report = Executor(
        writer=Writer(root, dry_run=False),
        libraries=["movies"],
        plex=None,
        answerer=cases.checked(case, root),
        clock=lambda: NOW,
    ).carry_out(given, cases.sidecars(case, Images()))
    assert report.result is Result.BASIS_CHANGED


@pytest.mark.parametrize("name", [GREAT_RACE, DOWNTON, POLAR])
def test_a_case_written_by_filing_plans_again_to_its_plan(
    name, tmp_path, guarded, edited
):
    """A case is the plan's whole evidence: the planner, given only what
    the case holds, makes the plan that was carried out: every answer
    from the case's answers."""
    case = cases.load(name)
    root = tmp_path / "video"
    cases.build(case, root)
    (root / "movies").mkdir()
    guarded(root)
    given = cases.made(case, ShareLibrary(root, "movies"))
    made = given.plan
    Executor(
        writer=Writer(root, dry_run=False),
        libraries=["movies"],
        plex=None,
        answerer=cases.checked(case, root),
        clock=lambda: NOW,
    ).carry_out(given, cases.sidecars(case, Images()))
    film = film_folder(made, ["movies"])
    assert film is not None
    (written,) = (root / film).glob("reelbarrow-*.json")
    assert replay.replan(Case.read(written.read_bytes())) == made


def test_a_case_plans_again_with_the_library_answering_as_it_did():
    """The library held a folder of the film under another name: the case
    keeps that answer, and planning it again fails the check as before."""
    case = cases.load(DOWNTON)
    other = "Downton Abbey (2019) {edition-theatrical}"
    given = cases.made(case, cases.Library.with_folders(other))
    made = given.plan
    assert failed(made) == ["library"]
    assert check_of(made, "library").detail.endswith(f"movies/{other}")
    again = replay.replan(given)
    assert again == made
    recorded = given.evidence.answers[LibraryEntries("Downton Abbey (2019)", 535544)]
    assert [f.path for f in recorded.folders] == [f"movies/{other}"]
