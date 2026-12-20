# dvd-images: plan a DVD ripped to an image

## Opening prompt

> Teach reelbarrow's planner to file a DVD whose manifest records a
> `dvd-image` raw copy: pair each transcode with the image's title, file the
> image and `disc.json` into the film's `raw/`, and name extras from
> TheDiscDB by `disc_title`. Read `todos/dvd-images.md`, then *What a raw
> folder holds*, *The raw copy's record*, *Confidence* (a transcode is raw
> title X, and which raw survives), *Extras*, and *Target layout* in
> `docs/design.md`, and `docs/architecture.md`. Agree the example below
> with Will before building it. Dry run stays on, and everything in this
> session is read-only on the share.

## Why

Since job 76 (2026-10-21) the deployment's ARM rips a DVD as a whole-disc
image: `<folder>.iso`, decrypted, with menus and short titles, and
`titles/`, the MKVs MakeMKV extracted from it for HandBrake. Its manifest
records the image, each title by its `disc_title`, and where each was
transcoded. The design already says how such a rip files, but join refuses
it: *"a recorded dvd-image isn't planned yet"* (`stages/join.py`, `_raw`).

Twelve manifests on the share are images (2026-12-14): Pinky and the Brain
76, 77, and 89–92; Robin Hood 87 and 88; Shrek the Third 105; Field of
Dreams 119 and 120; Around the World 123. Each also fails on something else
(a series, the runtime bar, a feature-length extra, a fold, or a failed
backup), so building this makes none of them automatic. But every DVD
ripped from now on is an image. Will put this third, after going-live and
plan-cache (2026-12-14), for the throughput of new discs filed: without
it no new DVD files at all. [library-reconciliation](library-reconciliation.md)'s
first case, *Shrek the Third*, holds an image (job 105), as do the hard
films' newest rips and *Pinky and the Brain*'s discs for
[episode-matching](episode-matching.md).

If no DVD image TheDiscDB knows has been ripped when this is started,
build it on what is: the five cases below, each planning to review on
the check named. The acceptance case then lands as its own pull request
once such a disc arrives, so new DVDs aren't held back by one title.

## Status (2026-12-20)

Built and live: everything below but the acceptance case, in #75,
released as 0.12.0, with the deployment's `stills` reason on its branch
`dvd-image-stills`, deployed. None of the images ripped since the spec
(jobs 126–143) is a disc TheDiscDB knows, nor are the twelve before;
*The Princess Bride*'s hash answers, so the client works. The spec stays
open for that case alone, which lands as its own pull request.

