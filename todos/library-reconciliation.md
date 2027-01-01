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
  can make the same determination for dvds?"* Answered by comparing
  the two images' bytes (*Raw copies compared*, below).
- **Incomplete copies are cleaned up wherever they are**: *"identifying
  and cleaning up these incomplete copies would be great (regardless of
  whether that's in the library or in import)"*.
- **Job 34's filing is read from its case**, by teaching the case reader
  schema 1 (*"okay, let's teach the reader to read schema #1."*).

And on reviewing what was left (Will, 2027-01-01):

- **T6 and T7 are built now**, without waiting for 0.15.0 to be released.
- **The new rip's image is kept**: *"Sounds like we need to build a rule around
  keeping the new rip, at least in these circumstances. Or maybe we always keep
  the new rip."* This replaces the design's *the ISO is kept*, written before
  job 105.
- **Nothing in the library is moved about for its own sake.** On whether the old
  sidecars are replaced and the trailers moved: *"Are we moving around existing
  files in the library? If so, that's probably something for the
  library-conformance project."* So a job files into the folder that is there,
  and its rename to `{tmdb-N}` is [library-conformance](library-conformance.md)'s,
  with the trailers and the old sidecars.
- **A second disc of a film is a spec of its own**,
  [second-disc](second-disc.md).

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
| T4 | an image over filed MKVs | 126 (29), 128 (55), 130 (62), 136 (68), 140 (47), 144 (56); 133 (34) and 162, found as it was built |
| T5 | a failed job's raw copy, of a disc the library holds whole | 122 (filed by 125); 7, 8, 23; 30, 31 |
| T6 | a job with no disc identity; a copy deleted isn't held back by a question about filing it | 58 (filed by 145); 72 (filed by 151) |
| T7 | a library entry from before reelbarrow; one title transcoded twice | 141, 164, then 105 (with 28 and 44) |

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

- **Same by every stream, not the video alone.** A transcode is the
  library's where every stream's packets are (`VideoPackets`): a preset
  changing only the audio would leave the video's hash as it was.
  Filing's edit writes tags and flags, never packets.
- **An image by its bytes** (`FileHash`), several gigabytes read once a
  file.
- **The library is listed and measured** (`LibraryEntries`), never read
  for what a file in it says.

*Von Ryan's Express* job 153, ripped again for this on 2026-12-23 by
Will's brother, is the case (E73): every transcode and the image are the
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

Built. A job that ripped its DVD to MKVs alone, whose every copy the library
already has better, deletes its files and changes nothing in the library
(`stages.choose`). Jobs 52, 59, and 69: old-preset transcodes and
raw MKVs, against a filed image of the same disc that ARM transcoded since.
The library also holds 7, 8, and 2 extras the jobs lack. The rules are in the
design's *Confidence* (*Which transcode is better*, *A rip deleted for a
better one*), and the measurements are E74.

Agreed with Will, 2026-12-30, on job 52's example (*"That seems fine."*), with:

- **The disc's CRC64 is required** before a raw MKV is deleted for an image:
  *"Yes, matching CRC64 should be required."* It is recomputed from the image,
  so no record in the library is read for it.
- **Audio tracks are among a video's properties**, so every video has them.
  Will first preferred them measured *"when necessary"*, then, 2026-12-30, on
  a video having three overlapping measurements and an image two: *"Let us
  combine those overlaps now - I accept new measurements being taken."*
- **Frames of another size or rate don't send a pair to review**: *"Remove
  the review rule for copies differing on frame size or frame rate."* Rule 6
  passes such a pair on, and the encoder and date decide.
- **The draft's rule was wrong for *The Shack***. Rule 4 decides its feature,
  not rule 5: job 52's copy folds the Spanish 5.1 to stereo. Rule 8 alone
  decides 7 of the 8 extras.

Its fixture is `dvd-film-rerip-bettered`, job 52's, beside job 127's
`dvd-image-film-cells-trimmed`, and `test_any_order.py` files the two in every
order to the same library. A plan that files nothing passes `wholes and parts`,
as it has none to keep, and `library`, as the library has everything. A film
held in a folder of another name still goes to review (T7).

### T3: a whole set that wins

