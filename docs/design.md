# reelbarrow design

reelbarrow files what the automatic-ripping-machine (ARM) rips into an archival
video library that Plex reads: films and episodes identified, raw disc copies kept
beside their transcodes, sidecars written, leftovers tidied.

This design was worked out from 2026-10-03 to 10-08 in the deployment
repository's spec for this project (see *The deployment half* in `AGENTS.md`),
and moved here on 2026-10-18, when this repository was created. It was verified against ARM `2.24.4`, Plex `1.43.4`, and the
share as it stood on those dates, unless a passage says otherwise. All of that
work was read-only: no file under `media/video` was moved or written.

"Will" is the repository's owner. His brother hosts the server and the drive, and
inserts the discs. *disc-ripping*, *the filename-charset migration* and
*backups* are projects in the deployment repository. Experiment artefacts are in
`captures/design/`, which is gitignored and exists only in Will's checkout.

The work that remains is broken into specs in [`todos/`](../todos/README.md).
When a finding here is overturned, the passage is rewritten in place, and the
wrong turn is recorded if a later session could plausibly repeat it.

---

## Goals, as Will stated them (2026-10-03)

The buckets:

> * `video/import`: a bit of a dumping ground, has collected many past video
>   import projects.
> * `video/import/youtube-dl`: videos grabbed from youtube, a bit of a mixed bag
>   between "real" tv shows/movies and random stuff. Most of which we would want
>   to end up in Plex eventually, under one category or another
> * `video/import/automatic-ripping-machine`: subdirectories contain the
>   pre-processed and final video files of movies and tv shows. This is the
>   primary target of this project. Ideally we make a solution that can be
>   extended to the prior categories, but this is the one we actually want to
>   solve today.

Archivist goals:

> 1. Videos (tv shows & movies) are watchable from Plex
> 2. Transcoded and "raw" source files for a given show/movie are stored
>    together (making it easy to re-transcode in the future, or do fun things like
>    play DVD games via the raw files)
> 3. Video files are accurately tagged (e.g. what was the show, but also what was
>    the episode of the show)
> 4. Files are metadata-complete (tagging, subtitles, audio channels, maybe movie
>    posters, etc.)

The two priorities from the disc-ripping project govern here too:
**data integrity** first, **self-service by Will's brother** second. The server
and the discs are at his house; he inserts them and holds the cases.

## Decisions already made

Recorded verbatim where Will gave words, so they are not relitigated.

- **Our own tool, not FileBot** (2026-10-04): *"yes, let's build our own tool.
  It will go in a new repo."* Named **`reelbarrow`** (2026-10-05) — a
  wheelbarrow for reels. Asked first whether FileBot offers anything that
  cannot be attained independently — the answer, in *Why not FileBot*, was no.
- **A command run on a schedule.** A Kubernetes CronJob runs `reelbarrow
  file`. A plan the gate doesn't pass waits unfiled as a hard case, until
  a new rule or a source's new data lets a later run file it. See *The
  service*. There is no inbox and no review page: the case folder is the
  record of plans not yet carried out, and the CronJob's last success is
  what is alerted on.
- **Transcoding stays in ARM** (2026-10-03): *"I currently like having
  Transcode as part of ARM because it provides a way to surface to the user
  what's going on. The wasted time is currently not of concern, though maybe a
  project for the future - at which point we can build something different or
  contribute play-all identification upstream."* So the ingest consumes ARM's
  transcodes; it does not re-encode.
