# hard-movie-cases: bonus discs, cuts, two films, split features, failed jobs

## Opening prompt

> File the fixtures table's hard movie rows through reelbarrow: Robin Hood
> (situations 2 and 5), The Rescuers (situation 6), Field of Dreams (failed
> jobs), Around the World in 80 Days (situation 4, two discs of one film),
> and Spider-Verse's split feature. Read `todos/hard-movie-cases.md`, then
> each situation's evidence in *The situations* and its rows in
> *Confidence*, in `docs/design.md`. Take one row at a time: each is its
> own pull request.

## How this is worked

There is no review page (Will, 2026-12-14, in going-live).
A plan that isn't automatic stays unfiled until a rule or a source decides
it, and a case that seems undecidable is a hard case not yet solved (Will,
2026-12-14: *"these are just another form of hard cases that we will
eventually solve for. No reason to decide now what's a 'case nothing can
decide'"*). So each row below is done when it files automatically, or when
its plan goes to review on the one check that names what is still missing,
with that missing piece written into this spec. Where the missing piece is
a fact a source lacks, the row names the source and what it would need,
so that once the source has it, a run files the disc.

The weighing of a manifest's copies against the library's, and against
other jobs', is [library-reconciliation](library-reconciliation.md)'s, which
comes first. Rows here that have several jobs of one disc (The Rescuers'
backups, Field of Dreams' two raws) use what it builds.

## What each needs

| job | outcome expected by the table | depends on |
|---|---|---|
| Robin Hood, job 35 | two cuts, verified as one film by fingerprint; **edition names need a source** (release data naming those exact runtimes, or TheDiscDB's labels once it knows the disc: jobs 87 and 88, the DVD images, are unknown to it on 2026-12-14) | [editions](editions.md) |
| Robin Hood, job 36 | a bonus disc; its documentary and two featurettes go to Robin Hood's extras (*Extras* in the design), and the documentary's three parts are leftovers (*Confidence*, which of a whole and its parts is kept) | a source saying it's a bonus disc: its volume label, its embedded name, or TheDiscDB |
| The Rescuers, job 27 | split into two films; raw and extras stay with *The Rescuers (1977)*; `title_71` becomes *The Rescuers Down Under (1990)*, with a pointer `.txt` | identity of the second film by transcript plus runtime, or review |
| Field of Dreams, jobs 30–31 | each deletes itself once a successful job of the disc has filed (*Confidence*, a failed job deleted) | job 60's or 120's filing, which wait on `extra` |
| Around the World in 80 Days, jobs 39 and 123 (disc 1), 48 (disc 2) | one film split across two discs (situation 4): disc 1's feature 112.7 min, disc 2's 69.1, together 181.8 against TMDB's 182 (E62). Both discs are ripped; a film whose later disc isn't is a **hold**, which needs and the hold bring | the discs as one unit, related by the film; *A film split across discs*, in *Target layout*, unverified until here |
| Spider-Man: Into the Spider-Verse, job 113 | the feature is a whole and its parts: ARM kept the body (`00001.mpls`, 105.4 min) and its two end-credits variants, and recorded the whole (`00249.mpls`, 116.8 min, TheDiscDB's `MainMovie`) as played by them. Its runtime check, against the parts, fails at −9.9% | the runtime check taken from the whole the manifest records, where TheDiscDB labels it `MainMovie`, or another rule for a feature split into parts; and which parts file |
| Willy Wonka & the Chocolate Factory, job 131 (a DVD image) | disc title 8 (9.4 min) is a play-all of disc titles 9–12, and ARM transcoded it beside 9–11, its manifest's titles compared. Title 12 (53 s) is under `MINLENGTH` and wasn't extracted, so the kept titles play 90% of title 8, under the deployment's 99%, and title 8 isn't recorded as played by them. MakeMKV then trimmed title 8 at its junk cell 4, so its MKV and transcode lack title 12's 53 s as well (2026-12-20, `captures/dvd-images/`). So title 8's transcode, 8:18.5 of the disc's 9:21.7, is titles 9 (2:53.7), 10 (3:36.3), and 11 (1:48.4) again, and nothing more. dvd-images first planned it automatic, title 8 an extra beside its own parts (Will, 2026-12-20: *"Yep, sounds like Willy Wonka needs to be added to the hard-movie-cases."*); then, on finding the transcode holds nothing of its own, a review rule: classify sends to review any image whose paired titles' cells one holds 95% or more of another's, whatever the manifest says (Will: *"I concur that the wholes-and-parts needs a review rule, and the data we found filed - for proper building in the hard-movies"*). It reviews on `wholes and parts` alone; its fixture is `dvd-image-film-play-all-kept` | which of a whole and its parts to keep where ARM compared the titles and MakeMKV's trim undid it (*Confidence*, which of a whole and its parts is kept: a movie disc keeps the whole where its parts follow one another with a chapter at each join, which title 8's do, so 9–11 would be leftovers). See *Kept titles holding one another*, below |
| One title transcoded twice: Shrek the Third, job 105, and Space Jam: A New Legacy, job 165 | one of each kept, the other a leftover. Shrek's disc titles 15 and 20, 16 and 21, and 17 and 22 are each the same in every stream; Space Jam's `01311.mpls` and `01312.mpls` are alike in picture and not in audio (2027-01-01). Each fails `extra`, its video identical to another's; 165 fails nothing else | a duplicate kept once (*Confidence*, a file is a duplicate), and for Space Jam's, which of two soundtracks to keep, or both |
| Le Mans, jobs 3, 61, and 129 (129 a DVD image) | the film. Each job's feature is disc title 1, 108.6 min, and TMDB gives 104 (TMDB 5920), so job 129 fails `runtime` at +4.5%; job 61 fails `tmdb` first, its IMDb id `tt1179062` unknown to TMDB, and job 3 left no transcode. The disc isn't long; TMDB is short. Its feature (see *Le Mans' runtime*, below) holds the film and nothing more | a source of this release's runtime beside TMDB's one runtime, as *The Hallelujah Trail* needs; then job 129 files, and jobs 3 and 61 are library-reconciliation's |
| Downton Abbey: A New Era, job 78 | its disclaimer card, `00010.mpls` (one clip of one card played as about forty stretches, 330.3 s), came out of HandBrake 5.5 s long, so it isn't paired, and the plan goes to review (E61). Its film and the rest pair | a transcode much shorter than its playlist predicts: a rule for what HandBrake makes of a playlist repeating one stretch, or ARM not keeping such a title |

## Fingerprints in place of classify's two stand-ins

Classify sent two cases to review until fingerprints were measured
(*Classify by elimination*, in the design):

1. a title 40 minutes or longer beside the feature, perhaps another cut or
   another work;
2. three or more titles whose wholes and parts the manifest doesn't record.

The fingerprints spec (retired 2026-12-29) replaced the first: such a
title is an extra only where it shares under 5% of its audio with the
feature and TheDiscDB labels it so; otherwise review (*Classify by
elimination*, in the design). Its measurement, `AudioOverlap`, is of any
two videos, so this spec's wholes and parts without structure can ask it
of a part and its whole. Structure or fingerprints decide the second
(*Title identity* 4, and the section below).
Will, 2026-12-08: *"Good investigation, keep the rules in."*

What removing them unbuilt would have done, from a pod run
(E56): five plans turn automatic, two of them misfiles. *Robin Hood*'s
155.9-minute director's cut, job 35, as `Other/ROBIN_HOOD_B1_t01.mkv`;
*Field of Dreams*' 88.8-minute title, job 60, 4:3 with 31 chapters. The
deployment's disc-ripping evidence read that title as another cut; its
audio and frames show a documentary (E67), which still can't be told from
a second film without a label. *The Shack* (52), *Dust to Glory* (59) and
*True Crime* (69) file their 9–23-minute extras, probably rightly. Jobs
35 and 60 are the first rule's regression cases: both come out for
review, never as an extra (E67).

## Le Mans' runtime

Measured 2026-12-22 in a one-off pod from the CronJob's template, the
share read-only (`captures/library-reconciliation/le-mans/`):

- **One feature, ripped three times.** The raw MKV of disc title 1 is
  7,431,779,485 bytes in jobs 3, 61, and 129, and 108.6 min in each.
  `lsdvd` gives the title 1:48:32 in 12 chapters and 28 cells; the disc
  has two other titles, of 21 s and 0.5 s.
- **No modern cards.** Job 129's transcode opens on 2 s of black, then
  the Solar Productions logo at 0:10 and the film at about 0:20. It ends
  on the original closing credits, their last card *"A Cinema Center
  Films Presentation / A National General Release"*, then 2.5 s of black
  at 1:48:27. No distributor logo, restoration card, or warning: the
  108.6 minutes are the 1971 film.
- **The sources disagree, and TMDB is lowest.** The AFI catalogue gives
  *"105-106 or 108 mins"*, IMDb 1h 46m, the New York Times' 1971 review
  106 minutes, TMDB 104. The disc agrees with the AFI's 108.
- **Not the ripper.** Of the film manifests measured against TMDB in the
  2026-12-21 corpus, 18 features are within 1% and three at +2.3%. Of the
  nine outside 3%, each but Le Mans is a case of its own: a roadshow
  length (*The Hallelujah Trail*), a film split across discs (*Around the
  World*, *The Ten Commandments*), a bonus disc (*Robin Hood* 87,
  *Victory by Design*), a feature in parts (*Into the Spider-Verse*), a
  director's cut (*Robin Hood* 88), and *Duel* at +20.7%, its theatrical
  cut against TMDB's television runtime.

So Le Mans is the runtime bar's second film released at more than one
length, after *The Hallelujah Trail* (*Confidence*, in the design). What
would decide both is a second source of a release's runtime, such as
TMDB's release data or the AFI catalogue, taken as evidence beside
TMDB's one runtime.

## Kept titles holding one another

The data behind the review rule dvd-images added, for building the
decision it defers. On the share's 28 DVD images (2026-12-20, from the
branch's cases in `captures/corpus-dvd-images-2026-12-20`), of every pair
of paired transcodes sharing sectors of one title set, the larger holds
all or 97.8% of the smaller, or under 0.1% (episodes meeting at a cell's
edge). Those holding one another:

| job | compared | held |
|---|---|---|
| 131 Willy Wonka | yes | 8 holds 9, 10, 11 (the play-all MakeMKV trimmed: above) |
| 105 Shrek the Third | yes | 28 holds 25 (563 s) |
| 123 Around the World, disc 1 | yes | 10 holds 11, which holds 12–14, 16, 17, 19–21; 7 holds 8 (711 s) |
| 124 Around the World, disc 2 | yes | 8 holds 9 (3,033 s); 12 holds 6 (2,808 s); 10 holds 11 |
| 87 Robin Hood, bonus disc | yes | 5 holds 9, 11–13, 15; 17 holds 18, 19 |
| 88 Robin Hood | yes | 1 holds 97.8% of 2: the two cuts, which fingerprints and editions decide |
| 76, 77 Pinky and the Brain D2 | no | 1, the play-all, holds 4–9 |

Every one but 131 is review on another check too (the library, runtime,
or kind), so the rule changed no other gate. Why ARM kept both sides where
it compared the titles isn't established for any but 131: its comparison
reads the image's whole titles, and a pair of nested titles each kept may
be a whole whose other parts were too short to extract, as 131's was, or
nested menus' targets. Measure each by its record before deciding them.

## Wholes and parts the manifest doesn't record

Robin Hood job 36 is
the first job filed that needs it; [episode-matching](episode-matching.md)
uses it for Tweety and the series jobs named below. A manifest whose
titles were compared (`raw.titles_compared`) already records the decision,
and the planner reads it.

- **A disc title's `reason`** (*The raw copy's record*) means it can be absent
  from `completed/` on purpose. Read it before calling a job's output
  incomplete. Downton Abbey gives both paths on one series: job 80 (D1)
  predates skipped disc titles being recorded and transcoded its 207-minute
  play-all, and job 83 (D2) skipped its 157-minute one and recorded the
  episodes' starts. Its first movie-disc case, a whole kept and its parts
  skipped, is job 87, the *Robin Hood* bonus DVD's re-rip: it transcoded disc
  title 1's documentary and the two featurettes, and skipped disc titles 2–4.
- **Where the manifest's titles weren't compared, the planner decides wholes
  and parts itself, by the deployment's rule** (Will, 2026-10-28;
  *Confidence*, which of a whole and its parts is kept). Port the decision
  from `_arm_duplicates` in the deployment's ARM patches, its thresholds and
  its final pass that unskips until every skipped disc title is played by
  those kept, with its tests as the model. The measurements are already
  here: `analysis.segments` over `bluray.playlists` and `dvd.structure`'s
  cells (*Title identity* 4), checked against job 83's recorded result. The
  cases, one per path: job 80 (Blu-ray, before disc titles were compared,
  its play-all transcoded) and job 76 (a DVD image whose record predates
  comparing; disc title 1 plays disc titles 4–9) by structure; *Robin Hood*
  job 36 and Tweety by fingerprint, since only MKVs survive. Job 36 has to
  keep `E1`'s transcode and drop those of `E2`–`E4`, which is what job 87
  recorded for the same disc. Placing a part by fingerprint within the 1 s a
  chapter join allows is unmeasured; measure it on job 36 first.
- **What is built instead, for now** (Will, 2026-12-11: *"keep
  it simple with the overlap plan for now"*). Classify passes a raw copy
  that keeps the disc's structure, whose titles weren't compared, where no
  two transcoded titles play any of the same clip (`analysis.segments`):
  then none can be a whole and its part, and there is nothing to decide.
  Where two overlap, the plan goes to review. That is the case the port
  replaces: it decides which side to keep, where the overlap check can only
  say there is a choice. Weighed on 2026-12-11. The port is about 1,100
  lines in the deployment's `arm-duplicate-titles.py`:
  - about 300 are the decision;
  - the rest compare frames (SSIM, stills) by reading clips through
    ffmpeg, which is measurement and belongs in the gatherer;
  - its TheDiscDB-label paths and its unskip pass come with it.

  A port is also a second copy of the deployment's rule, which can drift
  from it; its tests are the guard. The overlap check stays as the port's
  case of no wholes found.
- **A DVD whole's `start` is in playback seconds** (Will, 2026-10-28: the
  deployment scales, not the reader). lsdvd's unscaled lengths would place
  parts 0.1% early on NTSC. Job 87, the first record with a DVD whole, ran
  with the deployment's scaling: its starts equal its whole's MKV chapters to
  the millisecond and sit within 0.07 s of its transcode's.
- **The recorded raw copy against the one found by fingerprint.** Every job
  in the fixtures table predates the raw copy's record, so the table
  exercises only fingerprint pairing. Job 76, *Pinky and the Brain* D2, is
  the first DVD whose raw copy is recorded, and job 75 ripped the same disc
  the day before without one, so the two give both paths on one disc. Job
  76's title map was recorded after the job, and matches job 77's, a re-rip
  of the same disc that recorded its own.
- **Featurette variants that share their clips**, job 79's: without a map
  they go to review, or are decided by the prediction from their playlists.
  Job 79 has its map, so it hasn't been met yet.

## Bindings worth restating, because each was a wrong turn once

- The Rescuers' two playlists of near-identical length are **two different
  films**, not two encodes of one (*Correction: the Rescuers "duplicate"*). File
  size compares encodes only when the content is identical.
- A re-authored ISO never matches a pressed disc's pydvdid CRC. For images,
  identity is structural (*Situation 9*).

## Done when

Each row is done when its jobs are filed as the row expects, verified in
Plex and by listing the folders. Or its plan goes to review on one named
check, and this spec records what would decide it. The spec is retired
once every row is one or the other and the rows still waiting have each
been moved to a spec of their own, or to *Future work* in the design.
