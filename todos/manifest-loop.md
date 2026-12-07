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
   `plan.py`; and a test reading the planner's and its stages' imports,
   refusing any of a client, a service interface or the executor. Moves
   only: every existing test passes unchanged but for its imports.
2. **The stages and `Step`.** `plan.py` split into the stages job 34
   exercises (join, identify, classify, lay out, gate), each taking what it
   reads and returning a `Step`; the types named by the design's words.
   Checks' rule names become a fixed set; `Check` keeps its three fields
   (below). Job 34's plan unchanged.
3. **Nothing to file.** Failed jobs 15–17 beside job 18, and the empty
   skeletons (jobs 2, 3, 19, 38, 40, 41…), captured as directory listings,
   classified as leftovers. The matching `raw/` entry decides whether
   anything survives (`raw/Le Mans_177654944116/B1_t00.mkv` does).
4. **Extras.** The table's first films with extras, one by each naming:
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
   raw survives. The cases: *The Polar Express*, job 25, whose complete
   backup is in job 24's misnamed folder and whose 0.4 GB
   `raw/The-Polar-Express` is a leftover, paired by structure,
   `analysis.bluray.Playlist.handbrake_duration` (E36), with its extras named
   by playlist (`LOGICAL_VOLUME_ID_playlist_00019.mkv`), TheDiscDB not
   knowing the disc; job 24 itself; *The Rescuers* jobs 5, 7, 8 and 23
   beside job 27; Tweety job 33, byte-identical to job 22. Then the test
   that carries the table's manifests out on a synthetic tree in shuffled
   orders and finds the same library each time.
6. **The pod run.** `reelbarrow plan` over every manifest on the share, and
   a row-by-row comparison with the fixtures table. Where it differs, the code
   or the table is corrected, with the evidence written into the design. A
   row found planning wrong gets its fixture and a rule here. Then the spec is
   retired.

## Decisions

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

**Job 79, *Downton Abbey* (2019)**, a Blu-ray backup whose titles were
compared, content hash `6586016A6669180E10B1667F1F636F18`, the one release
record `2019-blu-ray-dvd-digital-code` disc 1. Its manifest names
`completed/movies/Downton-Abbey (2019)_179641076940/`, and ARM transcoded
three disc titles:

| disc title | transcode | TheDiscDB label |
|---|---|---|
| `00800.mpls`, 7303.1 s, clip `00246` | `title_57.mkv` | none; `00612.mpls`, the same clip, is `MainMovie` *Downton Abbey (2019)* |
| `01226.mpls`, 1014.7 s, five clips, the whole of `01227` and `01228` | `extras/title_75.mkv` | `Extra` *Play All* |
| `01234.mpls`, 609.4 s, clip `00357` | `extras/title_83.mkv` | by its clip, `Featurette` *"Downton Abbey" Series Recap* |

`01227.mpls` and `01228.mpls`, skipped as played by the whole, are
labelled `Featurette` *Upstairs Cast* and *Downstairs Cast*. Whether the
whole is filed as *Play All* is open (Will, 2026-12-07: *"Let's come back
to this when we get to that PR."*). Beside it,
`completed/movies/Downton-Abbey (2019)/`, a feature and eight extras from
2026-10-23, is no manifest's; it is left for the backlog.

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
    Play All.mkv                       open: see above
    'Downton Abbey' Series Recap.mkv   tags: 50 MOVIE, TITLE "Downton Abbey"
                                       Series Recap, CONTENT_TYPE Featurette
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
