"""A DVD ripped to an image, held against the share's image jobs.

Each fixture is one job's case, planned against an empty library:

- `dvd-image-film-cells-trimmed`: *The Shack* (job 127), automatic. MakeMKV
  left a frameless cell out of each title's MKV, and of the feature's two.
- `dvd-image-film-play-all-kept`: *Willy Wonka* (job 131), review on
  wholes and parts. Its disc title 8 is a play-all MakeMKV cut at a junk
  cell to the three titles kept beside it (a hard movie case). Without it,
  as `without_play_all` gives the case, it files itself.
- `dvd-image-stills`: *Duel* (job 139), review on its runtime alone. Its disc
  title 6 is a gallery of 22 stills, 0.7 s of MKV, with no transcode and no
  reason recorded.
- `dvd-image-film-long-extra`: *Field of Dreams* (job 120), review on its
  88.8-minute title, its image's checks passing. The title is a
  documentary, sharing 0.3% of its audio with the film, and no label says
  it isn't a second film.
- `dvd-image-film-two-cuts`: *Robin Hood* (job 88), review on its
  140.5-minute cut, which shares 95.3% of its audio with the 155.9, and
  on wholes and parts, its two cuts playing most of the same cells.
- `dvd-image-series-titles-not-compared`: *Pinky and the Brain* D2 (job
  76), review on its kind, its titles not compared.
- `dvd-image-film-labelled`: *The Princess Bride*'s 2001 special edition
  (job 164), automatic, a disc TheDiscDB knows: its extras named and filed
  by their labels, matched to their disc titles by number and length. The
  acceptance case, laid out as agreed.
"""

import json

import cases
import pytest

from reelbarrow.analyse import DvdDisc
from reelbarrow.case import Case
from reelbarrow.disc_record import DiscRecord
from reelbarrow.manifest import CheckState, Manifest, TitleReason
from reelbarrow.model import (
    DeleteFile,
    DeleteFolder,
    Gate,
    Plan,
    Rename,
    Rule,
    Sidecar,
    Write,
)

SHACK = "dvd-image-film-cells-trimmed"
BRIDE = "dvd-image-film-labelled"
WONKA = "dvd-image-film-play-all-kept"
DUEL = "dvd-image-stills"
FIELD = "dvd-image-film-long-extra"
PINKY = "dvd-image-series-titles-not-compared"
ROBIN = "dvd-image-film-two-cuts"


def failed(plan: Plan) -> list[str]:
    return sorted({str(c.rule) for c in plan.checks if not c.passed})


def check(plan: Plan, rule: Rule, path: str | None = None):
    (found,) = [c for c in plan.checks if c.rule is rule and c.path == path]
    return found


def disc_json(plan: Plan) -> DiscRecord:
    (write,) = [
        op
        for op in plan.operations
        if isinstance(op, Write) and op.sidecar is Sidecar.DISC_JSON
    ]
    return DiscRecord.model_validate(write.content)


def manifest_with(case: Case, **raw) -> Manifest:
    document = case.manifest.to_json()
    document["raw"] |= raw
    return Manifest.model_validate(document)


def without_play_all(case: Case) -> Case:
    """Willy Wonka's case as if ARM hadn't kept disc title 8, the play-all
    whose transcode is its titles 9, 10, and 11 again: what it would be
    once one side of the whole is decided. Its transcode and MKV are gone
    from the listing, and the title is recorded as played by them."""
    document = case.manifest.to_json()
    (play_all,) = [t for t in document["titles"] if t["disc_title"] == 8]
    gone = {play_all["transcode"]["path"], play_all["extracted"]["path"]}
    play_all |= {
        "transcode": None,
        "reason": "played_by_kept_titles",
        "played_by": {"disc_title": 9},
    }
    del play_all["extracted"]
    measured = case.measured

    def kept(folder):
        return folder.model_copy(
            update={"files": [f for f in folder.files if f.path not in gone]}
        )

    analysis = measured.model_copy(
        update={
            "completed": kept(measured.completed),
            "raw": [kept(folder) for folder in measured.raw],
        }
    )
    return cases.with_(
        case, manifest=Manifest.model_validate(document), analysis=analysis
    )


def wonka() -> Case:
    return without_play_all(cases.load(WONKA))


