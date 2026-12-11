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
   - *The Polar Express*, job 25. Its complete backup is in job 24's
     misnamed folder, and its 0.4 GB `raw/The-Polar-Express` is a leftover.
     It pairs by structure (`analysis.bluray.Backup.handbrake_duration`,
     E36). TheDiscDB doesn't know the disc, so its extras are named by
     playlist (`LOGICAL_VOLUME_ID_playlist_00019.mkv`).
   - Job 24 itself.
   - *The Rescuers*: jobs 5, 7, 8, and 23, which sit beside job 27.
   - Tweety job 33, byte-identical to job 22.

   Then the test that carries the table's manifests out on a synthetic tree
   in shuffled orders and finds the same library each time.

   Job 3, *Le Mans*, comes here from pull request 3 (Will, 2026-12-08). It
   succeeded, but all that is left of it is
   `raw/Le Mans_177654944116/B1_t00.mkv`, 7,431,779,485 bytes, the size of
   job 61's raw copy of the same disc (CRC64 `d9a43894ee1dbac3`). Whether
   it is that copy's equal, and so a leftover, is a related-copies
   question; until then it plans for review.

   Reconsider, here, a rule that reads other manifests (Will, 2026-12-08:
   *"Looking at other manifests may be useful in a later phase, doing
   related copies work."*): a failed job's empty folder isn't deleted while
   a manifest still `running` names it. Pull request 3 doesn't have it,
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

- **Checks keep `rule`, `passed` and `detail`** (Will, 2026-12-07). The
  design's richer check, adding the copies it concerns and the evidence it
  read, unlocks nothing before [review-ui](review-ui.md), which is to add the
  copies when its page needs to point at a file. Rule names as a fixed set
  costs nothing and changes no plan's JSON.
- **A service that doesn't answer is held by plan-inbox, not here** (Will,
  2026-12-07), as *Introduced when a case needs it* in the design has it.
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
