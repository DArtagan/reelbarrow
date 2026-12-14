# manifest-loop: every manifest, in any order

## Opening prompt

> Widen reelbarrow's planner from one manifest to every manifest on the share,
> so that the films the fixtures table files automatically plan as it says,
> with their extras, whatever order the manifests are taken in, and every
> other manifest plans for review. Read `todos/manifest-loop.md`, then *The
> planner's structure*, *The service* (*Any order* especially), *Confidence*,
> *Extras* and *Target layout* in `docs/design.md`. Find the first pull
> request below not yet merged and work on that one. Dry run stays on, and
> everything in this session is read-only on the share.

## Why

The third of the steps in [README](README.md): the loop over every manifest.
It is where *Any order* in the design has to be earned. Will: *"the rules
should ensure that manifests can be processable in any order, with the library
eventually being filled with the best results."* Each plan is still made from
one manifest and the library as it stands. *Monte Carlo or Bust!* (job 34)
is already filed (E49), so the loop starts from a library that holds one of
the table's films, and the order the rest arrive in is the property under
test.

It is also where the planner starts filing extras, which lets more films be
filed (Will, 2026-12-07).

## Pull requests

Several, each small enough to review on its own (Will, 2026-12-07: *"smaller
changesets are easier to review"*), all from the `manifest-loop` branch's
worktree, in this order. The first two change nothing a plan says.

1. **The source packages and `model`.** First, job 34's plan saved as a
   fixture, its JSON and its `render`, from the code on `main`, since no
   test holds it whole yet; every later pull request leaves it byte for
   byte as it is, unless that pull request is about changing it. Then `tmdb`
   and `thediscdb` each a package of its types and its `client`;
   reelbarrow's own types in a `model` module that imports nothing of
   reelbarrow's; `extras.py` importing `TargetTags` from `model`, not
   `plan.py`; and a test that reads the planner's and its stages' imports
   and refuses a client, a service interface, or the executor. Moves only:
   every existing test passes unchanged but for its imports.
2. **The stages and `Step`.** `plan.py` split into the stages job 34
   exercises (join, identify, classify, lay out, gate), each taking what it
   reads and returning a `Step`; the types named by the design's words.
   Checks' rule names become a fixed set; `Check` keeps its three fields
   (below). Job 34's plan unchanged.
3. **Nothing to file.** Done: a failed job whose named folders hold no
   file plans their deletion, automatic, with no record (*Confidence*, a
   failed job's folders, and E55).
   Job 3 moved to pull request 5 (below).
4. **Extras.** Done, on the branch (E56): both films below plan
   automatic, as the example shows. Built beyond the list: name became
   its own stage, `reelbarrow.extras` being a second namer; classify
   eliminates as *Classify by elimination* in the design says; a Blu-ray
   backup files whole (*Target layout*), its `arm-job.json` deleted by a
   new `delete_file` operation; `reelbarrow analyse` records a Blu-ray
   backup's playlists, which pair a transcode and find its label.
   Jobs 43 and 78 plan automatic too (E56), each a film with extras by
   the fallback (Will, 2026-12-08: *"That's fine."*). A duplicate is
   ruled out by video MD5, not by length (Will, 2026-12-08: *"We should
   spend our time building the thing that's correct, rather than building
   work-arounds."*). `reelbarrow analyse` takes the MD5 for a completed
   folder's videos. The two other stand-ins stay until hard-movie-cases'
   fingerprints replace them.

   Job 79's play-all `01226.mpls` was transcoded whole, filed as
   `Featurettes/Play All.mkv`, by ARM keeping a featurette play-all whole.
   That is fixed in the deployment repository's `arm-title-selection`
   (Will, 2026-12-08: *"We'll want to address the root of the "Play All"
   behavior in the `~/repositories/vulcanus-proxmox` repo."*). Job 79 was
   re-encoded under it, finishing on 2026-12-10, and its fixture is that
   job (below). The play-all is skipped for its two labelled featurettes,
   and every extra TheDiscDB labels is transcoded: eight in all.
   reelbarrow builds neither splitting nor joining.
   A first re-encode found that ARM's short-title skip recorded its titles
   as played by kept titles, which nothing played, and the manifest's
   contract refused them; such a title's reason is now
   `short_and_unlabelled`. The fixture is the second re-encode's, with
   that ARM deployed: its manifest exported by this branch from ARM's
   record as ARM wrote it.
   The table's first films with extras, one by each naming:
   - *The Great Race*, job 29, by the fallback: a DVD ripped to MKVs with no
     content hash, so nothing is asked of TheDiscDB, its extra named from
     MakeMKV's numbering, `THE_GREAT_RACE_B2_t01.mkv`.
   - A film on a disc TheDiscDB knows, by its TheDiscDB labels: *Downton
     Abbey* (2019), job 79, or *Spider-Man: Into the Spider-Verse*, job 113,
     if its job has finished by then (Will, 2026-12-07). Below.

   Classify finds extras, by elimination, as the design's classify order
   says; corroborate holds the feature and each extra against their
   TheDiscDB labels; `reelbarrow.extras` names them. `label_for` moves into
   join, and `name_extras`' check of an extra whose label is `MainMovie` or
   `Episode` into corroborate. TheDiscDB is asked as TMDB is now, by the
   command before planning, from the disc's content hash, and its reply goes
   in the plan's basis and the filing record's replies. A manifest whose
   titles were compared (`raw.titles_compared`) has its wholes and parts
   read from it: job 79 kept `01226.mpls`, the whole of `01227.mpls` and
   `01228.mpls`. Agree the example below with Will before building it.
5. **Related copies and choose.** Other jobs' copies of a disc found by
   content hash, and the library's entry for a work by TMDB id (*Related
   copies*, in the design); choose, by *Confidence*'s best copy and which
   raw survives. The cases:
   - *The Polar Express*, job 25. Its manifest records its complete
     backup, in the folder job 24's misidentification named, so no related
     copy is needed to find it. It pairs by the manifest's titles and
     HandBrake's predicted length (E36), on the video stream's length
     (below). TheDiscDB doesn't know the disc, so its extras are named by
     playlist (`LOGICAL_VOLUME_ID_playlist_00019.mkv`). What kept it from
     automatic, and the three rules that pass it, are under *Decisions*;
     the example to agree is below.
   - Job 24 itself, which plans automatic with nothing to do: it failed
     and named no folder. Jobs 24 and 26 were both abandoned by hand in
     ARM's UI, as its `notifications` table records (in
     `captures/manifest-loop/corpus-e90c378/arm.db`). Job 24 was abandoned
     at 07:31:49, during the manual wait, before any rip; the disc went in
     again 55 s later as job 25. Job 26 was given a placeholder title by
     hand 24 s in, and abandoned 112 s later, mid-backup. Its "Error while
     running MakeMKV" is that abandon. Neither says anything about job
     25's copy.
   - The 0.4 GB partial `raw/The-Polar-Express` is job 26's, not 25's,
     and goes to [superseded-sources](superseded-sources.md) (below).
   - *The Rescuers*: jobs 5, 7, 8, and 23, which sit beside job 27.
   - Tweety job 33, byte-identical to job 22.

   Related copies and choose are deferred (below, *Related copies wait
   for their first case*): of the cases above, only The Polar Express is
   built, and it needs neither. Done on the branch: The Polar Express, and
   `tests/test_any_order.py`, which lays every case out on one synthetic
   share and files it as `reelbarrow file` would, in six shuffled orders,
   each run until a run changes nothing, and finds the same library each
   time: the four films and Hallelujah Trail's failed job's folder gone,
   the review cases' folders left.

   Job 3, *Le Mans*, comes here from pull request 3 (Will, 2026-12-08). It
   succeeded, but all that is left of it is
   `raw/Le Mans_177654944116/B1_t00.mkv`, 7,431,779,485 bytes, the size of
   job 61's raw copy of the same disc (CRC64 `d9a43894ee1dbac3`). Whether
   it is that copy's equal, and so a leftover, is a related-copies
   question; until then it plans for review. Its MKV's video MD5 equals
   job 61's (`a0af7ae5…`, measured in the pod on 2026-12-11), but job 61
   isn't filed, as TMDB has no film for its IMDb id.

   Reconsider, here, a rule that reads other manifests (Will, 2026-12-08:
   *"Looking at other manifests may be useful in a later phase, doing
   related copies work."*): a failed job's empty folder isn't deleted while
   a manifest still `running` names it (deferred with related copies, as
   it reads another manifest). Pull request 3 doesn't have it,
   since each manifest is planned alone. The gap it would close: a new job
   given the folder a failed job named, as jobs 2 and 3 were both given
   `completed/movies/Le Mans (1971)`, between ARM choosing it and writing
   into it. A deletion landing there fails that job, and loses nothing.
6. **The pod run.** `reelbarrow plan` over every manifest on the share, and
   a row-by-row comparison with the fixtures table. Where it differs, the code
   or the table is corrected, with the evidence written into the design. A
   row found planning wrong gets its fixture and a rule here. Then the spec is
   retired.

## Decisions

- **Nothing to file** (Will, 2026-12-08), pull request 3:
  - A plan that deletes a failed job's empty folders and does nothing
    else is automatic, and writes no filing record, having no library
    folder to keep one in: its report is the account.
  - Only folders a manifest names, and the raw folders intake finds for
    it. Their `transcode/` twins and empty `raw/` folders that no
    manifest names, found by when they changed, go to
    [superseded-sources](superseded-sources.md), whose source is a scan
    of folders with no manifest, so the tool reads no more than it did.
  - Only a `failed` job: its state is final. ARM makes a job's folders
    before filling them, and job 113's completed folder was there and
    empty while it ran, so a `running` job's never are. Will:
    *"It seems to me that rule 1 is effectively sufficient: the job must
    have either succeeded or failed."* A job that succeeded and left
    nothing put its output where no manifest says, so it plans for
    review.
  - Liveness of the exporter (`exporter.json`'s `passed_at`) was
    considered and isn't read: the manifest's own state is enough.

- **A backup recorded afterwards is whole when `sizes` passed and `hashes`
  didn't fail** (Will, 2026-12-11: *"sounds good"*), pull request 5. Jobs
  7, 8, 23, 25, and 27's records were written after their jobs, so
  MakeMKV's hash check ran but its result was kept nowhere, and it can't
  be run again: it checks the disc's AACS content hash table against what
  was read, and the backup is decrypted. What `sizes` misses is a clip
  whose length is right but whose bytes were misread; with every kept
  title transcoded and paired at its playlist's length, a misread would
  most likely be in a clip nothing transcoded. A backup that never
  finished has `sizes` `not_run`, and a failed job goes to review on its
  state, so 7, 8, and 23 stay review. Choose ranks a copy with `hashes`
  `passed` above one with `not_run`, and `disc.json` keeps the manifest's
  checks as they are, so a later re-rip can be preferred once replacing a
  library copy is built.
- **A Blu-ray transcode pairs by its video stream's length** (Will,
  2026-12-11: *"proceed with moving blu-rays to pairing on video
  length"*), pull request 5, with job 25 as its case (Will, 2026-12-11:
  *"that fully clears Job 25 to stand-in as a case for doing
  video-length comparison"*). It isn't a fluke of the September encode:
  `00027.mpls` encoded three times on 2026-12-11 by ARM's image
  (`automatic-ripping-machine:2.25.0`, HandBrake 1.11.2) with its preset
  and arguments ran its audio 0.268–0.296 s past its video, each video
  within 0.06 s of the prediction and the three video streams
  byte-identical (`captures/manifest-loop/related/reencode-00027/`). HandBrake's prediction is where its video
  stops (E35), and a Matroska file's length is its longest stream's.
  `title_26.mkv`'s audio runs 0.25 s past its video: the file is 0.201 s
  past the prediction, its video 0.048 s short of it. Of the 113 Blu-ray
  transcodes 25 manifests pair, measured in the pod on 2026-12-11
  (`captures/manifest-loop/related/pairing-survey.jsonl`), it is the only
  one whose file and video differ by more than 0.1 s, so no other title's
  outcome changes. `reelbarrow analyse` records each transcode's video
  length beside `duration`, which stays: DVD pairing (whose tolerance was
  measured on file lengths), the runtime check, the subtitle rate, and the
  reasons read it. Job 79's analysis is recaptured with it; the DVD
  fixtures don't need it.
- **Related copies are compared only with the library** (Will,
  2026-12-11). A plan is still one manifest and the library as it stands;
  no plan reads another job's folders. A copy whose equal is filed, or
  worse than what is filed, is a leftover. One whose equal is in another
  job not yet filed plans as it does today, and a later run of
  `reelbarrow file`, which plans every manifest afresh, reaches it once
  the other is filed. Nothing here replans a stored plan: that is
  [plan-inbox](plan-inbox.md)'s. The shuffled-order test files every
  manifest in a shuffled order, runs again until a run changes nothing,
  and compares the libraries.
- **Related copies wait for their first case** (Will, 2026-12-11,
  choosing to defer over building on synthetic cases alone). No
  manifest's disc is in the library on 2026-12-11: every manifest's disc
  identity was compared with the content hashes of the library's 101
  discs (E50, E54), and none matched. By TMDB id, only *Shrek the Third*
  (jobs 28, 44, and 105) is filed, which is situation 9's fold. Every group of
  manifests sharing a disc is unfiled, and none of them can file yet:
  *Le Mans* (1, 3, 61), *Tweety* D2 (22, 33), *The Rescuers* (7, 8, 23,
  27), *Shrek the Third* (28, 44), *Field of Dreams* (30, 31, 60), and
  series' and failed jobs. So the rule would change no plan, and it would
  have to guess what makes two raw copies equal: analysis takes no raw
  copy's MD5, as that reads every byte of the disc. It comes with the
  first group one member of which files: *Le Mans* once job 61's IMDb id
  is corrected, or *The Rescuers* in
  [hard-movie-cases](hard-movie-cases.md). The library-only design above
  stands for it.
- **Polar Express's partial goes to superseded-sources** (Will,
  2026-12-11). `raw/The-Polar-Express` was written 14:04:40–14:05:40 on
  2026-09-04, during job 26's run, whose manifest names no raw folder, so
  no plan here sees it. Finding it would take intake finding whole folders
  by when they were written, a failed job's missing folder not blocking
  its plan, and a failed job's raw copy as a leftover, each reaching past
  this one folder.
- **Wholes and parts from the disc's structure, by overlap alone** (Will,
  2026-12-11: *"keep it simple with the overlap plan for now"*), pull
  request 5. Where a Blu-ray backup's titles weren't compared, classify
  passes it when no two transcoded titles play any of the same clip
  (`analysis.segments`), and sends it to review otherwise. Job 25's four
  share none, and job 27's five share none. Porting `_arm_duplicates` stays
  in [hard-movie-cases](hard-movie-cases.md), with the weighing of the two.
- **Checks keep `rule`, `passed` and `detail`** (Will, 2026-12-07). The
  design's richer check, adding the copies it concerns and the evidence it
  read, unlocks nothing before [review-ui](review-ui.md), which is to add the
  copies when its page needs to point at a file. Rule names as a fixed set
  costs nothing and changes no plan's JSON.
- **A service that doesn't answer is held by plan-inbox, not here** (Will,
  2026-12-07), as *Introduced when a situation needs it* in the design has it.
  Until then `reelbarrow plan` reports a service that failed and plans
  nothing for that unit, as it does for TMDB, and `name_extras` keeps taking
  `None` for no reply.
- **`reelbarrow plan`, given no path, already plans every manifest in
  `REELBARROW_MANIFEST_DIR`**, as first-filing used it; nothing to build.
- **Two playlists that play the same clips are one disc title** where a
  TheDiscDB label is matched (Will, 2026-12-07). TheDiscDB's MakeMKV log for
  job 79's disc skipped `00800.mpls` as equal to `00612.mpls` and labelled
  `00612.mpls` `MainMovie`; ARM's HandBrake transcoded `00800.mpls`. The two
  files are byte-identical on the share (MD5 `d7c01158…`, 578 bytes, measured
  2026-12-07), so neither tool's choice is better: each kept the first of
  two equal playlists by its own order. Will had wondered whether
  TheDiscDB's detection of duplicates was better than ARM's.
- **Not here, each moved to the spec that files the job** (Will,
  2026-12-07):
  - deciding wholes and parts where the manifest's titles weren't compared,
    by porting `_arm_duplicates` from the deployment's ARM patches, to
    [hard-movie-cases](hard-movie-cases.md) (Robin Hood job 36) and
    [episode-matching](episode-matching.md) (Tweety, and series like
    Pinky and the Brain jobs 75–77 and Downton Abbey 80 and 83). What they
    need of it is in hard-movie-cases, under *Wholes and parts the manifest
    doesn't record*, which builds it first.
  - a fixture for each of the table's review and hold rows. Each already
    plans for review, since anything the rules don't cover does, and the pod
    run checks every manifest at once. *Around the World in 80 Days*'s hold
    goes to hard-movie-cases with the rest of its film.
- **No TheDiscDB case from the fixtures table.** None of its discs is in
  TheDiscDB (*Disc identity*), so the first one comes from outside it.
  Will is asking for *The Princess Bride*'s 2001 special-edition DVD,
  which TheDiscDB knows (`tests/fixtures/thediscdb/princess-bride-dvd.json`),
  to be ripped as a DVD image: a case for extras' check of the recorded
  hash, and a DVD image with TheDiscDB labels.

## Downton Abbey and Spider-Verse

Both were read on 2026-12-07; their replies are in
`captures/manifest-loop/thediscdb/`.

**Job 79, *Downton Abbey* (2019)**, is a Blu-ray backup whose titles were
compared. Its content hash is `6586016A6669180E10B1667F1F636F18`, and its one
release record is `2019-blu-ray-dvd-digital-code` disc 1. It was re-encoded on
2026-12-10 under the deployment's `arm-title-selection`. Its manifest names
`completed/movies/Downton-Abbey (2019)/`, and ARM transcoded nine disc titles:

| disc title | transcode | TheDiscDB label |
|---|---|---|
| `00800.mpls`, 7303.1 s, clip `00246` | `title_57.mkv` | none; `00612.mpls`, the same clip, is `MainMovie` *Downton Abbey (2019)* |
| `01227.mpls`, 446.8 s | `extras/title_76.mkv` | `Featurette` *Upstairs Cast* |
| `01228.mpls`, 566.6 s | `extras/title_77.mkv` | `Featurette` *Downstairs Cast* |
| `01229.mpls`, 195.9 s, clip `00352` | `extras/title_78.mkv` | by its clip, `Featurette` *The Royal Visit* |
| `01230.mpls`, 135.7 s, clip `00353` | `extras/title_79.mkv` | by its clip, `Featurette` *True to the Twenties* |
| `01231.mpls`, 333.8 s | `extras/title_80.mkv` | `DeletedScene` *Deleted Scenes* |
| `01232.mpls`, 167.5 s, clip `00355` | `extras/title_81.mkv` | by its clip, `Featurette` *Welcome to Downton Abbey* |
| `01233.mpls`, 134.2 s, clip `00356` | `extras/title_82.mkv` | by its clip, `Featurette` *The Brilliance of Julian Fellowes* |
| `01234.mpls`, 609.4 s, clip `00357` | `extras/title_83.mkv` | by its clip, `Featurette` *"Downton Abbey" Series Recap* |

The play-all `01226.mpls` (`Extra` *Play All*) is skipped as played by
`01227` and `01228`. That loses the two title cards only it plays (5.8 s).
The menu loop `00010.mpls` is skipped as `short_and_unlabelled`. The
capture is in `captures/manifest-loop/job-79-reencode-2/`:

- ARM's row and record;
- the exported manifest;
- the branch's analysis, checksummed in the pod and after the copy;
- the fresh listing it was checked against, with each of the nine files'
  size, ffprobe's duration, and an MD5.

Recaptured on 2026-12-11 for pull request 49's review (E57), in
`captures/manifest-loop/review-49/`. The deployed exporter (0.8.0) refuses
the re-encode's manifest, because only the branch has `short_and_unlabelled`.
So the share's copy still says `running`. The manifest was exported by the
branch from a copy of `arm.db`, and equals the fixture's. The analysis,
taken by the branch in the pod, records whether each play item plays its
clip whole. Every one of the five clip-labelled featurettes does, so the
plan is unchanged.

**Job 113, *Spider-Man: Into the Spider-Verse***, a 4K Blu-ray, content hash
`28C540AEFE3D3B24F603953ED981A8EC` recorded as ripped, was running on
2026-12-07. TheDiscDB's one release record labels `00249.mpls` `MainMovie`
and two clips `Extra`: `00339.m2ts` *SPIDER-HAM: CAUGHT IN A HAM* and
`00340.m2ts` *Credits and After Credits Scene*.

## The example, to agree before building pull request 4

```
movies/The Great Race (1965) {tmdb-N}/
  The Great Race (1965).mkv
  movie.nfo · poster.jpg · …
  Other/
    THE_GREAT_RACE_B2_t01.mkv          tags: 70 COLLECTION, the film's ids;
                                       50 MOVIE, TITLE THE_GREAT_RACE_B2_t01
  raw/
    .ignore · .nomedia
    THE_GREAT_RACE {dvd-a494aa5091babe0b}/
      THE GREAT RACE-A1_t00.mkv
      THE GREAT RACE-B2_t01.mkv
      disc.json                        each title's extracted and transcode:
        {"extracted": {"path": "THE GREAT RACE-B2_t01.mkv"},
         "transcode": {"path": "../../Other/THE_GREAT_RACE_B2_t01.mkv"}}

movies/Downton Abbey (2019) {tmdb-N}/
  Downton Abbey (2019).mkv
  Featurettes/
    Upstairs Cast.mkv · Downstairs Cast.mkv
    The Royal Visit.mkv · True to the Twenties.mkv
    Welcome to Downton Abbey.mkv · The Brilliance of Julian Fellowes.mkv
    'Downton Abbey' Series Recap.mkv   tags: 50 MOVIE, TITLE "Downton Abbey"
                                       Series Recap, CONTENT_TYPE Featurette
  Deleted Scenes/
    Deleted Scenes.mkv
  raw/
    DOWNTON_ABBEY {thediscdb-6586016A6669180E10B1667F1F636F18}/
      BDMV/ · CERTIFICATE/ · disc.json
```

The names are what `reelbarrow.extras` gives today, run on the recorded
reply.

## The example, to agree before building pull request 5

*The Polar Express*, job 25, filed against an empty library. Its plan, as
`reelbarrow plan` would print it, cut to what differs from job 79's (the
artwork and each extra's edit as the Great Race's):

