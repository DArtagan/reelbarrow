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

## Replay and its practices

Built in pull requests 4 and 5. [`docs/replay.md`](../docs/replay.md) is
now the one description of the command, its comparison, its classes, its
report, `--json`, `--export`, the fixtures, and the practices, so this
spec no longer repeats them. What stays here is why each was chosen, and
Will's words for the decisions, so they aren't relitigated:

- **A baseline, beside the recorded plans.** The recorded plan shows every
  change since capture. As a timeline: on 12-14 a corpus of 116 cases
  replays `same`. On 12-20 a pull request renames every extra's folder,
  changing the 40 cases with extras. On 01-05 a branch adds a rule that
  should change 2. Without a baseline, replay reports 42 changed, the 2
  mixed in with the 40. With one, it reports 2. A baseline is compared
  with, never filtered by.
- **Operations match on fields they already have**, with no new field
  (Will, 2026-12-13, after the matching held on every fixture).
- **The report's format** was agreed with Will on 2026-12-13, on Monte
  Carlo's 0.7.1 record replayed on this work's code. That record is
  rewritten since (*Versions*), so the format is now held by
  `tests/test_replay.py`, on a fixture with a rule changed on purpose.
- **Every `gate to automatic` is checked.** Will, 2026-12-13: *"It is also
  potentially exactly what we're building for"*.
- **A pull request gives only the corpus's date, the baseline's commit,
  and the counts.** Will, 2026-12-13: *"I'd rather not too much of my
  families media choices be publicly published."*
- **A release pull request depends only on CI.** Will, 2026-12-13:
  *"Ideally the release PRs only have CI checks and don't depend on my
  local environment."*
- **A worktree reaches `captures/` by path**, as `../../captures/…`, with
  no link into each worktree (Will, 2026-12-13).
- **The practices are protocols**: principles, when, and steps, written
  for anyone running reelbarrow and not for one deployment (Will,
  2026-12-14).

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
   (Will, 2026-12-14). `docs/replay.md` holds what they built, and
   *Replay and its practices* above keeps why. Decided while building, and
   agreed with Will on 2026-12-14:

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
   - **The report of the 5-minute experiment** differs from the example
     agreed on 2026-12-13 in two places, both from today's plan. The operations are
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
- capture it as `docs/replay.md`'s *Capturing* says: checksummed in the
  pod and again after the copy, stored in `captures/corpus-<date>/` with
  its `SOURCE` and `SHA256SUMS`, and counted against the manifests.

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
