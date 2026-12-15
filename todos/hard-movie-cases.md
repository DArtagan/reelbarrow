# hard-movie-cases: bonus discs, cuts, two films, failed jobs, folds

## Opening prompt

> File the fixtures table's hard movie rows through reelbarrow: Robin Hood
> (situations 2 and 5), The Rescuers (situation 6), Field of Dreams (failed jobs) and
> Shrek the Third (situation 9). Read `todos/hard-movie-cases.md`, then each
> situation's evidence in *The situations* and its rows in *Confidence*, in `docs/design.md`.
> Around the World in 80 Days (situation 4) is planned as two discs of one
> film.

## What each needs

| job | outcome expected by the table | depends on |
|---|---|---|
| Robin Hood, job 35 | two cuts, verified as one film by fingerprint; **edition names need a source** (the case photo, or release data naming those exact runtimes) | [editions](editions.md), [review-ui](review-ui.md) |
| Robin Hood, job 36 | a bonus disc; its documentary and two featurettes go to Robin Hood's extras (*Extras* in the design), and the documentary's three parts are leftovers (*Confidence*, which of a whole and its parts is kept) | review-ui, since nothing but the case can confirm it's a bonus disc |
| The Rescuers, job 27 | split into two films; raw and extras stay with *The Rescuers (1977)*; `title_71` becomes *The Rescuers Down Under (1990)*, with a pointer `.txt` | identity of the second film by transcript plus runtime, or review |
| Field of Dreams, jobs 30–31 | review: no successful job vouches for the file; keep one of two identical raws | review-ui |
| Around the World in 80 Days, jobs 39 and 123 (disc 1), 48 (disc 2) | one film split across two discs (situation 4): disc 1's feature 112.7 min, disc 2's 69.1, together 181.8 against TMDB's 182 (E62). Both discs are ripped; a film whose later disc isn't is a **hold**, which needs and the hold bring | the discs as one unit, related by the film; *A film split across discs*, in *Target layout*, unverified until here |
| Spider-Man: Into the Spider-Verse, job 113 | the feature is a whole and its parts: ARM kept the body (`00001.mpls`, 105.4 min) and its two end-credits variants, and recorded the whole (`00249.mpls`, 116.8 min, TheDiscDB's `MainMovie`) as played by them. Its runtime check, against the parts, fails at −9.9% | the runtime check taken from the whole the manifest records, where TheDiscDB labels it `MainMovie`, or another rule for a feature split into parts; and which parts file |
| Downton Abbey: A New Era, job 78 | its disclaimer card, `00010.mpls` (one clip of one card played as about forty stretches, 330.3 s), came out of HandBrake 5.5 s long, so it isn't paired, and the plan goes to review (E61). Its film and the rest pair | a transcode much shorter than its playlist predicts: a rule for what HandBrake makes of a playlist repeating one stretch, or ARM not keeping such a title |
| Shrek the Third, job 28 | fold: ARM's transcode replaces the `.m4v`; the ISO becomes the raw; ARM's MKVs and the old files are leftovers | the fold rules; scanning a renamed folder's old path as well, which keeps Plex's watched state (E48) |

## Related copies and choose, built here

Deferred to their first case: on 2026-12-11 no manifest's disc was in the
library (every manifest's content hash against the library's 101 discs,
E50 and E54), so the rule would have changed no plan, and it would have
had to guess what makes two raw copies equal. The Rescuers' other backups
(jobs 7, 8, and 23, beside job 27) and Field of Dreams' raws are among the
first.

The design is settled (*Related copies*, in the design's *Introduced when a
situation needs it*): a plan reads one manifest and the library, never
another job's folders. A copy whose equal is filed, or that is worse than
what is filed, is a leftover. One whose equal is in another job not yet
filed plans as it does today, and a later run of `reelbarrow file`, which
plans every manifest afresh, reaches it once the other is filed. Nothing
here replans a stored plan: that is plan-inbox's.
Still to decide, with an example agreed before building it:

- **What makes two raw copies equal.** Analysis takes no raw copy's video
  MD5, as it reads every byte of the disc; the filing record keeps the
  transcodes' MD5s. Le Mans' two raw MKVs (jobs 3 and 61) have equal MD5s,
  measured by hand on 2026-12-11. Two complete backups of one disc by
  content hash being interchangeable is a rule the design doesn't have.
- **The library looked up by disc identity**, from each filed `disc.json`.
- **A failed job's empty folder that a `running` manifest also names** is
  left, not deleted, since it reads another manifest. The gap it closes:
  a new job given the folder a failed job named, as jobs 2 and 3 were both
  given `completed/movies/Le Mans (1971)`, between ARM choosing it and
  writing into it. A deletion landing there fails that job and loses
  nothing, so the rule waits for related copies.
- **Le Mans, job 3**: it succeeded, but all that is left is
  `raw/Le Mans_177654944116/B1_t00.mkv`, 7,431,779,485 bytes, the size of
  job 61's raw copy of the same disc (CRC64 `d9a43894ee1dbac3`), and its
  video MD5 equals job 61's (`a0af7ae5…`, measured in the pod on
  2026-12-11). It is a leftover once job 61 is filed, which waits on TMDB
  having no film for job 61's IMDb id.
- **Choose ranks a backup's checks**: `hashes` `passed` above `not_run`
  (*Confidence*, best copy, rule 3), so a later checked re-rip can be
  preferred to a backup recorded afterwards, once replacing a library copy
  is built.

The first pairing by fingerprint, here, also brings needs and `Measure`
(*The planner's structure*): a fingerprint is too costly to take for
every title, so a stage asks for it.

## Fingerprints in place of classify's two stand-ins

Until fingerprints are measured, classify sends two cases to
review (*Classify by elimination*, in the design):

1. a title 40 minutes or longer beside the feature, perhaps another cut or
   another work;
2. three or more titles whose wholes and parts the manifest doesn't record.

Fingerprint coverage (*Title identity* 2) decides the first. Structure or
fingerprints decide the second (*Title identity* 4, and the section below).
Will, 2026-12-08: *"Good investigation, keep the rules in."*

What removing them unbuilt would have done, from a pod run
(E56): five plans turn automatic, two of them misfiles. *Robin Hood*'s
155.9-minute director's cut, job 35, as `Other/ROBIN_HOOD_B1_t01.mkv`;
*Field of Dreams*' 88.8-minute title, job 60, 4:3 with 31 chapters, which
the deployment's disc-ripping evidence reads as another cut. *The Shack*
(52), *Dust to Glory* (59) and *True Crime* (69) file their 9–23-minute
extras, probably rightly. So replace each rule with its fingerprint check
when this spec builds it, and hold jobs 35 and 60 as its regression cases:
both must come out as an edition or for review, never as an extra.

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

Each job's outcome on the share matches its row, verified in Plex and by
listing the folders. Every review in this step went through the review page,
not a database edit.