```
arm 25-178850716455: automatic
  ok   runtime: 1 of The-Polar-Express (2004).mkv 99.9 min (-0.1%), title_18.mkv
       7.1 min (-92.9%), title_25.mkv 13.5 min (-86.5%), title_26.mkv 8.8 min
       (-91.2%) within 3% of TMDB's 100 min
  ok   extras: title_18.mkv 7.1 min, title_25.mkv 13.5 min, title_26.mkv 8.8 min:
       extras, as no two titles' video is identical, no two titles play the
       same clip, and none is as long as a film's 40 min
  ok   disc identity: TheDiscDB content hash 99A2FE4CD098CF02A7368BB007F882B1,
       from the raw copy
  ok   thediscdb: TheDiscDB doesn't know 99A2FE4CD098CF02A7368BB007F882B1
  ok   raw copy: import/…/raw/The-Adventures-of-Mary-Kate-and-Ashley--The-Case-
       of-the-Logical-i-Ranch, a Blu-ray backup, recorded: sizes passed, hashes
       not_run, the hash check's result not kept
  ok   pairing: title_26.mkv is 00027.mpls's transcode: its video 528.012 s
       against 528.060 s predicted, 0.048 s apart
  ok   name: extras: title_18.mkv as Other/LOGICAL_VOLUME_ID_playlist_00019.mkv,
       by its disc title's number; title_25.mkv as …_playlist_00026.mkv;
       title_26.mkv as …_playlist_00027.mkv
```

