# replay: plan recorded cases again on today's code

## Opening prompt

> Build replay as `todos/replay.md` specifies, one pull request at a time
> in the order it gives: the case as reelbarrow's one file of a unit's
> every detail, `REELBARROW_CASE_DIR` keeping one for every plan made,
> `reelbarrow replay` planning them again and reporting what changed, and
> the pre-filing corpus captured before automatic-filing starts emptying
> `import/`. Read `todos/replay.md`, then *The service*, *The manifest*,
> *The planner's structure*, and *Testing* in `docs/design.md`. Every
> format here was agreed with Will on 2026-12-13; an example that turns out
> wrong once built is corrected with him before the code is changed to fit.

## Why

Will, 2026-12-11: *"having this giant corpus of test cases to do dry-run
tests against gives us so much data to refine with. It's useful for
developing new features, improving old cases, and for regression testing."*

In dry run, every manifest can be planned again against the share, because
the share still holds what each job left. Filing ends that for the jobs it
touches. A filed job's files move and are edited, and its manifest's paths
go stale. Leftovers are deleted. So each plan's inputs have to be kept when
the plan is made, and a command has to plan them again.

Three things keep the corpus:

1. **The held snapshot** of the share as it was before filing (*Testing*,
   layer 3, in the design). It keeps the media, for a rule that needs a
   measurement no case recorded. It is the expensive route: clone, mount,
   and analyse again.
2. **The case**: one file holding everything a plan was made from, the plan,
   and what carrying it out did. `REELBARROW_CASE_DIR`, when set, keeps
   one for every plan made, in dry run too.
3. **`reelbarrow replay`**, which plans cases again on the code it runs and
   reports what changed.

### reelbarrow stays a command

Will, 2026-12-11: *"it would be nice to keep reelbarrow capable of being a
simple CLI command, one that can be arbitrarily filed off and doesn't have
the feel of a "service" with an explicit data directory. And then maybe we
could provide an environment variable option that writes these to an
explicit, fixed folder."*

So nothing here needs a data directory or plan-inbox's inbox.
`REELBARROW_CASE_DIR` is the one fixed folder, and only when it is set.
`data_dir` stays the service's.

Wrong turns, not to be taken again:

- **plan-inbox storing every plan's case**, with replay reading the inbox.
  It made the corpus depend on the service.
- **A delete-only plan's record beside its manifest.** It made reelbarrow a
  second writer in the exporter's directory.
- **A record beside the source files in `import/`.** A delete-only plan
  deletes exactly those folders, so a record there is deleted with them or
  makes `rmdir` refuse. A record in the folder above sits among ARM's job
  folders, which superseded-sources and the backlog scan as sources.
- **The whole film library's folder names in every case**, so replay could
  answer any question about the library. Will, 2026-12-13: *"I am not
  putting a list of my whole movie (and soon tv) library into every single
  plan. That's an infinitely growing cycle and makes one thing dependent on
  others. There would be re-planning all of the time."* The case keeps the
  one question the planner asks of the library and its answer (*The
  library, as a question*).
- **Keeping only the folder names that matched**, with the planner still
  matching. Replay would hand back the short list, and a rule that matched
  more widely would plan against it silently, never `unanswerable`.

## The case

A **case** is everything about one unit of work, in one file: what the
planner was given, the plan it made, and, once the plan is carried out,
what that did. It replaces the filing record, whose fields it keeps. Will,
2026-12-13: the file is `reelbarrow-<hash>.json`, *"as this is reelbarrow's
fundamental unit of all details, and the single file we would inspect for
replaying."*

Monte Carlo's, shortened:

```json
{
  "schema": 1,
  "source": "arm",
  "id": "34-178993082181",
  "version": "0.10.0",
  "planned": "2026-12-14T03:12:09Z",
  "manifest": {"…": "the manifest, as it was"},
  "analysis": {"…": "reelbarrow analyse's document"},
  "replies": {
    "tmdb": {"find/tt0064688": {}, "movie/38792": {}},
    "thediscdb": {}
  },
  "plan": {"…": "the plan, with its gate, checks, operations, and basis"},

  "result": "filed",
  "started": "2026-12-14T03:12:10Z",
  "finished": "2026-12-14T03:12:11Z",
  "steps": [{"…": "what each operation did"}],
  "sidecar_replies": {
    "tmdb": {"movie/38792/credits": {}, "movie/38792/images": {}},
    "fanart": {"movies/38792": {}}
  }
}
```

- **`result`, `started`, `finished`, `steps`, and `sidecar_replies`** are
  the outcome, present only once the plan has been carried out and changed
  the share. Without them, the file is a plan made and not carried out.
- **`replies`** are the replies the planner was given, trimmed, as the
  unit's clients recorded them by the time the plan was made: its
  evidence, and nothing else.
- **`sidecar_replies`** are what the sidecars asked while the plan was
  carried out, beyond `replies`: TMDB's credits and images, and fanart.tv's
  art. They are part of carrying the plan out, not of the evidence, so a
  fact the planner was given is in `replies` alone.
- **The model is `Case`**, and its schema is `docs/case.schema.json`,
  generated as `filing.schema.json` is now, which it replaces.
  `FilingRecord` and `filing-<source>-<id>.json` go.

### Evidence, held once

The planner is a pure function of its evidence (*The planner's structure*,
in the design), so a case is that evidence, the plan, and the outcome.
The evidence is every answer the planner was given: the manifest, the
analysis, the providers' replies, the library's answer, and the states of
the library paths lay out reads. Once needs are built, each need answered
is one more. Decided with Will on 2026-12-13:

- **Each fact is held once.** A plan doesn't repeat its evidence. Its
  basis is the part of the evidence the executor asks again before it
  changes anything, because the share can change between planning and
  filing: the manifest's hash, the paths' states, and the library's
  answer (*The library, as a question*). The case holds the rest.
- **TheDiscDB's reply leaves the basis** for `replies.thediscdb`, beside
  TMDB's. The executor never compared it, and it was in the basis so that
  a plan read alone showed the labels its extras were named by. Each
  extra's `labels` check and its rename's `reason` still say that.
- **The case has no `library` of its own.** The library's answer is the
  basis's, which the executor needs. A second copy beside the replies would
  catch nothing: the planner copies the answer into the basis as given, so
  a plan replayed from either copy carries the same one. What can be wrong
  is how the client matched, which its unit tests hold.