def test_a_labelled_image_files_as_agreed():
    """The example agreed before dvd-images was built, the volume label and
    the image's name the rip's."""
    case = cases.load(BRIDE)
    plan = cases.plan(case)
    assert plan.gate is Gate.AUTOMATIC
    folder = "movies/The Princess Bride (1987) {tmdb-2493}"
    disc = f"{folder}/raw/PBRIDESE {{thediscdb-94EDDB33072489939EC479567207637B}}"
    targets = sorted(op.target for op in plan.operations if isinstance(op, Rename))
    assert targets == [
        f"{folder}/Featurettes/'As You Wish' Documentary.mkv",
        f"{folder}/Featurettes/Cary Elwes Video Diary.mkv",
        f"{folder}/The Princess Bride (1987).mkv",
        f"{folder}/Trailers/The Princess Bride.mkv",
        f"{disc}/The-Princess-Bride.iso",
    ]
    written = {op.path for op in plan.operations if isinstance(op, Write)}
    assert {f"{folder}/raw/.ignore", f"{folder}/raw/.nomedia"} <= written
    assert f"{disc}/disc.json" in written
    raw = case.manifest.raw
    assert raw is not None
    deleted = [
        op.path for op in plan.operations if isinstance(op, DeleteFile | DeleteFolder)
    ]
    assert deleted[-2:] == [f"{raw.folder.path}/titles", raw.folder.path]


def test_a_labelled_images_disc_json_is_as_agreed():
    record = disc_json(cases.plan(cases.load(BRIDE)))
    assert record.raw.form.value == "dvd-image"
    assert record.raw.image is not None
    assert record.raw.image.path == "The-Princess-Bride.iso"
    assert record.raw.check is not None
    assert (record.raw.check.sizes, record.raw.check.hashes) == (
        CheckState.PASSED,
        CheckState.PASSED,
    )
    assert record.raw.problems == []
    assert record.raw.titles_compared is True
    filed = {
        t.disc_title: t.transcode.path for t in record.titles if t.transcode is not None
    }
    assert filed == {
        1: "../../The Princess Bride (1987).mkv",
        2: "../../Featurettes/Cary Elwes Video Diary.mkv",
        3: "../../Trailers/The Princess Bride.mkv",
        4: "../../Featurettes/'As You Wish' Documentary.mkv",
    }
    assert all(t.extracted is None for t in record.titles)


def test_a_labelled_images_extras_are_tagged_by_their_labels():
    plan = cases.plan(cases.load(BRIDE))
    labels = {
        c.detail
        for c in plan.checks
        if c.rule is Rule.LABELS and c.detail.startswith("the extra")
    }
    assert labels == {
        "the extra: Featurette '\"As You Wish\" Documentary' for 04",
        "the extra: Extra 'Cary Elwes Video Diary' for 02",
        "the extra: Trailer 'The Princess Bride Trailer' for 03",
    }


def test_an_image_whose_every_title_is_held_files_itself():
    assert cases.plan(cases.load(SHACK)).gate is Gate.AUTOMATIC
    assert cases.plan(wonka()).gate is Gate.AUTOMATIC


def test_a_whole_kept_beside_its_parts_is_reviewed():
    # ARM compared the titles, and kept title 8 since 9-11 play 90% of it on
    # the disc; MakeMKV then cut it to those three.
    plan = cases.plan(cases.load(WONKA))
    assert failed(plan) == ["wholes and parts"]
    assert check(plan, Rule.WHOLES_AND_PARTS).detail == (
        "the transcodes of a whole and its parts: disc title 8 plays 100% of 9; "
        "disc title 8 plays 100% of 10; disc title 8 plays 100% of 11"
    )
    # Its extras unclassified, nothing of theirs is planned: the feature
    # alone moves, and the raw copy stays where it is.
    moved = [op.target for op in plan.operations if isinstance(op, Rename)]
    folder = "movies/Willy Wonka & the Chocolate Factory (1971) {tmdb-252}"
    assert moved == [f"{folder}/Willy Wonka & the Chocolate Factory (1971).mkv"]


@pytest.mark.parametrize(
    ("name", "rules"),
    [
        (DUEL, ["runtime"]),
        (FIELD, ["extra"]),
        (PINKY, ["kind"]),
        (ROBIN, ["extra", "wholes and parts"]),
    ],
)
def test_an_image_job_is_reviewed_on_its_own_check_alone(name, rules):
    assert failed(cases.plan(cases.load(name))) == rules


@pytest.mark.parametrize(
    ("name", "detail"),
    [
        (
            FIELD,
            (
                "88.8 min: as long as a film, and 0.3% of its audio is in the "
                "feature's, so it isn't another cut, but it could be another "
                "film, and has no label"
            ),
        ),
        (
            ROBIN,
            (
                "155.9 min: as long as a film, and 95.3% of its audio is in the "
                "feature's: perhaps another cut, whose edition needs a name"
            ),
        ),
    ],
)
def test_a_title_as_long_as_a_film_is_never_filed_as_an_extra(name, detail):
    """Field of Dreams' documentary and Robin Hood's other cut, as the
    hard movie cases hold them: review, and nothing of the title filed."""
    plan = cases.plan(cases.load(name))
    (long,) = [c for c in plan.checks if c.rule is Rule.EXTRA and not c.passed]
    assert long.detail == detail
    assert not any(
        isinstance(op, Rename) and op.source == long.path for op in plan.operations
    )


