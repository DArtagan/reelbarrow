# replay: plan the corpus again on today's code

## Opening prompt

> Add `reelbarrow replay`, which plans recorded cases again on the current
> code and reports what changed. Add `REELBARROW_RECORD_DIR`, which, when
> set, keeps every plan's case and every deletion's record. Then capture
> the dry run's corpus before
> automatic-filing starts emptying `import/`. Read `todos/replay.md`, then
> *Testing* and *The service* (the filing's record) and *The manifest* in
> `docs/design.md`. Agree the report's format and the case file's shape
> with Will before building either.

## Why

Will, 2026-12-11: *"having this giant corpus of test cases to do dry-run
tests against gives us so much data to refine with. It's useful for
developing new features, improving old cases, and for regression testing."*
In dry run, every manifest can be planned again against the share, because
the share still holds what each job left. Filing ends that for the jobs it
touches. A filed job's files move and are edited, and its manifest's paths
go stale. Leftovers are deleted.

What is lost is narrower than the whole corpus:

- **Jobs not yet filed** (review and hold) keep their files in `import/`
  until someone decides them, so they can still be planned from the share.
- **Jobs filed into the library** keep their case in the filing record.
- **Plans that only delete** (a failed job's empty folders now, and
  superseded-sources' deletions later) write no record today, so nothing
  of their case survives. These are the gap.

Three things keep the corpus:

1. **A held snapshot of the share as it was before filing** (taken
   2026-12-11, and described under *Testing*, layer 3, in the design). It
   keeps the media for a rule that needs a measurement nobody has taken
   yet. It is the expensive route: the snapshot has to be cloned and
   mounted, and the analysis run again.
2. **`REELBARROW_RECORD_DIR`**, optional, which keeps a case for every plan
   made (in dry run too) and a record for every deletion carried out.
3. **`reelbarrow replay`**, which plans recorded cases again on today's
   code and reports the differences.

### reelbarrow stays a command

Will, 2026-12-11: *"it would be nice to keep reelbarrow capable of being a
simple CLI command, one that can be arbitrarily filed off and doesn't have
the feel of a "service" with an explicit data directory. And then maybe we
could provide an environment variable option that writes these to an
explicit, fixed folder."*

So nothing here needs a data directory or the inbox.
`REELBARROW_RECORD_DIR` is the one fixed folder, and only when it is set.
`data_dir` stays the service's (`reelbarrow serve` and plan-inbox's
SQLite), and no plain command touches it.

Two earlier drafts of this spec were dropped:

- **plan-inbox storing every plan's case**, with replay reading the inbox.
  A filing record can't replace that store, since review, hold, and
  delete-only plans write none. But it made the corpus depend on the
  service.
- **A delete-only plan's record written beside its manifest.** It would
  have made reelbarrow a second writer in the exporter's directory, and
  overturned Will's 2026-12-08 rule that such a plan's report is its
  account. With the record folder, a deletion leaves a file only where
  one was asked for (Will, 2026-12-11).

The record can't sit beside the source files in `import/` either (Will
asked, 2026-12-11). A delete-only plan deletes exactly those, so a record
there is either deleted with them or blocks the deletion. A record in an
empty folder makes `rmdir` refuse, and a failed job's folders are
leftovers only while they hold no file. A record in the folder above sits
among ARM's job folders, which superseded-sources and the backlog scan as
sources.

## What a case holds

A *case* is the planner's inputs, exactly:

- the manifest;
- the analysis;
- TMDB's, fanart.tv's, and TheDiscDB's replies, trimmed;
- **the library as the plan saw it**.

The filing record holds the first three already. For the library, `plan()`
asks two things. `stat` of the paths it targets is already kept in the
plan's basis. `movie_folders()` is not kept anywhere. Today's test of the
record replays against an empty library. That is right for a first filing,
but not once case 9 (filing into an existing folder) or the any-order rules
read what is filed. The case gains:

```json
"library": {
  "movies": "movies",
  "folders": ["A Bug's Life (1998) {tmdb-9487}", "Alien (1979) {tmdb-348}", "…"]
}
```

A few hundred names, on the share, is no concern. A case promoted to
`tests/fixtures/` keeps only the names the plan's library check matched,
because the repository is public and a fixture holds what a decision
needs.

The case is its own model, and the filing record holds a case plus what
carrying it out did (`result`, `started`, `finished`, and `steps`). One
shape serves the record, the record folder, and a fixture folder.

## Where records go

By what the plan does, and whether `REELBARROW_RECORD_DIR` is set:

| the plan | unset | set |
|---|---|---|
| files into the library | its record in the disc's folder, beside `disc.json`, as now | the same, and a copy in the record folder |
| deletes and files nothing | its report on stdout, and no file, as now | its record in the record folder |
| does nothing | nothing | nothing |
| any plan made, by `plan` or `file`, in dry run too | nothing | its case in the record folder |

Setting the variable is the one way to keep a deletion's record (Will,
2026-12-11: *"Let's make setting that the one-way that enables deletions
capture."*). A filing's record in the disc's folder is part of the
library and doesn't depend on it.

## The record folder

`REELBARROW_RECORD_DIR`, unset by default.

- **Outside the video root**, refused at startup otherwise. Then it is
  writable in dry run, and the write guard needs only one more exception
  that lands off the share, the kind the exporter already is.
- **A case file per distinct case**:
  `<source>-<id>/case-<sha256 of the case>.json`. Planning the same inputs
  again writes nothing. A changed manifest, analysis, or reply writes a new
  file beside the old, so the folder keeps each job's history. The plan it
  was given is kept with the case, with the version that made it, so
  replay has something to compare with.
- **A record per carried-out plan**:
  `<source>-<id>/filing-<started>.json`, the filing record's shape. A
  deletion's has no place in the library, so this is its one copy. A
  record is never rewritten. A later run that finds the folders already
  gone plans nothing to do and writes no record.
- **In the cluster it is `/data/records`**, on the `/data` volume the
  deployment already mounts (Will, 2026-12-11). Run from a laptop with it
  unset, reelbarrow writes only what it files.
- **Its size is no concern.** The largest analysis among the fixtures is
  0.6 MB, a Blu-ray with 92 playlists, so a pass over all 116 manifests
  writes well under 100 MB at worst, and a pass with nothing changed
  writes nothing. The volume is 5 GiB.

**Not forgetting to set it** (Will, 2026-12-11, asking for both):

- **The report says so.** When `reelbarrow file` carries out a deletion
  with the variable unset, its report ends with a line naming it, for
  example `deleted 3 folders; no record kept (REELBARROW_RECORD_DIR
  unset)`. In dry run, where nothing is deleted, the line says what
  would be lost.
- **The switch sets it.** automatic-filing's commit that sets
  `REELBARROW_DRY_RUN` to `"false"` sets `REELBARROW_RECORD_DIR` to
  `/data/records` too, so no live deletion runs without it. Setting it
  earlier, in dry run, starts the corpus sooner and changes nothing on the
  share.

The case file's shape, agreed with Will before it is built. A draft:

```json
{
  "schema": 1,
  "source": "arm",
  "id": "15-178822337980",
  "planned": "2026-12-11T20:14:03Z",
  "version": "0.10.0",
  "manifest": {"…": "the manifest, as it was"},
  "analysis": {"…": "`reelbarrow analyse`'s document"},
  "replies": {"tmdb": {}, "fanart": {}, "thediscdb": {}},
  "library": {"movies": "movies", "folders": ["…"]},
  "plan": {"…": "the plan, with its gate, checks, and basis"}
}
```

## Replay

```bash
reelbarrow replay [path ...]
```

Each path is a filing record, a case file, or a case folder in
`tests/fixtures/`'s layout, or a folder searched recursively for any of
them. That covers the library root, the manifest directory, the record
folder, and the pinned snapshot's copy of each. With no path, it reads
`REELBARROW_RECORD_DIR`, and fails if that is unset.

Each case is planned again from its recorded inputs. The providers answer
from the recorded replies, and the library from the recorded folders and
the basis's path states. Nothing on the share is read or written, and no
provider is asked. A question the recording can't answer fails that case
as `unanswerable`, naming what was asked. That is how a new rule wanting
new input shows up, and it is reported, never guessed.

The comparison is with the plan recorded beside the inputs: the record's
plan, the case file's, or a fixture's `plan.json`. Differences are
expected, because improving a rule changes plans. So replay reports and
classifies them, like a snapshot test, and doesn't simply fail:

- **gate changed to automatic**: listed first, since each is a new
  automatic decision and a possible misfile;
- **gate changed away from automatic**: automation lost;
- **same gate, different plan**: the checks and operations that differ;
- **same**;
- **failed**: a case that won't load or can't be planned.

Exit status 1 when any gate changes to automatic or any case fails. Exit
status 0 otherwise, so a script can stop on the first two.

`--json` gives each case's old and new plan. `--export <dir>` writes a
case out as a fixture folder (`manifest.json`, `analysis.json`,
`tmdb.json`, `fanart.json`, `thediscdb.json`, and `plan.json`), the
existing promotion to a regression fixture done by a command. `<dir>`
must be outside the video root, and the write guard holds that.

