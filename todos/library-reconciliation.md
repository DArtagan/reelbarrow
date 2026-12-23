# library-reconciliation: a manifest's copies weighed against the library's, tier by tier

## Opening prompt

> Teach reelbarrow's planner to weigh a manifest's copies against what the
> library already holds of the same film and disc: keep the better, delete
> the lesser, and fold a new rip into an existing entry. The work is in
> tiers, each a rule or operation set of its own, simplest first. Read
> `todos/library-reconciliation.md`, then *Any order*, *Situation 9*,
> *Confidence* (best copy, filing into an existing folder, which transcode
> is the film, which raw survives), and *The planner's structure* (choose,
> related copies, the library as a question) in `docs/design.md`. Work the
> next tier not done; agree its example with Will before building it. Dry
> run stays on in any pod, and the share is read-only there.

## Why

Will, 2026-12-14: *"We need to handle soon the reconciling of films
already in the library, against copies that haven't been filed yet (and
deleting the lesser)."*

reelbarrow files automatically since 2026-12-16, so the library fills, and
every re-rip of a filed disc meets it. In the 2026-12-21 corpus 17 plans
review on `library`, 11 of them on `library` alone or beside
`wholes and parts` (*The tiers*, below). Today a film in the library fails
`library` and goes to review whatever the two copies are.

Will, 2026-12-22, on how to work it: *"Let's break this into a series of
tiers/class-of-cases/groups/phases, with each tier tackling a new
rule/operation set - and later being relatively more complex than the
earlier ones."* (his spelling corrected) Each tier is its own pull request (or a few), and the spec
is retired once every tier is done or moved to a spec of its own.

## Decisions (Will, 2026-12-22)

- **The library is measured, never read for its records.** *"I'd really,
  really prefer not to need reading `disc.json`"*, and *"Let's do it
  without disc.json."* The library's entry for the film is listed and its
  files measured as a manifest's are (*The library as evidence*, below).
  `disc.json` and the cases kept in film folders stay write-only: for
  people and other tools, never the planner's evidence.
- **No comparing against other manifests.** *"I'd really like to find a
  way that doesn't involve comparing against other manifests."* A plan
  weighs its manifest against the library alone, as the design already
  says (Will, 2026-12-11).
- **No knowledge of the deployment's presets.** *"Keeping a list of presets
  heavily chains `reelbarrow` to the choices of the deployment repo and
  makes it near-impossible for anyone else to use."* Every rule reads only
  the two files and their sources.
- **What makes a transcode better**: *"Whether ARM made the transcode
  isn't interesting to me. But a newer version of Handbrake beating an
  older one (on a video with otherwise similar properties) is desirable.
  Being made from the same or better source: also desirable."* And
  *"Different source resolution: take the higher resolution."* He asked
  for *"a handful of other rules in the checklist before we get to the one
  that says "newer encode wins" - though I agree that should ultimately be
  the last comparison"*, and agreed the list below less one rule (a
  transcode shorter than its source losing): *"Skip rule #3. The rest are
  great."*
- **Blu-ray backups are trusted by their hashes**, and DVDs need another
  way to the same confidence. *"A new blu-ray rip replacing an old one
  feels safe to me - because blu-rays have hash checks. Is there a way we
  can make the same determination for dvds?"* Answered by *DVDs checked by
  agreement*, below (Will: *"Sounds good."*).