def test_the_image_files_whole_and_its_extracted_titles_are_leftovers():
    case = wonka()
    plan = cases.plan(case)
    raw = case.manifest.raw
    assert raw is not None
    assert raw.image is not None
    disc = (
        "movies/Willy Wonka & the Chocolate Factory (1971) {tmdb-252}/raw/"
        "WILLY_WONKA {thediscdb-6EC1E585D0DBCD7998858F20324BA81C}"
    )
    moved = [op for op in plan.operations if isinstance(op, Rename)]
    assert [op.target for op in moved if op.source == raw.image.path] == [
        f"{disc}/Willy-Wonka-and-the-Chocolate-Factory.iso"
    ]
    titles = f"{raw.folder.path}/titles"
    deleted = [
        op.path for op in plan.operations if isinstance(op, DeleteFile | DeleteFolder)
    ]
    extracted = [t.extracted.path for t in case.manifest.titles or [] if t.extracted]
    assert len(extracted) == 7
    # Each MKV, then titles/, then the emptied raw folder, last of all.
    assert deleted[-9:] == [*extracted, titles, raw.folder.path]


def test_disc_json_records_each_file_against_its_disc_title_and_no_mkv():
    record = disc_json(cases.plan(wonka()))
    assert record.raw.image is not None
    assert record.raw.image.path == "Willy-Wonka-and-the-Chocolate-Factory.iso"
    assert record.raw.check is not None
    assert record.raw.check.hashes is CheckState.PASSED
    assert [t.disc_title for t in record.titles] == [1, 5, 6, 7, 8, 9, 10, 11]
    assert all(t.extracted is None for t in record.titles)
    (play_all,) = [t for t in record.titles if t.disc_title == 8]
    assert play_all.transcode is None
    assert record.titles[0].transcode is not None
    assert record.titles[0].transcode.path == (
        "../../Willy Wonka & the Chocolate Factory (1971).mkv"
    )


def test_a_trimmed_title_pairs_as_the_run_of_cells_its_mkv_holds():
    plan = cases.plan(cases.load(SHACK))
    feature = [
        c
        for c in plan.checks
        if c.rule is Rule.PAIRING and c.path and c.path.endswith("title_12.mkv")
    ]
    (found,) = feature
    assert found.passed
    assert "the image holds it, as cells 2 to 18 of its 19" in found.detail


def test_a_title_of_stills_is_held_and_needs_no_transcode():
    case = cases.load(DUEL)
    plan = cases.plan(case)
    raw = case.manifest.raw
    assert raw is not None
    held = check(plan, Rule.PAIRING, f"{raw.folder.path}/titles")
    assert held.passed
    assert "disc title 6's MKV, 0.70 s for 22 cells, shows stills" in held.detail


def test_a_title_of_stills_is_recorded_as_such_in_disc_json():
    case = cases.load(DUEL)
    # Its runtime, the one check that holds it, passed.
    reply = cases.reply(case, _tmdb_movie(case))
    reply["runtime"] = 89
    answers = cases.tmdb_answers({f"movie/{reply['id']}": reply})
    plan = cases.plan(cases.with_(case, answers=answers))
    assert plan.gate is Gate.AUTOMATIC
    (stills,) = [t for t in disc_json(plan).titles if t.disc_title == 6]
    assert (stills.transcode, stills.reason) == (None, TitleReason.STILLS)


def test_a_title_recorded_as_stills_whose_mkv_is_video_is_reviewed():
    case = cases.load(SHACK)
    document = case.manifest.to_json()
    document["titles"][1] |= {"transcode": None, "reason": "stills"}
    plan = cases.plan(cases.with_(case, manifest=Manifest.model_validate(document)))
    assert "pairing" in failed(plan)