The library it leaves:

```
movies/The Polar Express (2004) {tmdb-5255}/
  The Polar Express (2004).mkv
  movie.nfo · poster.jpg · …
  Other/
    LOGICAL_VOLUME_ID_playlist_00019.mkv   7.1 min
    LOGICAL_VOLUME_ID_playlist_00026.mkv   13.5 min, plays 00004–00010.mpls in turn
    LOGICAL_VOLUME_ID_playlist_00027.mkv   8.8 min, plays 00014–00018.mpls in turn
                                           each tagged as the Great Race's extra:
                                           70 COLLECTION, the film's ids;
                                           50 MOVIE, TITLE its file's name
  raw/
    .ignore · .nomedia
    LOGICAL_VOLUME_ID {thediscdb-99A2FE4CD098CF02A7368BB007F882B1}/
      BDMV/ · CERTIFICATE/ · MAKEMKV/ · disc.json
```

`disc.json`'s `raw`, the manifest's checks as they are, `titles_compared`
left out as the manifest leaves it:

```json
"raw": {"form": "bluray-backup",
        "check": {"sizes": "passed", "hashes": "not_run"},
        "problems": []}
```

Its `titles` are the manifest's four, each transcode at its filed path
(`../../Other/LOGICAL_VOLUME_ID_playlist_00019.mkv`). The job's completed
folder, its raw folder, and the raw folder's `arm-job.json` are leftovers.