- **`replies` keeps its shape**, by service and then by request. A need
  answered later (a fingerprint, a transcript, a model's answer) is one
  more entry of that kind. Nothing more general is built until the first
  need is (*Introduced when a situation needs it*, in the design).
- **`replies` holds only the evidence** (Will, 2026-12-13). With needs,
  the evidence is exactly the set of questions the planner asked and their
  answers, which `replies` then is unchanged. What the sidecars ask is the
  outcome's, in `sidecar_replies`, beside `steps`. Recording which of one
  mixed map's requests planning made was considered and dropped: the
  keys of a planning-only `replies` are that list, and a second copy
  could drift from it.
- **Whether the sidecars render while planning** is left for later. With
  needs, TMDB's credits and images and fanart.tv's art could be needs lay
  out asks, and the plan's writes would hold the NFO and the artwork
  chosen, for review and for replay. `sidecar_replies` would then be
  empty, and the case's fields need no migration either way.

**The hash** is SHA-256, as canonical JSON, of `analysis`, `replies`, and
the plan's `basis`: the evidence, each input counted once. The basis is
evidence, so the hash covers every answer the planner had. A file
appearing at a target path, with the library's answer unchanged, changes
the plan and so must change the name.

- **Not the basis alone.** The basis holds what the executor asks again,
  not every input that changes a plan. TMDB correcting a runtime, a
  TheDiscDB release added, or a measurement corrected in the analysis each
  change a plan with the basis as it was, and two plans under one name
  would lose the second, since a case is written "unless that file is
  there".
- **No `manifest`, `source`, or `id`** (Will, 2026-12-14). The manifest
  is in the basis as `manifest_sha256`, the SHA-256 of its canonical JSON,
  and `source` and `id` are the analysis's. The hash is never of
`planned`, `version`, or the outcome, so planning the same evidence again
names the same file, a case keeps its name once it is carried out, and any
case's name can be computed again from its own contents.

**The name** keeps the first 60 bits of the SHA-256, as 12 characters of
lowercase base32: `reelbarrow-aiunsasalzap.json` (Will, 2026-12-14). The
full 64 hex digits made an 80-character name that no one reads.

- **60 bits, so a name can be compared across a corpus.** Two of 100,000
  cases, a generous lifetime's, share a name about 1 in 230 million times.
  Replay matches a baseline's cases by hash across a whole corpus, and a
  corpus pull is checked against an older one by hash, so the name must
  hold apart cases of every job, not only one job's. 40 bits would do
  within a job (1 in 220 across 100,000). 60 fills 12 characters at 5 bits
  each, where 64 needs a 13th carrying 4.
- **Lowercase base32, not base58.** Base58, 11 characters, uses both
  cases, and the share is SMB's, which takes two names differing only in
  case for one. Two hashes could then meet in one name, and the second
  case be refused.
- **A shared name is never silent**, whatever the length. In the library,
  the writer refuses to write over a file, so the filing stops and says
  so. In the case folder, see *Where a case is written*.

### "Case" and "situation"

The design used "case" for a kind of situation an ingest must tell apart:
*The cases an ingest must tell apart*, "case 9". Those become
**situations**: *The situations an ingest must tell apart*, "situation 9".
"Case" means this file, as replay and `tests/cases.py` already use it.
The rename covers `docs/` and `todos/`, where about 35 lines used the word
that way on 2026-12-13.

### Where a case is written

| the plan | `REELBARROW_CASE_DIR` unset | set |
|---|---|---|
| made, by `plan` or `file`, in dry run too | nothing | `<dir>/<source>-<id>/reelbarrow-<hash>.json`, unless that file is there with the same evidence |
| carried out, and filed into the library | the case in the film's folder, `reelbarrow-<hash>.json` | the same, and the case folder's file rewritten to the same bytes |
| carried out, deleting and filing nothing | nothing, and the report's last line says so | the case folder's file rewritten with what was done |
| carried out in dry run, every change refused | nothing | nothing: the share didn't change |

- **A file already there is compared, never assumed** (Will, 2026-12-14).
  Its evidence equal to the new plan's: the plan is the same, and nothing
  is written. Its evidence different: two cases share a name, which the
  hash's 60 bits make about 1 in 230 million across 100,000 cases. The
  plan's case isn't written, and the run reports the two files and fails,
  so no case is lost unseen.
- **Rewritten once, atomically.** Carrying a plan out changes the share, so
  the analysis changes, and the next plan of that manifest has a different
  hash. A file therefore goes from planned to carried out at most once. The
  rewrite is a temporary file in the same folder renamed over it, so an
  interruption leaves the plan as it was.
- **The library's copy is a duplicate**, byte for byte (Will, 2026-12-13).
  One checksum compares the two.
- **The case goes in the film's folder**, and the plan has no field for
  it (Will, 2026-12-13). Its place follows from the operations: the one
  film folder they write into (`executor.case_folder`). Every filing into
  the library has one, with or without a disc, and a fold that later
  replaces a disc's folder keeps the earlier filing's case. A plan writing
  into two film folders is refused until situation 6 is planned. That
  players take no `.json` for media is assumed, not checked; Will deals
  with it if one does.
  - **Wrong turns:** a plan's `record` became `case`, naming the disc's
    folder, beside `disc.json`. That repeated what the operations said, and
    a disc's folder is only there when a raw copy is filed.
  - **The name isn't in the plan.** It is the case's hash, which the
    gatherer computes once the plan is made. The planner can't, since it
    asks TMDB through an interface and never holds its replies as recorded.
    Even once it could, the name is derived from the evidence, and a plan
    holding it would change with any change to how the evidence
    serializes, though no decision did.
  - **Replay takes a file's name as its identity**, and never computes it
    again: `Case.hash` serializes the evidence through today's models, so a
    field added to the analysis changes it for a case written before.

  The basis no longer lists the file's path as absent. A filed job is still never filed twice: its
  film's folder is in the library, and its files have left `import/`, so
  its next plan fails the `library` and `recorded paths` checks.
- **Setting the variable is the one way to keep a deletion's case.**
  Will, 2026-12-11: *"Let's make setting that the one-way that enables
  deletions capture."* When `reelbarrow file` carries out a deletion with it
  unset, the report ends `deleted 3 folders; no case kept
  (REELBARROW_CASE_DIR unset)`. In dry run it says `would delete 3
  folders; no case would be kept (REELBARROW_CASE_DIR unset)`.

### The case folder

`REELBARROW_CASE_DIR`, unset by default. It holds cases, so it is named for
them, as `REELBARROW_MANIFEST_DIR` is for what it holds (Will, 2026-12-13).
It was drafted as `REELBARROW_RECORD_DIR`, and "record" is taken several
times over: ARM's raw copy's record, TheDiscDB's release records,
`disc_record`, and the filing record this replaces.

- **Wherever it is set**, the video root included (Will, 2026-12-14:
  *"If someone has taken the time to specify where they want Case files
  written, it's hardly our place to disagree."*). It is written in dry run
  too, so dry run means no change to the library, not none to the share.
  The write guard allows one module to write there, as it allows the
  exporter its `--out`. Refusing it under the video root was drafted and
  dropped.
- **In the cluster it is `/data/cases`**, on the `/data` volume the
  deployment already mounts (Will, 2026-12-11). Run from a laptop with it
  unset, reelbarrow writes only what it files.
- **Its size is no concern.** The largest analysis among the fixtures is
  0.6 MB, a Blu-ray with 92 playlists. A pass over all 116 manifests writes
  well under 100 MB at worst, and a pass with nothing changed writes
  nothing. The volume is 5 GiB.

### Versions

A case is `schema` 1, as are the manifest and the analysis it holds. The
design's rule for the manifest's `schema` (*The manifest*) becomes every
document's: a field added leaves it as it is, and a field removed or a
meaning changed raises it.

- **Readers ignore fields they don't know**, so a case written by a newer
  reelbarrow loads on an older one. Today `FilingRecord` forbids them. The
  generated schema stays strict about what a writer may produce.
- **The one older document is rewritten, not upgraded.** Monte Carlo's
  0.7.1 filing record is the only one ever written: first-filing's run was
  the one live run. Its plan has the retired `extras` rule and its steps
  `subject`, which today's reader refuses. Both copies, the library's and
  `captures/replay/filing-34.json`, become today's case (*Monte Carlo,
  brought to the present*), so `schema` stays 1 with nothing to upgrade
  (Will, 2026-12-13).
- **A reader upgrades older versions.** When a document's `schema` is
  first raised, its reader gains a function from the old JSON to the new,
  run before validation. Upgrades chain, and writers write only the
  current version. A case upgrades part by part, since its manifest and
  analysis carry their own `schema`. Nothing is built for this until the
  first version is raised.
- **Each version keeps a frozen fixture**, from the first raise on: a
  document of the old version, as written, which holds that it still loads.
  Version 1 needs none, since every reader reads it as it is.

## Paths: what each check and step is about

Every check and every step gains **`path`**: the share reference the item
is about, or null where it is about the job or the plan as a whole. An
operation already has `path`, or `source` and `target` for a rename. So a
check, the operation it supports, and that operation's step share one
value, and replay and the review UI line them up by it.

- **A check's `path`** is the copy, folder, or raw file it judges.
- **A step's `path`** is what its operation acted on: a rename's `source`,
  the case's file for the step that writes it, the folder for a Plex scan, and null
  for the basis. `Step.subject` goes, with its `source -> target` strings
  and plan ids.
- **Only a share reference.** Something a rule judges that has no share
  path, such as a disc title inside an ISO, gets its own named field when
  the rule that needs it is built (`disc_title`), as the manifest keeps a
  path apart from every other field. A general reference such as
  `source: "tmdb:535544"` was considered and dropped (2026-12-13): a small
  language inside a string, which writers drift apart in.
- **Rule and path are unique within a plan**, and a test holds it.

### Checks split by copy

A check whose verdict is about one copy is made once for each copy, with
its path. A check whose verdict is about the set keeps `path: null`. Will
agreed each split on 2026-12-13.

| rule | was | becomes |
|---|---|---|
| `labels` | one check listing every copy's label | one for each copy; the release records' film stays a check with `path: null` |
| `name` | the film's name, and one check listing every extra's | the film's name with `path: null`; one for each copy, the feature's file name included |
| `matroska` | the feature's, and one for every extra | one for each copy; the roll-up goes |
| `extras` | retired | **`extra`**, one for each copy besides the feature: its video unlike any other's, and shorter than a film's 40 min. **`wholes and parts`**, `path: null`: whether this set can hold a whole and its parts |
| `runtime` | one check | unchanged, `path: null`: the set had one copy near TMDB's runtime |
| the second `raw copy`, *its titles are recorded* | in `_backup` | a `pairing` check with `path: null`, the first line of `_pair_playlists`, still in join: *the manifest records no titles, so no transcode can be paired*. `raw copy` and `raw folder` then judge only the backup |

A detail no longer repeats its copy's name, which `path` holds. Any failed
check still sends the plan to review, and any failed `extra` or `wholes and
parts` still keeps every extra unfiled.

Downton Abbey's, with `C` for
`import/automatic-ripping-machine/completed/movies/Downton-Abbey (2019)`
here only:

```json
{"rule": "wholes and parts", "path": null,                    "passed": true, "detail": "the manifest's titles were compared for wholes and parts"},
{"rule": "labels",           "path": null,                    "passed": true, "detail": "TheDiscDB's release records are of TMDB 535544"},
{"rule": "name",             "path": null,                    "passed": true, "detail": "'Downton Abbey (2019)', from TMDB's 'Downton Abbey'"},
{"rule": "labels",           "path": "C/title_57.mkv",        "passed": true, "detail": "the feature: MainMovie 'Downton Abbey (2019)' for 00612.mpls, which plays as 00800.mpls does"},
{"rule": "matroska",         "path": "C/title_57.mkv",        "passed": true, "detail": "Matroska, so it can carry its identity"},
{"rule": "name",             "path": "C/title_57.mkv",        "passed": true, "detail": "Downton Abbey (2019).mkv"},
{"rule": "extra",            "path": "C/extras/title_76.mkv", "passed": true, "detail": "7.4 min: its video unlike any other title's, and shorter than a film's 40 min"},
{"rule": "labels",           "path": "C/extras/title_76.mkv", "passed": true, "detail": "the extra: Featurette 'Upstairs Cast' for 01227.mpls"},
{"rule": "matroska",         "path": "C/extras/title_76.mkv", "passed": true, "detail": "Matroska, so it can carry its identity"},
{"rule": "name",             "path": "C/extras/title_76.mkv", "passed": true, "detail": "Featurettes/Upstairs Cast.mkv, by TheDiscDB's Featurette 'Upstairs Cast'"}
```

A failing set, as printed:

```
  FAIL wholes and parts  3 titles, and the manifest's titles weren't compared
  …/title_3.mkv
    FAIL extra    95.0 min: as long as a film, so perhaps another cut or another work
  …/title_4.mkv
    FAIL extra    its video identical to title_5.mkv's
  …/title_5.mkv
    FAIL extra    its video identical to title_4.mkv's
```

A plan with the feature alone has no `extra` check, and passes `wholes and
parts` with `1 title, too few for a whole and its parts`.

### Checks printed grouped by path

`reelbarrow plan`, `file`, and `replay` print a plan's checks about the
whole plan first, then a group for each path, each path in full (Will,
2026-12-13). The JSON keeps `Rule`'s order.

```
arm 79-…: automatic
  ok   state             the job succeeded
  ok   runtime           1 of title_57.mkv 121.7 min (-0.2%), title_76.mkv 7.4 min (-93.9%), … within 3% of TMDB's 122 min
  ok   wholes and parts  the manifest's titles were compared for wholes and parts
  ok   name              'Downton Abbey (2019)', from TMDB's 'Downton Abbey'
  …
  import/automatic-ripping-machine/completed/movies/Downton-Abbey (2019)/title_57.mkv
    ok   labels      the feature: MainMovie 'Downton Abbey (2019)' for 00612.mpls, which plays as 00800.mpls does
    ok   matroska    Matroska, so it can carry its identity
    ok   subtitles   4 subtitle tracks, none forced
    ok   pairing     00800.mpls's transcode: 7302.128 s against 7302.207 s predicted, 0.079 s apart
    ok   name        Downton Abbey (2019).mkv
  import/automatic-ripping-machine/completed/movies/Downton-Abbey (2019)/extras/title_76.mkv
    …
```

## The library, as a question

The planner asks the library one thing: *which folders hold this film, by
its name or by its TMDB id?* The library's client does the matching, by
`library.holds_film`, and answers with the folders that match, usually
none. It replaced `Library.movie_folders()`, the whole list, which
the planner matched itself. Will agreed this on 2026-12-13.

- **The basis keeps the question and its answer**, under `library.films`,
  and the executor asks the question again before it changes anything, as
  it compares the paths. Before this, a folder of the same film under
  another name appearing between planning and filing went unseen. The
  case keeps it there and nowhere else (*Evidence, held once*), and its
  hash changes when a folder for this film appears or goes, which is when
  the plan should be made again.
- **How the client matches** is tested in its own unit tests, as TMDB's
  trimming is. Replay can't test a change to it: an answer is replayed as
  recorded.
- **A path's state** (`Library.stat`) is answered from the basis, as now.

## Monte Carlo, brought to the present

Done on 2026-12-14 (below). Monte Carlo's library file was
`movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}/filing-arm-34-178993082181.json`.
Its plan names the folder `[dvd-…]`, as 0.7.1 did. The folder was renamed
by hand to braces after #40, unrecorded (`raw/`'s time is 03:36 on 12-01,
the filing's 01:57). `disc.json`'s paths are relative to the disc's folder,
so they survived the rename, and the edit, the NFO, and the artwork are as
today's plan makes them.

It is rewritten as a case of today's code (Will, 2026-12-13: *"rewrite
the case to match today's schema/spec/order"*):

- **its plan** is today's plan of its recorded evidence, the library
  answering none, as its `library` check found;
- **its steps** follow today's operations' order, each with today's
  operation's `path` and `reason`, its recorded outcome, and what its
  detail said was done;
- **`planned`** is the filing's `started`, and `version` is 0.10.0, the
  first release that reads the format, unreleased when the case was
  placed. Were that release numbered otherwise, the field is corrected;
  the name doesn't change, since the hash is never of `version`;
- it is named `reelbarrow-<hash>.json`.

The migration isn't recorded anywhere. Will, 2026-12-13: *"why would we
care what the past had, if the present matches?"*
`captures/replay/filing-34.json` is replaced by the same rewritten case,
so no document in the old shape is left in the library or the corpus
(*Versions*). The 0.7.1 file is kept as
`captures/replay/filing-34.0.7.1.json` until Will says it can go.

**Placed on 2026-12-14**, after #56 merged and before 0.10.0 was
released. The case is
`movies/Monte Carlo or Bust! (1969) {tmdb-38792}/reelbarrow-aiunsasalzap.json`,
27,357 bytes, sha256
`0f0fc28e033d2c8dd7e30c0804c9d68aae716aed88abe369ef6051dfdcfed4fa`. Its
plan is today's plan of its evidence, which a script checked, as it
checked that its contents hash to its name.
`captures/replay/reelbarrow-aiunsasalzap.json` is the same bytes.

- **How:** a one-off pod in `apps`, on the deployed 0.9.0 image with the
  Deployment's uid and security context, mounted `video-reelbarrow-pvc`
  writable. The Deployment, its read-only mount, and dry run were left as
  they were, and the pod was deleted after.
- **What it did**, each step checked before the next: the new case's
  sha256; the old record's, against the 0.7.1 capture (`a2863b62…`);
  nothing at the new name or the temporary one; written under the
  temporary name without replacing anything, and read back; renamed into
  place and read back; the old record deleted.
- **Read afterwards from the deployed pod:** the film's folder holds the
  case beside `movie.nfo`, and the disc's folder only `B1_t00.mkv` and
  `disc.json`.
- **Found on the way:** a write to `/video` itself is refused (the
  share's root belongs to another user, by its permissions). A write in
  the film's folder works.

## Replay

```bash
reelbarrow replay [path ...] [--baseline <file>] [--json] [--all] [--brief] [--export <dir>]
```

Each path is a case file, or a folder searched for them. With no path it reads `REELBARROW_CASE_DIR`, and fails if that is
unset. Replay needs no token, asks no provider, and reads and writes
nothing on the share.

Each case is planned again from its recorded inputs on the code replay
runs:

- **TMDB and TheDiscDB** answer from the case's replies.
- **The library** answers its question from the basis's `library.films`,
  and a path's state from the basis's `paths`. A path under a folder
  recorded absent is absent: a file can't exist inside a folder that
  didn't. A film folder for this film's name and id, where the recorded
  answer held none, is absent.
- **A question the case can't answer** fails the case as `unanswerable`,
  naming what was asked. That is how a rule wanting new input shows up,
  and it is reported, never guessed.

### What it compares with

Every comparison plans the case's recorded inputs. What differs is which
plan the new one is compared with:

- **By default, the plan recorded in the case**, made by the code that
  captured it. This shows everything that has changed since capture, every
  pull request merged since included.
- **With `--baseline <file>`, the plan in an earlier `replay --json` run**
  of the same case files, matched by each case's hash. Usually that run is
  made on main at the branch's merge base, so the report shows only what
  the branch changes. A baseline can be any earlier run: a release tag's,
  or the branch's own before an experiment.

Why the default isn't enough, as a timeline: on 12-14 the corpus is
captured, and replay reports all 116 cases `same`. On 12-20 a pull request
renames every extra's folder, changing the 40 cases with extras. On 01-05
a branch adds a rule that should change 2 cases. Without a baseline it
reports 42 changed, the 2 mixed in with the 40. With one, it reports 2.

A baseline is compared with, never filtered by. Where main changed a
check's detail from A to B and the branch to C, the comparison shows B → C.

### Matching

- **Checks** match by rule and path. Every case has paths on its checks,
  since the one written before them is rewritten (*Versions*).
- **Operations** match on fields they already have, with no new field
  (Will, 2026-12-13, after the matching held on every fixture):

  | operation | matched by |
  |---|---|
  | `edit` | its `path`, the copy as ARM left it |
  | `rename` | its `source` |
  | `write` | its `sidecar`, then the artwork's `kind` or the file's name |
  | `make_folder`, `delete_folder`, `delete_file` | its `path` |

  Where exactly one operation of a kind is left unmatched on each side,
  the two are one changed operation. A matching that fails makes a change
  noisier and never hides it: an unmatched operation is reported removed
  and added.
- **Order** is the longest run of matched operations in the same order on
  both sides. Every other matched operation is reported as moved, with its
  old and new positions, so the same two plans always report the same
  moves.
- **`same`** is decided only by the two plans being equal as canonical
  JSON. Matching explains a difference and can't make one.

### Classes

Each case is in exactly one, tested in this order, so the counts add up:

| class | the case | why it matters |
|---|---|---|
| **failed** | couldn't be planned again: unreadable, the planner raised, or `unanswerable` | the corpus has a hole |
| **gate to automatic** | was review or hold, and is automatic | a new automatic decision: the goal of a rule, or a misfile, and only a check tells which |
| **gate from automatic** | was automatic, and is review or hold | automation lost, at the cost of a person's time |
| **plan changed** | anything else differs: a check, an operation, its order, or the basis. Review to hold is here, since neither files | the expected result of improving a rule |
| **same** | nothing differs | |
| **new** | with `--baseline`, a case the baseline doesn't hold | not compared |

A field an older case lacks isn't a difference. Exit status 1 when any case
is `gate to automatic` or `failed`, and 0 otherwise.

### The report

Monte Carlo's 0.7.1 filing record, replayed on this work's code. The
format was agreed with Will on 2026-12-13, on this example. The record is
rewritten since (*Versions*), so replaying it now reports `same`, and the
test of this report is a fixture's case with a rule changed on purpose.
The example is kept for its format; its `note` line, for checks without
paths, is no longer made.

```
replay: 1 case on reelbarrow 0.10.0 (checkout 4f1c2ab), against each case's recorded plan
  gate to automatic      0
  gate from automatic    0
  plan changed           1
  same                   0
  failed                 0

arm 34-178993082181  automatic → automatic, plan changed
  from          captures/replay/filing-34.json
  written by    0.7.1, carried out 2026-12-01T01:57:46Z, filed
  note          its checks have no paths, so they are matched by rule and order

  checks
    - extras            the feature alone
    + wholes and parts  1 title, too few for a whole and its parts
      disc identity     a DVD, CRC64 ef68a3c769a42a4f
                     →  a DVD with no content hash, CRC64 ef68a3c769a42a4f
    import/automatic-ripping-machine/completed/movies/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969)/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969).mkv
      matroska          Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969).mkv is Matroska, so it can carry its identity
                     →  Matroska, so it can carry its identity
    + name              Monte Carlo or Bust! (1969).mkv
    movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw
    + ignore markers    .ignore written before anything moves in

  operations
      make folder       movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN [dvd-ef68a3c769a42a4f]
                     →  movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}
        reason          disc THOSE_DARING_YOUNG_MEN, CRC64 ef68a3c769a42a4f
                     →  disc THOSE_DARING_YOUNG_MEN, a DVD with no content hash, CRC64 ef68a3c769a42a4f
      rename            import/automatic-ripping-machine/raw/Those-Daring-Young-Men-in-Their-Jaunty-Jalopies/B1_t00.mkv
        target          movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN [dvd-ef68a3c769a42a4f]/B1_t00.mkv
                     →  movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}/B1_t00.mkv
      write disc.json   movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN [dvd-ef68a3c769a42a4f]/disc.json
                     →  movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}/disc.json
      order             write movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/.ignore    14th → 4th
                        write movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/.nomedia  15th → 5th
      basis             4 paths added, 4 removed
```

- **The header** names the version, and the commit where replay runs from a
  checkout (read from `.git`, without running git), and what each plan is
  compared with: the recorded plans, or the baseline's file and commit.
- **A block** is listed for each case in `gate to automatic`, then `gate
  from automatic`, then `plan changed`. Cases that came out `same` are
  only counted, and `--all` lists them too. Failures come last, one each
  with the file read:

  ```
  failed
    arm 12-17881…   unanswerable: TMDB movie/1234 is not among the case's replies
                    /data/cases/arm-12-17881…/reelbarrow-04ad….json
  ```

- **Checks** come before operations: those about the whole plan, then a
  group for each path with a change. A changed check shows old above `→
  new`, and `ok → FAIL` or `FAIL → ok` where it turned. An added check is
  `+`, a removed one `-`.
- **Operations** show only a matched one's changed fields, `+` and `-` for
  the unmatched, and an `order` line for those moved.
- **Several copies changed alike** print the first in full, and a line
  naming the rest.
- **More than 10 operations added or removed** print a line counting them by
  kind first, then each. `--brief` keeps only the count.

The 5-minute experiment (2026-12-13: classify's `FEATURE_LENGTH` lowered
from 40 minutes to 5) put Downton Abbey and The Great Race from automatic to
review, dropping 30 of 40 and 13 of 23 operations, and left Monte Carlo
unchanged. A replay of it, with `C` here only for the completed folder:

```
arm 79-17…  automatic → review
  from          /data/cases/arm-79-17…/reelbarrow-9c1e….json
  written by    0.10.0, planned 2026-12-14T03:12:09Z, not carried out

  checks
    C/extras/title_76.mkv
      extra             ok → FAIL
                        7.4 min: its video unlike any other title's, and shorter than a film's 40 min
                     →  7.4 min: as long as a film, so perhaps another cut or another work
    (3 more copies' extra checks changed alike: title_77.mkv, title_80.mkv, title_83.mkv)

  operations            30 of 40 no longer planned: 8 edits, 11 renames, 4 make folders, 3 writes, 4 deletes
    - edit              C/extras/title_76.mkv
    …
```

### `--json`

The structured diff the report is a view of, written out whole. Nothing in
it is summarized: every case, every check and operation with `change`
(`same`, `changed`, `added`, or `removed`) and `matched_by`, each
operation whole on both sides, the basis, and both plans. A failure is
structured. Monte Carlo's, shortened here only:

```json
{
  "version": "0.10.0",
  "commit": "4f1c2ab",
  "against": "recorded",
  "counts": {"to_automatic": 0, "from_automatic": 0, "changed": 1, "same": 0, "failed": 0, "new": 0},
  "cases": [
    {
      "source": "arm",
      "id": "34-178993082181",
      "hash": "…",
      "file": "captures/replay/filing-34.json",
      "verdict": "changed",
      "written": {
        "version": "0.7.1",
        "planned": null,
        "carried_out": {"result": "filed", "started": "2026-12-01T01:57:46.344005Z", "finished": "2026-12-01T01:57:46.837082Z"}
      },
      "inputs": {"replies": {"tmdb": 2, "thediscdb": 0}},
      "gate": {"old": "automatic", "new": "automatic"},
      "checks": [
        {"change": "same", "matched_by": "rule", "fields": [],
         "old": {"rule": "state", "passed": true, "detail": "the job succeeded"},
         "new": {"rule": "state", "path": null, "passed": true, "detail": "the job succeeded"}},
        {"change": "removed", "matched_by": null, "fields": [],
         "old": {"rule": "extras", "passed": true, "detail": "the feature alone"}, "new": null}
      ],
      "operations": [
        {"change": "changed", "matched_by": "only one left of its kind", "fields": ["path", "reason"],
         "position": {"old": 3, "new": 6}, "moved": false,
         "old": {"op": "make_folder", "path": "movies/…[dvd-ef68a3c769a42a4f]", "reason": "…"},
         "new": {"op": "make_folder", "path": "movies/…{dvd-ef68a3c769a42a4f}", "reason": "…"}},
        {"change": "same", "matched_by": "sidecar and path", "fields": [],
         "position": {"old": 14, "new": 4}, "moved": true,
         "old": {"op": "write", "path": "movies/…/raw/.ignore", "sidecar": "ignore_marker", "reason": "…", "content": null},
         "new": {"op": "write", "path": "movies/…/raw/.ignore", "sidecar": "ignore_marker", "reason": "…", "content": null}}
      ],
      "basis": {
        "manifest_sha256": "same",
        "thediscdb": "same",
        "library": "not recorded",
        "paths": [
          {"change": "added", "old": null,
           "new": {"path": "movies/…/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}", "present": false},
           "answered_by": "inside movies/Monte Carlo or Bust! (1969) {tmdb-38792}, recorded absent"}
        ]
      },
      "plans": {"old": {"…": "the recorded plan, whole"}, "new": {"…": "today's plan, whole"}},
      "error": null
    }
  ]
}
```

A failure's `error`:

```json
{"kind": "unanswerable", "asked": {"service": "tmdb", "request": "movie/1234"},
 "detail": "TMDB movie/1234 is not among the case's replies", "traceback": null}
```

Its `kind` is `unreadable`, `unanswerable`, or `planner_error`, the last
with its traceback. A baseline run's `against` is `{"baseline": "<file>",
"version": "…", "commit": "…"}`.

### `--export <dir>`

Writes one case as a fixture: `<dir>/reelbarrow.json`, the case without
`result`, `started`, `finished`, and `steps`, and `<dir>/plan.txt`, its plan
as `plan.render` prints it. `<dir>` must be outside the video root, which
the write guard holds.

- **`reelbarrow.json`** holds the inputs and the expected plan. The test
  plans the inputs and requires the same JSON.
- **`plan.txt`** holds nothing the JSON doesn't. It tests the renderer, a
  person's view of a plan, byte for byte, and it makes a pull request that
  changes a rule readable: its diff is in sentences.
- **Nothing raw is kept.** A case holds what the planner reads. Parsing a
  provider's or a tool's raw output is tested on its own, against fuller
  replies (*captured with the rule that reads it*, *Testing*, layer 1). A
  rule that reads a field no case kept meets `unanswerable`, and is fed by
  the held snapshot, by asking the provider again, or by new cases.

### The fixtures run through replay

Each planner fixture in `tests/fixtures/<situation>/` becomes
`reelbarrow.json` and `plan.txt`, converted by `--export` and checked by its
plan coming out the same. `tests/cases.py` reads `Case`. The test that held
each fixture's plan byte for byte becomes replay over `tests/fixtures/`,
with every case `same`, and `plan.txt` as before. So the planner's
regression tests and replay share one comparison, and CI exercises replay,
which the corpus can't, since it names the library.
`tests/fixtures/manifests/` stays for the exporter's tests.
`test_any_order.py` finds its cases by `reelbarrow.json`.

## Practices

`docs/replay.md` holds these once built (Will, 2026-12-13).

```
captures/
  corpus-2026-12-14/            a dated folder of case files
    SOURCE                      one line: where it came from
    SHA256SUMS
    arm-34-178993082181/reelbarrow-<hash>.json
  replays/
    corpus-2026-12-14/
      v0.10.0.json              a release tag's run; kept
      4f1c2ab.json              a merge base's; deleted once its branch merges
```

Both are under `captures/`, which git ignores, since a corpus and a replay
name the library's every film. A worktree reaches them by path, as
`../../captures/…` (Will, 2026-12-13: no link into each worktree).

**Capturing**

1. **A corpus folder is never edited.** Older cases are read through their
   upgrades, never rewritten.
2. **Checksum twice**: in the pod, and after the copy. `SHA256SUMS` stays
   with the folder.
3. **Pull `/data/cases` into a new corpus** when a new kind of situation
   has been ripped, or the newest pull is old. The case folder only grows,
   so a new pull holds an older pull's cases. Check that by hash, then
   delete the older pull. The pre-filing corpus is kept for good.
4. **Count each pull against the manifest directory.** A finished job with
   no case means something wasn't recorded.

**Baselines**

5. **A baseline is named by the code that made it**: a tag or a short
   commit, never `main` or `latest`, which move.
6. **It is made at the branch's merge base** (`git merge-base HEAD
   origin/main`), not main's tip, so only the branch's changes show. It is
   made again after a rebase. `scripts/replay-baseline <commit> <corpus>`
   makes it: `git archive` of `src/reelbarrow` at the commit, built into a
   zipapp in a temporary folder, run by the current environment's Python,
   written to `captures/replays/<corpus>/<commit>.json`. A commit whose
   dependencies differ from the environment's stops the script, which says
   so.
7. **A release's baseline is kept**, as what that release changed is
   measured from it. A merge base's is deleted once its branch merges.

**Developing and merging**

8. **Every `gate to automatic` is checked**, whatever the gate's rules say.
   Will, 2026-12-13: *"It is also potentially exactly what we're building
   for"*: it is a rule's goal or a misfile, and only a check tells which.
   Check each against its case first: the plan's evidence, its TMDB match,
   runtimes, pairing, and labels, usually settle it. Go to the media, on
   the share or the held snapshot, only when they can't.
9. **Each newly handled situation is exported as a fixture**, named for the
   situation, in the same pull request.
10. **A pull request gives only the corpus's date, the baseline's commit,
    and the counts.** No job ids and no titles. Will, 2026-12-13: *"I'd
    rather not too much of my families media choices be publicly
    published."* The case-by-case account is given in the session, before
    Will approves the merge.
11. **An `unanswerable` case means a rule reads something no case
    recorded.** The new input is captured with the rule that reads it, and
    old jobs are measured from a read-only clone of the snapshot.

**Health**

12. **When a feature pull request is ready to merge**, the newest corpus is
    replayed without a baseline, and `failed` is 0 or explained in the
    session. This is also how a schema upgrade is proven: every older case
    still loads. A release pull request depends only on CI (Will,
    2026-12-13: *"Ideally the release PRs only have CI checks and don't
    depend on my local environment."*), where the fixtures' replay is CI's
    part.

## Pull requests

In order, each landing on main with its docs. manifest-loop is changing the
planner at the same time, so each is rebased on whatever of it has landed,
and its plans and fixtures regenerated from there.

1. **Checks and steps gain `path`.** The splits and the moved `pairing`
   check (*Checks split by copy*), `Step.subject` to `path`, printing
   grouped by path, and rule and path unique within a plan. The library as
   a question, its answer in the basis and asked again by the executor.
   Every fixture's `plan.json` and `plan.txt` regenerated, each change
   explained in the pull request.

   Done, #54. Decided with Will on 2026-12-13, beyond the tables above:

   - **The other checks' paths.** `completed folder` has the completed
     folder. `raw copy` and `raw folder` have the raw folder, or null
     where none was found or MKVs were in several. `ignore markers` is
     one check for each `raw/` a rename moves into. `pairing` is each
     copy's, an MKV no transcode equals is its own, and *no transcode
     recorded, nor why not* is null, being about the manifest's titles.
     The rest are null: `state`, `recorded paths`, `kind`, `identified`,
     `tmdb`, `tmdb record`, `disc identity`, `thediscdb`, `library`, and
     `leftovers`.
   - **A copy with no TheDiscDB label has no `labels` check.** One that
     always passes would say nothing, and replay shows a label appearing
     as a check added.
   - **Groups print in the order each path first appears**, leaving out
     `extra`, which is made for extras alone and would put every extra
     before the feature.
   - **The library's answer** is share paths, in the basis as
     `library.films` in the case's shape, left out where nothing was
     asked. `library.holds_film` matches, for `ShareLibrary` and the
     tests' library alike. A changed answer is a basis difference.
   - **A name that meets another fails both copies' `name` checks**, each
     naming the other, and an unwritable extra name fails that copy's.

   What pull request 1 left to settle, the case's top-level `library`
   repeating the basis's, is settled by *Evidence, held once*: the case
   keeps no copy, and the hash covers the basis.
2. **The case.** `Case` replaces `FilingRecord`, with `planned` and the
   optional outcome; `case.schema.json` replaces `filing.schema.json`; the
   library's copy is `reelbarrow-<hash>.json`, in the film's folder, and a
   plan's `record` goes. TheDiscDB's reply moves from the
   basis to the case's `replies`, and the hash covers the basis
   (*Evidence, held once*). Readers ignore unknown fields. "Situation" for
   the design's kinds. Monte Carlo's rewritten case prepared for Will, and
   `captures/replay/filing-34.json` replaced by it.

   Done, #56, and Monte Carlo's case placed on 2026-12-14 (*Monte Carlo,
   brought to the present*). Decided with Will on 2026-12-13 and 14,
   beyond the passages they rewrote:

   - **The case keeps the planner's replies apart from the sidecars'**
     (*Evidence, held once*): `replies` and the outcome's
     `sidecar_replies`.
   - **The case goes in the film's folder, and the plan has no field for
     it** (*Where a case is written*).
   - **The hash is of `analysis`, `replies`, and the basis**, its name 60
     bits in lowercase base32 (*Evidence, held once*).
   - **A shared name fails loudly** in the case folder, which pull request
     3 builds (*Where a case is written*).
3. **The case folder.** `REELBARROW_CASE_DIR`, wherever it is set; a
   case for every plan made, rewritten once when carried out; the
   report's line when a deletion keeps no case; the write guard's
   exception.

   Built on the `replay` branch. Decided with Will on 2026-12-14:

   - **Written wherever it is set**, the video root included. Refusing it
     there was dropped (*The case folder*).
   - **A shared name leaves the unit unplanned**, naming both files, so
     a plan whose case can't be kept is never carried out. Will: *"planning
     cannot continue. If there are other plans (e.g. `reelbarrow plan
     /some-directory`) that could be written, that's fine - those can
     continue. But the original one under planning cannot and the CLI
     should return a non-zero exit code."*
   - **The rewrite follows any operation attempted**, the filing finished
     or stopped: either may have changed the share. A basis changed, a
     sidecar not rendered, or every change refused in dry run leaves the
     plan's file as it was.
4. **Replay.** Planning a case again, matching, the classes, the report,
   `--json`, `--baseline`, and `--export`. The fixtures converted and run
   through it.
5. **The practices.** `scripts/replay-baseline` and `docs/replay.md`.

   4 and 5 are built together on the `replay` branch, in one pull request
   (Will, 2026-12-14). `docs/replay.md` now holds *Replay* and *Practices*
   above. Decided while building, for Will to confirm in review:

   - **A fixture keeps its `sidecar_replies`.** `--export` drops `result`,
     `started`, `finished`, and `steps`, as specified, and keeps what the
     sidecars asked, so the executor's tests can still carry a fixture's
     plan out from the one file. `Case` allows `sidecar_replies` without
     the rest of an outcome, and a case carried out must still have them.
   - **Every fixture is `reelbarrow.json` and `plan.txt`**, and the old
     `analysis.json`, `tmdb.json`, `fanart.json`, `thediscdb.json`,
     `plan.json`, and the fixture's own `manifest.json` go. Two fixtures
     read their manifest from `tests/fixtures/manifests/`. Their cases now
     hold a copy, and the exporter's copy stays for its tests. The four
     failed-job fixtures had no `plan.txt`; each gains one.
   - **A fixture's case is planned at `cases.PLANNED`**, 2026-11-10, by
     the version installed when it was exported (0.9.0), and its name has
     no hash: replay computes it once, for matching a baseline.
   - **The report of the 5-minute experiment** differs from *The report*'s
     example in two places, both from today's plan. The operations are
     counted in a fixed order (edits, renames, make folders, writes,
     deletes). And an `extra` check at 5 minutes reads "shorter than a
     film's 5 min" where it passes, so title_78's group changes too.
   - **`scripts/replay-baseline` compares `uv export`** of the commit's
     lock with the checkout's, runtime dependencies only. It refuses a
     commit that has no `reelbarrow/replay.py`. It writes the baseline's
     `version` and `commit` as the commit's, since a zipapp has no checkout
     to read and its installed version is the checkout's. It writes
     `replays/<corpus>/` beside the corpus, which is
     `captures/replays/<corpus>/` for a corpus in `captures/`.
6. **The pre-filing corpus**, captured in the pod (below), and the design's
   experiments table given its entry.

## The pre-filing corpus

Before `REELBARROW_DRY_RUN` goes to `false` (automatic-filing), capture
every manifest as a case:

- run the branch's `reelbarrow plan` in the pod as a zipapp, read-only, as
  E58 did, with `REELBARROW_CASE_DIR` set to a folder in the pod's `/tmp`;
- checksum the folder in the pod and again after the copy;
- store it in `captures/corpus-<date>/` with its `SOURCE` and `SHA256SUMS`.

`reelbarrow replay captures/corpus-<date>/` on the code that captured it
reports every case `same`. Once the deployment sets
`REELBARROW_CASE_DIR`, the case folder carries the corpus on.

The cluster is reached through the environment in
`~/repositories/vulcanus-proxmox` (`direnv exec`), whose `kubectl` reaches
the `apps` and `automatic-ripping-machine` namespaces (checked 2026-12-13).

## The deployment half

- The deployment repository's backups documentation names the held
  snapshot and why it is held, so a cleanup there doesn't release it.
- reelbarrow's Deployment sets `REELBARROW_CASE_DIR` to `/data/cases`,
  no later than the commit that turns dry run off, and earlier is better:
  in dry run it starts the corpus sooner and changes nothing on the share.
  The volume, `reelbarrow-pvc`, is in the `apps` namespace, which has a
  K8up Schedule, so restic backs it up. That was read from the manifests.
  Whether restic's snapshots hold it is unchecked, and is checked before
  the switch, since a deletion's case has no other copy.
- Monte Carlo's rewritten case is in its film's folder, and its filing
  record is deleted from the disc's folder: done on 2026-12-14 by a
  one-off pod, with no change to the deployment repository (*Monte Carlo,
  brought to the present*).

## Done when

- A case holds each fact once: the library's answer only in the basis,
  TheDiscDB's reply only in `replies`. A test plans a case written by the
  executor to the plan carried out, with the library answering a folder
  the check matches.
- Every check about one copy names it in `path`, rule and path are unique
  in every fixture's plan, and `plan` prints checks grouped by path.
- A failed job's empty folders, deleted live with `REELBARROW_CASE_DIR`
  set, leave their case in `/data/cases`, and nothing new on the share.
  Deleted with it unset, in a test, they leave no file, and the report's
  last line says no case was kept.
- With `REELBARROW_CASE_DIR` set, a `reelbarrow plan` run in dry run
  writes one case per finished manifest, and a second run with nothing
  changed writes none.
- Monte Carlo's film folder holds `reelbarrow-<hash>.json`, equal to
  today's plan of its inputs, and its disc's folder no `filing-*.json`.
  Met on 2026-12-14, read from the deployed pod.
- `reelbarrow replay` of Monte Carlo's rewritten case reports `same`, and
  of a fixture's case with a rule changed on purpose reports in *The
  report*'s format.
- The pre-filing corpus is in `captures/`, with one case per finished
  manifest the exporter wrote, counted against the manifest directory.
  Replay on the capturing code reports all of them `same`.
- A rule changed on purpose in a scratch branch shows up in the corpus's
  replay against a baseline as the cases it should change, and only those.
- The fixtures run through replay in CI.
- `tests/test_write_guard.py` passes. Replay writes nothing under the video
  root, and `--export`'s folder is refused inside it. The case folder is
  written wherever it is set.
- The design says what this makes true, in the pull request that builds
  each part: *The service* describes the case and the case folder, the
  *a failed job's folders are leftovers* row says its case goes to the
  case folder when one is set, *Testing* names `reelbarrow replay`, and
  the schema rule covers every document.