def test_an_mkv_the_image_does_not_hold_is_reviewed():
    case = cases.load(SHACK)
    measured = case.measured
    (folder,) = measured.raw
    assert isinstance(folder.disc, DvdDisc)
    assert folder.disc.titles is not None
    # The feature's title with its cells halved: no run of them is its MKV.
    titles = [
        t.model_copy(update={"cells": t.cells[: len(t.cells) // 2]})
        if t.disc_title == 1
        else t
        for t in folder.disc.titles
    ]
    disc = folder.disc.model_copy(update={"titles": titles})
    analysis = measured.model_copy(
        update={"raw": [folder.model_copy(update={"disc": disc})]}
    )
    plan = cases.plan(cases.with_(case, analysis=analysis))
    assert failed(plan) == ["pairing"]


def test_an_image_whose_titles_were_not_read_is_reviewed():
    case = cases.load(SHACK)
    measured = case.measured
    (folder,) = measured.raw
    assert isinstance(folder.disc, DvdDisc)
    disc = DvdDisc(
        content_hash=folder.disc.content_hash, titles_unread="lsdvd exited 1"
    )
    analysis = measured.model_copy(
        update={"raw": [folder.model_copy(update={"disc": disc})]}
    )
    plan = cases.plan(cases.with_(case, analysis=analysis))
    # Unpaired, the extras have no disc title to be named by.
    assert failed(plan) == ["name", "raw folder"]
    assert (
        "titles not read: lsdvd exited 1"
        in check(plan, Rule.RAW_FOLDER, folder.path).detail
    )


@pytest.mark.parametrize(
    ("sizes", "hashes"),
    [("failed", "passed"), ("passed", "failed"), ("passed", "not_run")],
)
def test_an_image_not_checked_whole_is_reviewed(sizes, hashes):
    case = cases.load(SHACK)
    problems = ["a check failed"] if "failed" in (sizes, hashes) else []
    manifest = manifest_with(
        case, check={"sizes": sizes, "hashes": hashes}, problems=problems
    )
    plan = cases.plan(cases.with_(case, manifest=manifest))
    assert failed(plan) == ["name", "raw copy"]


def test_a_title_with_no_transcode_and_no_reason_that_is_video_is_reviewed():
    case = cases.load(SHACK)
    document = json.loads(json.dumps(case.manifest.to_json()))
    # The feature's title as a record would leave it, transcode unrecorded.
    feature = document["titles"][0]
    del feature["transcode"], feature["reason"]
    plan = cases.plan(cases.with_(case, manifest=Manifest.model_validate(document)))
    assert "pairing" in failed(plan)
    assert plan.gate is Gate.REVIEW


def labelled(case: Case, titles: list[dict]) -> Case:
    """`case` with TheDiscDB knowing its disc, its titles as given."""
    from reelbarrow.needs import DiscLabels

    disc = case.manifest.disc
    assert disc is not None
    assert disc.thediscdb_content_hash is not None
    content_hash = disc.thediscdb_content_hash
    body = {
        "data": {
            "mediaItems": {
                "nodes": [
                    {
                        "title": "Willy Wonka & the Chocolate Factory",
                        "year": 1971,
                        "externalids": {"tmdb": "252", "imdb": "tt0067992"},
                        "releases": [
                            {
                                "slug": "dvd",
                                "discs": [
                                    {
                                        "slug": "dvd",
                                        "contentHash": content_hash,
                                        "titles": titles,
                                    }
                                ],
                            }
                        ],
                    }
                ]
            }
        }
    }
    return cases.with_(case, answers=[DiscLabels(content_hash).answered(body)])


def entry(number: int, duration: str, title: str, kind: str) -> dict:
    return {
        "sourceFile": f"{number:02d}",
        "duration": duration,
        "item": {"title": title, "type": kind},
    }


def test_an_extra_is_named_by_thediscdb_by_its_disc_title_and_kept_cells():
    # Disc title 5 is one cell, 1827.359 s: 1825 by MakeMKV's count. Title 11
    # kept one of its two cells, 108.441 s: 108, where its whole title would
    # count 117.
    case = labelled(
        wonka(),
        [
            entry(5, "0:30:25", "Pure Imagination", "Featurette"),
            entry(11, "0:01:48", "Original Theatrical Trailer", "Trailer"),
        ],
    )
    plan = cases.plan(case)
    assert plan.gate is Gate.AUTOMATIC
    folder = "movies/Willy Wonka & the Chocolate Factory (1971) {tmdb-252}"
    targets = {op.target for op in plan.operations if isinstance(op, Rename)}
    assert f"{folder}/Featurettes/Pure Imagination.mkv" in targets
    assert f"{folder}/Trailers/Original Theatrical.mkv" in targets


def test_a_label_for_the_whole_title_misses_where_cells_were_trimmed():
    # The label's length counts title 11's trimmed cell, which its MKV and
    # transcode don't hold: it isn't the extra's, which keeps its fallback.
    case = labelled(
        wonka(),
        [entry(11, "0:01:57", "Original Theatrical Trailer", "Trailer")],
    )
    folder = "movies/Willy Wonka & the Chocolate Factory (1971) {tmdb-252}"
    targets = {
        op.target for op in cases.plan(case).operations if isinstance(op, Rename)
    }
    assert f"{folder}/Other/WILLY_WONKA_disc_title_11.mkv" in targets


def _tmdb_movie(case: Case):
    from reelbarrow.needs import TmdbMovie

    (need,) = [n for n in case.evidence.answers.needs if isinstance(n, TmdbMovie)]
    return need