Built. Job 134, *The Polar Express*: a Blu-ray backup of the filed disc (content
hash `99A2FE4C…`), its `hashes` passed where the filed copy's (job 25) are
`not_run`; its four titles the filed four re-encoded, plus six extras. The rules
are in the design's *Confidence* (*A set replaced for a better one*), and the
measurements are E75.

Agreed with Will, 2026-12-31, on job 134's example (*"Sounds good, build it this
way."*), with:

- **Raw copies are compared by their bytes**, and the filed one stays where they
  are the same. The draft had the filed backup replaced by the new one whichever
  they were. Job 134's and the filed one are the same, 183 of 183 files, so the
  library's stays and the job's is deleted. Whether the filed one passed its own
  check needn't be known.
- **The disc's hash table can't check a filed backup.** Will asked whether
  comparing bytes was *"effectively implementing the hash checking ourselves"*,
  and for that to be looked into. The table is of the encrypted clips.
- **DVD images too, by bytes and not by their titles' streams**: *"We don't want
  to do re-extraction of library MKVs, so I guess we'll need to do byte
  comparison instead?"* Two that differ go to review.
- **An extra the new rip lacks**: *"send it to review."*
- **The sidecars are fetched again**: *"If a new rip is replacing an existing
  filing in the library, regenerate/refetch these sidecar files too. Maybe
  they've changed in the intervening time."* Any transcode replaced or added
  counts, and artwork no provider has any more stays.

Its fixture is `bluray-film-rerip-better`, beside job 25's as
`bluray-film-backup-recorded-afterwards`, and `test_any_order.py` files the two
in every order to the same library. Planned after job 134 has filed, job 25
deletes itself. No live job has a DVD image that wins over a filed one, or a
Blu-ray backup whose bytes differ from the filed one's: tests alone hold those.

### T4: an image over filed MKVs

Built. Jobs 126, 128, 130, 136, 140, and 144: a DVD image, both checks passed,
against the filed raw MKVs of the same disc, with every filed transcode the
lesser and 1 to 6 extras more. The rules are in the design's *Confidence* (*A set
replaced for a better one*), and the measurements are E76.

Agreed with Will, 2026-12-31, on job 126's example, with:

- **Every stream's packets the same** is what says the image holds a filed MKV:
  *"Let's do matching packets."* The draft had a run of the image's cells, by
  length and chapters, and the disc's CRC64. The filed copy's CRC64 is only in its
  folder's name and `disc.json`, and the packets compare what each holds.
- **The MKVs go last**, after the image and its `disc.json` are in place, and an
  extra filed under its MakeMKV name gives way to its disc title's
  (`THE_GREAT_RACE_B2_t01.mkv` to `…_disc_title_4.mkv`).
- **Two more jobs plan so**: 133, *Monte Carlo or Bust!*, over job 34's filing,
  and 162, *Meat Loaf: Three Bats Live*, ripped after the corpus.
- **T2 keeps its CRC64.** It weighs a job's MKVs against an image already filed,
  whose extracted MKVs were deleted as it filed, so there is nothing to compare
  packets with.

Its fixture is `dvd-image-film-rerip-over-mkvs`, beside job 29's as
`dvd-film-extra-raw-unrecorded`. Job 126 was given the folder names job 29's
filing freed, so it always comes second, and `test_any_order.py` lays it out so.

### T5: incomplete copies

Built. Job 122, *Everything Everywhere All at Once*: a backup stopped before the
feature's clip, 224 of the 226 files job 125 filed. A failed job's raw copy is
deleted where the library holds its disc whole. The rules are in the design's
*Confidence* (*A failed job deleted*), and the measurements are E77.

Agreed with Will, 2026-12-31, on job 122's example (*"That example looks
right."*), with:

- **A failed job's whole raw copy goes too.** *The Rescuers* 7, 8, and 23 aren't
  incomplete, as the draft had them: they are job 27's, byte for byte. *"Yes, if
  the library has a raw copy and the incoming rip's job is failed - then the
  incoming job should be deleted."* Where the library lacks the disc,
  it stays: *"that gives opportunity to re-run the transcode process and correct
  the situation."*
- **A whole backup whose `hashes` passed is compared by its bytes**, and goes to
  review where the library's differs, since it may be the only good one. Will, on
  whether to add it: *"I think we should."* No film is a case; *Downton Abbey*
  82, 99, and 100 are, once series are planned.
- **An incomplete copy in the library goes to review**: *"Agreed, we'll send this
  to review until a real case has been produced and we can build for it then."*
  None is there.