Filed (E66): Will chose to file through a release and an ad hoc run of
the CronJob (*"we'll do a release"*, then *"please also do the ad-hoc
dvd-images run and watch that everything goes as expected"*). That run,
0.12.0, filed *The Shack* (127), *True Crime* (135), and *Dust to Glory*
(143), each image with its `disc.json` and every MKV of its `titles/`
deleted; *Dust to Glory* was ripped after the survey, and filed by the
same rules. *Willy Wonka* reviews on the rule below.

What changed from *What to build*, each decided with Will:

- **Pairing goes through the MKV** (Will: *"I like the thoroughness of
  approach E."*). Item 2's rule, the transcode against the image title,
  failed 30 of the share's 149 transcodes: HandBrake keeps a stub's length
  where it drops its chapter mark, and MakeMKV trims cells from a title's
  ends. The transcode is paired with its MKV by the DVD-MKV rule, and the
  MKV must be one unbroken run of the image title's cells. All 149 pair;
  no MKV fits two runs (E65). The alternatives weighed, in
  `captures/dvd-images/`: the spec's rule (100 pass), widened (144), the
  MKV alone with nothing of the image (149, but nothing shows the image
  holds what `titles/` deletes).
- **The TheDiscDB length is counted over the cells MakeMKV kept**, the run
  and the frameless cells beside it, which gives MakeMKV's own count on 74
  of 79 titles (E65), and the rest a second off. Recording MakeMKV's kept
  cells instead is [kept-cells](kept-cells.md), optional (Will: *"At the
  moment, it doesn't seem we need it?"*).
- **A title of stills** (Will: *"Could we add this kind of still-detection
  to reelbarrow? And maybe additionally add it to the deployment repo"*,
  then *"let's go with Option A for the deployment repo. Please include
  the building of that deployment functionality in with this current
  spec"*). Jobs 123 and 139 each have a title whose MKV is a fraction of a
  second (one frame a cell of a still gallery), with no transcode and no
  reason. reelbarrow tells it by its MKV holding no more than a 25th of a
  second a cell, and `disc.json` records the reason `stills`, new in the
  manifest's contract; the deployment records the same reason at
  extraction, on its branch `dvd-image-stills`.
- **`arm-job.json`** is deleted as a leftover, as item 4 says (Will asked
  what it holds: the record's older copy in the raw folder, superseded by
  the manifest and `disc.json`).
- **MakeMKV's `MINLENGTH` is a minute** since 2026-12-08 in the deployment;
  the design said seven minutes, corrected.
- **Fingerprints wait** for their own spec, [fingerprints](fingerprints.md),
  before library-reconciliation (Will: *"I'd like to follow both of your
  suggestions"*).

Found and handed on: *Willy Wonka*'s disc title 8, a play-all ARM kept
beside its parts (Will: *"Yep, sounds like Willy Wonka needs to be added
to the hard-movie-cases."*); it is a row there. Its transcode turned out
to be its parts again and nothing more, which an earlier answer here had
wrong, so classify now sends to review an image whose paired titles' cells
one holds 95% or more of another's (Will: *"I concur that the
wholes-and-parts needs a review rule, and the data we found filed - for
proper building in the hard-movies"*). The data is in hard-movie-cases,
*Kept titles holding one another*.

A DVD's gallery of stills reaches neither Plex nor Jellyfin, and the docs
of both repositories say so (Will: *"We should probably add a note to
reelbarrow/the deployment repo that stills galleries are skipped."*). Its
rendering as an extra is in the design's *Future work*.

## What exists

- **The manifest and `disc.json`** carry `raw.image` and each title's
  `disc_title` and `extracted` (`reelbarrow.manifest`,
  `reelbarrow.disc_record`).
- **Analysis** records the image's content hash, read from its UDF
  directory (`analysis.content_hash`, E54), and measures each extracted MKV
  in `titles/` as any video: length, chapters. It records nothing of the
  image's own titles.
- **`analysis.dvd`** reads an image's titles with `lsdvd -c -d -v -Oy`: each
  title's length in playback seconds, its chapters, its cells, and
  `thediscdb_seconds`, its length as MakeMKV and TheDiscDB count it (E31,
  E33). Nothing calls it yet. `lsdvd` is in the image and in devenv.
- **Naming** already names a DVD title by its number:
  `test_a_dvd_disc_title_by_its_number` names *The Princess Bride*'s disc
  titles 2 and 4 from its TheDiscDB reply, and the fallback is
  `<LABEL>_disc_title_<n>.mkv`.

## What to build

1. **Analysis records the image's titles**: for each, its `disc_title`, its
   length, its chapter starts, its `thediscdb_seconds`, and its cells as
   `segments` reads them. A field is added only for a rule that reads it
   (*Testing*, layer 1), and these are read by the three rules below. An
   image `lsdvd` can't read is recorded as unread, and plans for review.
2. **Join pairs by the manifest's titles, confirmed by the image** (*Confidence*,
   a transcode is raw title X): the manifest names each transcode's
   `disc_title`, and the transcode's length and chapters match that image
   title's within 0.25 s, the title allowed one final chapter of ≤ 1 s more,
   which HandBrake drops. A DVD title is a `DvdTitle` with its number and its
   `thediscdb_seconds`, so labels match by number and length as on a
   Blu-ray.
3. **Classify's wholes and parts** read the manifest where its titles were
   compared (job 76's and 77's weren't; every later image's were). Where they
   weren't, the clip-overlap stand-in extends to an image's cells: no two
   transcoded titles playing any of the same cells passes, and otherwise the
   plan goes to review, as for a Blu-ray.
4. **Lay out files the image whole**, as *Target layout* says: the `.iso`
   renamed into `raw/<LABEL> {thediscdb-<hash>}/` beside `disc.json`;
   `titles/` and its MKVs, and an `arm-job.json` from before the raw copy's
   record, deleted as leftovers. The image's raw copy is whole when `sizes`
   and `hashes` both passed (job 119's `sizes` failed, so it stays review).
   `disc.json` records each library file against its `disc_title`, with no
   `extracted`, since `titles/` is gone.

Whether the image's title must be measured at all, or the extracted MKV is
enough to pair with, is for Will. The MKV is measured already and is the
transcode's direct source, so pairing with it is the DVD-MKV rule. But a
TheDiscDB label's length is MakeMKV's count of the image's cells, which the
MKV doesn't give: *The Princess Bride*'s feature is 23 s shorter there than
what plays (`analysis/dvd.py`). So labels need the image's titles either way.

## The cases

- **The acceptance case: a DVD film ripped to an image, which TheDiscDB
  knows, and which has extras.** It files automatically, its extras named
  from TheDiscDB. None of the share's images is one yet. The hope is *The
  Princess Bride*'s 2001 special-edition DVD, which TheDiscDB knows
  (`tests/fixtures/thediscdb/princess-bride-dvd.json`, content hash
  `94EDDB33072489939EC479567207637B`). Will is asking for it to be ripped,
  but another disc may come first: any new image rip meeting the three
  conditions will do. Check each new image's content hash against TheDiscDB
  (`python -m reelbarrow.thediscdb.client <hash>`) as it arrives. Its
  fixture is captured from its job by the branch's `reelbarrow analyse` in
  the pod.
- **Field of Dreams, job 120**: still review, on its 88.8-minute title
  (classify's feature-length stand-in), but its pairing and raw copy pass.
- **Shrek the Third, job 105**: still review, on the fold (situation 9);
  its four extras are named, where today they fail `name` for being
  unpaired. Measured (E65): it reviews on `library` alone, and its five
  titles pair and are named.
- **Pinky and the Brain, jobs 76 and 89**: still review, on their kind; job
  76 exercises the image whose titles weren't compared.
- **Job 119**: review, its `sizes` failed. Measured (E65): it plans as a
  failed job with no file, on `recorded paths`, since the share won't say
  the state of its raw folder, whose name ends in a space; its `sizes` is
  never reached.

A case recorded before this spec has no image titles in its analysis, so
replay answers a rule reading them as `unanswerable` for the twelve image
jobs (*Settle each failure*, in `docs/replay.md`). They are measured again
from the share, which still holds them, or from the held snapshot
(*Testing*, layer 3).

## The example, to agree before building

*The Princess Bride*, filed against an empty library, as its TheDiscDB
reply names it. Which titles ARM transcodes depends on its rip, so this is
what the reply gives where ARM transcodes disc titles 1–4. If another disc
becomes the acceptance case, its example replaces this one and is agreed
again:

```
movies/The Princess Bride (1987) {tmdb-2493}/
  The Princess Bride (1987).mkv
  movie.nfo · poster.jpg · …
  Featurettes/
    Cary Elwes Video Diary.mkv          Extra, 3:55
    'As You Wish' Documentary.mkv       Featurette, 27:15
  Trailers/
    The Princess Bride.mkv              Trailer, "The Princess Bride Trailer"
  raw/
    .ignore · .nomedia
    PRINCESS_BRIDE {thediscdb-94EDDB33072489939EC479567207637B}/
      The-Princess-Bride_<stage>.iso
      disc.json
```

`disc.json`'s `raw` and a title:

```json
"raw": {"form": "dvd-image",
        "image": {"path": "The-Princess-Bride_<stage>.iso"},
        "check": {"sizes": "passed", "hashes": "passed"},
        "problems": [], "titles_compared": true},
"titles": [{"disc_title": 1, "transcode": {"path": "../../The Princess Bride (1987).mkv"},
            "reason": null}, …]
```

The volume label and the image's name are the rip's. The job's completed
folder, its `titles/` and their MKVs, and its raw folder are leftovers.

## Done when

- The acceptance case, *The Princess Bride* or the disc found in its place,
  plans automatic from its fixture, laid out as the agreed example. The one
  condition left open (2026-12-20); the rest are met, but for job 119's,
  as its case above says.
- Jobs 76, 89, 105, 119, and 120 plan for review, each on the check named
  above and no other image check.
- Each fixture's file count, sizes, and durations matched a fresh listing
  from the pod when it was captured, and its image titles matched
  `lsdvd` run there.
- The corpus replays with no case `failed` but the image jobs' expected
  `unanswerable`, each measured again and settled.
- The share is unchanged: the mount is read-only.