- **A raw copy that preserves menus is a requirement** (2026-10-03, *"Yes, this
  is a requirement."*), but DVD-to-ISO belongs to the disc-ripping project:
  *"Let's design for the present realities, but I'll take for the separate
  `disc-ripping` project the task of how to also rip DVDs to ISO."* The ingest
  files whatever raw form ARM produced and must not assume it.
- **Automation is binary, and a misfile is a bug** (2026-10-04): *"Either a
  thing is sufficiently trusted to be filed without human intervention or it is
  not. If, in the future, we find that something was incorrectly automatically
  filed, then that's to be treated as a bug in the system for us to patch. In
  our automatic filing, we're looking for "excellent" but not "perfect"
  certainty."* There is no trust ramp and no "confirm the first N discs" mode.
- **Choosing the best copy should be automatic, under strict rules** (2026-10-03):
  *"We need to be strict on those definitions though such that if a "best" can't
  be identified - then the fallback will be to ask."*
- **Tidy over hoarding** (2026-10-04): leftovers — duplicates, play-all
  transcodes, files not chosen, empty directories — are deleted once filing
  succeeds. *"We want to tend toward being tidy. I have a number of ZFS
  snapshots should the worst happen."* Verified: `rpool/storage/media` holds 96
  snapshots, hourly to 2026-10-03 22:00, monthlies back to 2021-01-10, and is
  replicated to mini-nas.
- **Portability over Plex-only** (2026-10-03): *"I've been wanting to be as
  complete as possible to preserve portability of moving to other players in
  the future."* Applies to sidecars and to how editions are named.
- **Editions must be verified, then filed portably** (2026-10-04): *"We need a
  way to verify before we go forward. And in the case of editions, we still need
  to file both to the file-system library in a manner that is
  future-portable."* Will has Plex Pass, which editions require.
- **Unnamed extras are acceptable for now** (2026-10-04): *"moving them to an
  `extras/` folder is sufficient. As long as we're not losing opportunity to
  access information (e.g. while the original disc is in hand), then it's a
  problem that can be solved down the road."* The folder was wrong: Plex
  doesn't read `extras/`, and of the 44 MKVs in the 2024 entries' `extras/`
  it showed none (measured 2026-11-11, *Use local assets* on). See the next.
- **Extras are named from TheDiscDB where it knows the disc, and filed by
  extra type** (2026-11-11): *"#3 where possible. When that doesn't work, #2 for
  the filename and #1 for the embedded-tags. In the future, we might do #4
  and maybe even contribute back to TheDiscDB."* Asked to choose among
  TheDiscDB, the film's ids only, an honest generic name, the case photo, a
  transcript, and the review UI. The layout is Plex's extra type folders,
  `Other/` for an unknown type, and an unmatched extra's file is named by the disc's
  volume label and the disc title's number: *"We'll need to check for the case of two
  discs having the same label (e.g. processing something like The Return of
  the King where there's multiple discs being merged together, and they might
  each have their own extra titles)"*. Refined on 2026-12-01 to 12-03, each
  in *Extras* under *Target layout*.
- **Plex and Jellyfin, not Kodi** (2026-12-03): *"we do not need to
  presently design for Kodi - let's focus on Plex & Jellyfin. If Kodi
  compatibility comes up, we'll launch a new project for it at that time."*
  What Kodi does with the layout is E52, for that project.
- **Third-party identification services are fine** (2026-10-03): *"I'm open
  using third party services to do media identification (Claude or others)."*
  Will has a Claude Pro subscription, not an API account.
- **The LLM is Claude, through a pay-as-you-go API key** (2026-10-05): *"LLM
  Provider: let's go with Claude."* then *"Claude: we can do a pay-as-you-go
  for now"*. Not `claude -p` on the Pro subscription, for the reasons in *The
  LLM*. The key goes in SOPS; set a spend cap in the Console.
- **A film already in the library is folded together with the new rip, keeping
  the best of each** (2026-10-05): *"In this case we're also seeking to keep the
  best version. The Shrek the Third case is tricky because the archive raw (iso)
  might be better, but the new transcode may be better (size does not
  immediately trump, when newer file formats are in play). We'd probably keep
  the newer transcode, as it follows our latest conventions. Maybe the two
  copies need to be folded together?"* See *Situation 9: folding into an existing
  entry*.
- **Two films on one disc are split in the library; the disc's raw and extras
  stay with the first** (2026-10-05): *"Two films on one disc: should end up
  split up in the final library. The raw file(s) and extras can stay with the
  "first" film."* The second film's folder points at them with a plain text
  file — Will: *"A symlink could work, but maybe a simple text file is
  sufficient."* See *Target layout*.
- **Scope** (2026-10-03): ARM's current output is today's goal; the
  `unidentified/` tree is *"the immediate next for us to solve"*, so the design
  must have a rough awareness of it.
- **A public repository under the MIT licence, versioned by semver releases**
  (2026-10-18). release-please cuts each release and Flux deploys it; deploying
  is a deliberate act rather than a side effect of every merge. See
  [releasing.md](releasing.md).
- **Dry run first** (2026-10-18), behind a flag; see *The service*.
- **Library names are ASCII** (2026-11-10), not Latin-1, asked on reviewing
  the first planner: *"Would/could this process be simpler and more portable if
  we did ASCII names only (rather than Latin-1)?"* `media/video` held no
  non-ASCII name when the charset migration was measured, and ASCII keeps it
  so; the reasons are in `reelbarrow.names`. ARM's hook on a job's `title` in the deployment
  folds to ASCII too, for consistency.
- **No ledger database: each filing's case is kept in the library**
  (2026-11-11): *"let's go with this reelbarrow-log-in-library-folder
  approach and jetison the database ledger."* A record of history is kept
  for two things: undoing a misfile, which needs what was deleted, and
  turning one into a regression fixture, which needs the evidence the gate
  passed on. Whether a unit was filed, the share says. A filing that fails
  part way stops and says what was and wasn't done: *"the most important
  thing for us to do is stop and state clearly everything that was done and
  everything that wasn't done. That way the user can resolve the situation.
  This is also why we have so many checks before doing a Writer operation -
  we're looking to minimize the chances of a partial filing."* See step 7 of
  *The service*.

---

## What exists today

### The handoff that is missing

| | audio | video |
|---|---|---|
| ARM writes to | `audio-rw/import` | `media/video/import/automatic-ripping-machine/completed/` |
| picked up by | beets-flask, 30 s debounce | **nothing** |
| reaches library | automatically | never |

Plex mounts `video/movies` and `video/shows` only, as read-only subPaths. `filebot` and `media-toolkit-webtop`
mount the whole video share; both are manual UIs. `import/` and the library are
on the **same share and dataset**, so filing is a `rename()` — instant and atomic,
no copy.

### The library's conventions

`/video/movies` holds 105 folders and `/video/shows` 10. Three generations of
convention coexist:

| era | example | tool | shape |
|---|---|---|---|
| 2013–2017 | `Shrek the Third (2007)/` | tinyMediaManager 2.x | `.iso` + `.m4v` beside each other, Kodi sidecars, `movieset-*` art |
| 2017 | `Pacific Rim (2013)/Pacific Rim (2013)/BDMV` | by hand | raw BDMV nested under the film's own name |
| **2024** | `Dredd (2012) {tmdb-49049}/` | FileBot `amc` + hand-moved raw | film, `extras/`, **`raw/`**, `movie.nfo`, `poster.jpg`/`folder.jpg`, `fanart.jpg`, `clearart.png`, `logo.png`, `disc.png` |

The 2024 shape is the one to continue. `/video/movies/.plexignore` and
`/video/shows/.plexignore` both contain `*/raw/`, so Plex never indexes a raw
folder. TV in 2024 is `Show {tmdb-N}/Season NN/Show - SNNEMM - Episode Name.ext`.

**What Plex actually consumes.** Both libraries use the modern agents
(`tv.plex.agents.movie`, `tv.plex.agents.series`). Of 96 movies, 91 are matched
online (`plex://` GUIDs) and 5 are local-only; 91 posters come from the agent and
one from a file on disk. Current Plex agents do not read NFO files. So the 2024
NFO and artwork sidecars exist for **portability**, not for Plex — which is
exactly why Will wants them.

### How FileBot was actually used in 2024

`/data` on the filebot PVC holds `history.xml` (363 renames, last 2024-08-05),
the `amc` task arguments, and a shell history. Together they show:

- `amc` ran with `--def artwork=y clean=y ignore=raw`. Raw folders were moved
  into `<film>/raw` **by hand** afterwards (`mv Skyfall/ /video/movies/Skyfall\ (2012)\ \{tmdb-37724\}/raw`
  and a dozen like it).
- ARM's `unidentified/` folders were **renamed by hand** to `Name (Year)` before
  `amc` could match them.
- **Every TV episode from disc was renamed by hand before FileBot saw it.**
  Witch Hunter Robin arrives in `history.xml` as `s01e01.mkv … s01e26.mkv`.
  FileBot matches *names*; it cannot tell `title_3.mkv` is episode 4, and its own
  forum says so ("FileBot has no possibly way of identify the files",
  <https://www.filebot.net/forums/viewtopic.php?t=9689>).
- Its NOVA matches from `youtube-dl` names were wrong often enough that seven
  were renumbered by hand (`mv "NOVA - S30E12.mp4" "NOVA - S31E3.mp4"` …).

That is the hand-holding Will remembers, quantified.

### Why not FileBot

Asked on 2026-10-04 whether FileBot offers anything that cannot be built:

| FileBot provides | Equivalent here |
|---|---|
| Lookups (TMDB, TheTVDB, AniDB, OMDb) | TMDB API (free personal key) covers film and TV; the library already keys on TMDB IDs. FileBot's licence does bundle TheTVDB access, which is otherwise paid — not needed. |
| Naming formats | String formatting, plus `ffprobe` for technical fields |
| Artwork, NFO | TMDB + fanart.tv (free personal key), and writing XML |
| History / revert | A case of each filing, kept in the library in the film's folder |
| Fuzzy matching of messy filenames | Its one real asset, and it matters only for the `youtube-dl` and legacy `import/` buckets. ARM supplies an IMDb ID, and TV needs content matching, which FileBot does not do. |

Licence at the time: US$8/year or US$80 lifetime. Not bought.

**TMDB's own data has gaps**, which shapes episode matching: of the 13 season-1
episodes of *The Sylvester & Tweety Mysteries* (TMDB `9867`), only 2 have an
English overview. Reference text has to come from several sources.

### What ARM knows, and where

ARM's SQLite database (`/root/db/arm.db`, on a node-local PVC on worker-1) is the
only place that knows, per job: `title`, `year`, `imdb_id`, `video_type`,
`label`, `disctype`, `crc_id`, `status`, `path` (the completed directory,
including any `_<stage>` suffix), and a `track` table holding **both** MakeMKV's
and HandBrake's view of every title. None of it is written next to the output.
The exporter copies what reelbarrow needs of it out as manifests (*The
manifest*).

- **`crc_id`** is pydvdid's CRC64 for DVDs. It is `None` for every Blu-ray job.
- **Who identified a job is in three sets of columns.** ARM's lookup, a hit in
  its CRC64 database (`identify_dvd`) or an OMDb/TMDB search (`update_job`),
  writes the `_auto` columns and sets `hasnicetitle`; the two hits write the
  same columns, so the database can't tell them apart. ARM's UI alone writes
  the `_manual` columns, and only the fields its form sets: the series route
  sets `title_manual` and `year` but not `year_manual`. The plain
  `title`/`year`/`imdb_id`/`video_type` are what ARM filed under. With
  `hasnicetitle` false, `title` is only the disc's volume label or a Blu-ray's
  embedded name. Of 103 jobs (2026-11-08), 28 have a `title_manual` and 8 no
  identification. **Read from 2.24.4's source.**
- **ARM copies an identity between jobs by volume label.** After its lookup,
  `job_dupe_check` (`main.py:116`) finds the successful jobs with the new job's
  volume label. When there is exactly one, it copies that job's `title`,
  `year`, `video_type`, and `hasnicetitle` over the lookup's. It writes no
  `_auto` or `_manual` column, and leaves `imdb_id` as the lookup found it. Volume labels
  are shared by different discs (`Sherlock` is on five successful jobs), so a
  copied identity is as good as the volume label match. Jobs 23, 27 and 61 have one:
  23 and 27 took job 5's corrected *The Rescuers (1977)*, with no IMDb ID.
  It is upstream code; the deployment doesn't patch it, and with
  `ALLOW_DUPLICATES` on, copying is all it does there.
- **`job_id` restarts at 1 if ARM's database is recreated; `stage` doesn't
  repeat.** ARM sets `stage` once per job from the clock in hundredths of a
  second. It was unique across all 103 jobs, and the `stage` in every
  `arm-job.json` (*The raw copy's record*) matched its job's (2026-11-08).
  ARM's web UI also writes its progress text into `stage` and commits it
  (`json_api.process_makemkv_logfile`) while a browser shows an MKV-mode
  rip. No job's was left that way (all 104, 2026-11-10), and such a value
  fails the manifest id's pattern, so the exporter skips the job rather than
  export it under a second id. In `backup` mode the same code raises
  instead, shown as the job's stage: `Unknown - 'NoneType' object has no
  attribute 'group'`.
- **The track table is not a reliable raw↔transcode map.** For job 21,
  HandBrake's track *N* is MakeMKV's track *N−1*, and the final `title_K.mkv`
  names follow neither cleanly. Nothing links a MakeMKV row to a HandBrake one,
  and their lengths for one title differ by seconds. Pairing has to be done by
  content, unless the raw copy's record maps the titles (below).
- **There is no completion hook, and no notification sees a job's end.** ARM
  calls `BASH_SCRIPT` with `$1=title $2=body` on every notification
  (`ripper/utils.py:88`), synchronously, logging and ignoring its exit status,
  and `arm-audio-handoff.sh` uses it by matching the message text. But ARM sets
  a job's final status after its last notification: `success` in `main.py`'s
  `else:`, after `main()` and its closing `notify_exit()` have returned, and
  `fail` after the fatal-error notification. A job abandoned from the UI is
  never notified. So a hook that reads the database never sees `success` or
  `fail`, which is why the manifest is exported by polling (*The
  manifest*). **Read from 2.24.4's source, not exercised.**
- **Pushover is wired** (`PO_USER_KEY`/`PO_APP_KEY`), so the brother already
  receives ARM's messages on his phone.

### The raw copy's record

ARM's database records a job's completed folder and never its raw one, nor
whether the copy is whole, nor which transcode each disc title became. The raw
folder keeps the name the job had when its rip started, while a job's `title` corrected
later renames only the completed folder, so nothing on the share ties the two
by name. The deployment patches ARM to record those facts as the job runs, in
ARM's own database, in a table of the patch's, `reelbarrow_raw_copy`, one JSON
document a job. The document is the manifest's `raw` and `titles` already, in
ARM's container's paths, each title also holding `handbrake_title`, the
number HandBrake and ARM's moves know it by and the patch's key for it. It may
also hold `thediscdb_content_hash`, TheDiscDB's content hash computed from the
disc as it was ripped, which the exporter moves into the manifest's `disc`.
The exporter translates the paths, drops that number, and checks the rest
against the model; it is the one contract, and the deployment repository's ARM
documentation describes how the patch keeps it. A site without the patch exports no `raw`, and
its raw folders are paired by structure and fingerprint. On a real job (104,
2026-11-09) the record appeared at the start of the rip with both checks
`not_run`, and ended with both `passed` and each transcode at its path.

Before the record, the patch wrote the same facts into each raw folder as
`arm-job.json`, from job 76 on. They were written afterwards for Blu-ray jobs
7, 8, 23, 25, and 27: the early folders that hold the whole disc and are
provably their job's. The deployment moves those into the table once, so a job's record is
in one place whenever it was ripped. A stamp still in a folder is superseded,
and nothing reads it.

What a manifest's raw-copy fields mean:

- **`raw.form`** is what the folder holds (*What a raw folder holds*):
  `bluray-backup`, `dvd-image` with its `image`, or `mkv-titles`.
- **`raw.check`** is the backup's two checks, each `passed`, `failed`, or
  `not_run`. `sizes` checks every Blu-ray clip against its `.clpi`, or a DVD
  image against its ISO 9660 volume size. `hashes` is MakeMKV's check of each
  file against the disc's hashes as it copied: the AACS content hash table's
  checksum of each piece of each clip, which catches a clip of the right
  length whose bytes were misread. The copy is whole when both passed.
  When either failed, `raw.problems` says how, and the job failed before
  transcoding. Both are `not_run` when the job died or was abandoned
  mid-backup, so the copy is partial. A copy recorded afterwards has `hashes`
  `not_run` for good: its sizes could be checked again, MakeMKV's hashes
  can't, as the result wasn't kept and the backup is decrypted. Such a copy
  is filed as whole as far as can still be known: `sizes` passed and
  `hashes` didn't fail (Will, 2026-12-11), its checks kept in `disc.json` as
  they are, so a later copy checked whole can be preferred.
- **`titles`** traces each title from the disc to its transcode, keyed by the
  disc's own number for it. A DVD's are its `disc_title`s, which open the title
  in the image directly (`HandBrakeCLI -i <iso> -t <disc_title>`), for the
  titles MakeMKV extracted, those of the deployment's `MINLENGTH` or more
  (a minute from 2026-12-08, seven minutes before) and not every title on
  the disc; `extracted` is its MKV in `titles/`, whose `_tNN` is neither
  number, since MakeMKV counts only the titles it kept. A Blu-ray's are its
  `playlist`s, for every title HandBrake was given, skipped ones included,
  since its transcodes are made from `BDMV/` directly. Lengths can't recover a
  Blu-ray's: four of job 79's featurettes come in variants 1–3 s apart that
  share 99–100% of their clips, and nearest length paired `title_76` with the
  playlist that made `title_84` (E34). `titles` holds no length: MakeMKV's
  duration counts each kept cell in whole seconds of the IFO's clock, up to a
  second a cell short of what plays (E33), and a length is read from the raw
  copy.
- **A title's `transcode`** is the file where ARM put it, recorded as ARM moves
  it. In `completed/` every transcode keeps its `title_N.mkv` once the
  deployment's patch for it is in (2026-10-26): flat for a series, and for a movie the title ARM took for the
  feature sits above `extras/`, the rest inside it. That placement is ARM's
  guess, from HandBrake's main-feature flag or the largest file, and is often
  wrong on a bonus disc; the feature is decided here. Earlier jobs (25, 27,
  78, and 79) renamed it `<Name (Year)>.mkv`. Which title that was is ARM's
  own record: the HandBrake track it marked `main_feature`. The record names
  that file its transcode.
- **A title with no transcode** says why in its `reason`:
  - `played_by_kept_titles`: ARM chose not to transcode it because titles it
    kept already play it. They are compared by what each plays from the disc
    (a Blu-ray playlist's clips and times, a DVD title's cells) at 99%
    coverage.
  - `not_extracted`: a DVD title MakeMKV listed and did not save.
  - `short_and_unlabelled`: a title under seven minutes on a disc TheDiscDB
    knows, which labels it as nothing to keep. It is unlabelled, or labelled
    `Other` (TheDiscDB's type for menus, logos, and region notices). It is a
    menu loop or a stinger. Nothing plays such a title, and the manifest says
    nothing does.
  - `stills`: a DVD title of still pictures, a gallery or a text card. The
    disc holds each picture for as long as it says, so MakeMKV lists the title
    at that length, but its MKV holds a frame for each cell, a fraction of a
    second, which HandBrake skips as too short. Its MKV holds no more than a
    25th of a second for each of the title's cells (E65). A title of stills
    whose record says nothing, from before the deployment recorded the reason,
    is told so by the planner, by the same measure, and `disc.json` records
    it as `stills`.

  A title's absence is then neither a failed transcode nor an incomplete
  copy.
- **A whole**, a title that two or more disjoint others play between them,
  carries those `parts`, each with `start`, the second of the whole at which it
  begins, in the playback time its transcode's chapters keep, a DVD's as a
  Blu-ray's (*Situation 9*), and `interleaved`. A series keeps the parts, so a
  play-all is skipped. A movie disc keeps a whole whose parts follow one
  another with a chapter at each join, a documentary in parts, and skips the
  parts; its transcode has a keyframe at each chapter, so a part can be cut
  out at `start` without re-encoding. Interleaved parts, featurettes cut into a
  film, are kept and the whole skipped. Which side was kept is which side has
  no `reason`. A series ARM filed as a movie therefore arrives as one long
  file, and `start` is where to split it.
- **What plays a title not transcoded is said once.** A whole's own `parts`,
  or the whole a part is in, say it; otherwise `played_by` names the title it
  repeats: a copy, a shuffle (one of many playlists a disc offers an episode
  as, its clips in different orders, only one in order), or a title inside a
  kept whole that isn't one of its parts. What it names may be played by others in turn, as a
  shuffle of a play-all is by the play-all's episodes; every chain ends in
  titles kept, and the model refuses a manifest where one doesn't.
- **`raw.titles_compared`** is `true` when the titles were compared for those
  that repeat others, so a title that is no whole and has no `reason` repeats
  nothing. It is absent from a job from before job 83, one that ended before
  transcoding began, or one whose disc structure couldn't be read, which
  transcodes every title. None of those says nothing repeated.
- **Title numbers** are named for their numbering: `disc_title` or `playlist`,
  the disc's own. HandBrake's numbering, the *N* of `title_N.mkv`, stays inside
  the exporter: the transcode's path replaces it.

Manifests exported from real records are test fixtures, one folder per situation in
`tests/fixtures/manifests/`, each holding the exporter's input from ARM's
database (`arm-db.json`) beside its output (`manifest.json`), with a test
holding each rule above against them. A change to the record brings a
fixture.

### What a raw folder holds

- **A Blu-ray:** the full backup, decrypted, `BDMV/` with the AACS data moved
  aside into `MAKEMKV/`. MakeMKV does that for every decrypted backup,
  keeping there what decryption removed so it can rebuild the original disc
  from the backup (its author, <https://forum.makemkv.com/forum/viewtopic.php?t=22790>).
  It is harmless to reelbarrow and to players, which read `BDMV/`, and the
  folder is kept with the backup.
- **A DVD from 2026-10-21:** `<folder>.iso`, the whole disc decrypted, menus
  and short titles included, and `titles/`, the titles of `MINLENGTH` or more
  (a minute from 2026-12-08, seven minutes before) that MakeMKV extracted
  from the image and HandBrake transcoded. The image is a
  superset of `titles/`. On job 76 all seven extracted MKVs matched in size the
  ones the job before extracted from the disc, and the one pair hashed stream by
  stream was identical. No pack in the image
  carried a CSS scrambling flag, though whether that disc is CSS-protected isn't
  established.
- **A DVD from before, or from a site without the patch:** per-title MKVs of
  seven minutes or more at the folder's top level, with no menus and no short
  titles (`raw/The-Hallelujah-Trail/B1_t00.mkv`). ARM `2.24.4` backs up the
  whole disc only for a Blu-ray (`makemkv.py:753`).

The ingest files whatever raw form arrives and must not assume one.

---

## What is waiting

### ARM's current output — the fixtures

These are the acceptance tests. Each row is what the ingest must conclude; the
evidence is in *The situations*. "Leftovers" means deleted once filing succeeds.

| ARM output (under `completed/`) | jobs | expected outcome |
|---|---|---|
| `movies/The-Hallelujah-Trail (1965)_178824223068` | 18 ok; 15–17 failed | **review**: the feature runs 155.5 min against TMDB's 165 (`23194`), −5.7%, outside the runtime bar (E38). Otherwise film → `The Hallelujah Trail (1965) {tmdb-23194}`; raw `raw/The-Hallelujah-Trail/B1_t00.mkv`, its pairing within 0.13 s; leftovers: jobs 15–17's three empty completed folders, each planned **automatic** by its own manifest (*Confidence*, a failed job's folders), and their `transcode/` twins, which no manifest names, left for [superseded-sources](../todos/superseded-sources.md) |
| `movies/Those-Daring-Young-Men-…-Jalopies (1969)` | 34 | **auto**: film only, → `Monte Carlo or Bust! (1969) {tmdb-38792}`, TMDB's English name, the disc's being the US release's (Will, 2026-11-10: *"Sure, I'll accept the English title on this one."*); raw `raw/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies/B1_t00.mkv`; the job's emptied folders are leftovers (E38). **Filed**, by one deliberate run of `reelbarrow file` (E49). Its files having left `import/`, its manifest plans nothing left, gone: it was filed before the case folder held filings (E62, *Nothing left*) |
| `movies/The-Great-Race (1965)` | 29 | **auto**: film + 1 extra, → `The Great Race (1965) {tmdb-11575}`. `extras/title_2.mkv` → `Other/THE_GREAT_RACE_B2_t01.mkv` by the fallback, since there is no content hash to ask TheDiscDB by. Both raw MKVs go to `raw/THE_GREAT_RACE {dvd-a494aa5091babe0b}/`, each paired with its transcode (E56). **Filed** (E63) |
| `movies/The-Polar-Express (2004)` | 25 ok; 24 and 26 abandoned by hand | **auto**: film + 3 extras by the fallback, two of them play-alls of featurettes too short for ARM to transcode alone. The raw copy is the complete backup the manifest records, in `raw/The-Adventures-of-Mary-Kate-and-Ashley--…` (14.3 GB), the name job 24's misidentification gave it; its `hashes` is `not_run`, its record written afterwards. Pairs by the manifest's titles and each video's length (E59). `raw/The-Polar-Express`, a 0.4 GB partial, is job 26's, which no manifest names, so it is left for superseded-sources. **Filed** (E63) |
| `movies/Field-of-Dreams (1989)` | 30, 31 — **both failed**; file recovered by hand | **review**: no successful job vouches for the file. Two raw copies whose video hashes match (disc-ripping, 2026-09-20): keep one |
| `movies/Field-of-Dreams (1989)_…` | 60 ok, 120 ok (a DVD image); 119 failed | **review**: each disc holds an 88.8-minute title beside the feature, 4:3 with 31 chapters. It is a documentary, not another cut: 0.3% of its audio is the film's, and its frames are interviews (E67). TheDiscDB doesn't know the disc, so nothing says it isn't a second film, and it goes to review. Job 120's image pairs and passes its checks, and its plan is held by that title alone. Job 119's backup failed its `sizes` and named a raw folder ending in a space, which ARM's `mkdir` failed on, so it never was; the folder its parent's listing lacks is missing, and its empty completed folder is a failed job's leftover (E68) |
| `movies/Shrek-the-Third (2007)` | 28 | **fold** (situation 9): ARM's AV1 transcode replaces the 2013 `.m4v`; the 2009 `.iso` is kept as raw and ARM's five per-title MKVs are leftovers, because the ISO is a decrypted superset of them (measured); the folder gains `{tmdb-N}` and fresh sidecars. Automatic only if every fold rule in *Confidence* holds |
| `movies/Robin-Hood (2010)` | 35, and 88 (a DVD image of the same disc) | **review** for edition names: two cuts, verified as one film (situation 5), the 140.5-minute cut sharing 94.9% of its audio with the 155.9 (95.3% on 88's transcodes, E67) |
| `movies/Robin-Hood (2010)_178999705941` | 36, different `crc_id` | **review**: a bonus disc whose 62.7-minute documentary ARM named `Robin-Hood (2010).mkv`; it and two featurettes → Robin Hood's extras, and the documentary's three parts, also transcoded, are leftovers (*Title identity* 4) |
| `movies/The Rescuers (1977)_178961349896` | 27; 5, 7, 8, 23 earlier | two films on one disc (situation 6), split: the feature, the raw disc and the three extras → *The Rescuers (1977)*; `title_71` → *The Rescuers Down Under (1990)* with a pointer file. ARM never identified the second film, so it files automatically only if its identity meets the bar (transcript + runtime), else review. The four other raw backups are the same disc and are leftovers |
| `movies/Around-the-World-in-80-Days (1956)` | 39 and 123 (disc 1, the second an image), 48 (disc 2) ok; 40–42 (disc 2) failed empty | **review**: one film split across two discs (situation 4). Disc 1's feature runs 112.7 min and disc 2's 69.1, together 181.8 against TMDB's 182 (E62). Each disc fails the runtime bar alone, which is review until situation 4 is planned ([hard-movie-cases](../todos/hard-movie-cases.md)) |
| `tv/The-Sylvester-and-Tweety-Mysteries (1995-2002)` (+ two `_<stage>` siblings) | 21 (D1), 22 (D2), 33 (D2 again) | **auto** if the episode matcher meets the bar, else review: S01E01–E13; both play-alls dropped; job 33's six files are byte-identical duplicates of job 22's |
| empty: `An-American-Tail…`, `Le Mans (1971)`, `Around-the-World…_<stage>`, `The-Sandlot…`, `Pinky-and-the-Brain (1995-1998)`, `The Rescuers (1977)_177666019980`, `Field-of-Dreams…_178986306879`'s | failed 2, 6, 19, 40–42, 45, 46, 73, 114, 117, 118 | **auto**: each completed folder, empty, deleted (E55); 117's and 118's raw folders too (E62). **Deleted** (E63), as were the empty folders of jobs 15–17 (*The Hallelujah Trail*, above), and each now plans nothing left, gone. Their `transcode/` twins and empty `raw/` folders, which no manifest names, are left for superseded-sources |
| failed, a file left | 31 (`raw/Field-of-Dreams_178986306879/A1_t00.mkv`, 6336 s); 38, whose folder job 50 filled | **review**, on the job's state: a file is never a leftover by its job failing |
| succeeded, nothing left | 3 | **review** until related copies: its one survivor, `raw/Le Mans_177654944116/B1_t00.mkv`, is the size of job 61's raw copy of the same disc (CRC64 `d9a43894ee1dbac3`), which size can't decide |
| DVD images, from 2026-10-21 | 76, 77, 87–92, 105, 119, 120, 123–140, 164 | each image's raw copy, folder, and pairing checks pass (E65); 119's raw folder was never made, and its empty completed folder was deleted by its own plan (E68, E70). 164, *The Princess Bride*'s 2001 special edition, is the first image TheDiscDB knows with extras: against an empty library it files automatically, its two featurettes and its trailer named and folded by their labels into `Featurettes/` and `Trailers/`; the library holds a 2013 entry for the film, so it reviews on `library` until [library-reconciliation](../todos/library-reconciliation.md) weighs them (E70). **auto**: 127 (*The Shack*, whose titles' frameless cells MakeMKV left out), 135, and 143 (*Dust to Glory*, ripped since). **Filed** (E69). **review** for the rest, each on a check of its own: a whole kept beside its parts (131, *Willy Wonka*'s play-all, [hard-movie-cases](../todos/hard-movie-cases.md)), the library holding the film already (105, its fold, and the films filed from their MKV-era rips), its kind (*Pinky and the Brain*, 138 unidentified), runtime, or a title as long as a film. 139 (*Duel*) holds a title of stills, recorded by nothing, which the planner tells |
| films with extras, from 2026-10 | 43, 47, 55, 56, 62, 68, 79, 121 | **auto** (E58, E62): a DVD's film and its extras by the fallback, or a Blu-ray's with TheDiscDB's labels (79's eight, *Downton Abbey*; 121, *Across the Spider-Verse*, film only). **Filed** (E63), and each now plans nothing left, filed |
| `movies/Downton-Abbey--A-New-Era (2022)` | 78, re-encoded 2026-12-11 | **review**: its disclaimer card, `00010.mpls`, one clip played as about forty stretches, came out of HandBrake 5.5 s long against 330.3 s predicted, so it isn't paired (E61). It is a title ARM shouldn't have kept; [hard-movie-cases](../todos/hard-movie-cases.md) |
| `movies/Spider-Man--Into-the-Spider-Verse (2018)` | 113 | **review** on runtime, 105.4 min against TMDB's 117 (−9.9%). The disc splits the film: ARM kept its body (`00001.mpls`) and its two end-credits variants (`00247`, `00248`), and recorded the whole (`00249.mpls`, 116.8 min), which TheDiscDB labels `MainMovie`, as played by them. The feature as a whole and its parts is [hard-movie-cases](../todos/hard-movie-cases.md)' |
| `completed/Everything Everywhere All At Once {av1,h264}.mkv` | none — hand encodes, 2024-02 | not ARM output; leave for the backlog. Job 122, its Blu-ray, failed mid-backup: **review**, on its state |
| `movies/Everything-Everywhere-All-at-Once (2022)_…` | 125 | **auto**: film + 8 extras by TheDiscDB's labels, among them a 40.8-minute making-of that shares 1.2% of its audio with the film, 30 s it quotes (E67) |

### The backlog, roughly

Will asked for rough awareness only (2026-10-03); it is the next project.

- `completed/unidentified/`: **180 entries, 154 holding no files at all** —
  skeletons of failed or already-filed jobs. 25 hold ~150 GB of 2024-era
  transcodes with volume labels as names (`DVD_VIDEO_170762049617`, `X2_DISC2`,
  `PRE0NNW1`, `MUMMY_ULTIMATE_BD_COLLECTION`, two Pirates of the Caribbean
  spellings…).
- `raw/`: **181 entries, 101 non-empty, 2.14 TB** — most of the backlog's
  substance. Many are Blu-ray backups whose transcode was filed by hand in 2024
  without its raw (Alien ×5, the Dark Knight trilogy and its bonus discs, Firefly
  D1–D3, Howl's Moving Castle…); some were never transcoded.
- `raw/` also proves how much re-ripping happened: `LOGICAL_VOLUME_ID` has 48
  suffixed siblings, `Puccini_-_Manon_Lescaut` 49, `Dune` 9 — almost all empty.

The design below is built so that the backlog is a *source*, not a special case.
It gets the same analysis, identity, and filing. It has no ARM manifest, and a
person supplies a name where ARM had none.

---

## The situations an ingest must tell apart

Will named three on 2026-10-03; the evidence turned up six more. Each is
something that has actually happened on this share.

| # | situation | example | how it is recognised |
|---|---|---|---|
| 1 | **the same disc ripped again** | Tweety D2 (jobs 22, 33); Rescuers ×5; Hallelujah Trail ×4; Field of Dreams ×2 | same disc identity |
| 2 | **a film plus its bonus disc** | Robin Hood job 36; Dark Knight bonus discs in the backlog | same film, different disc identity, no title of the film's runtime |
| 3 | **a TV season across discs** | Tweety D1, D2 | same series, different disc identity |
| 4 | **one film split across discs** | Around the World: disc 1's feature runs 112.7 min and disc 2's 69.1, together 181.8 against TMDB's 182 (E62) | each disc's feature far shorter than the film's runtime, a "disc 1" name, and the discs' features summing to it. Until every disc is ripped, a hold |
| 5 | **two cuts of one film on one disc** | Robin Hood job 35: 155.9 min and 140.5 min | audio of the shorter is found, in order, inside the longer |
| 6 | **two films on one disc** | The Rescuers job 27: `title_71` is *The Rescuers Down Under* | two feature-length titles whose audio does not overlap at all |
| 7 | **a misidentified disc** | job 24 named The Polar Express "The Adventures of Mary-Kate and Ashley" (D12 in disc-ripping) | the runtime check; disc identity shared with a correctly named job |
| 8 | **a play-all title** | Tweety: 168.8 min on D1, 105.7 min on D2 | the manifest's titles, compared; without that, length ≈ sum of the others, *and* every episode's audio is found inside it |
| 9 | **already in the library** | Shrek the Third | the target folder exists |

Underneath all of them: **`title_N` carries no identity.** Re-ripping Tweety D2
renumbered every title (`title_4`→`title_5`, `title_1`→`title_0`,
`title_3`→`title_4`, `title_5`→`title_1`, `title_0`→`title_3`), and on D1 the
true order was E5, play-all, E1, E2, E3, E4, E7, E6, E8. Directory names carry an
`_<stage>` suffix that records when a job ran. Neither may be used as evidence of
what a file contains.

### Correction: the Rescuers "duplicate"

Earlier versions of this design said a Blu-ray
"presents the feature through two playlists", that the 1,719 MB `title_71` was the
same film as the promoted 1,435 MB feature, and that *"at a fixed CRF a 20% larger
file means more retained detail, so … the better encode is the one filed as an
extra."* The 2026-10-03 session went further and, from mismatched frames at 0:45
and 73:20, called `title_71` a localisable version with credits moved to the end.

**Both were wrong.** Transcribing the same moments of each file
(2026-10-04) gives Miss Bianca at the Rescue Aid Society in the feature at 10:00,
and *"Okie dokie… grab on"* and *"a lovely lady's purse"* in `title_71`. Its
opening is an Outback landscape and its credits name Michael Kelly, editor of
*The Rescuers Down Under* (1990, 77 minutes — the name read off the physical
case during D12 in disc-ripping, then wrongly applied to the Polar Express disc
that had been put in it). The 35th Anniversary disc carries both films. An audio
fingerprint comparison finds 0.0% overlap, the same as two unrelated films.

The lesson that matters for the design: **two titles of near-identical length
told us nothing, and file size compares encodes only of identical content.**
Content comparison is the only safe test.

### Situation 9: folding into an existing entry

Shrek the Third is the worked example. The library entry (2013–2017) holds a
7.2 GB `Shrek the Third (2007).iso`, a 1.07 GB `.m4v` (tinyMediaManager tags it
`h264-480p AC3-6ch`), a trailer, and two generations of sidecars. ARM job 28
produced an AV1 transcode, four extras, and five per-title raw MKVs.

Measured 2026-10-05:

- **The ISO is the same disc content as ARM's rip, and a superset of it.** It
  mounts as UDF with volume label `SHREK_THE_THIRD`, which is ARM's label for
  job 28. Its long titles match ARM's MakeMKV tracks one for one:

  | ISO title (lsdvd) | ARM track |
  |---|---|
  | 10:40.9, 2 ch | 640 s, 1 ch |
  | 9:54.6, 2 ch | 594 s, 1 ch |
  | 1:32:36.7, 19 ch | 5549 s, 18 ch |
  | 9:23.3, 2 ch | 562 s, 1 ch |
  | 18:24.6, 4 ch | 1102 s, 3 ch |

  MakeMKV drops the trailing stub chapter, hence one fewer each. The ISO also
  holds 34 shorter titles and the menus, which ARM's rip discarded.
- **The ISO is decrypted.** The 1 GB main-feature VOB decodes end to end with two
  warnings at its first GOP, and a frame at 5:00 is a clean picture.
- **pydvdid cannot confirm it.** The ISO's CRC64 is `413bb4d303e0a872` against
  ARM's `1e6b40d952fd6649`. pydvdid hashes file timestamps, and every file in
  the image is stamped 2009-12-29 19:38 — the night the image was made, not
  the disc's mastering date. **A re-authored image will never match a pressed
  disc's CRC**, so for images the identity check has to be structural, as above.
- **The IFO's lengths run 0.1% short on NTSC.** An NTSC DVD's IFO counts 30
  frames to each second of its timecode while the video runs at 30000/1001, so
  what lsdvd prints, the table above included, is short of what plays: 5.1 s on
  the feature. `reelbarrow.analysis.dvd` scales to playback seconds, and so
  every DVD length reelbarrow compares is in those. Against the scaled lengths,
  ffprobe's durations for job 28's five raw MKVs are each 0.50 s shorter, the
  0.5 s stub chapter MakeMKV dropped from each, and job 76's seven agree with
  its image within 0.06 s, or 0.50 s on the one whose stub was dropped (E31).
  Chapter by chapter it is closer still: MakeMKV's chapters start within
  0.10 s of the image's, on job 76's two-hour title and job 28's feature, and
  HandBrake's within 0.21 s, where IFO time drifts to 7.7 s and 5.0 s by the
  last chapter (E32). An MKV left with one chapter lists none. The table above
  sets lsdvd against ARM's track table, which is no MKV's length: 5549 s for a
  feature whose MKV runs 5561.8 s. *Confidence* compares the MKVs themselves.

So the fold is: ARM's transcode becomes the film (Will's call: newer, current
conventions); the ISO becomes `raw/SHREK_THE_THIRD […]/`; ARM's five raw MKVs
and the old `.m4v` are leftovers; the trailer goes to `trailers/`; the old
sidecars are replaced by a fresh set; and the folder gains `{tmdb-N}`.

**Plex keeps watched state and ratings** when an item's folder is renamed and
its file replaced, provided the old folder is scanned too (E48). Scanned at
its new folder alone, the item holds both paths, the old one gone from disk;
scanning the old folder as well drops it, and the item keeps its play count,
rating and Plex's match. So a fold that renames a folder asks Plex to scan
the folder's old path as well as its new one. Every legacy title re-ripped
goes through this.

---

## Identity: what is this disc, and what is this title

From whatever arrives to a filed or reviewed plan. Each box's rule, and its
threshold, is in the section it names; *Confidence* holds the bars.

```mermaid
flowchart TD
  arm["ARM job: its manifest, completed/ and raw/<br/>by the paths it records"]
  backlog["Backlog folder: no manifest,<br/>a name supplied by hand"]
  raw{"What raw is there?<br/>What a raw folder holds"}
  arm --> raw
  backlog --> raw
  raw -->|DVD image, recorded| pIso["Pair by the manifest's titles,<br/>confirmed by the image title's chapters"]
  raw -->|DVD MKVs, not recorded| pMkv["Pair each transcode with its source MKV:<br/>equal length and chapters"]
  raw -->|Blu-ray BDMV| pBd["Pair by the manifest's titles;<br/>else predicted length, one to one"]
  raw -->|none usable| pNone["Nothing to pair:<br/>the transcode is the only copy"]
  pIso -.->|image unreadable| pMkv
  pIso & pMkv & pBd -.->|ambiguous| pFp["Pair by fingerprint;<br/>shared audio goes to review"]
  roles["Each title's role, Title identity:<br/>hash duplicate, whole or part, other cut, other work, extra"]
  pIso & pMkv & pBd & pFp & pNone --> roles
  disc{"Which disc? Disc identity"}
  roles --> disc
  disc -->|its structure kept, or recorded| dHash["TheDiscDB's content hash:<br/>as ripped, or from the raw copy"]
  disc -->|a DVD as MKVs, unrecorded| dDvd["crc64 from the manifest"]
  disc -->|no raw| dNone["none: the work's identity stands alone"]
  work{"Which work?"}
  dHash & dDvd & dNone --> work
  work -->|film| film["IMDb ID or the supplied name to TMDB:<br/>one disc title within 3% of its runtime"]
  work -->|series| series["transcripts to the episode matcher,<br/>and an independent signal"]
  film -.->|no title near the runtime| bonus["a bonus disc? review"]
  film -.->|the feature far short| split["one film across discs: hold"]
  gate{"Gate: Confidence"}
  film & series --> gate
  gate -->|every decision meets its bar| filed["file"]
  gate -->|any falls short| review["review the whole plan"]
```

The raw copy is needed only to pair, to place wholes and parts by structure, and
to identify a disc no ARM job vouches for. Where it is missing, each of those
falls back as the chart shows, and the work is identified from its transcodes
alone. A DVD job whose raw copy is recorded and which has transcodes had a
complete image when it ran, since a backup that fails its check stops the job
before transcoding.

### Disc identity

**A disc is known by [TheDiscDB](https://thediscdb.com)'s content hash**
(Will, 2026-12-03, choosing it over reelbarrow's own ids: *"A migration is
acceptable. We're still forming the system, now is the time to build the
right thing."*). It is TheDiscDB's lookup key, so the identity that names a
disc is also what finds its entries' TheDiscDB labels there (*Extras*). The
*optical-disc-manifest* specification, section 4.1
(<https://github.com/TheDiscDb/optical-disc-manifest>), defines it: MD5 over
each media file's size as an 8-byte little-endian integer, ordered by bare
file name, the media files being a Blu-ray's `BDMV/STREAM/*.m2ts` or a DVD's
`VIDEO_TS/*.VOB`, `.IFO` and `.BUP`; 32 uppercase hex digits.

It is had two ways, and where both are, they must agree or the plan goes to
review:

- **As ripped**: the deployment's ARM patch computes it while ARM's identify
  step has the disc mounted, for every rip method, and records it in the raw
  copy's record; the manifest carries it as `disc.thediscdb_content_hash`.
  Jobs from before the patch (to job 109) have none, and none is
  backfilled (Will, 2026-12-04: *"no need for us to do a backfill then"*).
  The hash from the raw copy is the same value and the same TheDiscDB key,
  and a backfilled one would pass for a hash taken as ripped.
- **From the raw copy** (`reelbarrow.analysis.content_hash`, recorded by
  `reelbarrow analyse` as a raw folder's `disc`): a Blu-ray backup's from
  each `.clpi`'s packet count, 192 bytes a packet, so a partial backup gives
  its whole disc's; a DVD image's from its own directory, UDF first as
  players and libdvdread read it, ISO 9660 for an image without UDF; a
  `VIDEO_TS` folder's from its files. MakeMKV writes an image's directory
  first, so a partial image also gives its whole disc's hash (shown on a
  synthetic image cut short, not yet on a real one).

**ARM's CRC64 stands in only for a DVD with neither**, one ripped to MKVs
alone before ARM recorded the hash: its `VIDEO_TS` sizes weren't kept, and
nothing on the share can recompute either id for it.

**An image gives its disc's CRC64 too** (`reelbarrow.analysis.crc64`), which
is how a DVD ripped to MKVs alone is found to be a filed image's disc. pydvdid
hashes each `VIDEO_TS` file's time, size, and name, then the first two IFOs,
and MakeMKV's image keeps the disc's own directory. Recomputed unmounted, each
of the share's 45 readable images with a CRC64 recorded by ARM gives exactly
it (E74). It proves two copies are of one disc, never that they aren't: an
image re-stamped when it was made, as the 2009 Shrek ISO was, gives another
(E24). So it is evidence to delete by, and no name for a disc.

| measured on the share, 2026-12-03 | |
|---|---|
| the 87 Blu-ray backups | 74 discs, exactly as the nav hash this replaced divided them. The 13 partial copies give their whole twins' hashes: the 0.4 GB `raw/The-Polar-Express` joins the misnamed Mary-Kate folder, and the partial Scott Pilgrim, X-Men, and Downton Abbey copies join theirs. On all 74 whole backups every clip's `.clpi` agreed with its `.m2ts` |
| 158 DVD images | 133 hashed. 5 list some IFOs and BUPs a few sectors longer in ISO 9660 than in UDF, whose sizes equal what each IFO records of itself, so UDF is read. 18 are Blu-ray images, UDF 2.50 alone, not read here; 2 begin with no file system. None of those 25 is in ARM's `raw/` |
| in TheDiscDB | 42 of the 74 Blu-ray discs and 3 of the images; none of the fixtures table's discs. 26 more images are of films TheDiscDB lists on DVD, other pressings presumably: matching by the film and its disc titles' lengths would try them, and isn't done (*Extras*) |
| as ripped (E60) | jobs 110–113, four Blu-rays, and job 120, a DVD image: each hash ARM recorded at insert equals the one computed from the raw copy, a partial backup's (job 112) included |

Not used, each for a reason measured:

- **libdvdread's disc id** (TheDiscDB's `dvd-disc-id`, MD5 of the first
  IFOs): two images of each of Robin Hood's discs, one content hash apiece,
  have different ones.
- **`CERTIFICATE/id.bdmv`**: three different Dark Knight bonus discs share
  one; several discs lack it.
- **A hash over every file's path and size** (TheDiscDB's `matrix256`):
  MakeMKV's decrypted backup moves the disc's `AACS/` into `MAKEMKV/`
  (*What a raw folder holds*), so no backup matches the disc's.

A hash of sizes alone could in principle be shared by two discs; none of the
share's 74 Blu-ray discs share one. **The identity doesn't say whether a
copy is whole**, as computed from the `.clpi` records it is the same for a
partial copy: that is `raw.check`'s `sizes`, every clip against its
`.clpi`, for a copy ARM recorded, and for one from before the record, the
same measure taken from the share (*Partial Blu-ray copies*, in
[superseded-sources](../todos/superseded-sources.md)). *Confidence*'s
best-copy rule reads it.

### Title identity — four tools, each measured

**1. Exact duplicate: each stream's packets hashed.** `ffmpeg -map 0:V
-map 0:a? -map 0:s? -c copy -f streamhash -hash sha256`, one SHA-256 for
each stream. All six Tweety D2 titles' video streams hash identically
across jobs 22 and 33 despite different numbering; Field of Dreams' two
jobs did too (both measured by MD5, E20). SVT-AV1 under ARM's preset is
deterministic for identical input, so equal video hashes mean the same
picture, and every stream's equal, interchangeable files. SHA-256 is
reelbarrow's one hash, as its case names and the manifest's are, though
MD5 is faster in ffmpeg on the share's node, whose CPU has no SHA
instructions: 40% over SMB, a cost taken once a file (E72). TheDiscDB's
content hash is the one MD5, being TheDiscDB's.

**2. Same work, different work, or an edit of it: audio fingerprint alignment.**
Chromaprint (`fpcalc -raw -length 0`) over each file's first audio track at
11,025 Hz mono, then map every 15-second window of the shorter onto the longer by
voting on frame offsets (`reelbarrow.analysis.alignment`).

| pair | coverage of the shorter by the longer |
|---|---|
| Robin Hood 140.5 min cut vs 155.9 min cut | **94.9%**, offset rising 0 → +15.5 min across ~15 inserted passages, with four scenes reordered |
| Rescuers `title_71` (77:07) vs feature (77:12) | 0.0% |
| control: either Robin Hood cut vs Rescuers `title_71` | 0.0% |
| control: Rescuers feature vs either Robin Hood cut | 0.3% |

The 0.3% is a single window, and it is silence: the Rescuers feature's silent
first 15 seconds against the silence that ends either cut. Silence matches
silence and says nothing about identity, so one matched window is noise and a
gate sits well above it. Past that the separation is total, which is what makes
it usable as a gate. The unmatched windows in the Robin Hood pair are the
15-second slices straddling an edit. It works across codecs, so it also pairs a
transcode with its raw source (AC3/DTS vs Opus), and it proves a play-all
contains each episode.

On the share's titles of 40 minutes or more beside the feature (E67), it
separates the same way:

| title beside the feature | coverage of the shorter by the longer |
|---|---|
| Robin Hood's two cuts, jobs 35 and 88 | 94.9%, 95.3% |
| Mad Max, jobs 67 and 137: one cut twice | 99.8% |
| Everything Everywhere's making-of, job 125, 40.8 min | 1.2%: two windows, 30 s of the film it quotes |
| Field of Dreams' documentary, jobs 60 and 120, 88.8 min | 0.3%: one window |
| *The Rescuers Down Under*, job 27 | 0.0% |
| Around the World's eight long extras, Cowboy Bebop's two long titles | 0.0% |

**Low coverage doesn't tell an extra from another film.** Field of Dreams'
documentary and *The Rescuers Down Under* both share nothing of their
feature's audio. Coverage says a title isn't another cut. Whether it is
another film needs a second signal (*Confidence*).

**A fingerprint is trusted only once its length matches its container's.**
Two of the four fingerprints the table was first measured on came back short
through `kubectl exec`: the Rescuers feature by 224 s and the 140.5-minute cut
by 154 s. The figures above are from complete fingerprints taken inside the pod
(E30). fpcalc cannot catch a short read itself, because the duration it reports
is the container's, not what it decoded. The frame count can: a complete
fingerprint of *s* seconds has exactly ⌊(11025*s* − 4096) / 1365⌋ − 18 frames.

**3. Which episode is this: speech transcript matched against references.**
`whisper.cpp` with `ggml-base.en` on a 4-minute clip starting at 0:30 of each
Tweety episode — 8 clips in 32 s on 8 desktop CPU threads (no GPU). Every
transcript names its episode on sight (*"Pamplona periscope"*, *"Blarney
Stone"*, *"Copenhagen … Interpol"*): **13 of 13** identifiable by a reader.

As a deliberately crude baseline, TF-IDF cosine between transcript and the
Wikipedia synopsis:

| method | correct |
|---|---|
| top-1 per file | 11 of 13 |
| greedy one-to-one assignment | 13 of 13 |

Several margins were thin (1.0×–1.3×), so the one-to-one step got lucky in
places. The baseline proves the signal is there; it is not a sufficient gate on
its own. See *Confidence* for how the real matcher works.

Not measured: Whisper speed on worker-0's CPU; transcripts of a show whose
episodes lack distinctive proper nouns; any non-English audio.

**4. Which titles repeat which: what each plays from the disc.** Where the raw
keeps the disc's structure, a `BDMV/` backup or a DVD image, each title is a
sequence of segments: a Blu-ray playlist's clips between their in and out
times, or a DVD title's cells as sector ranges of its title set
(`reelbarrow.analysis.segments`). Two titles play the same material exactly
where their segments overlap, so a play-all, or a documentary the disc also
offers in parts, is found without decoding anything, and each part's start is
read off the whole's own clock. The definitions are those the deployment's ARM
skips titles by (*The raw copy's record*, a whole): a part is at least 95%
inside the whole, parts overlap one another by less than 5% (a DVD's episodes
can share a closing cell that their play-all plays once), and between them they
play at least 99% of it. A part's start is placed by what only it plays, since
episodes can share a recap and featurettes an intro.

| disc | whole | parts | the whole played by them | each part's start |
|---|---|---|---|---|
| Downton Abbey D2, job 83, Blu-ray | `00006.mpls`, 157.1 min | `00001`–`00003.mpls`, each 100% inside | 99.94% | 0.000, 2859.790, 5658.620 s: the raw copy's record's figures exactly, each on a chapter |
| Pinky and the Brain D2, job 76, DVD image | disc title 1, 127.9 min | disc titles 4–9, each ≥ 99.98% inside, sharing a 0.5 s closing cell | 100% | each on a chapter of the whole |

A DVD ripped before images (*What a raw folder holds*) keeps only per-title
MKVs, and there fingerprints stand in: each part's audio is found inside the
whole (2), and the offset it is found at is its start. Robin Hood's bonus disc,
job 36, is that situation. Its raw `E1` (3761.6 s, chapters at 0, 1086.1 and
2854.4 s) is `E2`, `E3` and `E4` (1086.1, 1768.3 and 907.2 s) end to end by
length, each join on a chapter. Their audio has not been aligned.

Structure also says when two titles are nearly one. Job 79's near-identical
playlists play the same featurette with a title card before it or the copyright
card after it. Each card is 2.7 to 4.5 s of dim text fading in and out of black
over silence. The disc's menus are BD-J code, which can't be read for which
button plays which. Such titles differ only by their cards, so which transcode
is kept decides which card is lost. ARM keeps the one TheDiscDB labels, whose
name it is. `blackdetect` counts every frame of those cards black, which is how
they were first taken for padding.

Their transcodes still differ from their playlists, by HandBrake rather than
the disc. HandBrake drops a chapter that starts within 1.5 s of a title's end.
It stops the encode when playback reaches that chapter, at the keyframe before
its mark. A stub chapter 0.25 s from the end is common, so a Blu-ray transcode
is up to a second short. From the playlist and its clip's keyframes, the length
is predictable within two frames (E35). That prediction, not a tolerance, is
what pairs a Blu-ray without a title map. `reelbarrow.analysis.bluray.Backup.handbrake_duration` makes the
prediction from the playlist and the entry points in each clip's `.clpi` EP map, the
I-picture times libbluray finds a mark by, so it needs no video read (E36).

---

## Architecture

```
  ┌────────────── reelbarrow file, a CronJob ────────────────┐
  │ intake → analyse → identify → plan → gate → file         │
  │ a case per plan, in /data/cases                          │
  └──┬──────────────▲───────────────────────┬────────────────┘
     │ reads/moves  │ manifests             │ partial scan
     ▼              │                       ▼
  video share   exporter, a sidecar      Plex API
  (import/ and  in ARM's pod: arm.db
   library)     → manifests/manifest-arm-<id>.json
```

### The planner's structure

How steps 3–6 of *The service* are built, agreed with Will on 2026-12-04
after the extras spec showed what the first planner had wrong: deciding
which titles are extras and naming them had ended up in one function,
which could check TheDiscDB labels against the planner's choice of
extras but never against its choice of feature. Each piece below is
introduced by the situation that first needs it (*Introduced when a
situation needs it*), as fixtures are captured with the rule that reads them.

**Three parts: the gatherer, the planner, the executor.** The *gatherer*
reads the world (the share, the analysis tools, TMDB, TheDiscDB, the
library) and records what it found as evidence. The *planner* turns
evidence into a plan, and is pure: it reads nothing and changes nothing
but its result, so the same evidence always gives the same plan (E39), a
fixture is recorded evidence, and a case holds the evidence its plan was
made from. The *executor*, behind its one `Writer`, carries a plan out.
Only the gatherer and the executor have effects, the one reading, the
other writing.

```mermaid
flowchart LR
  subgraph gatherer["Gatherer: reads"]
    G["gather"]
    F["fulfil needs:<br/>measure, ask, look up"]
  end
  subgraph planner["Planner: pure"]
    K["join → identify → classify → corroborate<br/>→ choose → name → lay out → gate"]
  end
  subgraph executor["Executor: writes"]
    E["executor (Writer)"]
  end
  G -->|evidence| K
  K -->|needs| F
  F -->|evidence + answers| K
  K -->|"needs nothing can meet yet,<br/>or a service down"| H["hold"]
  K -->|plan| E
```

**Needs: how the planner gets evidence it doesn't have.** The planner
never asks anything itself. Some evidence costs too much to take for every
title (a whole film's fingerprint, a transcript, an LLM's answer), and some
reads depend on what planning decided (the library paths a plan would
write). So a stage returns, beside its result, a `Need`: a value saying what
it is missing, such as "TMDB's film for tt0955308", "a fingerprint of this
file", or "the state of these library paths". The gatherer reads the needs,
calls the service or tool that meets each, adds the answers to the
evidence, and runs the planner again from the start:

```mermaid
sequenceDiagram
  participant G as gatherer
  participant P as planner
  participant S as TMDB, TheDiscDB, the share
  G->>S: what the manifest names: the disc's content hash, its IMDb id, its files
  S-->>G: answers
  G->>P: plan(evidence)
  P-->>G: needs: a fingerprint of title_3, the state of 4 library paths
  G->>S: fingerprint title_3, stat the paths
  S-->>G: answers
  G->>P: plan(evidence + answers)
  P-->>G: a plan, needing nothing
```

Evidence only grows and an answered need is never asked again, so the loop
ends. A planner that breaks that is a bug, which the loop stops and names
rather than spinning (`reelbarrow.gather`): every pass's outcome, its plan
or its set of needs, is kept, so a pass repeating any earlier one stops it,
a cycle of any length included; a need answered and asked again stops it a
pass sooner; and a cap on its passes, well above any plan's depth, stops a
planner that asks something new forever. The manifest is left unplanned,
and the run fails. A need
nobody can meet yet, disc 2 of a film split across discs, is exactly a
**hold**. An answer from a model is cached by its inputs (the transcript's
hash, the prompt's version, the model), so a replan reuses it rather than
asking again.

**Stages take what they read.** Each declares its inputs, rather than
taking all the evidence, so its signature says what it depends on and its
test builds only that. Each returns a `Step`: its value, its checks, and its
needs. Choose's rules return an `Outcome`, one type for each way a rule can end:
it found something, it isn't about this job, it refuses and says why, or it has
needs. The second and third both have no value and send a plan different ways, so
a `None` for both would leave a reader to tell them apart by the checks.

```python
join(sources, related, measurements)  -> Step[list[Copy]]
identify(copies, tmdb, decisions)     -> Step[list[Work]]
classify(work, decisions)             -> Step[list[Classified]]
corroborate(classified, labels)       -> list[Check]
choose(works)                         -> Step[Selection]
name(selection, labels)               -> Step[list[Placement]]
lay_out(placements, library)          -> Step[list[Operation]]
gate(checks, needs)                   -> Gate
```

| stage | does |
|---|---|
| join | one `Copy` for each disc title on each disc, and each file already filed: the manifest's entry, its transcode, its raw source (*Confidence*, a transcode is raw title X), its measurements, and the TheDiscDB label of the entry matching it by number and length. No later stage goes back to the manifest or the analysis |
| identify | each `Work` a disc holds: a film, a series, a second film (situation 6), each through TMDB |
| classify | one `Role` for each copy, by rules in order, each a pure function claiming copies; two rules claiming one copy is a conflict, and a copy none claims is `Unresolved`, never an extra by default |
| corroborate | every role against its TheDiscDB label, both ways. The plan goes to review, and the label is dropped, where TheDiscDB labels the feature other than `MainMovie` or an extra `MainMovie` or `Episode`. Agreement is a passing check. The release records' film is held against TMDB's |
| choose | for each work, the best of its copies from this job, other jobs, and the library (*Confidence*: best copy, and which raw survives). The rest are leftovers |
| name | each kept copy's target and edit, one namer for each role: the film's name, `reelbarrow.extras` for an extra, the editions naming, the second film's folder. The edit is everything written into the file, its forced full subtitle tracks unforced among it, so a copy that is never filed is never judged for one |
| lay out | the operations, in the executor's order |
| gate | automatic, review, or hold, from every check and any need left |

Each stage is a module of `reelbarrow.stages`, and `reelbarrow.plan` runs
them in order. The signatures above are the target; the stages' signatures
as they stand, and what of this section is still to come, are in
[architecture.md](architecture.md). A check's
`rule` is one of `model.Rule`, a fixed set. A plan lists its checks in that
set's order whichever stage made each, so moving a check between stages
doesn't change a plan.

**Classify by elimination.** Classify decides from what is measured. A
title beside the feature is an extra only where no earlier rule could
claim it. It goes to review where a rule could claim it but can't yet
decide. Three conditions decide it:

- **Every copy's video stream is hashed, and no two are equal.** A
  completed folder's videos have each stream hashed. Two whose video
  streams are equal are one title twice, for choose to decide between
  once it is built.
- **The manifest's titles were compared for wholes and parts**
  (`raw.titles_compared`). Or there are fewer than three titles, since a whole
  has two parts or more. Or every title is a Blu-ray playlist and no two
  play any of the same clip, so none can be a whole and another its part
  (Will, 2026-12-11: *"keep it simple with the overlap plan for now"*).
  Where two do, deciding which to keep is
  [hard-movie-cases](../todos/hard-movie-cases.md)'s, and the plan goes to
  review.
- **No title beside the feature is 40 minutes or longer, unless its audio
  and its label clear it.** A title that long could be another cut or
  another work. Forty minutes is the least for a feature film by the
  Academy's, the AFI's, and the BFI's definitions. Such a title's audio is
  compared with the feature's (*Title identity* 2). Sharing 5% or more of
  it, it could be another cut, and goes to review: naming an edition is a
  rule of its own ([editions](../todos/editions.md)). Sharing less, it
  isn't the film, but could be another film, which audio can't tell from
  an extra. So it is an extra only where TheDiscDB labels it, and not as
  `MainMovie` or `Episode`.

The second stands in for structure and fingerprints, which hard-movie-cases
builds. Without the second and third, jobs 35 and 60 would file a second
cut and a documentary as extras (E56); with them, each goes to review.

The forty minutes is the rule that a shorter title can't be another film.
Fingerprints tell another cut at any length, but not another film from an
extra, so a title shorter than a feature film needs no label. Most extras
have none: of the 109 that pass in each unit's newest case, 99 come from
discs TheDiscDB doesn't know, running 0.1 to 30.5 minutes (E71).

The audio comparison is the one measurement a stage asks as it plans,
rather than up front: the pair exists only once classify has found the
feature, and only the titles that long are compared. Its case records the
coverage, not the fingerprints ([architecture.md](architecture.md)).
Fingerprinting decodes a file's whole audio, at 0.3 s a minute of it in
the pod (E67), so a run compares only titles new since the last.

The second is the set's check, `wholes and parts`. The first and third are
each copy's check, `extra`, made for every copy beside the feature. Any
failed one keeps every extra unfiled.

A copy is paired with its disc title before it is named. An extra with no
disc title has nothing to be named by, and goes to review. Name edits each
copy filed as it does the feature (its tags and its forced full subtitle
tracks), since ARM's DVD extras forced theirs too.

```
classify, in order:
  not transcoded ─ the manifest's reason ─────────────────────────► NotTranscoded
  duplicates ───── video stream hash ────────────────────────────► Duplicate
  wholes, parts ─ the manifest, structure, fingerprints ──────► Whole / Part
  feature ──────── one title within 3% of TMDB's runtime ──────► Feature
  other cuts ───── fingerprint coverage ≥ 90%, monotonic ─────► Edition
  other works ──── feature-length, ~0% overlap ───────────────► OtherWork
  episodes ─────── the episode matcher ──────────────────────────► Episode
  what is left ─────────────────────────────────────────────► Extra
```

A person's decision, a review's correction, an edition's name, a case
photo's reading, is evidence too, recorded with when and why, and a rule
consults it first. **Related copies** are found by identity, not name:
other jobs' and the library's copies of the disc by content hash, the
library's entry for the work by TMDB id. So whichever of two related
manifests is planned last plans the whole, as *Any order* asks.

**Imports point inward.** The diagrams above show data flowing; this one
shows source modules, an arrow meaning *imports*. Every arrow points
towards the types, and none away from them:

```mermaid
flowchart TB
  gatherer["gatherer and executor: cli, the service"] --> planner["planner: runs the stages"]
  gatherer --> clients["clients: tmdb.Client, thediscdb.Client, the share, Plex"]
  gatherer --> interfaces
  planner --> stages["stages: join, identify, classify, ..."]
  stages --> model["model: Copy, Role, Check, Need, operations, tags"]
  stages --> sourcetypes["each source's types: tmdb.Movie, thediscdb.Label, ..."]
  clients --> interfaces["service interfaces: Tmdb, TheDiscDb, Library, Measure, Plex"]
  clients --> sourcetypes
  interfaces --> sourcetypes
  sourcetypes --> model
```

- **`model`** holds reelbarrow's own types and imports nothing of
  reelbarrow's.
- **Each source's types are in its own namespace**, apart from its client:
  `tmdb.Movie` and `thediscdb.Label` are importable without importing an
  HTTP client, which is in `tmdb.client` and `thediscdb.client`: each source
  is a package, its types in the package and its client in the module
  beside them.
- **The planner and its stages import only types**, `model`'s and the
  sources', never a service interface or a client: they ask nothing, needs
  carrying their questions out. So nothing the planner runs can reach the network or `Writer`. A
  test, `test_planner_imports.py`, reads the imports and holds that, as
  `test_write_guard.py` holds the one writer. It names no exception.
- **Each outside service has an interface** (a small `Protocol`) **and two
  implementations**: a client that calls it, and a recording that replays
  its replies. `Tmdb`, `TheDiscDb`, `Library`, and fanart.tv have them
  already, and the analysis tools become one too (`Measure`). Only the
  gatherer and the executor use them: the gatherer through an answerer
  for each, which replay gives a recording of a case in place of the
  client, so a case plans again through the code it was planned by.

Why this shape, from what this codebase has met rather than from a
textbook:

- **No import cycles.** The planner calls the extras naming, and both
  build `TargetTags`; were it in `plan.py`, `extras.py` importing it would
  close a cycle Python refuses. Types two modules need live in `model`, or
  in their source's types.
- **What changes often is kept from what shouldn't.** TheDiscDB's interface
  changed twice in one session (its repository wasn't its service; its REST
  lookup gave one record of several). Each change belongs in one client
  file, never in the rules of what a match is.
- **The planner's tests can't reach the network**, by construction rather
  than by care.
- **The one-writer rule, extended.** The planner can't import what writes,
  so it can't write.

It isn't for swapping TMDB out, which won't happen. And it is little
ceremony: the interfaces are a few small `Protocol`s, the types are frozen
data classes, and the gatherer is the `cli.py` and service that
exist. The common alternative, layers with the rules above the data access,
has the rules importing HTTP clients, as `plan.py` importing `Movie` once
imported `httpx`.

**Checks are data**: the rule, the copies it concerns, the evidence it
read, whether it passed, and a sentence for a person. A program reads
the fields; the sentence is for reading.

A check's `path` is the share path its verdict is about: the copy,
folder, or raw file it judges. It is null where the verdict is about the
job or the plan as a whole. A check about one copy is made once for each
copy (`labels`, `matroska`, `subtitles`, `pairing`, `extra`, and each
copy's `name`), and one about the set keeps a null path (`runtime`,
`wholes and parts`, the film's `name`). An operation already names its
path, or its `source` for a rename, and the executor's step for it names
the same. So a check, the operation it supports, and that operation's step
line up by one value. A rule and a path are made once in a plan, which
`plan.assemble` holds. A copy TheDiscDB gives no label has no `labels`
check, since there is nothing to corroborate. A `path` is only ever a
share path. Something a rule judges that has none, such as a disc title
inside an image, gets a field of its own when that rule is built, never a
reference packed into a string, which writers drift apart in.

`reelbarrow plan` prints the checks about the whole plan first, then a
group for each path, in the order each path first appears among the
checks. `extra` is left out in deciding that order: it is made for extras
alone and precedes `labels`, so counting it would put every extra before
the feature. The JSON keeps `Rule`'s order.

**The library, as a question.** The planner asks the library one thing:
what it holds of this film (`LibraryEntries`). The film is its folded
name and its TMDB id (`FilmKey`), which names the folder it is filed into
and says which folders hold it, by its name or its id. The library's
client answers with each such folder, listed as a job's folders are: its
entries' sizes and times, no media read. Usually none. The folder a plan
files into is among them where it is there, so whether a path the plan
writes is taken is read from the listing, never asked a path at a time.
The case keeps the question and the answer, so a replay answers as
recorded, and the executor asks again before it changes anything: a
folder of the film appearing under another name since planning holds none
of the plan's paths, and only the question sees it. The planner never
sees the whole library's list, nor reads what a file in it says, such as
`disc.json`: the library is weighed by what it holds.

**A service that doesn't answer is not an answer**, and every service is
treated alike (Will, 2026-12-04: *"As one would be retried, as exceptions
would be handled, so too should the other. If TheDiscDB is down, we may
want to consider holding off from filing - as there's not another
opportunity for us to know the most 'correct' way for the extras to be
filed."*). A failure (no connection, a timeout, a server error, a reply
not understood) is retried; one still failing leaves the need unmet, and
the plan is **held**, neither reviewed nor filed, until a later pass gets
an answer. An answer, "no such film" or "no such disc", is a fact the rules
judge: TheDiscDB not knowing a disc is an answer, which gives no labels, and
reelbarrow's naming gives each extra without one its fallback name. So
TMDB down and TheDiscDB down both hold a plan, since filing without the
answer would file extras under names a later answer would have bettered,
and a filed name changes only by a plan of its own.

**TheDiscDB is asked as a need.** Join needs its reply for the content
hash the disc is identified by, and plans nothing until it has one: not
asked is not an answer. A disc with no content hash, and a failed job with
nothing to file, ask it nothing. The reply (`thediscdb.Reply`) is kept,
trimmed, as the answer to its need among the case's `answers`, beside
TMDB's (*What a case holds*, step 7 of *The service*), and asked again
before filing as every answer is. So a filed plan replays with the labels
it was named by. `reelbarrow plan` reports TheDiscDB
failing, as it does TMDB, and plans nothing for that unit. The next run
asks again.

**A unit's states**, as each run of `reelbarrow file` finds it:

```mermaid
stateDiagram-v2
  [*] --> Planned: manifest exported
  Planned --> Automatic
  Planned --> Review
  Planned --> Held
  Held --> Planned: evidence arrives
  Review --> Planned: a rule or a source changes
  Automatic --> Filing: dry run off
  Filing --> Filed
  Filing --> Incomplete: stopped part way
  Incomplete --> Review
  Automatic --> Planned: basis changed
  Filed --> [*]
```

An answer that changes after filing, TheDiscDB changing a label, replans
nothing filed by itself: a filed name changes only through a plan a person
accepts.

**Words, one meaning each.** Two types of one name have already silently
broken a generated schema (`analyse.Disc` and `manifest.Disc`), so the
design and the code keep to these (Will, 2026-12-04). A term for something
only one source says names its source; once reelbarrow resolves it into its
own decision, the source drops from the name. *Title* means only a disc
title. In code, a module's name is the source, so `thediscdb.Label` is a
TheDiscDB label, with no source repeated in the type's name.

Said by one source:

| term | means |
|---|---|
| disc title | a title on a disc, by the disc's own number: a DVD's `disc_title`, a Blu-ray's `playlist`. The only *title* |
| HandBrake title number | the *N* of ARM's `title_N.mkv`, HandBrake's numbering of disc titles, which changes between rips |
| MakeMKV file name | the MKV MakeMKV extracted, `B1_t03.mkv` |
| volume label | the disc's own name for itself, as ARM read it: `ROBIN_HOOD` |
| TheDiscDB entry | one item of TheDiscDB's listing of a disc, keyed by its source: a DVD title number, a Blu-ray playlist, or a clip, which is no disc title (`thediscdb.Entry`) |
| TheDiscDB label | TheDiscDB's name and type for one entry (`thediscdb.Label`) |
| TheDiscDB type | a TheDiscDB label's `Item.Type`: `Extra`, `Featurette`, `MainMovie`, … |
| TheDiscDB release record | one release's record of a disc in TheDiscDB (`thediscdb.ReleaseRecord`) |
| TheDiscDB content hash | the hash as TheDiscDB defines it |
| TMDB name | TMDB's name for a film, its `title` |

reelbarrow's own, once resolved:

| term | means |
|---|---|
| disc identity | the TheDiscDB content hash, or the CRC64 where there is none, once taken as the disc's identity |
| copy | a disc title on one disc, or a file in the library, as the planner weighs them |
| transcode | ARM's encode of a disc title, in `completed/` |
| raw copy | what ARM kept of the disc: a backup, an image, or MKVs |
| set | one rip's copies of one disc, its transcodes and its raw copy together: what choose weighs against the library's of the same disc (`stages.choose.sets`). Not a DVD's *title set*, its own division of its files, nor discs sold together |
| node | anything a listing finds on the share, a file or a folder, by its path and time (`analyse.Node`); a folder found under another is a subfolder (`Subfolder`). "Entry", in code, is TheDiscDB's alone |
| film name | the folded name a film is filed under, from its TMDB name |
| extra name | the name an extra is filed under: its TheDiscDB label's, where an entry matches its disc title, or else the fallback |
| extra type | the category an extra is filed under, its folder: from its TheDiscDB type, or `Other` for the fallback. The folders are the ones Plex and Jellyfin read: `Featurettes/`, `Trailers/`, `Other/`, … |
| unit | one unit of work, planned as one: today, one manifest, by its `source` and `id` (`model.Unit`), which stay the same while the exporter rewrites the manifest, so every version of it is the same unit. Its cases are kept together, in its folder in the case folder, and a filing is of the unit, not of one version of its manifest. A library entry or a backlog folder, which has no manifest, is a unit too ([library-source](../todos/library-source.md)). Not the job's files, which are its analysis, nor a disc |
| case folder | where `REELBARROW_CASE_DIR` points: a case for every plan made, of every unit, in dry run too, in a folder for each unit, `<source>-<id>/` (`case_dir.CaseFolder`, `UnitFolder`). The corpus replay reads. Not the film's folder, where a filed case is also kept |
| case | everything about one unit of work, in one file, `reelbarrow-<hash>.json`: what the planner was given, the plan, and what carrying it out did (`case.Case`). Kept in the library, in the film's folder, once filed |
| situation | a kind of unit an ingest must tell apart, numbered in *The situations an ingest must tell apart*: "situation 9" |
| report | the executor's account of carrying out one plan: each operation and its outcome, as `reelbarrow file` prints it (`executor.Report`). Printed, never kept; the case keeps the same steps where there is a library folder for it |

Outside formats keep their own words, qualified: the *Matroska segment
title* and the *Matroska `TITLE` tag*. A recorded reply keeps its service's
field names, TMDB's `title` and TheDiscDB's `Item.Title`, being the reply as
it came.

**Introduced when a situation needs it**, as the situations' table (*The
situations*) and
the specs bring them:

| piece | introduced by |
|---|---|
| the model module, the stages with `Step`, these words | built ([architecture.md](architecture.md)) |
| a check's copies and evidence | the first reader of them; until then a check is its rule, whether it passed, and its sentence |
| related copies, choose | the first group of manifests sharing a disc one member of which files: [hard-movie-cases](../todos/hard-movie-cases.md)'s Rescuers, or *Le Mans* once job 61's IMDb id is corrected. A plan compares its copies with the library alone, never another job's folders (Will, 2026-12-11). On 2026-12-11 no manifest's disc was in the library, so the rule would have changed no plan, and *The Polar Express*'s manifest records its own raw copy |
| needs | built: TMDB, TheDiscDB, and the library are needs, answered in a loop that stops on its own ([architecture.md](architecture.md)) |
| `Measure` | built for a video's lengths, MD5, and subtitles and a raw folder's disc, each a need answered from earlier cases (*Plans and their evidence*); a fingerprint is one more kind, with the first pairing by fingerprint: [hard-movie-cases](../todos/hard-movie-cases.md) |
| the error policy | the first spec whose unit has to be held; until then `reelbarrow plan` reports a service that failed and plans nothing for that unit, as it does for TMDB, and the next run asks again |
| nothing left | built: a manifest none of whose files is left plans no operations, as filed where the case folder holds its carried-out case, and as gone where it doesn't (*Nothing left*, in *The manifest*) |

How the design's situations and later specs fit it:

| situation or spec | where | uses |
|---|---|---|
| 1, the same disc again | related by content hash; choose | related copies |
| 2, a bonus disc | identify: no feature-length title, and the disc saying so | — |
| 3, a season across discs | related by series; episodes per disc | related copies |
| 4, a film across discs | a need for disc 2, a hold; both discs in one plan once it arrives | needs, related copies |
| 5, editions | classify: `Edition`, its name from a source: TMDB's release data or TheDiscDB | — |
| 6, two films on a disc | identify: a second work, TMDB asked as a need; two folders | needs |
| 7, a misidentified disc | identify: the runtime check | — |
| 8, a play-all | classify: `Whole` | — |
| 9, already in the library | the library entry's files as copies; choose | related copies |
| series-by-thediscdb | identify: a series by content hash; classify: `Episode` by TheDiscDB's label and TMDB's runtime | related copies |
| episode-matching | classify: `Episode`; transcripts and the LLM as needs, cached | needs |
| library-source, library-conformance | a source with no manifest: a folder scan | — |
| superseded-sources | a unit over one work's copies, with nothing new: choose alone | related copies |

Two things it leaves to others: related manifests planned as one unit, so
their plans don't overlap, is the first spec's that needs it; and evidence too large
to copy into every plan (fingerprints, transcripts) is stored once and
referred to by its hash.

### The manifest

How reelbarrow learns of work to file: one JSON file per unit of work, a disc's
worth of files and what is claimed about them. It is reelbarrow's own
vocabulary, not any producer's, so that whatever produces the files can say so
in the same terms and intake has one thing to read. ARM's exporter writes one
per job (below); a backlog folder has no producer and no file, and intake can
build the same record from a scan. Job 87's, shortened:

```json
{
  "schema": 1,
  "source": "arm",
  "id": "87-179323748073",
  "state": "succeeded",
  "start_time": "2026-10-29T01:31:20.799631Z",
  "finish_time": "2026-10-29T02:44:18.917235Z",
  "errors": null,
  "disc": {"type": "dvd", "label": "ROBIN_HOOD", "crc64": "d3c5ce89aef40f61"},
  "identity": {
    "title": {"value": "Robin Hood", "reason": "set_by_person"},
    "year": {"value": "2010", "reason": "set_by_person"},
    "imdb_id": {"value": "tt0955308", "reason": "set_by_person"},
    "kind": {"value": "movie", "reason": "set_by_person"}
  },
  "completed": {"folder": {"path": "import/automatic-ripping-machine/completed/movies/Robin Hood (2010)"}},
  "raw": {
    "form": "dvd-image",
    "folder": {"path": "import/automatic-ripping-machine/raw/Robin Hood"},
    "image": {"path": "import/automatic-ripping-machine/raw/Robin Hood/Robin Hood.iso"},
    "check": {"sizes": "passed", "hashes": "passed"},
    "problems": [],
    "titles_compared": true
  },
  "titles": [
    {
      "disc_title": 1,
      "extracted": {"path": "import/automatic-ripping-machine/raw/Robin Hood/titles/Robin Hood (Unrated) [2010]-E1_t00.mkv"},
      "transcode": {"path": "import/automatic-ripping-machine/completed/movies/Robin Hood (2010)/title_3.mkv"},
      "reason": null,
      "interleaved": false,
      "parts": [{"disc_title": 2, "start": 0.0}, {"disc_title": 3, "start": 1086.118},
                {"disc_title": 4, "start": 2854.385}]
    },
    {
      "disc_title": 2,
      "extracted": {"path": "import/automatic-ripping-machine/raw/Robin Hood/titles/Robin Hood (Unrated) [2010]-E2_t01.mkv"},
      "transcode": null,
      "reason": "played_by_kept_titles"
    }
  ]
}
```

The models in `reelbarrow.manifest` are its machine-checkable form: the
exporter builds one for every manifest, so none is written that breaks the
contract, and intake parses with them. [`manifest.schema.json`](manifest.schema.json)
is the JSON Schema generated from them (`python -m reelbarrow.manifest`), for a
producer that isn't Python, with a test holding it current. This section says
why each field is as it is; the schema says exactly what it may hold.

- **`source` and `id`** name the unit, `id` unique within its source, and the
  file is `manifest-<source>-<id>.json`. ARM's `id` is `<job_id>-<stage>`: a job
  id alone restarts if ARM's database is recreated (*What ARM knows*), and a
  manifest of an unrelated disc would replace the old one. The job id is the
  part ARM's UI shows.
- **`state`** is `running`, `succeeded` or `failed`. Only the last two are
  final, and intake reads `running` as "not yet".
- **Every path is a share reference**, `{"path": …}`, and nothing else in the
  manifest holds a path. A path is relative to the video root, the root of the
  share that holds `import/` and the libraries, which filing already requires
  to be one filesystem; it uses `/`, has no leading `/`, no `.` or `..`, and is
  the name exactly as on the share. It is never a fragment to join with
  another field. No process's mounts appear in it, and each process knows only
  its own: reelbarrow where it mounts the share's root,
  `REELBARROW_VIDEO_ROOT`, and the exporter where ARM mounts its folder of it
  (`--arm-path /root/video=import/automatic-ripping-machine`, ARM's path and
  the folder's path on the share), given again for each place ARM has mounted
  it, since a job keeps the paths it ran with. A path outside those folders
  fails the manifest rather than becoming a plausible wrong one, and intake
  refuses one that resolves outside the video root.
- **A claim is `{"value", "reason"}`**, the reason from a closed vocabulary,
  since the gate branches on it. For `identity`'s fields: `set_by_person`
  (corrected in the producer's UI), `lookup` (a database matched the disc),
  `copied_from_earlier_job` (taken from another job matched only by the disc's
  label, *What ARM knows*), or `not_identified` (the value is only the disc's
  own name, never an identity). A title's `reason`, null when it has a
  transcode, says why it has none (*The raw copy's record*).
- **Absent means not recorded; null means none.** A producer that doesn't know
  a fact leaves its field out, and a reader takes a missing field as unknown,
  never as empty: `raw` absent is a copy nobody recorded, not a job without
  one, and a title without `transcode` one whose transcode wasn't recorded.
- **Times are UTC, with the zone written.** A time with no zone is refused,
  never guessed. A producer's own times are what it must convert: ARM stores
  its local time without a zone, and the exporter takes it as UTC, the zone
  ARM's image runs in, unless told otherwise (`--arm-timezone`). Nothing
  compares ARM's times only with each other: the metrics' age of a job, a case
  photo matched to its job, and another source's manifests are all on other
  clocks.
- **`schema`** other than 1 is refused, not guessed at. A field added leaves it
  at 1. Once reelbarrow's reader is deployed, removing a field or changing what
  one means raises it; until then the contract is still being settled and
  stays at 1. A reader ignores fields it doesn't know. The rule is every
  document's, the analysis's and the case's too (Will, 2026-12-13). When a
  document's `schema` is first raised, its reader gains a function from the
  old JSON to the new, run before validation, and a frozen document of the
  old version is kept to hold that it still loads. Nothing is built for
  that until the first raise.

**After filing the manifest is out of date, and that is its nature.** It is the
producer's account of what it made as of its last write, a delivery note.
Filing moves the files, and from then on the library's `disc.json` and the
case beside it are authoritative; the service never moves or marks
a manifest, whose directory is the exporter's. Intake takes every path as a
claim and checks the file is there. Whether a unit was filed, the share says:
its manifest's files are gone, its film is in the library, and its case
is in its film's folder.

**Nothing left.** Every run plans every manifest, so a filed unit's is
planned again every run. A manifest none of whose files is on the share
plans **nothing left**: automatic, no operations, and one check, `nothing
left`, saying why (`stages.nothing_left`). A plan with no operations can't
change the library, so it is safe to pass, and a share that only seemed
empty is planned again, in full, by the next run that sees the files. Its
reason is the case folder's record of the unit, asked as evidence
(`CarriedOut`), so a case records it and replay answers it:

| the case folder holds | plan |
|---|---|
| no case of the unit carried out | nothing left: **gone**, with no record of where |
| the latest filed | nothing left: **filed**, saying so where the manifest has changed since |
| the latest carried out incomplete | review, naming it |

The case folder alone is asked, never the library's copy of a case: with
no case folder, a filed unit plans gone, which is still nothing left and
buries nothing. A failed job's empty folders aren't nothing left: they are
leftovers to delete, and once deleted, the next run finds nothing left. A
succeeded job's empty folders stay, since no rule deletes them yet, and it
plans nothing left. A job still running is never nothing left: its folders
may yet fill.

**A later job's files in a filed unit's folder** leave it filed. ARM names a
completed folder by its title, adding the job's stage only where the name
is taken, and filing empties and deletes the job's folders, so a re-rip of
the same disc takes the same name. The folder's name is no evidence of
whose its files are; when each was written is. A filed unit whose folders
hold only files written after its latest filing finished plans nothing
left, filed, and its check says its folders hold a later job's files. One
file written before the filing, or a unit with no filing on record, is
planned as any job, since such a file may be the job's own, restored with
its time. The case folder is asked only where every file was written
after the job finished, which a job's own files aren't unless replaced by
hand, or where the manifest records no finish.

A later job's folder can be empty too, its rip not yet begun to fill it. So a
failed job whose folders are empty and changed since it finished, or since it
was filed where it records no finish, plans nothing left. After a filing that
stopped part way they are its own still, since deleting its files changed them.

**What identifies a manifest.** A manifest has two identities. Its unit,
`(source, id)`, is fixed for the job: ARM's is `<job_id>-<stage>`, the
stage being the rip's start time, which never repeats, so it survives
every rewrite of the manifest and a recreated ARM database. Its version is
its content's hash (`Manifest.sha256`), which changes with every rewrite.
A filing is of the unit, not of a version: a disc ripped and filed stays
filed, however its delivery note is edited since. A re-rip of the disc is
a new job, and so a new unit, which related copies decide.

**A manifest that changes after its unit was filed** is noted, and
ignored. Its unit plans nothing left, filed, whatever the manifest's hash,
and its check says the manifest has changed since the filing (`Filing`
records the hash it was planned from). Nothing is planned again, and
nothing goes to review. A manifest's hash changes for two kinds of reason.
A value can change, such as a title corrected in ARM, which may mean the
filing was wrong. A field the running reelbarrow reads can first appear,
and the exporter and the reader ship in one image, so on the release that
adds one, every filed film's manifest gains it. Which of these a change is
can only be told by planning the filing's evidence again with today's
manifest, which takes another case's whole evidence. That is
[library-conformance](../todos/library-conformance.md)'s, which checks
filed films beside their cases in the library; a nightly run's
nothing-left plan, which does nothing either way, doesn't ask it. So every
case holds every answer it was given, inline, and replays from its own
file alone.

**ARM's manifests.** `reelbarrow arm-export-manifests`, shipped in reelbarrow's
image and run beside ARM (a sidecar in ARM's pod), reads ARM's database
read-only every 30 seconds and writes a manifest for every job into
`import/automatic-ripping-machine/manifests/` on the share, rewriting one only
when its job has changed. It is the one place that knows ARM's schema: it
reads the `job` row and the raw copy's record, and nothing else, not the track
table nor the `config` table, which holds API keys. A job's row exists before
ARM's "Found disc" notification, so its manifest appears within one interval
of it, while the disc is still in the drive,
and the last rewrite carries the status ARM ends the job with, which no
notification hook can see (*What ARM knows*). ARM's `success` and `fail` are
`succeeded` and `failed`; every other status is `running`, including `active`,
which also means between stages, and a job whose ripper died, which ARM marks
`fail` only when its next job starts. A column the exporter needs that ARM no
longer has stops every pass, rather than letting fields go silently missing.
Using it is [exporter.md](exporter.md).

A file on the share rather than an HTTP call because it is durable: if the
service is down, nothing is lost, the manifest outlives ARM's own job-log
retention, and it stays when ARM's UI deletes its job. The service finds new
manifests by scanning on an interval. If that proves too slow, ARM's `JSON_URL`
notification could trigger an early pass. It carries no job id, so it can only
say "look now".

Jobs from before the exporter need nothing special: its first pass writes a
manifest for every job in the database.

### The service

The service is `reelbarrow file`, run on a schedule as a Kubernetes
CronJob, one run at a time. It is written in Python, where ARM, beets, and
the ffmpeg, chromaprint, and Whisper bindings all live. Each run plans
every manifest and files each automatic plan. Its state is the case
folder (step 7): what was filed, and how, is recorded in the library, and
every plan's case is in the case folder. The next run is the retry for
anything a run couldn't do. A plan that isn't automatic is a hard case,
solved by a new rule or by a source learning the disc; it isn't a
failure. A run fails, exiting 1, where a manifest is left unplanned (a
source that doesn't answer, a planner that doesn't settle) or a filing
doesn't succeed, and the deployment alerts on a run that hasn't
succeeded within a day. The next run asks again. This repository's
CI builds and releases the image; Flux deploys it from the deployment
repository ([releasing.md](releasing.md)).

**Dry run** (Will, 2026-10-18): *"Initially we won't want to make actual changes,
just do dry-runs and collect data - might be worth an flag."* `REELBARROW_DRY_RUN`
is true unless the deployment sets it to `false`, so a missing variable can only
fail safe. In dry run each run plans and keeps a case for every job, and
changes nothing in the library. Whenever dry run is on, the deployment also
mounts the share read-only, so a bug in the flag's handling meets `EROFS`
rather than the library.

The pipeline, per ARM job (and later per backlog folder):

1. **Intake.** Read the manifest; locate the completed folder and the raw
   folder by the paths it records, never by name-matching, and check they are
   there. Where it records no raw copy, the copy is the one the job made
   (Will, 2026-11-10): the MKVs ARM wrote into a folder of its `raw/` while
   the job ran, by their modification time, which content then confirms (*Confidence*, a
   transcode is raw title X). That finds each rip's own copy where re-rips
   of one disc share a volume label and ARM's `title`, and a copy moved or rewritten since
   isn't found, so it is left unfiled rather than misfiled. MKVs written into
   more than one folder during one job go to review. On the share as it stood
   on 2026-11-10 this found exactly one folder for jobs 18 and 34 (E38). Only
   a folder's top level is looked at, where a DVD's MKVs were written before
   images; a Blu-ray from before the record is paired by its structure.
2. **Analyse.** For every output file: duration, streams, chapters, each
   stream's hash, audio fingerprint. For raw: Blu-ray nav and listing hashes, a DVD
   image's titles, what each title plays (*Title identity* 4), per-title
   fingerprints. Verify decoded duration against the container before trusting a
   fingerprint.
3. **Classify titles**: feature, episode, play-all, extra, exact duplicate, other
   cut of the same work, other work. Pair each transcode with its raw source by
   the manifest's `titles` where it has them, otherwise by fingerprint. Where
   its titles were compared, they name the play-alls and the wholes and parts
   that ARM resolved before transcoding: their `parts`, `reason`s, and
   `played_by` do.
   Where they weren't, the raw's structure or the fingerprints find them, and
   the same rule decides which to keep.
4. **Identify.** Film: ARM's IMDb ID → TMDB, checked against the feature's
   runtime. Series: episodes by TheDiscDB's labels, or by transcript.
5. **Plan.** A complete list of operations — renames, sidecar writes,
   deletions — each with its reasons.
6. **Gate.** Execute automatically only if every item in the plan meets the bar
   in *Confidence*; otherwise put the whole plan up for review. A plan is never
   half-executed.
7. **File.** The feature's edit, then folders, then renames on the same
   filesystem, sidecars, then deletion of leftovers, then the filing's
   record, in that order. Then a
   Plex partial scan of the touched folder
   (`/library/sections/{id}/refresh?path=…`). Plex's own change detection
   cannot be relied on over a CIFS mount. Every sidecar is rendered before
   the first operation, so a provider that can't be reached stops the filing
   before anything moves.

   **The feature is edited first, where ARM left it** in `import/`, before
   anything moves. Will chose this on 2026-11-11, over tagging last in the
   library and over keeping a copy of the bytes an edit can change. The `edit`
   operation sets everything inside the file in one run of mkvpropedit: its
   segment title, its tags, and its subtitle tracks' flags (Will,
   2026-11-16, choosing one edit over a second operation for the flags, so
   the file has one window in which an interruption can damage it, not
   two). mkvpropedit rewrites only a file's metadata, but killed part way it
   can leave that metadata damaged past a second run's mending (E41). Edited
   first, a failure stops the filing with the library untouched, the
   damaged file out of Plex's sight and its raw copy still there to
   transcode again. A filing that stops before the film's folder is made
   writes no case, and its report is the account. The file is checked
   before the edit and after: mkvinfo finds no fault, which catches damage
   ffprobe passes over in silence; ffprobe reads back the segment title,
   every tag and each subtitle flag set, and every other track's flags as
   they were; the duration and the chapters' starts are as they were. The
   tags reach
   mkvpropedit in memory, a `memfd` it opens by `/proc/self/fd/<n>`: it
   can't read them from a pipe, and a temporary file is a write the guard
   would have to allow. An interruption on CIFS itself isn't measured,
   since the pod mounts the share read-only; mkvpropedit makes the same
   calls either way. A feature that isn't Matroska can't carry its tags, so
   its plan goes to review rather than filing untagged. What each file is
   given is under *Sidecars and embedded metadata*.

   **The case is written** into the film's folder,
   `reelbarrow-<hash>.json`, once the operations have finished or
   stopped (Will, 2026-12-13). That is the one library folder the plan's
   operations write into (`executor.film_folder`), so every filing into the
   library keeps one, with or without a disc, and a fold that later
   replaces a disc's folder keeps each earlier filing's case. The plan
   doesn't name the place, since its operations say it; a plan writing into
   two film folders is refused until situation 6 is planned. Plex, Jellyfin,
   and Kodi take no `.json` for media, which is assumed rather than
   checked. The file's name is the case's hash, which the gatherer computes
   once the plan is made; the planner can't, since it asks TMDB through an
   interface and never holds the replies as recorded. It is the library's own
   history, kept with the film and in the share's snapshots, and it is what
   undoing a misfile reads. It is also a misfile's regression fixture,
   whole (Will, 2026-11-11: *"so that a regression can be fully
   inspected"*). Providers' data changes, and files once moved can't be
   measured as they arrived, so nothing else could rebuild it. Every folder
   is made before anything moves, so once anything has, the film's folder
   is there for it.

   **What a case holds.** A case is everything about one unit of work, in one file: what
   the planner was given, the plan it made, and, once the plan is carried
   out, what that did. The planner is a pure function of its evidence, so
   a case is that evidence, the plan, and the outcome, and each fact is
   held once (Will, 2026-12-13):

   - **`manifest`** as it was, and **`analysis`**, the job's files
     listed before they moved: every folder and file, its size and time.
   - **`answers`**: every need the planner was given, and its answer, each
     once, ordered by the need, each need tagged by its `kind`. That is
     every measurement of the listed files, each with the
     `measure_version` that made it; TMDB's and TheDiscDB's replies,
     trimmed; and the library's answers without what their needs say. They
     are the evidence beside the manifest and the analysis, and the
     executor asks every one again before filing.
   - **`plan`**: the decision alone, its gate, checks, and operations.
   - **`version`** and **`planned`**: the reelbarrow that planned it, and
     when. A release records its version, `0.10.1`; code after one, a
     checkout or a branch's zipapp, records the release and its commit,
     `0.10.1+gfee1b67`, since that release didn't write it and the next
     one's number isn't known until it is made (`reelbarrow.provenance`).
   - **The outcome**, present only once the plan has been carried out:
     `result`, `started`, `finished`, `steps`, and **`sidecar_replies`**,
     what the sidecars asked beyond the evidence (TMDB's credits and
     images, and fanart.tv's art). A reply is the evidence's or the
     outcome's, never both.

   A case of an older `schema` is read through its upgrades, each to the
   next, and keeps the name its file has. Schema 1 kept the services'
   replies by request and the library's answers in the plan's `basis`;
   each becomes the answer to its need. Schema 2 held its measurements in
   its analysis; they become answers at `measure_version` 0, which no run
   reuses. Schema 3 asked the library a path at a time and took a video's
   MD5; its library answers become what the library holds of the film
   where it held none, and are dropped where it held a folder, and its
   MD5s are dropped, a SHA-256 not being made from one. So every filing
   still reads, and a replay names what an upgraded case lacks.

   Its hash is SHA-256, as canonical JSON, of the manifest's hash, the
   `analysis`, and the `answers` (`Case.hashed`): everything the planner
   had, each fact once, so planning the same evidence again names the
   same file. The unit's `source` and `id` are in it as the analysis's
   (Will, 2026-12-14). The plan isn't, since it follows from these. The name
   keeps the hash's first 60 bits, as 12 characters of lowercase base32:
   two of 100,000 cases share a name about 1 in 230 million times, so a
   name can be matched across every job's cases. It is lowercase alone
   because the share is SMB's, which takes two names differing only in
   case for one. A shared name is never silent: the writer refuses to
   write over a file, so the filing stops and says so. The outcome isn't hashed, so a case keeps its name once
   carried out, and any case's name is computed again from its own
   contents. Its format is
   [`case.schema.json`](case.schema.json), generated from
   `reelbarrow.case.Case`, each answer in the form its kind of need reads
   it, so the schema documents every field a case records. A reader
   ignores fields it doesn't know, so a case written by a newer reelbarrow
   loads on an older one.

   **An operation that fails stops the rest**, and the report and the
   case say what was done and what wasn't; nothing is undone
   automatically, and no scan follows (Will, 2026-11-10, choosing *"Stop,
   record it as incomplete"* over undoing what was done, since undoing can
   fail too and is more code acting on the share). A process that dies part
   way writes no case; the next plan finds the share part filed and goes
   to review. The executor and the sidecars are `reelbarrow.executor` and
   `reelbarrow.sidecars`.

   **The case folder.** `REELBARROW_CASE_DIR`, unset by default, keeps a
   case for every plan made, by `plan` or `file`, in dry run too, as
   `<folder>/<source>-<id>/reelbarrow-<hash>.json`: the corpus `reelbarrow
   replay` plans again. Unset, reelbarrow stays a command with no data
   folder, and the one case kept is the one filed into the library
   (Will, 2026-12-11). It is written wherever it is set, the video root
   included (Will, 2026-12-14), so dry run means no change to the
   library, not none to the share; `reelbarrow.case_folder` is the one module
   that writes there, which the write guard holds. In the cluster it is
   `/data/cases`.

   | the plan | unset | set |
   |---|---|---|
   | made, in dry run too | nothing | the case, unless that file is there with the same evidence and plan |
   | carried out, filed into the library | the case in the film's folder | the same, and the case folder's file rewritten to the same bytes |
   | carried out, deleting and filing nothing | nothing, and the report's last line says so | the case folder's file rewritten with what was done |
   | carried out in dry run, every change refused | nothing | nothing: the share didn't change |

   A file already at a case's name is compared, never assumed. The same
   evidence planned alike writes nothing. The same evidence planned
   otherwise - a release whose rules now decide it differently - rewrites
   the file under its name with the new plan and the version that made
   it, so a case not carried out always holds today's code's plan of its
   evidence, which is what replay and a person read. Other evidence is two
   cases sharing a name, so the plan's case isn't written, the unit is left
   unplanned naming both, and the run fails. A carried-out plan's file is
   rewritten once, as a temporary file in its folder renamed over it, so an
   interruption leaves the plan as it was. It is never rewritten twice:
   carrying a plan out changes the share, so the next plan of its manifest
   has another name. The rewrite follows any operation attempted, the
   filing finished or stopped, since either may have changed the share.

By hand, `reelbarrow analyse <manifest>` prints steps 1 and 2's result for one
manifest as JSON: the document a fixture is (*Testing*, layer 1). `reelbarrow
plan [path]` prints steps 1–6's plan and gate for each manifest at `path`,
which is a manifest or a folder of them. By default it plans every manifest in
`REELBARROW_MANIFEST_DIR`.
Neither changes anything on the share; `plan` keeps each plan's case where
`REELBARROW_CASE_DIR` is set. SMB answers a name ending in a space with
`EIO`, whether or not it exists, and a measurement never guesses. So a
recorded folder the share won't stat is read from its parent's listing:
one the parent lists, or whose parent can't be listed, is the analysis's
`unreadable`, neither there nor missing, and fails `recorded paths`, so
the plan goes to review; one the parent doesn't list is missing. The
share's Samba lists a name Windows can't hold under a mangled name, never
its own, but such a name can't be made over SMB, and none was made on the
fileserver (E68). A failed job's missing folder has nothing to delete, and
passes `recorded paths`. Job 119's manifest records such a raw folder,
`Field of Dreams `, which ARM failed to make, so its plan deletes its empty
completed folder by itself. A refusal anywhere else while measuring leaves that
manifest unplanned, saying why, and the others are planned. A rule the planner doesn't have yet
fails a check, so a situation it can't plan goes to review, never files itself.
`reelbarrow file [path]` plans the same manifests and hands each automatic
plan to the executor, which carries out step 7, and prints each review or
hold plan and leaves it. In dry run it reports every change as refused, and
changes nothing on the share. It needs fanart.tv's key as well as
TMDB's token, so a film is never filed without the artwork only fanart.tv
has (Will, 2026-11-10). When live, it also needs Plex's URL, token, and
paths.
`reelbarrow replay [path]` plans cases again, from their recorded inputs
alone, on the code it runs, and reports what changed against each case's
recorded plan or a baseline's. It asks no provider and reads nothing on the
share. [`replay.md`](replay.md) describes it, and how a corpus of cases is
captured and used.

**Plans and their evidence.** A plan is what steps
1–6 make of one manifest: every operation with its reasons, and the gate's
outcome. Its case holds what it was made from: the manifest, the analysis
with the size and modification time of every path it found, and every
answer, among them the state of every library path the plan writes,
renames onto, or deletes, absent ones included. The answers also hold
the library's answer to which of its folders hold the film (*The
library, as a question*).
Its answers also hold every measurement of the files the analysis lists:
each video's properties, a transcode's packets, and a raw folder's disc. Each is a need keyed by its file's path,
size, and time, so a later run reuses it from an earlier case of the unit
where the file is unchanged, and measures only what is new.

**Measured once, and every measurement recorded.** A file unchanged since
an earlier case is not read again: measuring a pass over every manifest
is most of its time, spent on hashing and counting packets, which reads
every byte of each transcode (E61, E64, E66). So the planner asks every
measurement of the analysis before it plans, and the gatherer answers
each from the newest of the manifest's own cases that holds it, where its
file's size and time are unchanged. It never answers from another
manifest's case of the same path, so a measurement can't leave its job.
A measurement isn't reused:

- **where it failed**, as a service that didn't answer is asked again;
- **where the measuring has changed since**: each answer carries the
  `measure_version` that made it, raised by any change to what is
  measured or how, and a test fails any change to the measuring code
  until the version is raised or the change is declared not to measure
  differently. The version is the measuring's, not the release's, which
  would measure everything again at every release.

Every measurement is asked, not only those a stage reads, because a case
must hold what a later rule will read: a plan stopped at identify that
recorded no MD5s would replay as `unanswerable` the day a rule let it
reach classify, as two cases did for library paths when `RUNTIME_TOLERANCE`
was widened (E61). Once measurements are reused, measuring them all
costs only a new file's first reading, and a widened rule fails no case
for a missing measurement (E64). Each kind of measurement says
which entries of a listing it is asked of, so "every" is mechanical, and
a test holds that no stage reads one that isn't asked.

**Before filing, measured afresh, and only once a run.** The check before
filing asks every recorded need again, and a measurement is asked of the
measurer alone, never of an earlier case, so nothing is filed on a
measurement from an earlier run. A measurement carried over from a case
days old, of a file rewritten in place since, stops the filing as
`basis_changed`. A measurement this run made is kept for the run and
isn't made again, since a process's own measurement minutes old isn't
that risk, and reading a feature twice would double a filing's cost. Dry
run checks the same way, so the dry-run code stays the live code, and a
dry-run night shows the filing's cost.
Size and time can't see a file rewritten in place to the same size within
the share's time resolution; nothing on the share is known to do that, and
the fresh measurement before filing is the guard if something does.

The gate gives a plan one of three outcomes:

- **Automatic**: every item meets its bar in *Confidence*, and the plan files
  without a person.
- **Review**: a rule failed, or one the planner doesn't have yet was needed.
  The plan waits unfiled, its case saying why, until a release's new rule
  or a source's new answer lets a later run file it.
- **Hold**: nothing can decide it yet, because what it needs hasn't been
  ripped: a film's second disc (situation 4), or a service that didn't
  answer. A later run plans it again.

Every run plans every manifest again:

- In dry run, every plan is kept as its case, which is the data the dry
  run collects.
- Otherwise an automatic plan goes straight to the executor, with no
  confirmation step (*Confidence*).
- The executor checks that the evidence is still today's immediately
  before a plan's first operation: the manifest, every path the analysis
  found, and every recorded need, asked again, the planner being a
  function of its evidence alone. If anything differs it executes
  nothing, and the next run plans the manifest again. TMDB's and
  TheDiscDB's answers are kept for the run, so asking them again doesn't
  reach them; the library, which the run changes, is asked afresh.
- A plan with nothing left has nothing to do, so it is listed apart,
  counted by why, and never handed to the executor (*Nothing left*, in
  *The manifest*).

**Any order** (Will, 2026-11-09): *"the rules should ensure that manifests can
be processable in any order, with the library eventually being filled with the
best results."* A plan compares what its manifest brings with what the library
holds, and keeps the better. If the rules that prefer one file over another
are clear, the order manifests arrive in can't change where the library ends:
a file deleted lost to one that stays, or to one that later loses to a better
one. A manifest whose every copy loses to what is filed plans only deletions:
the re-rips of a disc already filed clean themselves up. The rules are clear
when:

- **Each file has one place it competes for**: its work, cut and disc, decided
  by the identity rows of *Confidence*. Two files either compete for one place,
  or are both kept.
- **Within a place, preference is a fixed order** that never consults arrival
  or a job's age (Will, 2026-11-09: *"our desired goal is the best possible
  outcome"*). Byte-identical copies are equal, so the one filed stays. Two
  copies the rules can't order go to review.
- **What the order compares is readable from a filed entry** as well as from a
  manifest: measured from the file where it can be, so the 2024 entries, which
  have no `disc.json`, compare too, and carried in `disc.json` where it can't,
  such as a raw copy's backup checks.

What order can change is the way there: which copies are filed and later
replaced, and how many plans go to review. A misidentified job planned after
its disc is filed can be matched to it by `crc_id`; planned before, it goes to
review.

### The LLM

Used for matching transcripts to episodes.
Volume is small — a handful of calls per disc. Will has Claude Pro, not an API
account. The options, as of 2026-10-05:

| option | cost | fit |
|---|---|---|
| **Anthropic API key**, pay as you go | Haiku 4.5 is priced per million tokens; one disc's matching prompt is ~5k tokens in and ~1k out, so roughly a cent per disc. Pro does not include API credit | the documented route for a service; text and vision; a spend cap can be set in the Console |
| **`claude -p` under the Pro subscription**, via `claude setup-token` (`CLAUDE_CODE_OAUTH_TOKEN`) | nothing extra; shares Pro's usage limits with interactive use | it works — the measurements above ran this way from the workstation — but Anthropic's Claude Code legal page says OAuth is *"designed to support ordinary use of Claude Code and other native Anthropic applications"*, that *"developers building products or services … should use API key authentication"*, and reserves enforcement *"without prior notice"*. A cluster service calling it unattended is at best a grey area, and enforcement would break ingest silently. It also puts the Node-based CLI in the image |
| **Google Gemini API** | a free tier with rate limits; free-tier inputs may be used to improve Google's products | text and vision; a viable zero-cost option |
| **OpenAI API** | pay as you go, comparable | text and vision |
| **A local model on worker-0's CPU** (Ollama or llama.cpp) | free | no GPU in the cluster: a 7–8B model would prefill a 5k-token prompt in minutes and is markedly weaker. Not measured. The workstation's RTX 4090 is not always on |
| **No LLM**: local sentence embeddings + one-to-one assignment | free | a plausible replacement for TF-IDF as the *independent* signal whichever LLM is chosen; does not read photos |

Whatever is chosen sits behind one small interface, so it can be swapped.
Because the gate requires two independent signals, a weaker provider sends more
discs to review rather than misfiling them.

### Secrets

TMDB and fanart.tv keys, the LLM API key, and a Plex token, all read from
the environment. They are SOPS-encrypted in the deployment repository; none
is ever committed here.

---

## Confidence: when a thing files itself

Will's bar is *"excellent" but not "perfect"*, and binary. Operationally, an item
files automatically only when **two independent signals agree and nothing
contradicts them**. Anything else goes to review. Each rule here is meant to be
read as a test case.

| decision | automatic when | otherwise |
|---|---|---|
| this disc is film X | ARM's identification (OMDb hit, CRC64 hit, or confirmed in the manual wait) **and** exactly one title within ±3% of TMDB's runtime for X | review — this is what catches situation 7 |
| a title is a whole of others: a play-all, or a documentary in parts | a DVD image's title whose transcode's cells hold 95% or more of another transcoded title's is that title's whole, whatever the manifest says: ARM compares the image's titles as the disc plays them, and MakeMKV may then trim one to just the parts kept beside it. *Willy Wonka*'s play-all (job 131) is: its parts 9–11 play 90% of it on the disc, so ARM kept it, and MakeMKV cut its fourth part, which wasn't extracted, so its transcode is 9–11 again. Until which to keep is decided ([hard-movie-cases](../todos/hard-movie-cases.md)), the plan goes to review. On the share's images a kept title sharing sectors with another holds 97.8% or all of it, or under 0.1% (E65). Otherwise, the manifest's titles were compared and give it `parts`, **or** its raw keeps the disc's structure and ≥2 others each ≥95% inside it, overlapping one another by <5%, play ≥99% of it (*Title identity* 4), **or** its length within 0.5% of the sum of ≥2 others **and** each of those others' audio is found inside it | treat as an ordinary title |
| … which of a whole and its parts is kept | as the deployment's ARM decides (Will, 2026-10-28): a series keeps the parts, and the whole's transcode is a leftover; a movie disc keeps the whole when each part after the first starts within 1 s of one of its chapters and the parts follow one another, and the parts' transcodes are leftovers; parts that interleave are kept, and the whole's transcode is a leftover | keep both |
| a file is a duplicate | identical video stream hash to a file being kept | not a duplicate |
| a failed job's folders are leftovers | the manifest's state is `failed` **and** every folder it names, and every raw folder intake found for it, holds no file. Its state is final, so nothing more of the job's will arrive; `rmdir` refuses a folder not empty, and the check of the evidence one changed since planning. The plan deletes and does nothing else, so it needs no identity and writes no case into the library (Will, 2026-12-08). Its case goes to the case folder when `REELBARROW_CASE_DIR` is set, the one way to keep it (Will, 2026-12-11); unset, the report is the account, and its last line says no case was kept. A job still `running` is never one, since ARM makes a job's folders before it fills them; one that succeeded and left nothing put its output where no manifest says | its folders are planned as any job's, for review on its state |
| best copy | rule 1: every stream's hash identical → the copies are equal, and the one filed stays. Rule 2: same disc identity, one copy a failed job's → keep the library's, where that is whole (*A failed job deleted*, below). Otherwise one copy incomplete (a raw copy whose `sizes` didn't pass or whose `hashes` failed, missing files other than titles with a `reason` for having no transcode, decoded length short of its raw title's) → keep the complete one. Rule 3: same disc, two Blu-ray backups whose bytes differ, the job's `hashes` `passed` → keep the job's, which was checked. The filed one's own check isn't read (*A set replaced for a better one*, below). Between two transcodes of one disc title, *Which transcode is better*, below | ask — never choose by size or bitrate |
| a transcode is raw title X | by the raw's form. **DVD image:** the manifest's `titles` pair them, through the title's MKV in `titles/`, **and** the transcode matches that MKV as for DVD MKVs, **and** the MKV is exactly one unbroken run of the image title's cells, in length and in each chapter's start within 0.25 s. The run is found rather than taken to be the whole title: MakeMKV trims the low-rate cells a copy protection pads a title with from its start and end, on a play-all taking whatever follows the first, and drops the frameless cells of a few sectors from the MKV while counting them as kept (E65). The title's TheDiscDB length is counted over the run and the frameless cells beside it, as MakeMKV counts it. A transcode isn't matched with the image's title alone: HandBrake keeps the length of a stub whose chapter mark it drops, so 30 of 149 transcodes missed their whole title (E65). **DVD MKVs:** the MKV, which is the transcode's source, matches it in length and chapters within 0.25 s, one to one, the MKV allowed one final chapter more where it starts within 1.5 s of its end, which HandBrake drops from an MKV as from a playlist (E38). **Blu-ray:** the manifest's `titles` pair them **and** the transcode's video stream's length is within 0.15 s of the one predicted from the playlist (the video's, not the file's, which is its longest stream's: job 25's `title_26.mkv` runs its audio 0.25 s past its video, E59); without a map, that prediction assigned one to one, playlists that differ only by clips of black silence counting as one. The prediction is HandBrake's (1.10 and 1.11): the playlist's length, except that where a chapter mark starts within 1.5 s of the end, the transcode stops at the keyframe at or before that mark, which the clip's `.clpi` lists (E35) | pair by fingerprint; candidates that share their audio, as featurette variants do, → review |
| a title is an extra of film X | shorter than the feature, not another cut or another work, from a disc identified as X or as X's bonus disc. Shorter than 40 minutes, it is neither. As long, it shares under 5% of its audio with the feature, **and** TheDiscDB labels it, and not as `MainMovie` or `Episode`: audio alone can't tell an extra from a second film, which shares none of it either (*Title identity* 2). The highest coverage of a title not the film is 1.2%, and the lowest of another cut 94.9% (E67) | review |
| two cuts of one film | fingerprint coverage ≥ 90% with a monotonic offset | edition **names** always need a source — the case photo, or TMDB/IMDb release data naming those exact runtimes |
| a bonus disc | no title near the film's runtime **and** the disc says so (volume label, embedded disc name, or the case photo) | review — otherwise indistinguishable from a misidentified disc |
| episode N | the LLM matcher assigns it with high confidence **and** an independent signal agrees (the TF-IDF baseline's assignment, the reference runtime, or a case photo's episode list) **and** the season assignment is one-to-one with no duplicates | review the disc's whole mapping |
| filing into an existing folder (situation 9) | the existing entry is the same work by TMDB ID **and** every role below resolves by its own rule | review the whole fold |
| … which transcode is the film | same cut (fingerprint coverage ≥ 90%, lengths within 1%) **and** the newer is encoded from a source of equal or higher resolution → keep the newer, current-preset transcode (Will, 2026-10-05) | a different cut is an edition (situation 5), not a replacement; a newer transcode from a *lower*-resolution source (a DVD rip beside a Blu-ray one) → review |
| … which raw survives | a job's DVD image, over MKVs filed of the disc, where each filed MKV has every stream's packets the same as one MakeMKV extracted from the image → keep the image, drop the MKVs. This compares what each holds, so it asks no disc identity (*A set replaced for a better one*, below). Where nothing extracted from the image is there to compare, as with an image already filed: a decrypted full-disc image (ISO, `VIDEO_TS`, `BDMV`) of the same disc (its content hash, or `crc_id` against MKVs with no hash, or for an image without either its volume label) holding, for each per-title MKV, a title whose chapters start within 0.25 s of the MKV's (by ffprobe; an MKV with none has one, at 0) and whose length is within 0.25 s of the MKV's, the title allowed one final chapter of ≤ 1 s more than the MKV, the stub MakeMKV drops, and its length then taken without it, is a superset of them → keep the image, drop the MKVs. Structure can't tell two pressings with the same edit apart, a widescreen and a full-screen one, which is why disc identity comes first (*Situation 9*). A DVD image whose `sizes` and `hashes` both passed, and whose every file in `titles/` is an `extracted` of the manifest's `titles` that the image holds as a run of that title's cells, or as stills (below), → keep the image, drop `titles/`. Two raws of different discs (a DVD and a Blu-ray of one film) are both kept, each in its own `raw/<disc>/` | review |

**Which transcode is better.** Two transcodes of one title of one disc are
compared by rules in order (`stages.choose.transcodes`). Each decides only where
those before it found the two alike:

1. **Every stream equal**: the same copy, and the one filed stays.
   The disc title's tracks are its MKV's, or its playlist's in a Blu-ray backup,
   which `mkvmerge` reads. A text subtitle track that neither lists is the
   picture's closed captions, which HandBrake writes as `ass`: a track kept like
   any other.
2. **Source**: the one from the higher-resolution source, by the raw copy each
   was made from, never by its own frame, which cropping changes. Not built:
   both are of one disc so far.
3. **Container**: Matroska, over one that can't carry the identity and
   subtitle flags reelbarrow writes.
4. **Tracks kept**: each of the source's audio tracks at its channels, and
   each of its subtitle tracks. A downmix of a track isn't another track, and
   is told from a commentary by order: HandBrake writes tracks in the
   source's order, so a stereo track ahead of the 5.1 is the 5.1's.
5. **Default audio**: the source's own default track at its full channels.
6. **Picture**: more bits a sample, where the two are of one frame size and
   rate. Where they aren't, the next rule decides.
7. **Encoder**: the newer HandBrake.
8. **Date**: the newer encode, last.

Neither size nor bitrate is compared, and no rule knows a preset, since
presets are a deployment's own. The two go to review where:

- each keeps something the other lacks;
- either has a track its disc title doesn't;
- either was written by something other than HandBrake, or doesn't say when.

**A rip deleted for a better one.** A job that ripped its DVD to MKVs alone is
deleted whole where nothing of it is worth keeping. All of these hold, or it
goes to review:

- An image in the library has the disc's CRC64. It is required, because
  matching lengths and chapters can't tell two pressings of one edit apart. An
  image re-stamped when it was made always goes to review. A disc can have no
  CRC64 to give: *Von Ryan's Express*'s files are dated before 1601, which
  pydvdid refuses. Then what the two hold decides, below.
- The image is no shorter than its own directory says its files reach. A
  partial image lists every file whole, so its content hash can't say this.
- The image holds each MKV as one run of a title's cells. Where several titles
  fit, they play the same bytes: *The Shack*'s image lists its film in three
  title sets that lie in one place.
- Each transcode has exactly one of the library's of its title, by length and
  chapters, that no other has, and that one is the same or better.

**A disc with no CRC64 is told by its streams.** For each of the job's MKVs, the
cells it would be are read out of the filed image, and every video, audio, and
subtitle stream of the MKV has to be among theirs, hash for hash
(`TitleStreams`, `CellStreams`). Another pressing of the film is as long and
holds other streams, so no id is needed (E78). Two things are left out of it:

- **Closed captions**, which a DVD carries inside its picture. MakeMKV reads them
  into a text track, and its MKV's picture lacks them.
- **Streams only the image has**: a title's cells can hold subtitle tracks that
  its menus don't list, and MakeMKV leaves those out.

It reads gigabytes of each, so it is asked only where a whole image has one place
as long as each MKV. Where the disc has a CRC64 it isn't asked at all: an id that
says the image is another disc isn't overruled.

**A copy to be deleted raises no question of how to file it.** A plan that files
nothing passes the checks that ask one: a whole beside its parts, and a subtitle
track that may be wrongly forced.

**A set replaced for a better one.** A job that kept its disc whole, as a
Blu-ray's backup or a DVD's image, is weighed as a set where the library holds
the same disc in the same form, or a DVD as MKVs (`stages.choose.sets`). Its transcodes and its raw
copy are judged apart: the same raw copy says the two rips had one source, and
nothing of how each was encoded.

The raw copies are compared by their bytes, file by file, and only once the
transcodes leave a winner, since that reads tens of gigabytes:

| the job's raw copy against the filed one | Blu-ray backup | DVD image |
|---|---|---|
| the same bytes | the filed one stays | the filed one stays |
| not the same, the job's `hashes` `passed` | the job's replaces it | review: a DVD has no hash table, so `passed` checked nothing |
| not the same, the job's `hashes` `not_run` | review | review |

- **Whether the filed copy passed its own check is never asked**, since only
  `disc.json` records it, and the library isn't read for its records. It needn't
  be: the same bytes as a checked copy are as good as checked.
- **The disc's own hash table can't check a filed backup.** MakeMKV keeps it
  (`MAKEMKV/AACS/ContentHash000.tbl`), a hash for each 192 KiB of each clip, but
  of the clips as encrypted, and a backup's are decrypted (E75).

**A DVD's image replaces the MKVs filed of it** where it holds every one. The job
still has the MKVs MakeMKV extracted from its image, each found to be a run of
the image's cells, so each filed MKV is compared with those:

- **The same is every stream's packets the same** (`VideoPackets`): video, audio,
  and subtitles. The CRC64 *A rip deleted for a better one* requires isn't asked.
  That stands in for a comparison that rule can't make, since a filed image's
  extracted MKVs are gone. Here only the filed folder's name and `disc.json` say
  what the CRC64 was, and neither is evidence.
- **The image is whole** by its own directory, as well as by MakeMKV's checks.
- **The MKVs go last**, once the image and its `disc.json` are in the library, in
  a folder of their own: `{dvd-<crc64>}` gives way to `{thediscdb-<hash>}`.
- **MKVs none of which is as long as one of the job's** are another disc's, and
  the plan stays in review on `library`. One that alone has no match, or whose
  streams differ, sends the plan to review saying so.

One set wins only copy for copy:

- **The library's** is as good or better of everything the job has: the job is
  deleted, and the library doesn't change.
- **The job's** is as good or better of everything the library has: each lesser
  transcode is deleted just before its replacement moves in, what the library
  lacked is added, and `disc.json`, `movie.nfo`, and the artwork are written
  again, since their sources may have changed. Artwork no provider has any more
  stays. Each earlier filing's case stays, as history.
- **Otherwise it goes to review**: each side has the better of something; two
  transcodes can't be told apart; a filed video is as long as two titles of the
  disc; or the library holds an extra the job lacks, or a file no filing writes.

**A failed job deleted.** A job that failed has its folders cleaned up wherever
that loses nothing (`stages.choose.failed`, `stages.join.nothing_to_file`):

| what it left | deleted where |
|---|---|
| empty folders | they are its own, as it left them |
| a raw copy alone, the rip stopped part way or whole | the library holds the disc whole |
| transcodes | the library has each as good or better, as for any job |

The library holds the disc whole where it has one of:

- **A Blu-ray backup** with its content hash, each clip as long as its `.clpi`
  says. The hash can't say the backup is whole: it is made from the `.clpi`s,
  and a rip stopped part way has them all.
- **A DVD image** with its content hash or CRC64, no shorter than its own
  directory says.
- **MKVs** that each of the job's is one of, every stream's packets the same.

Where the library doesn't, the raw copy stays, in review: a whole one can still
be transcoded, and the job made good.

For the first two the job's copy isn't read, since the library's is whole and
the job's has nothing to add. What is compared is each file's name and size. A
file the library's copy lacks, or has shorter, sends the plan to review. The
exception is a whole Blu-ray backup whose `hashes` passed. It is known to be
read right, and whether the library's was isn't asked, so it is deleted only
where the two are the same byte for byte, and otherwise goes to review. That
leaves out `MAKEMKV/`, which isn't what the disc plays. One file is left out of the
names and sizes, `MAKEMKV/discattd.dat`, which MakeMKV writes of each rip: it alone differs among
four rips of *The Rescuers* (E77).

An incomplete copy in the library goes to review. None is there (E77), and
filing requires a raw copy's `sizes` passed.

**A folder's name doesn't say whose it is.** Deleting a failed job's folder frees
its name, which ARM can give a later rip. ARM makes that rip's folder before it
fills it, so the failed job's manifest then names the empty folder of a rip
still running. So nothing changed more than a minute after the job finished is
deleted as its own: a failed rip's last write is within a second of its finish
(E77). For a job whose manifest records no finish, its own filing is the bound
instead (*Nothing left*, in *The manifest*).

**The episode matcher.** Whisper transcripts from two windows per episode (to
survive a cold open or recap), plus reference text from several sources, given
to an LLM that must return a one-to-one mapping with per-item confidence and
quoted evidence. References: Wikipedia episode lists (which had all 13 Tweety
synopses), TMDB (which had 2), IMDb plots, and OpenSubtitles text where
available (dialogue-to-dialogue is the strongest signal, but free accounts allow
5–20 downloads a day). The quoted evidence is kept in the case.

Measured on 2026-10-05 with Claude Haiku 4.5 over the 13 Tweety transcripts
(through `claude -p` with a JSON schema):

| references given | correct | notes |
|---|---|---|
| episode names only | **8 of 13** | the wrong ones were confident: the "Cajun Canary" episode went to *The Maltese Canary* at 0.75 |
| Wikipedia synopses | **13 of 13** | its one 0.6 was E08 by elimination — the same episode TF-IDF found hardest |

Two things follow. Reference text decides the outcome far more than the model
does, so gathering synopses is a first-class step. And a model's own confidence
is not calibrated — a wrong answer at 0.75 is exactly why the gate requires an
independent second signal rather than a confidence threshold. Repeating the
names-only prompt (E28) sharpened both points; see *Testing*.

A misfiled automatic decision is, per Will, a bug: the fix is a new row in the
table above plus a regression fixture, not a confirmation step.

The runtime bar has met one disc it sends to review on evidence alone: *The
Hallelujah Trail*'s DVD runs 155.5 min where TMDB and the AFI catalogue give
its 165-minute roadshow length (E38). TMDB holds one runtime a film, so a disc
of a film released at two lengths fails the bar, and review is the right
outcome until a source of each release's length is evidence.

The thresholds in this table — ±3% runtime, 90% fingerprint coverage, what
counts as "high confidence" from the matcher — are starting points. They are set
from the evaluation results in *Testing*, not chosen in advance and defended.

---

## Testing

Will raised this on 2026-10-08: *"how should we set up a testing framework for
assessing the success of the system? Especially since it will depend on a model,
and model behaviour can be non-deterministic? Maybe we can use something like
https://inspect.aisi.org.uk/ ?"*

### What success is measured as

Following Will's rule that an automatic misfile is a bug and a review is only a
cost, the system is judged on two numbers, in this order:

1. **Misfile rate** — of the decisions the gate let through automatically, the
   share that were wrong. Target: zero.
2. **Automation rate** — the share of decisions filed without a person. Higher
   is better, never at the expense of the first.

The unit under test is the **whole decision**: the model's answer, the
independent second signal, and the gate. A model wrong 30% of the time is
acceptable if the gate always catches it; one wrong 1% of the time is not if the
gate lets that 1% through. So no layer below scores the model's raw accuracy as
the headline.

### Run-to-run variance, measured

The names-only matching prompt (no synopses), run four times on the same 13
Tweety transcripts with Haiku 4.5 (E27, E28):

| run | correct |
|---|---|
| 1 | 8 of 13 |
| 2 | 9 of 13 |
| 3 | 6 of 13 |
| 4 | 9 of 13 |

- **One run proves little.** Every model-dependent sample is repeated.
- **Consistent is not correct.** `d1_title_2` (*The Cat Who Knew Too Much*, the
  "Cajun Canary" episode) went to *The Maltese Canary* in all four runs, at
  0.75–0.85. Majority voting or self-consistency would have approved it. Only an
  independent signal or better reference text catches it, which is the case for
  the two-signal gate made with data rather than argument.
- **Output format drifts despite a JSON schema.** Run 4 answered with episode
  names instead of `E05`; a naive scorer read 0 of 13 where the content was
  9 of 13. The schema must restrict episode answers to an `enum` of the valid
  IDs, and scoring must count malformed output separately from wrong answers.

### The layers

**1. Deterministic tests — pytest, every commit.** Everything that is not the
model: disc identity, play-all detection, duplicate checks, fingerprint
alignment, planning, and the gate's rules. They run on **frozen fixtures derived
from the media**, not the media: ffprobe JSON, Chromaprint fingerprints, Whisper
transcripts, disc content hashes, ARM manifests. These are small enough to commit,
so CI never needs the share. Model replies are recorded and replayed, so the
gate's behaviour for a given set of answers is exactly reproducible.

Fingerprints are safe to publish. Each frame is 16 two-bit comparisons between
regions of a 12-bin chroma image, octaves folded together and timbre and phase
discarded ([how Chromaprint works](https://oxygene.sk/2011/01/how-does-chromaprint-work)),
about 260 bits a second, from which neither speech nor music can be recovered.
AcoustID publishes millions of them under CC BY-SA
([AcoustID database](https://acoustid.org/database)). They are stored as
fpcalc's `-raw -plain` text beside the container duration they are checked
against, as in `tests/fixtures/fingerprints/`. Open films such as Blender's
would avoid the question, but hold none of the situations: none has a second cut, and
one made by splicing tests only the splice.

A fixture is named for the situation it holds, not for the job or file it was taken
from. Filing empties the folders it came from, and a job number tells a reader of
the tests nothing. Where it came from is in the commit that added it.

**The planner's fixtures, case by case.** A fixture is a folder under
`tests/fixtures/<situation>/` holding one job's case, `reelbarrow.json`, as
`reelbarrow replay --export` writes it. It holds the job's manifest, the
listing of its files and each measurement of them, the replies the planner was given
(TMDB's as `python -m reelbarrow.tmdb.client <imdb_id>` records them, and
TheDiscDB's as `python -m reelbarrow.thediscdb.client <content hash>` does),
and the plan, with its plan as a person reads it in `plan.txt`.
`tests/cases.py` loads it as intake would see the job on the share. The
planner reads the same evidence from a fixture as from the share, so a
fixture is what `reelbarrow plan` records.

- **Captured with the rule that reads it, never ahead of it** (Will,
  2026-11-09). A capture made before its rules has to guess at what they need
  and at the loader's shape. The manifest's fields were chosen the same way,
  each traced to a rule that reads it; Will, 2026-11-08: *"An interface that
  includes everything is both fragile and wasteful."*
- **What a rule reads, no more.** The document holds each file's size and
  modification time, and a video's length and chapter starts. It grows a
  field when a rule first reads one. Video MD5s, fingerprints, and Blu-ray
  hashes came that way. So did a Blu-ray's playlists and clips, as
  `bluray.Backup.from_folder` reads them, and so would a DVD image's
  `lsdvd -c -d -v -Oy` output. TMDB's replies keep
  only the fields identify reads.
- **Run in the pod, only results copied out.** Media streamed through
  `kubectl exec` ran at 17.6 MB/s (E25) and truncated two fingerprints (E30).
  Compare a checksum of the output taken in the pod with one taken after the
  copy.
- **Captured by the branch's code, before it is released**, since a case's
  fixture lands with the rule that reads it. A pod made from the CronJob's
  template already has reelbarrow's dependencies, so the branch's
  `src/reelbarrow` as a zipapp runs there read-only against the share, as
  *Running a branch's code in the cluster* in [usage.md](usage.md) says.
- **Checked against a fresh listing** from the pod: its file count, sizes and
  durations. That catches a truncated capture.
- **No Whisper transcripts** until [episode-matching](../todos/episode-matching.md),
  the first spec that reads them, settles whether they are committed.

**2. Model evaluations — Inspect, on demand and on any prompt or model change.**
[Inspect](https://inspect.aisi.org.uk/) (UK AISI; Python, `pip install
inspect-ai`) maps onto this directly:

| Inspect piece | here |
|---|---|
| dataset | one sample per decision: a disc's episode mapping, a case photo, a "which film is this" for a misidentified disc or a second film on a disc. Targets are known answers |
| solver | reelbarrow's own prompt and call, not a reimplementation. So reelbarrow's model interface is pluggable, and the eval drives it through Inspect's model layer. That gains Inspect's logging, caching, and provider switching |
| scorer | custom, scoring the **gate's outcome**: filed correctly, **filed wrongly**, sent to review, or invalid output |
| epochs and reducer | each sample repeated N times (10 to start). A custom reducer fails the sample if **any** epoch filed it wrongly; a mean would hide a 1-in-10 misfile |
| several models | Haiku against Sonnet, as cost against automation rate |
| log viewer | the transcript, reference text and evidence behind every wrong answer |

Inspect's datasets, custom solvers and scorers, epochs, and multi-provider support
are documented; the reducer behaviour described here has not yet been exercised.
At this volume a full run costs pennies.

Whisper transcripts are frozen fixtures for this layer, so it isolates the model.
A separate, slower end-to-end eval runs the whole pipeline from media, so a
Whisper change is measured too.

**3. Dry run against the real share.** The deployed service in dry-run mode
plans everything and executes nothing; its plans are compared row by row with the
fixtures table.

The share as the dry run planned it is kept: the snapshot
`rpool/storage/media@reelbarrow-corpus-2026-12-11` is held by the tag
`reelbarrow-corpus` (`zfs holds` lists it). sanoid prunes only its own
`autosnap_` snapshots, and the hold refuses a `zfs destroy`, so the snapshot
outlives the two-year monthlies. It holds every job's files as they were
before filing moved, edited, or deleted any of them. A rule that needs a
measurement no recorded case has is developed against a read-only clone of
it. It costs only the space of what has since been deleted or rewritten.

**Replay, over the cases.** Each planner fixture is a case,
`tests/fixtures/<situation>/reelbarrow.json`, with its plan as `plan.render`
prints it in `plan.txt`. `reelbarrow replay` plans it again from what it
recorded, and the tests require every fixture `same` and each `plan.txt` byte
for byte. Every other test plans a fixture's case as replay does, through
the gatherer's loop and the case's own recording, and varies it as another
input would arrive: another library, or the case with another manifest,
analysis, or reply. So the tests' path to a plan is the application's,
and nothing reshapes a case into a form of the tests' own. The corpus the
case folder keeps is replayed the same way, against
a baseline made at a branch's merge base, so a rule's change shows as the
cases it changes ([`replay.md`](replay.md)).

**Any order, as a test.** `tests/test_any_order.py` lays every planner
fixture out on one synthetic share and files it as `reelbarrow file` would,
in six shuffled orders. Each order is run again until a run changes
nothing, and every order must end in the same library: every path, each
file filing wrote by its bytes, and each media file by its size. Four
fixtures are re-rips of a disc another files, so it holds the property for
them, and catches a plan that depends on an unrelated one's
outcome, such as a folder listed or a name taken.

**4. Production feeds the eval set.** Every case the gate sent to review
and a later rule or source decided is a gate catch, and its case becomes
an eval sample with the answer that decided it. Every misfile found later
becomes an eval sample **and** a layer-1 regression fixture, per Will's
rule that a misfile is a bug.

### The eval set has to be bigger than Tweety

With zero misfiles across N independent decisions, the 95% upper bound on the
misfile rate is about 3/N (the rule of three). Thirteen episodes × 10 epochs is
130 decisions, bounding it only to ~2.3%, and epochs of one sample are not
independent, so the real bound is weaker. "Excellent" needs hundreds of distinct
decisions.

The library already holds labelled TV: Witch Hunter Robin (26 episodes), Miss
Fisher's Murder Mysteries, Leverage, and 122 NOVA episodes. Strip their names,
shuffle them into synthetic "discs" (inserting a concatenated play-all where
useful), and ground truth is free. Two cautions:

- Some NOVA filings were wrong until renumbered by hand in 2024, so spot-check
  that ground truth before trusting it.
- Hold out a test split that prompts are never tuned against, so the prompt does
  not overfit Tweety or whatever set it was developed on.

Movies: the misidentified Polar Express, the two Rescuers films, Robin Hood's
cuts and its bonus disc, and the backlog's labelled-by-hand films.

### How this sets the gate

Thresholds in *Confidence* are tuned on the development split until the
any-epoch-misfile count is zero there with margin, then confirmed on the held-out
split. The automation rate measured on the held-out split is the honest estimate
of how much will need review. Auto-filing of a decision type (episodes, case
photos, second films) is not switched on until its eval passes on the held-out
split.

---

## Target layout

### Movies

```
movies/
  Robin Hood (2010) {tmdb-N}/
    <feature or edition files — see Editions>
    movie.nfo · poster.jpg · fanart.jpg · clearlogo.png · disc.png · …
    reelbarrow-<hash>.json              each filing's case
    Featurettes/                        extras by extra type, as TheDiscDB names them — see Extras
      <TheDiscDB's name for it>.mkv
    Other/                              an extra TheDiscDB doesn't know
      ROBIN_HOOD_title_17.mkv
    raw/
      .ignore · .nomedia                plus the library-wide .plexignore
      ROBIN_HOOD {thediscdb-070ACEFF3387A487A65976ACBA9176D6}/   one folder per disc
        Robin-Hood_179332820300.iso
        disc.json                       the manifest as filed: the disc, the film, raw → library file
      ROBIN_HOOD {thediscdb-D7EC3CD613B9D5693D751F719FDF9258}/   the bonus disc
```

`raw/` gets **one subfolder per disc**, named by volume label and identity
(*Disc identity*): `{thediscdb-<content hash>}`, or `{dvd-<crc64>}` for a DVD
ripped to MKVs before ARM recorded the hash. Always —
even for a single-disc film — so a later bonus disc, re-rip or second disc of a
split film has an obvious home. `disc.json` records which raw title became which
library file, so a re-transcode or a menu-driven play of the raw copy (goal 2)
never needs this pipeline again. The 2024 entries keep their flat `raw/`; they
are not migrated.

**`disc.json` is the manifest as filed** (Will, 2026-11-11, asking *"Do you
think we could get to a place where simply copy the manifest to the library
folder instead?"*). It uses the manifest's own models for the disc, its raw
copy and its titles, so a reader of one reads the other, and
[`disc.schema.json`](disc.schema.json) is generated from them
(`reelbarrow.disc_record`). It isn't the manifest copied as it stands, which
would be wrong in the library four ways:

- **Its paths go stale at filing.** A manifest's point into `import/`.
  `disc.json`'s are where the files are now, relative to the disc's folder,
  so a renamed film folder leaves them right.
- **Its identity is the producer's claim**, which can be wrong (job 34's is
  the US release's name for the film; job 24 named The Polar Express as another film).
  `disc.json` holds the identity decided, a TMDB id. It names the manifest it
  was filed `from` by source, id, and content hash. The case beside it
  keeps the manifest itself.
- **It can be silent on what `disc.json` is for.** A job from before the raw
  copy's record has no `titles`; which raw title became which file is known
  only from the planner's pairing by content, recorded in the same shape, the
  title known by its MKV since there is no disc number for it.
- **It describes the job, not the folder**: the run's state and times, its
  completed folder, and titles filed nowhere. Two films from one disc are two
  folders.

As in the manifest, absent means not recorded: a raw copy never checked has no
`check`, rather than one that reads as passed.

A Blu-ray backup files whole. Its folders are each renamed into the disc's
folder, beside `disc.json`: `BDMV/`, `CERTIFICATE/`, and `MAKEMKV/`. Its `arm-job.json` is
deleted, since `disc.json` supersedes it. The analysis holds that stamp's
size and time, so a stamp changed since planning is left.

A backup goes to review where any of these hold:

- it holds anything else at its top;
- it isn't whole by both its checks;
- `reelbarrow analyse` couldn't read it.

`disc.json`'s `titles` are the manifest's: every playlist with its reason, and
each transcode at the path it is filed at.

A DVD ripped to an image files as the image and `disc.json`. Its `titles/` is a
leftover, by *Confidence*, and so is an `arm-job.json` left from before the raw
copy's record, which `disc.json` supersedes. `disc.json` then
records each library file against the image's `disc_title`, which a player or
HandBrake opens directly, rather than against an MKV that no longer exists.
What MakeMKV kept of a title isn't recorded: another rip of the same disc may
keep other cells, and the title is opened by its number. A DVD image goes to
review where its `sizes` or `hashes` didn't pass, where its folder holds
anything but the image, `titles/`, and a stamp, or where `lsdvd` couldn't read
its titles:

```
      PINKY_AND_THE_BRAIN_D2 {thediscdb-5AB3841B18A20A8E07063117A4304DF3}/
        Pinky-and-the-Brain_179261218992.iso
        disc.json
```

**Two films on one disc** (situation 6): the films are split into their own folders.
The disc's raw and its extras stay with the *first* film — the one ARM
identified, unless the review says otherwise. The second film's `raw/` holds one
plain text file named after the disc folder, so a listing of `raw/` reads the
same in both places:

```
The Rescuers Down Under (1990) {tmdb-N}/raw/RESCUERS_35TH_ANNIVERSARY {thediscdb-61DBE8E9A1F5005212480C2C17E20950}.txt

  The raw disc for this film is stored with The Rescuers (1977):
  ../../The Rescuers (1977) {tmdb-N}/raw/RESCUERS_35TH_ANNIVERSARY {thediscdb-61DBE8E9A1F5005212480C2C17E20950}/
  This film is playlist title_71 on that disc (77:07). The disc's extras are
  filed with The Rescuers (1977).
```

Not a symlink. The cluster mounts the share over CIFS with no `mfsymlinks`
(`video-pv` mount options are just `rw`), so a symlink could only be made on the
fileserver itself. It would not survive a copy to exFAT, a Windows client, or
most backup tools. A text file reads the same everywhere, and the first film's
`disc.json` records both films for any program that needs it.

**A film split across discs** (situation 4): concatenate the parts losslessly with
`mkvmerge` into one file, which every player handles, rather than relying on
`- part1/part2` stacking. Unverified: Around the World's two discs (jobs 39 and 48) are its first case.

### TV

```
shows/
  The Sylvester & Tweety Mysteries (1995) {tmdb-9867}/
    tvshow.nfo · poster.jpg · fanart.jpg · …
    Season 01/
      The Sylvester & Tweety Mysteries - S01E01 - The Cat Who Knew Too Much.mkv
      The Sylvester & Tweety Mysteries - S01E01 - The Cat Who Knew Too Much.nfo
      …
    Featurettes/ · Other/ …             extras, as for a film
    raw/
      SYLVESTER_TWEETY_MYSTERY_D1 {dvd-c27d6c87dc7dbea2}/
        THE SYLVESTER … DISC 1-B1_t00.mkv …    including the play-all
        disc.json
      SYLVESTER_TWEETY_MYSTERY_D2 {dvd-7da9a52fcee55723}/
```

The play-all's transcode, where ARM made one, is a leftover; its raw stays,
because it is part of the disc. A job whose titles were compared
(`raw.titles_compared`) has no play-all transcode.

### Extras

An extra is filed by its **extra type**, Plex's and Jellyfin's word, in the
folder Plex reads for it
(<https://support.plex.tv/articles/local-files-for-trailers-and-extras>),
which Jellyfin reads too. Both list each extra under its film, of its
folder's extra type, and both show its **file name** as its name, not its
Matroska segment title or tags (E52). The file name is its **extra name**,
and `reelbarrow.extras` gives one disc's extras theirs together.

```
movies/Dredd (2012) {tmdb-49049}/
  Featurettes/
    Mega-City Master - 35 Years of Judge Dredd.mkv   its TheDiscDB label's name
    Dredd.mkv                                       from "Dredd Featurette"
  Trailers/
    Theatrical.mkv                                  from "Theatrical Trailer"
  Other/
    DREDD_playlist_00800.mkv                        a disc title TheDiscDB doesn't label
```

**From a TheDiscDB label** where [TheDiscDB](https://thediscdb.com) knows
the disc by its content hash (*Disc identity*). One of its entries must match
the extra's disc title in number and in length, within a second. An entry
lists one of three things:

- a DVD's `disc_title`;
- a Blu-ray's playlist;
- a clip, which stands for the playlist that plays that clip whole and
  alone. TheDiscDB often lists an extra this way instead.

*Whole* is to the tick: the play item's in and out times are its clip's
presentation start and end in its `.clpi`. A play item can play any stretch of
a clip (a menu loop plays a long one five seconds at a time), and one playing
part of a labelled clip isn't that extra. Of the 98,493 play items on the
share's 93 Blu-ray backups, 88,698 play their clip whole. Of its 3,337
one-clip playlists, 157 play part of theirs (2026-12-10).

The length check is no stand-in for that. On the 38 Blu-rays TheDiscDB knew,
every one-clip playlist of a labelled clip was within its second, whole or
not. The length is checked for what it does catch: a label that isn't of what
plays. On our 47 Blu-rays TheDiscDB knows, the lengths of 20 of its 219
labelled playlist entries disagreed with their playlists' (2026-12-11). Each
of the 20 is better under the fallback name:

- a menu loop labelled for one pass of it;
- a play-all labelled for less than it plays;
- *The Dark Knight Rises*'s feature, 13 minutes longer than its label.

TheDiscDB keeps whole seconds, cut: Dredd's 867.909 s playlist is 0:14:27
there. A DVD disc title's length is counted as MakeMKV counts it, each cell's
whole seconds.

**A Blu-ray playlist TheDiscDB doesn't list** takes the label of one it lists
that plays the same clips between the same times, where every such one agrees.
Two such playlists are one disc title (Will, 2026-12-07). Job 79's
`00800.mpls` and `00612.mpls` are byte-identical. MakeMKV listed one of them
for TheDiscDB, and ARM's HandBrake transcoded the other; each took the first of
the two by its own order. Join finds the label, so every role is corroborated
by it, the feature's too.

A match by the film and its disc titles' lengths isn't one (Will, 2026-12-03:
*"Content hash only. Correctness matters. If we add a feature to start
submitting to TheDiscDB, then we may want to open that back up."*). A wrong
name from a wrong match is a misfile, and the fallback is always safe.

- **Read through its GraphQL**, every TheDiscDB release record holding the
  hash (Will, 2026-12-03: *"Option C, let's use their API."*, over a pinned
  copy of its data repository), each reply recorded as TMDB's are. Its REST
  lookup, `/api/dischash/<hash>`, answers one release record of several,
  so it can't serve the rule that follows (E53). One pressing
  can be several releases' records; an entry takes a TheDiscDB label only
  where the release records that label it agree (*"Take titles that are
  agreed upon across matching records, fallback for the rest."*). On the
  45 discs of ours it knows, 6 had two release records, and all 510
  labelled entries agreed (E53). Only the content hash is sent. TheDiscDB
  not knowing a disc is an answer, which gives no labels, and reelbarrow's
  naming gives each extra without one its fallback name; TheDiscDB not
  answering holds the plan, as TMDB not answering does (Will, 2026-12-04:
  *"If TheDiscDB is down, we may want to consider holding off from filing
  - as there's not another opportunity for us to know the most 'correct'
  way for the extras to be filed."*).
- **A TheDiscDB label's type to a folder** (Will, 2026-12-03: *"we need to
  have a mapping from TheDiscDB's types to Plex's types, so we know what
  folders to file them in"*):

  | TheDiscDB type | folder |
  |---|---|
  | `Featurette`, `Extra`, `Music` | `Featurettes` |
  | `DeletedScene` | `Deleted Scenes` |
  | `Trailer`, `Interview`, `Scene`, `Short` | its own: `Trailers`, `Interviews`, `Scenes`, `Shorts` |
  | anything else | `Other` |

  For `Extra`: *"Good call, let's do that"*. For `Music`: *"Let's go with
  Featurettes, as for Extra."*

  `Extra` is TheDiscDB's generic type, its commonest after `Episode`. `Other`
  shows as *other* in Plex and *Unknown* in Jellyfin, so it is kept for what
  nothing is known of. `Behind The Scenes` has no TheDiscDB type.
- **An extra whose TheDiscDB label is `MainMovie` or `Episode`** sends the
  plan to review (Will, 2026-12-03: *"Yes, that's a conflict and should be
  reviewed."*): the planner and TheDiscDB disagree, and it may be a second
  film (situation 6), or another version of the feature, as Dredd's *Dredd (3D)*
  beside *Dredd*. *Corroborate*, in *The planner's structure*, makes this
  check both ways.
- **The label's name is folded** as every library name is, and the tags
  keep it unfolded. **An extra type's word at its end is dropped**, the folder
  saying it (Will: *"stripping the category from the filename is okay
  because the file has been placed into its category directory"*);
  Jellyfin cuts ` Trailer` itself (`CleanStrings` in its
  `NamingOptions`), so dropping the word first has both servers show one
  name. A name that is nothing but the word keeps it. 2,030 of TheDiscDB's
  33,740 extras' names end in such a word, 1,321 of them in *Trailer*
  (E50). **A name repeated on the disc** takes each disc title's number:
  `Deleted Scene 01 (playlist_00014).mkv`. 202 of TheDiscDB's 4,296 discs
  with extras repeat a name, over 1,442 entries (*Deleted Scene*,
  *Warning*, *Previews*).

**Otherwise, the fallback**, in `Other/`: the disc's volume label and the
disc title's number, named for its numbering (Will, 2026-12-01 and 12-03):
*"If we can get a real track;playlist number that's critically best.
Otherwise, using MakeMKV's raw file name as the fallback convention is fine
with me."*

| known | extra name |
|---|---|
| a DVD's `disc_title` | `PINKY_AND_THE_BRAIN_D2_disc_title_4.mkv` |
| a Blu-ray's `playlist`, zeros kept | `LOGICAL_VOLUME_ID_playlist_00083.mkv` |
| only the MakeMKV file name, a DVD ripped before the raw copy's record | `THE_GREAT_RACE_B2_t01.mkv`, from `THE GREAT RACE-B2_t01.mkv` |

**A DVD's gallery of stills isn't an extra.** A title of still pictures
(`stills`, in *The raw copy's record*) has no transcode, so nothing of it
reaches Plex or Jellyfin. `disc.json` records it, and it is seen by playing
the disc's image, where a player holds each picture for as long as the disc
says.

`title_<n>` isn't used: in the library it would read as ARM's `title_N.mkv`,
whose HandBrake title number changes between rips. Old jobs' disc title
numbers aren't recovered from ARM's logs (Will, 2026-12-02). The disc's
identity isn't in the name; two extra names that meet, on one disc or two
discs of one volume label filed into one film, send the plan to review
(Will, 2026-12-03: nothing else numbers a disc in a set).

**Its tags** hold the film at 70, `COLLECTION` (`TITLE`, `IMDB`, `TMDB`), as
an episode holds its show, so the film's ids are never read as the extra's
own; and the extra at 50, `MOVIE`: `TITLE` its TheDiscDB label's name,
unfolded, or the fallback name, and `CONTENT_TYPE` the label's type where
there is one (Will, 2026-12-03). The Matroska segment title is the
level-50 `TITLE`.

### Editions

Verified as one film (fingerprint), then named. The two conventions conflict:
Plex wants `{edition-Director's Cut}` at the end of the filename
(<https://support.plex.tv/articles/multiple-editions/>); Jellyfin wants each file
to begin with the folder name exactly, then a ` - Label`
(<https://jellyfin.org/docs/general/server/media/movies/>). The candidate is

```
Robin Hood (2010) {tmdb-N}/
  Robin Hood (2010) {tmdb-N} - Theatrical {edition-Theatrical}.mkv
  Robin Hood (2010) {tmdb-N} - Director's Cut {edition-Director's Cut}.mkv
```

plus a per-file NFO carrying `<edition>`. **This must be tested against Plex and
a throwaway Jellyfin before it is adopted** — [`todos/editions.md`](../todos/editions.md).

### Sidecars and embedded metadata

For goal 4 and Will's portability requirement:

| what | why |
|---|---|
| NFO per movie, show and episode, Kodi schema, with TMDB and IMDb IDs | the one format Kodi, Jellyfin, Emby, and tinyMediaManager all read; the durable record of the identification decision |
| artwork at Kodi-standard names (`poster`, `fanart`, `clearlogo`, `clearart`, `landscape`, `disc`, `season01-poster`) | read by all four; Plex can use it as a local asset |
| `{tmdb-N}` in folder names | Plex; it is the existing convention |
| inside each MKV: its segment title, the Matroska `TITLE` and ID tags, a full subtitle track not forced (*Subtitle flags*), chapter names; for an extra, its film's ids and, where TheDiscDB names it, its TheDiscDB type as `CONTENT_TYPE` | travels with the file through any rename. Raw copies aren't tagged: they are the disc's own bytes (Will, 2026-11-11) |
| ignore markers in every `raw/`: `.plexignore` (exists), `.ignore`, `.nomedia` | keeps raw copies out of every player's scan (E52). `.ignore` is written before anything moves into `raw/`, and a plan that wouldn't is refused: Jellyfin keeps what it has indexed, so a raw MKV it saw first stays a film |

The tags inside a file follow Matroska's tagging specification
(<https://www.matroska.org/technical/tagging.html>):

- **A feature** gets `TITLE` (TMDB's title, unfolded, since a tag holds any
  Unicode where a name on the share is folded to ASCII), `DATE_RELEASED`,
  `IMDB`, and `TMDB` as `movie/<id>`, the kind prefix the specification
  requires, all at target level 50, `MOVIE`. It also gets its segment title,
  which most players show as its name. For a feature the segment title and the `TITLE` tag agree;
  for an extra they can differ.
- **Each tag's target level is in the plan** (Will, 2026-11-16). `model.Edit`
  holds a list of groups, each with its level, type, and tags. So a filing
  record says where each tag went without the code that wrote it. An
  episode's file can carry its show's tags at 70 (`COLLECTION`), its season's
  at 60 (`SEASON`), and its own at 50 (`EPISODE`). Each level and type appears once
  in an operation, since ffprobe reads a tag back by its type
  (`MOVIE/TITLE`).
- **Tags already in the file are kept.** mkvpropedit replaces all of a
  file's global tags at once, so the file's own are read first and written
  back with reelbarrow's. One of the same name at the same level is
  replaced by reelbarrow's. Tags aimed at a track, such as HandBrake's
  per-track `DURATION`, aren't touched.
- **No other tags.** `ORIGINAL_MEDIA_TYPE`, `DATE_DIGITIZED`, a custom tag
  linking the file to its disc, and the descriptive tags the NFO already
  holds were offered and declined (Will, 2026-11-11: *"No thanks."*).

### Subtitle flags

Matroska gives each track two flags a player chooses subtitles by
(<https://www.matroska.org/technical/notes.html>). **Default** makes a track
*"eligible to be automatically selected as the default track for a given
language"*, the regular track for when that language's subtitles are
wanted; it doesn't ask for them to be shown. **Forced** asks the player to
*"display this subtitle track, even if user preferences usually would not
call for any subtitles"*, and is meant for a track holding only the lines a
viewer needs whatever they chose, such as foreign dialogue. A full track
forced puts the whole film's subtitles on screen: Plex's *"Shown with
foreign audio"* mode, for one, turns on forced subtitles in the audio's
language (reported on Plex's forum, not measured here).

**ARM's DVD transcodes force their full track** (E42, E44). MakeMKV flags
the first subtitle track default, and HandBrake keeps a source track's
default flag. HandBrake's Matroska muxer then flags every default subtitle
track forced as well, since `7e6a28f65` (2015, *"Makes 'default' do the
right thing in plex"*), from when HandBrake had no way to force a track and
its default was mainly the foreign-audio search's forced-only track. Its
#8187, merged 2026-10-20 and in no release yet, stops that; ARM runs 1.11.2.
Blu-ray transcodes, from the disc rather than MakeMKV's MKV, are neither.
The foreign-audio search itself runs: on Shrek the Third it made a
forced-only track of one event. That event is blank, a 0.6 s picture at
the film's start whose brightest pixel is one step above the black frame
beneath it (E47), the kind of empty forced picture DVDs carry, so Shrek
shows the flags but not a forced line on screen.

**The rule**, name's `subtitles` check on each transcode it files:

- **Only a forced track is judged.** Default is left as it is, since it is
  right for a full track (Will, 2026-11-16, choosing *"Forced only, keep
  default"*: subtitles stay off until asked for, a player set to show them
  for foreign audio finds the regular track, and a forced-only track still
  shows its lines by itself).
- **A forced track of 5 events a minute or more is a full one**, and the
  `edit` clears its forced flag. An event is a line of text or a picture
  put on screen, counted by `reelbarrow analyse` for a completed folder's
  videos (`Video.subtitle_events`). The full tracks of four DVD transcodes ran
  7.5 to 16.7 a minute (E44).
- **One of 1 a minute or fewer is forced-only**, and is left alone: Shrek's
  ran 0.01.
- **Anything between, or subtitles not counted, sends the plan to review.**
  A forced-only track for a film in much foreign dialogue could run denser
  than 1 a minute, and a sparse full track thinner than 5; a person tells
  them apart.

Other tools draw the same line: HandBrake's foreign-audio search takes a
track with 10% or fewer of the busiest track's events as forced-only, a
common rule of thumb puts forced-only tracks under 100 events against a
full one's 1,000 and more, and Sublarr tells signs and forced tracks from
dialogue by cues a minute and coverage, acting only when confident.

**ARM doesn't make them any more.** Its HandBrake arguments end
`--subtitle-default=none` (Will, 2026-11-16, choosing it over waiting for a
HandBrake release with #8187), which clears the default flag from every
track the preset selects, and so the forced flag the muxer derives from it.
The foreign-audio search's track keeps both, as a forced-only track should.
A re-rip of Shrek the Third came out so, its extras too, and its plan
leaves the forced-only track alone (E45). Transcodes made since have no
default subtitle track, which reelbarrow doesn't add. The rule stays, for
the transcodes made before, and anything else that forces a full track.
The deployment repository's `docs/handbrake-preset.md` (*Arguments beside
the preset*) holds the configuration, and when the argument can go.

**Not measured:** a forced-only track with lines on it, through ARM. Of the
library's DVD images, *My Neighbor Totoro* is the disc to measure it on
(E47): its first audio track is English, and its third subtitle track,
English, is wholly forced, 21 pictures of which about 14 vary in size as
text does. Hunchback of Notre Dame's and Crouching Tiger's forced pictures
are blank, and *Howl's Moving Castle*'s forced track is French. Ripped,
Totoro should come out with that track's lines as the search's forced-only
track, default and forced, its plain copy dropped by HandBrake since every
line in it is forced, and its two full English tracks neither; with
subtitles off, those lines alone should show.

---

## Future work

Kept so it is not lost, each deliberately outside the specs in `todos/`:

- **An explorer of the unfiled cases**: a separate service, perhaps
  another repository, that reads the case folder through
  `case.schema.json` and shows why each unit waits. Where a source lacks a
  fact (TheDiscDB not knowing a disc), it helps file that fact upstream,
  and the next run of reelbarrow files the disc. A case holds what a
  TheDiscDB submission is built from: the content hash and each disc
  title's structure.
- **A review page**, for hard cases no rule or source can settle: one page
  per job, phone-first, for whoever has the disc case in hand. It shows
  what ARM thought, the plan in plain language, and the evidence that
  made each item uncertain: a frame grab, a transcript excerpt, a
  runtime. Its actions are accept, correct (search TMDB, pick an episode,
  name an edition), or leave for Will. A correction is evidence, recorded
  with when and why, that a replan reads; the gate still decides.
- **The case photo**: when a disc is found, a Pushover link to a page that
  is a camera button and nothing else. A vision model reads the photo of
  the case's back for the film's name, year, disc number ("Disc 2 of 2",
  "Bonus Disc"), edition names, and the episode list. It is evidence for
  situations 2–6, captured while the disc is in hand. It is optional and
  never enough to file on alone. The exporter's manifest appears within
  one interval of "Found disc", which is the trigger.

- **The `unidentified/` + `raw/` backlog** — Will's stated next project. The same
  pipeline, with a name supplied by a person where there is no manifest, and the 2024
  hand-filed films needing their raw reunited (e.g. the Alien and Dark Knight
  BDMVs).
- **Naming the extras TheDiscDB doesn't know**, from the case photo's listing
  of them (Will, 2026-11-11: *"In the future, we might do #4"*), and
  **contributing back to TheDiscDB** the discs ripped here that it lacks
  (*"and maybe even contribute back to TheDiscDB"*). The photo already
  captures the disc's listing, so nothing is lost by deferring.
- **Every measurement asked by the stage that reads it**, as the audio
  comparison is, rather than all of a listing's up front. A run would read
  only what a plan reaches; the cost is a rule added later finding a
  measurement its old cases never recorded, `unanswerable` on replay as a
  library path is.
- **Another film told from an extra without a label**, so a long title
  from a disc TheDiscDB doesn't know can file. Candidate signals, none
  measured: its frame rate (film's 24 against video's 29.97), its audio
  and subtitle tracks against the feature's, where it sits on the disc,
  a DVD's menu commands, another release's TheDiscDB labels, a TMDB
  collection sibling of its runtime, a studio fanfare at its start, its
  end credits read, and a transcript. Two that agree would stand as the
  second signal.
- **Text subtitles by OCR** of the DVD (VobSub) and Blu-ray (PGS) image subtitles,
  kept alongside the originals. Image subtitles force many Plex clients to
  transcode video to burn them in; text subtitles also strengthen episode
  matching.
- **The `youtube-dl` and legacy `import/` buckets** as further sources. This is
  where name matching — FileBot's one strength — would matter; an LLM over names
  plus metadata may suffice.
- **Re-transcoding from raw**, which `disc.json` is designed to make possible.
- **A DVD's gallery of stills as an extra**: each cell's picture held for its
  cell's seconds, rendered as a short video for `Featurettes/` or `Other/`,
  so Plex shows what only the image holds now. Read from the image with
  ffmpeg's DVD reader, one picture a cell; Duel's (job 139, 22 pictures) and
  *Around the World*'s (job 123, 84) were rendered so by hand (2026-12-20).

---

## Experiments

All read-only against the cluster and the share. Artefacts in
`captures/design/` (gitignored).

| # | date | what | result |
|---|---|---|---|
| E1 | 10-03 | inventory of `import/` from the filebot pod | backlog, duplicate rips, the size of `raw/` |
| E2 | 10-03 | read `makemkv.py`, `arm_ripper.py` | DVD raw is per-title MKV, not `VIDEO_TS` |
| E3 | 10-03 | survey of `/video/movies`, `/video/shows` | three conventions; 2024 `raw/` + `.plexignore` |
| E4 | 10-03 | FileBot `history.xml`, task args, shell history | TV renamed by hand before FileBot; raw moved by hand |
| E5 | 10-03 | `ffprobe` of Tweety and movie outputs | durations, chapters, embedded disc names |
| E6 | 10-03 | ARM `job` and `track` tables, read-only | `crc_id`, volume labels; the track table does not pair raw with transcode |
| E7 | 10-03 | Whisper `base.en`, 13 × 4-min Tweety clips | 13/13 identifiable; 32 s per 8 clips on CPU |
| E8 | 10-03 | TF-IDF vs Wikipedia synopses | 11/13 top-1; 13/13 one-to-one, thin margins |
| E9 | 10-03 | Plex library sections, read-only | modern agents only |
| E10 | 10-03 | research: FileBot forum, mkv-episode-matcher, TheDiscDB, FileBot pricing | FileBot cannot; TheDiscDB has no Tweety entry; OpenSubtitles limits |
| E11 | 10-03 | Blu-ray nav/listing/`id.bdmv` hashes over 50 raw backups | nav hash is the identity; `id.bdmv` is not unique; Polar Express raw found misnamed |
| E12 | 10-03 | streams and chapters of the Rescuers pair | different length, crop, chapters, subtitle coverage |
| E13 | 10-03 | frames at 0:45 and 73:20 of the Rescuers pair | misread as a localised version — see E19 |
| E14 | 10-03 | survey of `unidentified/` and `raw/` | 154/180 empty; 101 non-empty raw, 2.14 TB |
| E15 | 10-03 | ARM notification and audio-handoff code | `BASH_SCRIPT` is the only hook; `$PPID` = `job.pid` from source. That a hook can't see a job's end is E37 |
| E16 | 10-03 | Plex GUIDs and poster sources | 91/96 online-matched, posters from the agent |
| E17 | 10-03 | Jellyfin naming docs; TMDB season page | `[tmdbid-…]` naming; TMDB missing 11/13 overviews |
| E18 | 10-04 | `zfs list` on the Proxmox host | `rpool/storage/media`: 96 snapshots, hourly current, back to 2021 |
| E19 | 10-04 | Chromaprint alignment: Robin Hood cuts, Rescuers pair, two controls | 94.9% vs 0.0% ×3; Whisper at 10:00/40:00 shows the Rescuers pair are two films. Two of the four fingerprints were truncated; see E30 |
| E20 | 10-04 | video-stream MD5 of Tweety D2, jobs 22 vs 33 | 6/6 identical, all renumbered |
| E21 | 10-04 | Plex editions and Jellyfin versions docs | the naming conflict in *Editions* |
| E22 | 10-04 | library vs ARM output | Shrek the Third already filed (situation 9) |
| E23 | 10-05 | `video-pv` mount options; ARM track table for job 28 | CIFS without `mfsymlinks`; job 28's five long titles |
| E24 | 10-05 | Shrek ISO: volume label, pydvdid, `lsdvd`, decode test (copied locally, then deleted) | same disc content, decrypted superset of ARM's raw; CRC64 differs because the image re-stamped every file |
| E25 | 10-05 | streaming 7.2 GB through `kubectl exec` | 6 min 49 s, 17.6 MB/s — the service must read the share directly |
| E26 | 10-05 | Claude Code legal and authentication docs | OAuth is for ordinary use; services should use API keys; `claude setup-token` exists |
| E27 | 10-05 | Haiku 4.5 episode matching, episode names only vs synopses | 8/13 (confidently wrong) vs 13/13 |
| E28 | 10-08 | the names-only prompt three more times | 9, 6, 9 of 13; one file wrong in all four runs; one run broke the answer format |
| E29 | 10-08 | Inspect documentation | datasets, solvers, scorers, epochs, caching, multi-provider; reducers not exercised |
| E30 | 10-20 | E19's four fingerprints retaken inside the reelbarrow pod; fpcalc on a deliberately truncated file | two of E19's were short; complete ones match the frame-count formula exactly and E19's figures stand; fpcalc reports the container's duration for a truncated file |
| E31 | 10-28 | lsdvd over job 76's and 77's images and the Shrek ISO's IFOs, against ffprobe of job 76's `titles/` and job 28's raw MKVs; job 83's playlists and job 76's cells through `reelbarrow.analysis.segments`; ffprobe of job 36's raw | NTSC IFO lengths are 0.1% short, and scaled agree within 0.06 s bar dropped 0.5 s stubs; lsdvd's title numbers are the stamp's `disc_title`; job 83's whole and starts reproduced exactly; job 36's `E1` is `E2`–`E4` by length |
| E32 | 10-28 | ffprobe chapters of job 76's `B1_t00` and its transcode, and job 28's raw feature and its transcode, against their images' chapter starts | MakeMKV's within 0.10 s of the scaled starts, HandBrake's within 0.21 s; unscaled, 7.7 s and 5.0 s off by the last chapter |
| E33 | 10-28 | MakeMKV `info` over job 76's image; ARM's `convert_to_seconds`; ffprobe of job 76's and job 28's transcodes against their MKVs | MakeMKV's reported duration is Σ⌊cell⌋ in IFO time over the cells it keeps, exact on all 7 of job 76's titles and all 5 of Shrek's; a transcode's length equals its MKV's to the millisecond, chapters within 0.13 s |
| E34 | 10-28 | ffprobe of jobs 78, 79, 80, and 83's 21 transcodes against their playlists; job 79's job log; every Blu-ray job log's title-to-playlist lines | transcodes run 1.0 s shorter to 0.05 s longer than their playlist, chapters within 0.67 s; 17 of 21 unambiguous by length; job 79's variants share their clips and nearest length mispaired `title_76`; 14 of 19 Blu-ray jobs still have their logs, jobs 5–9's are gone |
| E35 | 10-28 | job 79's playlists, clips and job log; HandBrake 1.11.2's `bd.c` and `reader.c`; keyframes at each playlist's last mark; thumbnails of transcode and clip frames | the near-identical playlists differ only by clips of black silence; HandBrake drops a chapter starting within 1.5 s of the end and stops the encode at the keyframe before it; that prediction is within −0.084 to +0.048 s on all 22 transcodes, and separates the variants by ≥ 1.4 s |
| E36 | 10-28 | the `.clpi` EP maps of jobs 78, 79, 80, and 83 through `bluray.clips`, against ffprobe's keyframes and the 22 transcodes | every keyframe is an entry point, 2–5 ms early as the map's 5.7 ms steps store it; `Playlist.handbrake_duration` from playlists and EP maps alone is within −0.079 to +0.048 s of all 22, and each of job 79's variants is nearest its own playlist of 92, the next 1.4 s or more away |
| E37 | 11-08 | ARM 2.24.4's `main.py`, `arm_ripper.py`, `utils.py`, `ProcessHandler.py`, `models/job.py` and the UI's JSON API, from GitHub | the final status is set after the last notification, and an abandoned job is never notified; the hook runs synchronously and its exit status is ignored; the UI's JSON API lists finished jobs only when authenticated, as strings and without tracks; `JSON_URL` carries no job id |
| E38 | 11-10 | job 34's completed and raw folders through `reelbarrow analyse` in the pod, checked against a fresh listing and checksum there; ffprobe of job 18's transcode and raw MKV; MKVs under `raw/` by modification time against jobs 18, 34 and 35's runs; TMDB's and AFI's runtimes for both films | one folder of MKVs written during each job's run, and none from another job's; job 34's MKV and transcode both 7487.913 s, the MKV's 21st chapter 1.03 s before its end and dropped by HandBrake, the other 20 within 0.10 s; job 18's within 0.13 s; job 34 within 2.3% of TMDB's 122 min, job 18 −5.7% of its 165 min, the roadshow length AFI also gives |
| E39 | 11-10 | `reelbarrow plan --json` on job 34's manifest in the deployed pod (0.4.0), against the share, beside the plan its fixture gives | identical, byte for byte, checksummed in the pod and after the copy: `automatic`, the same operations and basis. The pod mounts the share read-only, in dry run |
| E40 | 11-11 | `reelbarrow file` on job 34's manifest in the deployed pod (0.5.0), in dry run, with job 34's folders and the film's library folder listed with sizes and modification times before and after; Plex's sections and the 2024 entries' `extras/` read through Plex's API with reelbarrow's token | every operation refused but the four artworks neither provider has, after the basis (the manifest and 20 paths) matched; rendering fetched TMDB's poster (830,862 bytes) and backdrop (427,378 bytes) and fanart.tv answered; the listings identical. Plex's section 1 alone holds `/data/movies`; it shows none of the 44 MKVs in 14 film folders' `extras/` |
| E41 | 11-11 | mkvpropedit 102.0 setting job 34's tags and segment title on a copy of its transcode, checksummed against the pod's, outside the library; killed before each of its 19 writes in turn; a second run, and mkvmerge, on each state left; the built image's `Writer.tag` (mkvpropedit 92.0) on another copy | every stream's hash unchanged; 983 bytes changed at the head and 502 appended, in 0.06 s, in place with no temporary file or fsync; interrupted, the streams always survive but the metadata can be left without a duration, failing mkvinfo, or with HandBrake's track tags lost, and a second run refuses 7 of the 19 states; mkvmerge rebuilds them with every stream's hash changed; the image's run gives the same tags |
| E42 | 11-11 | ffprobe's stream flags over every MKV in ARM's `completed/` in the pod; subtitle event counts for job 34, Pale Rider, Field of Dreams, and Shrek the Third; ARM's HandBrake preset | on every DVD transcode the full English subtitle track is default and forced (job 34's 1,790 closed captions; Pale Rider's 876; Field of Dreams' 1,703; Shrek's 1,092, beside a forced track of 1 event); Blu-ray transcodes' are neither; the preset has foreign-audio search on |
| E43 | 11-16 | `reelbarrow plan` on job 34's manifest in the deployed pod (0.6.0), in dry run | `automatic`, all 16 checks passing, `matroska` among them; 18 operations, the first the tag of the transcode in `import/`: segment title *Monte Carlo or Bust!*, and at 50, `MOVIE`, `TITLE` the same, `DATE_RELEASED` 1969-04-28, `IMDB` tt0064688, `TMDB` movie/38792 |
| E44 | 11-16 | ffprobe's subtitle flags on job 34's, Pale Rider's, Field of Dreams', and Shrek the Third's transcodes and the MKVs MakeMKV made of them, and each subtitle event's time on the transcodes, in the reelbarrow pod; HandBrake's source at 1.11.2 and its history; HandBrake 1.11.2 with ARM's preset on an MKV made by ffmpeg, its subtitle track default, with and without `--subtitle-default=none` | every MakeMKV MKV's first subtitle track default, none forced; on the transcodes that track default and forced, 876 to 1,790 events, 7.5 to 16.7 a minute, with events in every tenth of the film; Shrek's forced-only track 1 event, forced and not default; the muxer flags each default subtitle forced (`7e6a28f65`, removed by #8187 after 1.11.2); the transcode's track default and forced without the argument, neither with it |
| E45 | 11-30 | job 105, Shrek the Third ripped again after `--subtitle-default=none` was deployed: ffprobe's subtitle flags and event counts on its feature and four extras; HandBrake's commands and subtitle setup in ARM's log of the job; `reelbarrow plan` on its manifest in the deployed pod (0.7.0) | the feature's full English track (1,092 events), SubRip, French and Spanish neither default nor forced; the foreign-audio search's track (1 event) default and forced; each extra the same, its forced-only track 1 or 3 events; every command carries the argument, and only the search's track is set `Default`; the plan's `subtitles` check passes, the forced-only track left as it is |
| E46 | 11-30 | `reelbarrow plan` on job 34's manifest in the deployed pod (0.7.0), in dry run, its analysis made there | `automatic`, all 17 checks passing; `subtitles`: s1, English SubRip, 1,790 events, 14.3 a minute, a full track forced; the first operation, `edit`, sets the four `MOVIE` tags and segment title as E43 found, and subtitle s1 not forced |
| E47 | 11-30 | job 105's first frame drawn with and without its forced-only track's one event; the forced subpictures in eight of the library's DVD images, each one's data size, read from the VOBs of the title `lsdvd` calls longest; `lsdvd`'s audio and subtitle lists for Totoro and Howl's | Shrek's event 0.6 s long at 0:00, the frame's brightest pixel 17 against 16: blank. Blank forced pictures recur at one size, 988 or 996 bytes; text varies. Shrek, Hunchback (2) and Crouching Tiger (1) only blank ones; Totoro's English track 3 21 forced, about 14 text; Howl's forced track French; Porco Rosso's 9 with 1 text. Times within a disc aren't reliable, its timestamps restarting |
| E48 | 11-30 | Plex 1.43.5, its change detection and scheduled scans off: a throwaway *Night of the Living Dead (1968)* folder with a 10 s MKV, scanned by path with reelbarrow's token, marked watched and rated 8; the folder renamed to `… {tmdb-10331}` and its file replaced by a different 12 s MKV, then each folder scanned by path; then deleted and scanned | the first scan matched it, item 21508; after the rename, the new folder's scan added its file to the same item, which also kept the old, missing path; the old folder's scan dropped that, leaving one file, the new one, with play count 1 and rating 8 intact. Deleting the folder and scanning removed the item, with nothing left in the trash |
| E49 | 11-30 | `reelbarrow file` on job 34's manifest in the deployed pod (0.7.1), live, its video mount writable as uid 1000 (a PV of its own, the shared one presenting every file as root's); its feature's streams hashed with ffmpeg's `streamhash` and its raw MKV with `sha256sum` before and after; Plex read with reelbarrow's token, no scan asked but the run's own | `filed`, exit 0. It made the edit, 3 folders, and 2 renames. It wrote 6 sidecars and skipped 4 artwork kinds, which neither provider has. It deleted both emptied folders, then wrote the record and asked for the scan. All four streams hash as before, and the raw MKV; duration 7487.913 s and the 20 chapter starts as before; mkvinfo finds no fault. The file carries its segment title and the four `MOVIE` tags; its caption track is default and no longer forced. Plex matched it to `tmdb://38792`, but shows its own agent's title, *Those Daring Young Men in Their Jaunty Jalopies*, not the folder's. `reelbarrow plan` over every manifest before it, in one run: 105 plans, 6 automatic, 99 review |
| E50 | 12-02 | TheDiscDB's data repository at `9586ddb`, its *optical-disc-manifest* specification and its site's source; every DVD image, `VIDEO_TS` folder and Blu-ray backup on the share hashed in the reelbarrow pod by each of its ids; libdvdread's `DVDDiscID` on four images | its content hash is MD5 over the media files' sizes; computed for 245 of 246 copies' first survey; 41 Blu-ray copies and 3 images matched; libdvdread's id differs between images of one disc; 7,888 disc files, 83% of titles unlabelled, `Extra` the commonest label after `Episode` |
| E51 | 12-03 | each Blu-ray backup's `.clpi` packet counts against its `.m2ts` sizes; the content hash from each, and the nav hash, over all 87 | every clip agreed on the 74 whole backups; the `.clpi` hash gives a partial backup its whole twin's, divides the 87 into the same 74 discs as the nav hash, and matches 48 copies in TheDiscDB against 41 |
| E52 | 12-03 | Plex 1.43.5 and Jellyfin 12.4 in podman, Kodi 21.3 under Xvfb, on a scratch folder with a film, six extras in five extra type folders and `Other/`, and `raw/` with its markers | both servers list every extra under the film by its folder's extra type, titled by file name, not segment title; Jellyfin cuts a trailing ` Trailer`; `raw/` hidden by `.plexignore`, `.ignore` and `.nomedia`; Jellyfin keeps a raw MKV it indexed before `.ignore` was written. Kodi shows none of the extras in the extra type folders, with *Ignore video extras on scan* on or off, and never scans one as a film; it reads one `Extras/` folder, only with that setting off, and lists what is there as versions of the film, not by extra type; and it adds no film without `movie.nfo` or a scraper (`captures/extras/players/kodi.sh`) |
| E53 | 12-03 | TheDiscDB's `/api/dischash/<hash>` for each of the 45 matched hashes, and its GraphQL by content hash | all 45 answered, one after a retry; the REST lookup gives one record of several, GraphQL all; the API and the repository disagree on 2 discs' labels |
| E55 | 12-08 | `reelbarrow analyse` of jobs 4, 15, 31, 38, and 41 in the pod (0.8.0), checked against a fresh listing of `completed/`, `transcode/`, and `raw/` there (35,154 entries) and ffprobe's durations; every manifest's state and named folders against the listing; then the branch's `reelbarrow plan --json` over every manifest, as a zipapp in the pod's `/tmp`, checksummed there and after the copy | 113 manifests: 77 succeeded, 35 failed, 1 running (113). Of the failed, 12 name a completed folder that is there and empty, and plan automatic, each deleting it; 10 name no folder and plan automatic with nothing to do; 26's folder is gone, so review; 31, 38 and 99 name one holding files, 38's job 50's, and with the recorded raw backups of 7, 8, 23, 82, and 100–102 plan for review. 112 plans: 27 automatic, the five films of first-filing's run among them, 85 review. Every top-level folder of ARM's last changed during exactly one job's run, and no two runs overlapped. Job 113's completed folder was there and empty while it ran |
| E56 | 12-08 | the branch's `reelbarrow analyse` of jobs 29 and 79 in the pod (0.8.0, as a zipapp checksummed there and after the copy), checked against a fresh listing of their folders (724 entries) and ffprobe's durations; TMDB's, fanart.tv's, and TheDiscDB's replies recorded there; then the branch's `reelbarrow plan --json` over every manifest | Both analyses match the listing in every entry, size, and time, and in every duration. Job 79's 92 playlists equal the local capture's. TheDiscDB's reply for job 79's disc is as on 12-07. 112 plans: 31 automatic and 81 review, against E55's 27 and 85. Job 34's plan is identical. New automatic plans: jobs 29 and 79, as the agreed example; job 43 (*Meat Loaf: Three Bats Live*), a DVD's concert with one 7.2-minute extra by the fallback; job 78 (*Downton Abbey: A New Era*), a Blu-ray TheDiscDB doesn't know, with its two extras by the fallback. Among the review plans, jobs 25 and 28 now fail on classify's elimination because their titles weren't compared. Job 35 fails on its 155.9-minute second cut. Series' plans, reviewed on their kind, also fail pairing now that each copy is paired. Job 110's (*Cowboy Bebop* D2) fail it rightly. Jobs 109 and 110 were both given `completed/movies/Cowboy Bebop (1998-1999)`, and ARM's log for D2 has each of its nine moves `already exists.  Not moving.` The folder holds D1's transcodes, each within 0.041 s of D1's playlist. D2's lie unmoved in `transcode/movies/Perfect-Cowboy (2014)_179643815517/`, each within 0.019 s of the playlist its manifest names. So its manifest names transcodes at paths holding another job's files, and pairing by predicted length caught it |
| E54 | 12-03 | `analysis.content_hash` in the reelbarrow pod over the same 246 copies; ISO 9660 against UDF sizes and each IFO's own length on five images | all 87 backups and the folder as E51; 133 of 158 images as E50; 5 differ by reading UDF, whose sizes are the IFOs' own; 18 Blu-ray images and 2 not images say why |
| E57 | 12-11 | `bluray.Backup.from_folder` over every Blu-ray backup on the share, in the reelbarrow pod as a zipapp checksummed there and after the copy; TheDiscDB's data repository at `9586ddb` against our 47 Blu-rays it knows; job 79's manifest from the branch's exporter over a copy of ARM's `arm.db` (checksummed in the sidecar and after the copy), and the branch's `reelbarrow analyse` of it in the pod, checked against a fresh listing (723 entries) and ffprobe's durations | All 93 backups read whole: every clip a playlist plays has its `.clpi`. Of 98,493 play items, 88,698 play their clip whole. Of 3,337 one-clip playlists, 157 play part of theirs. Of 219 labelled playlist entries, 199 agree in length within a second. The 20 that don't are menu loops labelled for one pass, play-alls labelled for less than they play, and two features: *The Dark Knight Rises*'s is 13 minutes longer than labelled, and *Scott Pilgrim*'s 4K one 6 s shorter. Job 79's re-encode finished on 12-10 with nine transcodes. Its manifest equals the fixture's. Its analysis equals the fixture's in every entry, size, time, duration, and MD5. Its 92 playlists equal the fixture's in every length and play item. TheDiscDB's reply is unchanged. The deployed exporter (0.8.0) refuses the manifest, because `short_and_unlabelled` is only the branch's |
| E59 | 12-11 | ffprobe of the 113 Blu-ray transcodes 25 manifests pair with a playlist, each stream's length against HandBrake's predicted length, in the reelbarrow pod as a zipapp, the results checksummed there and after the copy; job 25's backup's `00027.mpls` and its five clips copied out (checksummed in the pod and after the copy) and encoded three times on the workstation by ARM's image (`automatic-ripping-machine:2.25.0`, HandBrake 1.11.2) with ARM's preset and arguments; ARM's `notifications` table for jobs 24–26; then the branch's `reelbarrow analyse` of jobs 25 and 79 in the pod, checked against a fresh listing (935 entries) and each video's container and stream lengths | One transcode of 113, job 25's `title_26.mkv`, has a file length more than 0.1 s from its video's: its audio runs 0.249 s past its video, the file 0.201 s past the prediction, its video 0.048 s short of it. Every re-encode did the same, 0.268–0.296 s, each video within 0.06 s of the prediction and all three byte-identical. Jobs 24 and 26 were abandoned by hand in ARM's UI, 24 before its rip and 26 112 s into its backup. Both analyses match the listing in every entry, size, time, and length; job 79's equals its fixture but for the new field |
| E58 | 12-11 | the branch's `reelbarrow plan --json`, in dry run, over every manifest the branch's exporter wrote from a fresh copy of `arm.db` (checksummed in the sidecar and after the copy); run in the reelbarrow pod as a zipapp, with the manifests and the plans checksummed there and after the copy | 116 manifests: 78 succeeded, 37 failed, and 1 running (116), which isn't planned. 115 plans: 32 automatic and 83 review. Nine automatic plans file a film: jobs 29, 43, 47, 55, 56, 62, 68, 78, and 79. Jobs 29 and 43 file one extra each by the fallback name, job 78 two, and job 79 eight by TheDiscDB's labels. The other 23 automatic plans are failed jobs: 13 delete their empty completed folder, and 10 have nothing to do. Of the review plans, 41 fail on their kind (series and the like), 9 on classify's stand-ins for fingerprints, 8 at TMDB, and 8 on the runtime bar. Every job E56 planned has the same gate and fails the same checks. The three new jobs are 113 (*Spider-Man: Into the Spider-Verse*), review on runtime at −9.9%; 114 (*Cowboy Bebop*), failed, its empty folder deleted; and 115, failed again, review. The run took about 45 minutes, most of it taking video MD5s |
| E78 | 2027-01-01 | *Von Ryan's Express* job 58, a DVD with no CRC64 ripped to one MKV in October, against the image job 145 filed of the same disc, in a one-off pod from the CronJob's template, the share read-only: ffmpeg's `streamhash` of the MKV, and of the cells of the image's feature, with the picture's user data in and left out; then the branch's `reelbarrow plan` of jobs 58 and 72 (*The Ten Commandments*, 1923), and of 52, 28, and 44, and `file` in dry run of 58 and 72, as a zipapp checksummed there and after the copy | the MKV is the image's disc title 1 less its last cell, 0.5 s: the same video once the user data is left out, where the two differ by 1.4 MB with it in, and the same three audio and three subtitle tracks. The image's cells hold three subtitle tracks more, and the MKV a text track of the captions. Job 58 plans automatic in 165 to 205 s, four deletions, and job 72 in 69 s, seven, all in `import/`. `file` checked every answer again and refused each deletion. Job 52 plans as on `main`; 28 and 44 stay in review, their film in a folder no filing named |
| E77 | 12-31 | from a one-off pod from the CronJob's template, the share read-only: *Everything Everywhere All at Once* job 122's backup, stopped part way, against the one job 125 filed; each clip's `.m2ts` against its `.clpi` for every Blu-ray backup on the share; how far each DVD image in the library ends short of its directory; every file of *The Rescuers*' backups of jobs 7, 8, 23, and 27 by SHA-256; the newest file of each failed job's raw folder against the job's finish; then the branch's `reelbarrow plan` of jobs 122, 7, 8, 23, 30, and 31, as a zipapp checksummed there and after the copy | job 122 has 224 of the filed copy's 226 files besides `disc.json`, each the same size; it lacks the feature's clip, 35.5 GB, and that clip's `.cmap`. None of the library's 9 Blu-ray backups lacks a clip or has one short. Of its 56 DVD images 51 are whole, and 5 older ones' directories couldn't be read. The four *Rescuers* backups are the same in every file but `MAKEMKV/discattd.dat` and the stamp. The last file of each of the five rips that stopped part way is 6.8 s before to 0.6 s after the job's finish. Job 122 plans automatic, 249 deletions (224 files and 25 folders), all in `import/`. The other five stay in review, their films not in the library |
| E76 | 12-31 | jobs 126, 128, 130, 136, 140, and 144, six DVDs ripped to images, against the MKVs and transcodes jobs 29, 55, 62, 68, 47, and 56 filed of the same discs, in a one-off pod from the CronJob's template, the share read-only: every video of each, filed, extracted, and transcoded (58), by its properties and by each stream's packets; then the branch's `reelbarrow plan`, and `main`'s, of each and of the 14 other jobs in review on the library holding their film, as zipapps checksummed there and after the copy, and `file` in dry run of 126 and 140 | the 7 filed MKVs (29.6 GB) are each the same as the one MakeMKV extracted from the new image of the same length and chapters, in every video, audio, and subtitle stream, two months or more apart; two of the files differ in size, by one byte and by two. Each of the 7 filed transcodes is the lesser: four features by rule 5, *Fievel Goes West*'s by rule 4 (three 5.1 tracks folded to stereo), and *When Worlds Collide*'s and the one filed extra by rule 8. All six plan automatic, 7 transcodes replaced and 15 extras added, in 109 to 322 s, a job's every measurement new. Two others do too, *Monte Carlo or Bust!* (133) and *Meat Loaf: Three Bats Live* (162), their three filed MKVs the same as those extracted, and 12 plan as on `main`. `file` refused every operation, its evidence checked again. Job 126's fixture matches a fresh listing (23 files, each's size) and ffprobe's durations (12 videos) |
| E75 | 12-31 | *The Polar Express* job 134, a re-rip of the Blu-ray job 25 filed, in a one-off pod from the CronJob's template, the share read-only: both backups' every file by SHA-256; the disc's content hash table against the clips of every backup on the share it could be read of; `mkvmerge -J` of every playlist transcoded from a Blu-ray on the share (225, of 26 jobs) against ffprobe of its transcode; ARM's logs for MakeMKV's `MSG:5085`; then the branch's `reelbarrow plan`, and `file` in dry run, as a zipapp checksummed there and after the copy | the backups are the same, 183 of 183 files, though the filed one's `hashes` is `not_run`. None of 979 units of either's clips matches the table; in *Cowboy Bebop*'s, all 50 tried of clip 00010 and both of 00009 do, and none of its other nine clips', so the table is read right and is of the encrypted clips. The playlists' tracks fit 224 of the 225 transcodes; the other, of job 110's 00009.mpls, calls Japanese a stereo and a subtitle track the playlist calls English. All 35 Blu-ray backups checked complete in ARM's logs loaded the table, so their `passed` is a check. Job 134 plans automatic in 3.5 minutes: the feature replaced by rule 5, three extras by rule 8 (encoded before and after the deployment's preset went from CRF 30 to 26), six added, the filed backup staying |
| E74 | 12-30 | jobs 52, 59, and 69, three DVDs ripped to MKVs in October, against the image and transcodes jobs 127, 143, and 135 filed of the same discs, in a one-off pod from the CronJob's template, the share read-only: each image's CRC64 recomputed from its UDF, unmounted, beside ARM's, for every image whose manifest records one; ffprobe of all 50 videos, and mkvinfo of the 39 transcodes; then the branch's `reelbarrow plan` as a zipapp checksummed there and after the copy | 45 of 45 images give ARM's CRC64, 1 more unreadable over SMB (its folder's name ends in a space). Each of the 11 MKVs is one run of the filed image's cells, and each transcode has one of the library's of its length. The library's is the better of all 11: by the Spanish 5.1 the older preset folds to stereo (*The Shack*'s feature), by the default audio (two features, one extra), and by date alone (7 extras, whose one stereo or mono track the older preset writes twice). All three plan automatic, 31 deletions (22 files and 9 folders), all in `import/`, in 67, 42, and 36 s. Job 153 still plans its deletion, and the 13 jobs of later tiers stay in review |
| E73 | 12-23, 29 | *Von Ryan's Express* job 153, a re-rip of the disc job 145 filed on 12-20, in a one-off pod from the CronJob's template, the share read-only: each of its seven transcodes against the library's copy at its place, by size, by video and audio packets' MD5, and per stream (`ffmpeg -f streamhash`); its image and the library's by SHA-256; then the branch's `reelbarrow plan` and `file` (dry run) of job 153 as a zipapp checksummed there and after the copy, its case copied out checksummed and exported as a fixture, checked against a fresh listing (32 files, each's size) and ffprobe's durations (14 videos). On 12-29, the branch rebuilt on case schema 4 planned job 153 again the same way, every hash SHA-256 | every stream of every transcode equal to the library's: video, three audio, and four subtitle tracks on the feature, the files 413–708 bytes apart by the tags filing wrote. The images are equal byte for byte (`4d0b1c4b…`); with *Pinky and the Brain* D2's three images (jobs 76, 77, 90, equal by SHA-256), ARM's rips of one disc are the same files. The plan is automatic: 15 files and 4 folders deleted, nothing filed, 21 videos and 3 discs measured in 77 s. `file` in dry run checked its 72 answers again, the library's listing among them, and refused each of the 19 deletions. The fixture matches the listing and every duration within 1 ms. On 12-29 the plan was the same (19 deletions, 8 copies found identical, nothing filed), measuring 21 videos and 3 discs in 157 s, and its case replays `same` |
| E72 | 12-23, 24, 29 | MD5 against SHA-256: in a one-off pod from the CronJob's template (an i7-6800K, no SHA instructions), ffmpeg's `streamhash` over a 0.56 GB file on local disk and a 0.94 GB transcode read over SMB, and Python's `hashlib` over 512 MB in memory; the same on the workstation (a Ryzen 9900X, with them). Then every transcode the fixtures record hashed per stream with SHA-256 by the branch's `analysis.video`, where each is on the share now, copied out checksummed: 83 of 14 fixtures (about 43 GB) on 12-24, and *The Princess Bride*'s 4 on 12-29; and the branch's `reelbarrow plan` over every manifest as a zipapp checksummed there and after the copy, `REELBARROW_CASE_DIR` a copy of the service's `/data/cases` | in ffmpeg on the share's node, SHA-256 2.8 times as slow as MD5 locally (3.1 s against 1.1 s), 1.3 to 1.6 times over SMB (12.6 s against 8.1 to 9.8 s); in Python there, 0.33 GB/s against 0.69; on the workstation, Python's SHA-256 2.2 times as fast as its MD5 (2.50 GB/s against 1.13), ffmpeg's 1.5 times as slow. Each moved transcode's video MD5 matches its fixture's, 43 of 44 (the other, job 34's, never recorded one): filing's edit touches no video. Every fixture re-recorded at case schema 4 plans as its `plan.txt`, byte for byte. The plan run took 56 minutes, measuring every one of 837 videos and 108 discs at `MEASURE_VERSION` 3: every unit the service had planned (115) planned the same gate, failed checks, and operations; nothing left 33 filed and 15 gone, as the service has it |
| E71 | 12-29 | 0.13.0's runs since its release, against the long-title rule: the logs of the three nightly runs the cluster keeps (12-27 to 12-29); job 125's case, folder, and file on the share, and its extras as Plex lists them; the service's case folder copied out through a one-off pod from the CronJob's template, checksummed there and after the copy (the first copy, cut short over `kubectl exec`, failed the check), and replayed at 0.13.0 | job 125 filed by a run started by hand after the release (2026-12-22), every step done, its 40.8-minute making-of in `Featurettes/` at its 2446.3 s, and in Plex as a featurette. 120 and 60 review on their documentary, 35 and 88 on their other cut, at the coverages E67 measured. A new disc, *KPop Demon Hunters* (167), passes its 49.0-minute featurette at 4.1% and TheDiscDB's label; its plan is review on the library holding the film and its feature's label. No long title passed without its audio and its label. The runs took 2 to 4 minutes, measuring 9 to 28 videos. The folder (368 cases, 167 units): each unit's newest case replays `same`; the 17 `failed` are older cases, 10 long-title cases measured before the comparison and 7 filings older than the need. Of the 109 extras passing in those newest cases, 99 have no TheDiscDB label, running 0.1 to 30.5 minutes |
| E70 | 12-29 | from a one-off pod from the CronJob's template, the share read-only, and on the fileserver over ssh: 0.13.0's nightly runs of 12-27 to 12-29 and job 119's four cases; TheDiscDB asked for each image's content hash from job 141 on (20); job 164's case from 0.13.0's 12-29 run, checksummed there and after the copy, against a fresh listing, ffprobe of each video, and `lsdvd` of its image, then planned again against an empty library | job 119: 0.13.0 planned it automatic on 12-22 and deleted `Field of Dreams  (1989)` (`delete_folder` done), and from 12-23 it plans nothing left, filed; the folder is on neither the share nor the fileserver. TheDiscDB knows 2 of the 20: *Avatar* (141, a feature alone) and *The Princess Bride* (164). Job 164's case matches the share: its 9 files in size and time, its 8 videos' lengths to the millisecond, and its image's 12 titles and their cells. Live it reviews on `library` alone, the library holding *The Princess Bride (1987)*, a 2013 entry with a 2010 `.ISO` and an `.m4v`. Against an empty library it plans automatic: four transcodes paired through their MKVs, each MKV the run of its title's cells, every title's label matched by `disc_title` and length, the extras filed as `Featurettes/'As You Wish' Documentary.mkv`, `Featurettes/Cary Elwes Video Diary.mkv`, and `Trailers/The Princess Bride.mkv`, the image as `raw/PBRIDESE {thediscdb-94EDDB33072489939EC479567207637B}/The-Princess-Bride.iso` beside `disc.json`, and `titles/` deleted |
| E69 | 12-20 | the three DVD images 0.12.0's first run filed (that run's timing and measurements are E66's), read from a one-off pod from the CronJob's template, the share read-only: each film's folder, its `disc.json`, and the jobs' folders; Plex's library through its API; and the run's plans compared, gate by gate, with the 0.11.0 nightly run before it | filed 127, 135, and 143, every step done but artwork neither source has; each film's folder holds its feature, its extras in `Other/`, and `raw/<LABEL> {thediscdb-<hash>}/` with the `.iso` and `disc.json` (form `dvd-image`, both checks passed, its titles by `disc_title`, no `extracted`), and its case; the job's completed and raw folders gone. In Plex each film under its TMDB and IMDb ids at the new path, its extras listed by their fallback names, no scan by hand. Against 0.11.0 only these three gates changed, and five failed jobs (15, 19, 29, 45, 55) plan nothing left, filed, where they had planned review: their folders hold only a later job's files, which #71 reads as filed |
| E68 | 12-21 | from a one-off pod from the CronJob's template, the share read-only: a stat and its parent's listing of job 119's raw folder `Field of Dreams `, an invented name with a trailing space, and one without; on the fileserver over ssh, `testparm` and a search for any name ending in a space under `video/`, six levels deep; then the branch's `reelbarrow plan` (on 0.12.0), as a zipapp checksummed there and after the copy, over job 119 and over every manifest with a copy of the service's case folder | a stat of either name ending in a space is EIO, of the invented one without ENOENT; the listing of `raw/` (267 entries) holds no name ending in a space and no `Field of Dreams `. Samba runs `mangled names = illegal`; the fileserver holds no name ending in a space, and holds job 119's completed folder `Field of Dreams  (1989)`, empty, but no raw folder. Job 119 plans automatic, deleting the completed folder, its raw folder missing; over all 107 manifests no path is left unreadable, and the gates are 0.12.0's but 119's |
| E67 | 12-21 | every title of 40 minutes or more beside another as long in the 2026-12-20 corpus (28 files), fingerprinted by the branch's `analysis.fingerprint` in a one-off pod from the CronJob's template, the share read-only, and copied out checksummed there and after; each long title aligned with its feature; three frames of Field of Dreams' 88.8-minute title; then the branch's `reelbarrow plan` over every manifest as a zipapp checksummed there and after, `REELBARROW_CASE_DIR` a copy of the service's `/data/cases`, its cases checksummed there and after the copy and replayed; three fixtures exported and checked against a fresh listing (250 files, each's size and length) | every fingerprint's frame count matches its container's length. Coverage: Robin Hood's cuts 94.9% (35) and 95.3% (88); Mad Max's two titles 99.8%; Everything Everywhere's making-of 1.2%; Field of Dreams' 88.8-minute title 0.3%, its frames interviews, so a documentary and not the cut disc-ripping inferred; *The Rescuers Down Under*, Around the World's eight, and Cowboy Bebop's 0.0%. Fingerprinting ran at 0.3 s a minute of audio (39.7 hours in 11.7 minutes); aligning two two-hour fingerprints takes 0.03 s. The plan run took 13 minutes, measuring 5 audio comparisons, 38 videos, and 5 discs: 125 automatic, its making-of filed by its label; 120, 60, 35, and 88 review, each on its long title alone but 88, whose image's titles also hold one another. Each unit's newest case, 149, replays `same`; against a baseline at the merge base, the 2026-12-20 corpus is `same` but for the 5 long-title cases, `unanswerable` for the comparison they never recorded, and 7 filed units whose filings are older than the need. Then, with the comparison keyed as an unordered pair of videos, the branch's `plan` again over a fresh copy of `/data/cases`, the same way: it read 13 videos, the five pairs' and a re-ripped job's, and every plan and coverage came out as before; the three fixtures exported from it and checked against a fresh listing again, and each unit's newest case, 150, replays `same` |
| E65 | 12-20 | `lsdvd` of every DVD image on the share (27 jobs), with ffprobe of each title's extracted MKV and transcode, and MakeMKV's `info` messages from ARM's logs, in a one-off pod from the CronJob's template, the share read-only (`captures/dvd-images/`); then the branch's `reelbarrow plan` over the 28 image manifests not running, as a zipapp checksummed there and after the copy, and its cases replayed | 149 transcodes recorded: against their whole image title, 100 within 0.25 s and the spec's stub rule; through their MKVs, all 149; each of the 157 MKVs one run of its title's cells, none fitting two. MakeMKV logs its trims (messages 3037 and 3038: Around the World 124's first 30 cells of 2 s at 0.45 Mb/s; Willy Wonka 131's title 8 cut at a 10 s junk cell, losing the 53 s of title 12 after it). The run and its frameless neighbours give MakeMKV's own cell count and duration on 74 of the 79 titles whose log is kept, the other 5 a second off. Two MKVs hold a frame a cell, 0.0004 and 0.03 s a cell, both stills; the next is 30 s a cell. The plans: The Shack, Willy Wonka, and True Crime automatic; the rest review on a check that isn't the image's, but for job 119, whose raw folder the share won't name. Of each pair of paired titles sharing sectors, the larger holds 97.8% or all of the smaller, or under 0.1% (episodes meeting at a cell's edge): Willy Wonka's title 8 holds all of 9, 10, and 11, and the whole-and-parts check that followed sends it to review, with Shrek the Third's 28 and 25 and Robin Hood 88's two cuts, already review |
| E66 | 12-21 | 0.12.0's two runs from the CronJob, live: a Job made by hand from its template (`file`, 2026-12-20), and the nightly run after it, with six jobs ripped between them; their logs, Job records, and a pull of `/data/cases` checksummed there and after the copy (`captures/plan-cache/cronjob/`, `captures/corpus-2026-12-21/`), replayed at 0.12.0 | the first, by the Jobs' own start and end, 44 min 36 s: 715 of 715 videos and 100 of 100 discs measured, every one *measured by older code*. The second, 4 min 14 s: 54 of 710 videos and 6 of 102 discs, all six jobs ripped since and every one *new*; none of the 101 units both runs planned was measured again, and their plans are the same but two, each from the world changing between the runs (job 58's film now in the library, filed by the second run from job 145, a re-rip; job 84 running again in ARM). All 155 cases the two runs wrote replay `same` |
| E64 | 12-18 | the branch's `reelbarrow plan` (0.11.0 and plan-cache's measurements as needs), run twice in a row as a zipapp checksummed in a one-off pod from the CronJob's template, the share read-only, `REELBARROW_CASE_DIR` a copy of the service's `/data/cases` (161 cases, all of case schema 2) in the pod's `/tmp`; the cases checksummed there and after the copy, then replayed; and `RUNTIME_TOLERANCE` widened to 10% in a scratch copy, replayed against them | first run 37 min 42 s: 619 of 619 videos and 87 of 87 discs measured, every one *measured by older code*, the schema-2 cases' measurements never reused. Second run, straight after, 58 s: 0 videos and 0 discs measured, no case written, its plans byte-identical to the first's. The 161 schema-2 cases read through their upgrade, keep their names, and replay as on main: 157 `same`, 4 `unanswerable` for filings older than the need. With the tolerance widened, no case of the 291 fails for a missing measurement; three fail for library paths their plans never reached |
| E61 | 12-14 | the pre-filing corpus: the branch's `reelbarrow plan --json` (0.10.0, with a manifest whose files the share refuses to measure left unplanned), in dry run with `REELBARROW_CASE_DIR` in the pod's `/tmp`, over every manifest the deployed exporter (0.10.0) wrote; run in the reelbarrow pod as a zipapp checksummed there and after the copy, the cases checksummed there and after the copy, and counted against the manifests; then `reelbarrow replay` of the corpus on the capturing code, a baseline made at `v0.10.0` by `scripts/replay-baseline`, and two rules changed on purpose in a scratch checkout, replayed against it | 123 manifests, none running: 82 succeeded and 41 failed. 122 cases, 19.8 MB, the largest 1.5 MB; job 119 left unplanned: its manifest records a raw folder, `Field of Dreams `, that ARM failed to make, and SMB answers that name with `EIO`, not as absent. 35 automatic and 87 review. Ten automatic plans file a film: jobs 25, 29, 43, 47, 55, 56, 62, 68, 79, and 121. The other 25 are failed jobs: 15 delete their empty completed folder, and 10 have nothing to do. Job 78, automatic in E58, is review: its 00010.mpls transcode's video is 5.5 s against 330.3 s predicted (E59's pairing). The corpus replays 122 `same`, against its recorded plans and against `v0.10.0`. `FEATURE_LENGTH` at 5 minutes changed the 13 cases holding an extra shorter than 40 minutes, and only those, 4 from automatic to review. `RUNTIME_TOLERANCE` at 10% reached the 44 cases with a runtime check, and only those: it changed 42 and failed 2, jobs 18 and 113, as `unanswerable`: each now lays out a film folder whose state no case recorded, since a plan stopped at classify records none. The run took 35 minutes |
| E63 | 12-16 | 0.11.0's switch to live filing: a dry-run pass over every manifest, then *Pale Rider* (job 55) filed by hand from the CronJob's template, then the CronJob run by hand; each filing checked on the share and in Plex, from a pod that read both | the dry run: 25 automatic, each with its check before filing done and every change refused, 85 for review, 15 nothing left, gone. Live: 24 filed, 85 for review, nothing left 1 filed and 15 gone, no step failed. Each of the 10 films in Plex at full length with its extras (1 to 21), without a manual scan; each case the same bytes in its folder and the case folder; each raw disc folder with `disc.json`; nothing of the jobs left in `import/`; the 15 failed jobs' empty folders gone. The first nightly run, 2026-12-17: 24 filed and 15 gone as nothing left, 88 for review, *The Great Race* (job 29) among them, back from filed, its completed folder's name taken by job 126's re-rip of the same disc |
| E62 | 12-14 | the deployed service's case folder (0.10.1, `/data/cases`, written by one `plan` pass in dry run over every manifest), checksummed in the pod and after the copy and counted against the manifests; `reelbarrow replay` of it on `main`; each plan compared with the fixtures table, row by row | 123 manifests, none running, and 123 cases: 82 succeeded and 41 failed. All replay `same`. 35 automatic and 88 review: ten film plans (jobs 25, 29, 43, 47, 55, 56, 62, 68, 79, and 121), 15 failed jobs' empty folders deleted, and 10 failed jobs with nothing to do. Every row of the table that was planned matches, with no misfile. Three rows had fallen behind: job 34, filed, now plans review on its files having left `import/`; Around the World's disc 2 was ripped as job 48 (69.1 min beside disc 1's 112.7, 181.8 against TMDB's 182); and later jobs (60, 78, 113, 114, 117–123) had no row. 12 manifests record a DVD image, which join doesn't plan yet; each fails on something else as well. Review's commonest checks: `kind` 42, `pairing` 23, `raw copy` 22, `runtime` 19 |
| E60 | 12-13 | the content hash ARM's patch recorded at insert, in the raw copy's record and the manifest, for jobs 110–113 (Blu-ray) and 120 (DVD image), against `analysis.content_hash` from `main` over their raw copies in the reelbarrow pod; job 120's hash at TheDiscDB | all five equal, job 112's partial backup included; every manifest since the exporter's 0.8.0 carries it. Job 120, *Field of Dreams*, `8A2FD246…`, is unknown to TheDiscDB, whose one DVD of the film is its 2012 release. Job 119, the same disc failed earlier, has a raw folder named with a trailing space, `Field of Dreams `, whose image reads over the share as an I/O error |

---

## Related

Projects in the deployment repository:

- **disc-ripping** — produces what this consumes. Owns the raw copy (DVD to
  ISO, and the raw copy's record), D12 (misidentification) and the play-all
  observation.
- **the filename-charset migration** — the share rejects any name above
  U+00FF with `EIO`, and TMDB's names hold curly apostrophes and en dashes.
  Library names are folded to ASCII (`reelbarrow.names`), so none is ever
  rejected and the migration never has to convert one, and a failed write is
  not to be taken for anything but this.
- **backups** — `media/video` is snapshotted and replicated, which is what makes
  deleting leftovers acceptable; deleted data still occupies space
  until the snapshots holding it expire (monthlies are kept two years).