- **A failed job's folder a later job has taken isn't deleted.** *"I like the
  idea of conducting this clean-up - generally speaking, failed jobs folders
  should be deleted. Are there any risks?"* The risk is a rip still running, in
  a folder whose name the clean-up freed.

Its fixture is `bluray-failed-rip-incomplete`, beside job 125's as
`bluray-film-long-extra-labelled`, and `test_any_order.py` files the two in every
order to the same library. Waiting on others:

- *The Rescuers* 7 and 8 on job 27's filing
  ([hard-movie-cases](hard-movie-cases.md)). Job 23 also has no IMDb id, so its
  film isn't known to look for.
- *Field of Dreams* 30 and 31 on job 60's or 120's. Job 119 left nothing.
- Series' (Cowboy Bebop 112, 115; Downton Abbey 101, 102) on
  series-by-thediscdb.

**`MAKEMKV/discattd.dat` differs between rips of one disc** (E77), and T3's
comparison of two backups reads it. Two successful rips alike but for it are
taken for different: the job's replaces the filed one where its `hashes` passed,
and goes to review where they didn't run. Neither loses anything, so it is left
until a disc is ripped so.

**The library's raw copy has a type of its own** (`choose.filed_raw.FiledRaw`),
built in a pull request before the rule, every plan the same before and after.
One kind for each form filed: a Blu-ray backup, a DVD's image, and a DVD's MKVs.
Each says which files in its folder are its own, how the job's raw copy compares
with it, and what is deleted where the job's replaces it, and when. Whether it is
whole is asked by `choose.failed` instead, of whatever the library holds of the
film: a job that failed has no place its copy would be filed at to find it by.
The job's side, in join and lay out, is
[kinds-declare-behaviour](kinds-declare-behaviour.md)'s fifth step, and stays
there.

### T6: no disc identity

Job 58, *Von Ryan's Express*: no CRC64 and no content hash, related to
job 145's filed image by TMDB id alone. The disc can have no CRC64: its files
are dated in the year 21, which pydvdid refuses, so none can be recomputed
from the image either. Structure can't tell two pressings apart.

**What each holds can.** Measured 2027-01-01, in a one-off pod, the share
read-only (`captures/library-reconciliation/zoom-out/`): the filed image's
feature, its last cell (the 0.5 s stub MakeMKV drops) left out, holds the same
video as job 58's MKV, hash for hash, and the same three audio tracks. The
closed captions are left out of both: MakeMKV takes them out of the picture
into a text track of their own. So T2's rule holds with this in the CRC64's
place: the image has each of the job's MKVs by its streams, not its length.

**Job 72**, *The Ten Commandments* (1923), is T2's and was missed by it. The
library betters its every copy, and it reviews on `subtitles`, whether a track
of a transcode to be deleted is forced. A plan that files nothing raises no
such question.

### T7: an entry from before reelbarrow

*Avatar* (141) and *The Princess Bride* (164), then *Shrek the Third* (105,
with 28 and 44): a 2013 `.m4v` (HandBrake 0.9.9, H.264) and an unchecked image
in a folder with no `{tmdb-N}`. 64 of the library's 124 film folders are of this
shape, each waiting for its disc to be ripped again.

Measured 2027-01-01, as T6's was:

- **The old image is the new rip's disc**, though neither its content hash nor
  its CRC64 says so. Their titles are the same, sector for sector, once the
  navigation packs are left out: they hold disc addresses, which the 2009 and
  2010 rips rewrote. Of the three discs' 75 titles four differ, all Shrek's, and
  the old image has 4 or 8 sectors of each: a ripper blanked them. Those rips
  also left out menus (Shrek's has none of its `VIDEO_TS.VOB`).
- **The `.m4v` pairs by its length and chapters**, with no fingerprint: within
  0.12 s and 0.18 s, each file's chapters counted from its own first. HandBrake
  0.9.9 wrote that one at a negative time. The new transcode is the better by
  rule 3, its container.

So a job's image replaces an older one whose every title it holds, and its
transcodes the older, in the folder that is there. What the library holds that
isn't the disc's stays as it is: trailers fetched from elsewhere, and the old
sidecars but for those a filing writes.

Shrek waits on three pairs of titles that are one, every stream the same (disc
titles 15 and 20, 16 and 21, 17 and 22), and no longer on title 28 holding 25,
since ARM's title comparison has since left 25 untranscoded, as a part of 28. One of each is kept. *Space Jam: A New Legacy*
(165) has a pair alike in picture and unlike in audio, which this doesn't
decide.

## The library as evidence

The planner's one question of the library grows from which folders hold
the film to what they hold. The library's answerer lists the film's
folder (each path, size, and time), as intake lists a job's, and the
planner asks the same measurements of it as of a job's files
(`VideoProperties`, `VideoPackets`, `DiscStructure`), each answered from
earlier cases where its file is unchanged. A library file is placed by measurement alone:

- a transcode, by its length and chapters against the job's transcode of
  the same disc title, within 0.25 s, as join pairs a transcode with its
  raw title; equal by every stream's hash;
- a raw image or backup, by its content hash (`DiscStructure`);
- a filed raw MKV, by every stream's packets against the MKVs extracted from the
  job's image (T4);
- an image from before reelbarrow, by what each of its titles holds (T7).

The case records the listing and the measurements, as it records the
job's. The executor lists the folder again before filing, so a library
changed since planning stops the plan. A case grows by the entry's
listing and its videos' measurements: about 5 to 10 KB for a DVD entry
(today's DVD cases are 35 to 70 KB), and about 35 KB for a Blu-ray
backup's listing (Polar Express's case, 135 KB today).

## Transcodes compared

Built with T2, and for a Blu-ray's titles with T3, but for rule 2: the design's *Which transcode is better* has
the rules. Rule 2, the higher-resolution source, waits for a tier that weighs
copies of two discs. On today's pairs, rules 4 and 5 decide all seven DVD
features and *The Polar Express*.

## Raw copies compared

1. **A failed job's loses** to a whole one in the library (built with T5). One
   incomplete of a job that succeeded, or in the library, goes to review.
2. **The same bytes, the filed one stays** (built with T3), a Blu-ray backup or a
   DVD image.
3. **Not the same**: a Blu-ray's job whose `hashes` passed replaces the filed one
   (*Confidence*, best copy rule 3). Otherwise review: one of the two was misread,
   and a DVD's `hashes` checks nothing.
4. **An image over MKVs** where it holds each, every stream's packets the same
   (built with T4).
5. **Two raws of different discs** are both kept, each in its own
   `raw/<disc>/` (*Confidence*, which raw survives).

## Still to decide

- Whether the new rip is always kept, as Will wondered: of two images filed the
  same way whose bytes differ, one was misread, and they go to review (T3). No
  live job has one.

## Examples, to agree before building each tier

Each tier's example is the plan of one of its jobs in `plan.txt`'s form
and the film folder after it, listed. T1's to T5's are their fixtures'
`plan.txt`.

## Done when

Each tier is done when its jobs plan as its example on the share, and
what they filed or deleted is listed there and in Plex:

- T1: job 34 plans nothing left, filed, in the deployment's run (done,
  2026-12-22, 0.13.0's ad hoc run); job 153's files are gone from
  `import/`, and *Von Ryan's Express*'s folder is as it was, listed before
  and after.
- T2: jobs 52, 59, and 69's files are gone from `import/`, and their
  library entries are unchanged, listed before and after.
- T3: *The Polar Express* holds job 134's ten transcodes and the backup filed
  first, listed before and after, and nothing of job 134 is left in `import/`; in
  Plex it keeps its watched state and plays the new transcode.
- T4: each of the eight holds its image and the new transcodes, its old MKVs
  gone, its extras renamed and added; each plays in Plex.
- T5: job 122's files are gone from `import/`, and *Everything Everywhere All at
  Once*'s folder is as it was, listed before and after.
- T6: jobs 58's and 72's files are gone from `import/`, and their library
  entries are unchanged, listed before and after.
- T7: *Avatar*, *The Princess Bride*, and *Shrek the Third* each hold the new
  rip's image and transcodes in the folder they had, the old image and `.m4v`
  gone and everything else there as it was; each keeps its watched state and
  rating in Plex. Jobs 28 and 44 then delete themselves (T2).

And throughout: `tests/test_any_order.py` holds fixtures whose disc is
filed by another, every order ending in the same library; and no plan
deleted a copy that wasn't equal to or worse than one kept, checked
against the case of every deletion this spec's runs made.