- **Incomplete copies are cleaned up wherever they are**: *"identifying
  and cleaning up these incomplete copies would be great (regardless of
  whether that's in the library or in import)"*.
- **Job 34's filing is read from its case**, by teaching the case reader
  schema 1 (*"okay, let's teach the reader to read schema #1."*).

## What was measured (2026-12-21 and 22)

In a one-off pod from the CronJob's template, the share read-only, against
the 2026-12-21 corpus (`captures/corpus-2026-12-21/`, 150 manifests) and
a listing of every film folder the corpus relates to. Working files are in
`captures/library-reconciliation/`.

- **Every filed `disc.json` matches a manifest's disc** by CRC64 or content
  hash (15 of 15). That was how the tiers below were found; the rules use
  measurement instead.
- **A DVD's `hashes: passed` checks nothing.** MakeMKV loads a Blu-ray's
  content hash table (`MSG:5085`, *"Loaded content hash table, will verify
  integrity of M2TS files"*) and reports each file failing it. No DVD
  image's log of the 25 read has that message: a DVD has no table, so
  `passed` means only that nothing was reported. *Confidence*'s best copy
  rule 3 (`passed` over `not_run`) is evidence for a Blu-ray alone.
- **Two rips of one DVD give the same title streams.** The video and audio
  packets' MD5 (`ffmpeg -map 0:v -map 0:a -c copy -f md5`) of a title's
  MKV is equal across rips months apart: Pale Rider's filed `A1_t00.mkv`
  (job 55, October) and job 128's `titles/A1_t00.mkv` (December),
  `7bfb5e03…`; Shrek's `Q1_t02.mkv` from jobs 28 and 105, `6f3b3c6d…`.
- **Re-rips of one disc differ in their audio, not their picture.** Each
  of the seven DVD pairs and *The Polar Express* matches its filed feature
  in resolution, codec, bit depth, subtitle tracks, HandBrake (1.11.2), and
  length to the millisecond (`stream-pairs.txt`). The filed (October to
  early December) encodes make a stereo downmix the default audio ahead of
  the 5.1; the re-rips make the 5.1 the default; *Fievel*'s older encode
  also folds its Spanish and French tracks to stereo, which the new keeps
  as 5.1. The video MD5 of each pair differs, but *Monte Carlo*'s.
- **Monte Carlo's apparent duplicate is a reused folder.** Job 133 was
  given job 34's completed folder name after filing had deleted it, so job
  34's manifest reads job 133's files. Job 34's filing is recorded only in
  the library (`reelbarrow-aiunsasalzap.json`, case schema 1, reelbarrow
  0.10.0), from before the case folder kept filings; the 14 other filed
  units' cases are in both. Today's reader takes schemas 2 and 3 only.
- **The 2024 entries' images aren't the new rips'.** Shrek's library ISO
  hashes `6B00703B…` against job 105's `90F7DA4B…`; Avatar's `B186B18C…`
  against job 141's `F9FCA942…`. Each pair's `lsdvd` agrees in every title
  but the dummy titles' lengths (Shrek) and the `DVDDiscID` (both). The
  library's images were never checked.
- **Le Mans isn't this spec's**: its runtime is TMDB's, and is in
  [hard-movie-cases](hard-movie-cases.md) (*Le Mans' runtime*).

## The tiers

Each tier adds one rule or operation set to those before it. Jobs are the
2026-12-21 corpus's; "filed by" is the job whose filing made the library
entry.

| tier | what is new | jobs on the share |
|---|---|---|
| T1 | a copy identical to the library's: the library's stays, the job's is deleted | 153 (filed by 145), a re-rip made for it; job 34's case read |
| T2 | a re-rip that loses outright: deletions in `import/` only | 52 (filed by 127), 59 (143), 69 (135) |
| T3 | a whole set that wins: the library's transcodes and raw copy replaced | 134 (filed by 25) |
| T4 | an image over filed MKVs | 126 (29), 128 (55), 130 (62), 136 (68), 140 (47), 144 (56) |
| T5 | incomplete copies, in `import/` or the library | 122 once 125 files; 7, 8, 23; 31, 119 |
| T6 | a job with no disc identity | 58 (filed by 145) |
| T7 | a library entry from before reelbarrow | 141, then 105 (with 28 and 44) |

Fifteen pairs of one disc ripped twice, neither filed, wait on other
checks (most on `runtime`); each joins T2 or T4 once one of its pair
files: Duel 65/139, Mad Max 67/137, MADMAX2 66/138, The Train 57/142,
Willy Wonka 64/131, The Ten Commandments 70/149 and 71/150, The
Hallelujah Trail 18/132, Le Mans 3/61/129, Robin Hood 35/88 and 36/87,
Around the World 39/123 and 48/124, Field of Dreams 60/120, Victory by
Design 147/148. Two kinds have no case today: an extra each side holds
that the other lacks, and two ARM images of one disc (only *Pinky and the
Brain* D2, 76/77/90, a series).

### T1: identical copies

Built. A job whose every copy is in the library at the place it would be
filed at, the same file, deletes its copies and files nothing
(`stages.choose`). The copy filed stays (*Confidence*, best copy rule 1).
Agreed with Will, 2026-12-23, on job 153's example (*"For all three of your
questions: yes, your approach looks right."*):

- **Same by every stream, not the video alone.** A transcode equals the
  library's where every stream's packets do (`StreamsMd5`): a preset
  changing only the audio would leave the video's MD5 as it was. Filing's
  edit writes tags and flags, never packets.
- **An image by its bytes** (`FileSha256`), several gigabytes read once a
  file.
- **The library is listed and measured** (`LibraryListing`), never read
  for what a file in it says.

*Von Ryan's Express* job 153, ripped again for this on 2026-12-23 by
Will's brother, is the case (E69): every transcode and the image equal the
library's. Its fixture is `dvd-image-film-rerip-identical`, beside job
145's as `dvd-image-film-filed-first`, and `test_any_order.py` files the
two in every order to the same library.

- **Job 34** plans nothing left, filed, once its case is readable: every
  file in its folder was written after its filing finished (#71's rule).
  The case reader learns schema 1 (`case._from_schema_1`, as
  `_from_schema_2`), held by a test on job 34's case; then the case is
  copied into `/data/cases/arm-34-178993082181/` with the CronJob
  suspended, after the release that reads it. Copied before, the run
  can't read the folder and fails (`Unreadable`).

### T2: a re-rip that loses outright

Every copy of the job's has a place the library already fills better, so
the plan deletes the job's files and changes nothing in the library.
Jobs 52, 59, and 69: old-preset transcodes and raw MKVs, against a filed
image of the same disc that ARM transcoded since. Each new copy has a
library copy of the same length within 0.001 s; the library also holds
7, 8, and 2 extras the job lacks.

New:

- **The library as evidence** (below), and **choose**, its first rules:
  *Transcodes compared* and *Raw copies compared*.
- **`wholes and parts` judges what is filed.** A plan that files none of
  its copies has no whole or part to keep, so the check passes there; 52,
  59, and 69 fail it today only because their titles weren't compared.
- **`library` becomes choose's.** A target already there is no longer a
  failure by itself: it is a place the library fills, weighed by choose.
  A folder holding the film under another name still fails (situation 9's
  rename is T7's).

### T3: a whole set that wins

Job 134, *The Polar Express*: a Blu-ray backup of the filed disc (content
hash `99A2FE4C…`), its `hashes` passed where the filed copy's (job 25) are
`not_run`; its four titles the filed four re-encoded, plus six extras.

New:

- **Deleting in the library.** A library file that loses is deleted, its
  size and time checked against the plan's basis before (`Writer` and the
  executor; held by a test). A filed BDMV tree is replaced by the new one.
- **Sets compared copy by copy.** The new set replaces the filed one only
  where every filed copy has a place the new set fills as well or better.
  The plan goes to review where:
  - a filed copy has no counterpart (an extra, a raw title, an audio or
    subtitle track the new side lacks);
  - the two disagree on the feature (its disc title, length, or cut);
  - the sources differ (disc identity, or resolution: the higher wins only
    by *Transcodes compared*);
  - the filed side holds a file choose can't place: not a transcode, a raw
    copy, or a sidecar reelbarrow writes.
- **DVDs checked by agreement** (*Raw copies compared*).

### T4: an image over filed MKVs

Jobs 126, 128, 130, 136, 140, and 144: a DVD image, both checks passed,
against the filed raw MKVs of the same disc (its CRC64), with every filed
transcode re-encoded and 1 to 6 extras more. Once T2 and T3 decide the
transcodes, T4 is the raw copy: the image wins where it holds each filed
MKV as a run of one title's cells (the check `titles/` already gets in
dvd-images). New:

- the disc's folder changes form, `raw/<LABEL> {dvd-<crc>}/` to
  `{thediscdb-<hash>}/`, with `disc.json` written afresh;
- an extra filed under its MakeMKV name is renamed to its disc title's
  (`THE_GREAT_RACE_B2_t01.mkv` → `…_disc_title_4.mkv`);
- extras the library lacks are added.

### T5: incomplete copies

A raw copy that is incomplete (a failed job's, `sizes` not passed, or a
Blu-ray's `hashes` failed) loses to a complete copy of the same disc, in
`import/` or in the library (*Confidence*, best copy rule 2). The first
live case is *Everything Everywhere* 122 (224 files of a backup, neither
check run) once job 125 files; then The Rescuers 7, 8, and 23 against 27,
and Field of Dreams 31 and 119 against 60 and 120. Series' (Cowboy Bebop
112, 115; Downton Abbey 101, 102) follow series-by-thediscdb.

### T6: no disc identity

Job 58, *Von Ryan's Express*: no CRC64 and no content hash, related to
job 145's filed image by TMDB id alone. Structure can't tell two pressings
apart, so it reviews until a heuristic is found (Will: *"We'll do a deep
dive on trying to identify some heuristics when we get there."*).

### T7: an entry from before reelbarrow

*Avatar* (141), then *Shrek the Third* (105, with 28 and 44): a 2013
`.m4v` (HandBrake 0.9.9, H.264) and an unchecked image in a folder with no
`{tmdb-N}`. New: fingerprint coverage for the `.m4v`, which has no raw
copy to pair by; the image identified by structure (*Situation 9*); the
folder renamed with Plex scanning both paths (E48); the trailer to
`Trailers/`; the 2024 sidecars. Shrek also waits on its title 28 holding
25, which is [hard-movie-cases](hard-movie-cases.md)'s.

## The library as evidence

The planner's one question of the library grows from which folders hold
the film to what they hold. The library's answerer lists the film's
folder (each path, size, and time), as intake lists a job's, and the
planner asks the same measurements of it as of a job's files (`VideoProbe`,
`VideoMd5`, `SubtitleTracks`, the new `AudioTracks`, `DiscStructure`), each
answered from earlier cases where its file is unchanged. A library file is
placed by measurement alone:

- a transcode, by its length and chapters against the job's transcode of
  the same disc title, within 0.25 s, as join pairs a transcode with its
  raw title; equal by video MD5;
- a raw image or backup, by its content hash (`DiscStructure`);
- a filed raw MKV, as held by the job's image title (T4), or by its length
  and chapters against the job's MKV;
- a 2024 file with no raw copy beside it, by fingerprint coverage (T7).

The case records the listing and the measurements, as it records the
job's. The executor lists the folder again before filing, so a library
changed since planning stops the plan. A case grows by the entry's
listing and its videos' measurements: about 5 to 10 KB for a DVD entry
(today's DVD cases are 35 to 70 KB), and about 35 KB for a Blu-ray
backup's listing (Polar Express's case, 135 KB today).

`AudioTracks` (each audio track's language, channels, codec, and default
flag, by ffprobe) is a new kind, asked of every video. An old case
replayed under it is `unanswerable` until measured again, as
`AudioOverlap` was.

## Transcodes compared

Two transcodes of one place (one disc title of one disc, one cut), in
order. Each rule decides only where one side is better on it and the
other is better on nothing before it; otherwise the next rule. Neither
size nor bitrate is ever compared.

1. **Equal video MD5**: equal, and the copy filed stays.
2. **Source**: the one from the higher-resolution source wins, read from
   the raw copy each was made from (a Blu-ray over a DVD), not from the
   transcode's frame size, which cropping changes.
3. **Container**: Matroska wins over a container that can't carry the
   identity and subtitle flags reelbarrow writes (the 2024 `.m4v`).
4. **Tracks kept**: each of the source's audio and subtitle tracks, kept,
   at its channels. A downmix of a track the source has once doesn't count
   as a track. Keeping more, or more channels of one, wins; each keeping
   something the other lacks goes to review.
5. **Default track**: the one whose default audio is the source's default
   track at its full channels wins.
6. **Video**: more bits a sample wins, at the same resolution and frame
   rate.
7. **Encoder**: the newer HandBrake wins (`Writing application`).
8. **Encoded**: the newer encode wins (the MKV's `Date`). Last, as Will
   asked.

Two the rules can't order go to review. On today's pairs, rules 4 and 5
decide all seven DVD features and *The Polar Express*; the sources'
tracks are measured for Pale Rider only so far.

## Raw copies compared

1. **Incomplete loses** (T5): a failed job's, `sizes` not passed, or a
   Blu-ray's `hashes` failed.
2. **A Blu-ray's `hashes` `passed` beats `not_run`** (*Confidence*, best
   copy rule 3). Not a DVD's, whose `hashes` checks nothing.
3. **DVDs checked by agreement**: two images of one content hash whose
   kept titles' streams have equal packet MD5s are equal, and the filed
   one stays. Unequal streams go to review: one of them misread.
4. **An image over MKVs** where it holds each (T4).
5. **Two raws of different discs** are both kept, each in its own
   `raw/<disc>/` (*Confidence*, which raw survives).

## Still to decide, each with its tier's example

- T3: whether a filed copy with no counterpart reviews the plan or stays
  beside the new set (above it reviews; no case today).
- T5: a failed job's empty folder another `running` manifest names (jobs
  2 and 3 were both given `completed/movies/Le Mans (1971)`).
- T7: the 2024 sidecars: replaced by a fresh set (*Situation 9*), or kept
  where reelbarrow writes none of that kind. And which image stays for
  Shrek: job 105's (both checks run) over the library's (never checked),
  against the design's *the ISO is kept*, written before job 105.

## Examples, to agree before building each tier

Each tier's example is the plan of one of its jobs in `plan.txt`'s form
and the film folder after it, listed. T2's, *The Shack* job 52, drafted
for agreement:

```
arm 52-179178484550: automatic
  ...
  ok   choose     every copy has a better one filed: the library holds the disc's image and its transcodes
  movies/The Shack (2017) {tmdb-345938}/The Shack (2017).mkv
    ok   choose   kept over The-Shack (2017).mkv: same length (0.000 s), the same four tracks kept, its default audio the source's English 5.1 where the job's is a stereo downmix (rule 5)
  ...
  delete       import/automatic-ripping-machine/completed/movies/The-Shack (2017)/The-Shack (2017).mkv
               lost to movies/The Shack (2017) {tmdb-345938}/The Shack (2017).mkv: rule 5
  delete       import/automatic-ripping-machine/raw/The-Shack/E1_t00.mkv
               held by the filed image, as disc title 1's cells 2 to 18
  ...
  delete       import/automatic-ripping-machine/completed/movies/The-Shack (2017)
               the job's completed folder, emptied
```

The library is unchanged; the case is kept in the case folder, as a
failed job's is, since the plan writes into no film folder.

## Done when

Each tier is done when its jobs plan as its example on the share, and
what they filed or deleted is listed there and in Plex:

- T1: job 34 plans nothing left, filed, in the deployment's run (done,
  2026-12-22, 0.13.0's ad hoc run); job 153's files are gone from
  `import/`, and *Von Ryan's Express*'s folder is as it was, listed before
  and after.
- T2: jobs 52, 59, and 69's files are gone from `import/`, and their
  library entries are unchanged, listed before and after.
- T3: *The Polar Express* holds job 134's set and backup, the old gone; in
  Plex it keeps its watched state and plays the new transcode.
- T4: each of the six holds its image and the new transcodes, its old MKVs
  gone, its extras renamed and added; each plays in Plex.
- T5: each incomplete copy whose complete twin is kept is gone.
- T6: job 58 files or reviews on one named check, and this spec says what
  would decide it.
- T7: *Avatar* and *Shrek the Third* are folds as *Situation 9* has them;
  each keeps its watched state and rating in Plex.

And throughout: `tests/test_any_order.py` holds fixtures whose disc is
filed by another, every order ending in the same library; and no plan
deleted a copy that wasn't equal to or worse than one kept, checked
against the case of every deletion this spec's runs made.