Two of the extras are play-alls of the short featurettes ARM didn't
transcode (each 1–3 minutes, under ARM's minimum length), so the play-all is the only
copy of them, and it is kept whole. Their names are the fallback's: nothing
names them better until a person or a case photo does.

## Bindings from the design that are easy to miss

- Choosing the best copy never uses size or bitrate (*Correction: the Rescuers
  "duplicate"*).
- Nothing on the share is evidence of identity by its name: Polar Express's
  complete backup is in a folder named for another film.

## Needs

A manifest on the share for every job in the fixtures table, which the
[exporter](../docs/exporter.md) has written for every ARM job since
2026-11-09. 114 were there on 2026-12-07, jobs 1–113 and the exporter's
state.

## Done when

- Job 34's plan is byte for byte as it was before the refactor.
- *The Great Race* and job 79 (or 113) plan automatic from their fixtures,
  their extras named as the agreed example shows.
- *The Polar Express* plans automatic, its raw from job 24's folder.
- Each fixture's file count and durations matched a fresh listing from the pod
  when it was captured.
- A layer-1 test plans and carries out the table's manifests on a synthetic
  tree in several orders, shuffled, and every order ends in the same library.
- `reelbarrow plan` in the deployed pod has planned every manifest on the
  share, and a row-by-row comparison with the table matches. Where it does
  not, either the code or the table is corrected, with the evidence written
  into the design.
- The share is unchanged: the mount is read-only.