The report, agreed with Will before it is built. A draft, from a real run
of main at `e051a8e` over Monte Carlo's record from the pinned snapshot:

```
replay: 1 case on reelbarrow 0.9.0
  gate to automatic      0
  gate from automatic    0
  plan changed           1
  same                   0
  failed                 0

arm 34-178993082181  automatic, unchanged  (filing record, written by 0.7.1)
  record        …/THOSE_DARING_YOUNG_MEN [dvd-ef68a3c769a42a4f]/filing-arm-34-178993082181.json
             →  …/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}/filing-arm-34-178993082181.json
  check         disc identity: a DVD, CRC64 ef68a3c769a42a4f
             →  a DVD with no content hash, CRC64 ef68a3c769a42a4f
  check         ignore markers: (none)
             →  every raw/ filed into has .ignore before anything moves in
  check         subtitles: s1 eng subrip, 1,790 events, 14.3 a minute: a full track, forced
             →  Those-Daring-Young-Men-in-Their-Jaunty-Jalopies (1969).mkv: s1 eng subrip, …
  - make folder movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN [dvd-ef68a3c769a42a4f]
  + make folder movies/Monte Carlo or Bust! (1969) {tmdb-38792}/raw/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}
  - write       …/THOSE_DARING_YOUNG_MEN [dvd-ef68a3c769a42a4f]/disc.json
  + write       …/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}/disc.json
```

Verified 2026-12-11: the 0.7.1 record parses with main's models, and
planned again on main it keeps its gate. The differences are the four
above: the raw disc folder's brackets became braces, and three checks were
reworded or added. That record is a fixture for this spec. It is Monte
Carlo's, whose manifest and analysis are already in
`tests/fixtures/dvd-film-raw-unrecorded/`, and it holds that a record from
an older release keeps loading. The record is `schema` 1, and nothing else
tests that its readers still accept one written months ago.

## The pre-filing corpus

Before `REELBARROW_DRY_RUN` goes to `false` (automatic-filing), capture
every manifest as a case:

- run the branch's `reelbarrow plan` in the pod as a zipapp, read-only, as
  E58 did, with `REELBARROW_RECORD_DIR` set to a folder in the pod's `/tmp`;
- checksum the folder in the pod and again after the copy;
- store it in `captures/corpus-<date>/`, which stays out of the
  repository because it names the whole library and every job.

`reelbarrow replay captures/corpus-<date>/` on the code that captured it
reports every case `same`. That is the baseline. Once the deployment sets
`REELBARROW_RECORD_DIR`, the record folder carries the corpus on from
there.

## The deployment half

- The deployment repository's backups documentation names the held
  snapshot and why it is held, so a cleanup there doesn't release it.
- reelbarrow's Deployment sets `REELBARROW_RECORD_DIR` to `/data/records`,
  no later than the commit that turns dry run off. The volume,
  `reelbarrow-pvc`, is in the `apps` namespace, which has a K8up
  Schedule, so restic backs it up. That was read from the manifests;
  whether restic's snapshots hold it is unchecked, and is checked before
  the switch, since a deletion's record has no other copy.

## Done when

- A case carries `library`, and a test plans a record written by the
  executor against that library to the plan carried out, with the library
  holding a folder its check matches.
- A failed job's empty folders, deleted live with `REELBARROW_RECORD_DIR`
  set, leave their record in `/data/records`, and nothing new on the
  share. Deleted with it unset, in a test, they leave no file, and the
  report's last line says no record was kept.
- With `REELBARROW_RECORD_DIR` set, a `reelbarrow plan` run in dry run
  writes one case per manifest, and a second run with nothing changed
  writes none.
- `reelbarrow replay` over the pinned snapshot's `video/movies/` finds
  Monte Carlo's record and reports what the draft above shows, or the
  report Will agrees instead.
- The pre-filing corpus is in `captures/`, with one case per manifest the
  exporter wrote, counted against the manifest directory. Replay on the
  capturing code reports all of them `same`.
- A rule changed on purpose in a scratch branch shows up in the corpus's
  replay as the cases it should change, and only those.
- `tests/test_write_guard.py` passes. Replay writes nothing under the video
  root, and the record folder is refused inside it.
- The design says what this makes true, in the pull request that builds
  it: the *a failed job's folders are leftovers* row says its record goes
  to the record folder when one is set, *The service* describes the
  record folder, and *Testing* names `reelbarrow replay`.
