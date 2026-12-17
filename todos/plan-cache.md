# plan-cache: measurements are needs, answered from earlier cases

## Opening prompt

> Make the analysis's measurements needs: the planner asks for a file's
> video MD5, its subtitle counts, or a disc's structure only when a stage
> reads it, and the gatherer answers each from an earlier case where the
> file is unchanged, measuring only what is new. So a run over every
> manifest reads almost no media, and the CronJob can run hourly. A plan
> that would be filed is measured afresh first. A capture mode measures
> everything, so a corpus still holds every measurement. Read
> `todos/plan-cache.md`, then *Needs*, *The planner's structure*, and
> *Plans and their evidence* in `docs/design.md`, `docs/architecture.md`
> (the loop, the answerers, and `run_cache`), and `docs/replay.md`. Agree the report's example with Will before
> building it.

## Why

Will, 2026-12-14:

> it does require a lot of time/compute/disc-io/etc. to re-plan everything
> in the provided manifest directory. … If the input file's time/size
> hasn't changed, and there's already a record of a plan in the Cases
> directory, then there's no reason to re-do that plan. Until, that is,
> the plan has cleared all gates and is being filed for real - then maybe
> double-checking all hashes is worthwhile. … In short: can we use our
> collection of planned cases to speed-up future planning runs?

reelbarrow is a nightly CronJob (going-live, retired 2026-12-17). Each run
plans every manifest, and each plan measures the share again. A pass over
123 manifests took 35 minutes on 2026-12-14 (E61), and most of it went on
video MD5s and subtitle counts, which read every byte of each transcode.
So going-live runs it daily (Will, 2026-12-14: *"the later spec can
increase the cadence to hourly"*). This spec, once a run reads no media,
moves the CronJob to hourly, which the deployment's `CronJobNotSucceeding`
then gives a 3-hour budget by itself.

## Measurements as needs

This spec was first written as a cache of the analysis, reused folder by
folder from the newest case of the same manifest. On 2026-12-15, with
needs built (planner-needs), Will asked:

> To what extent could the manifest and analysis also be considered needs?

The answer, which he accepted (*"Yes, that sounds good."*), splits the
analysis in two, and leaves the manifest as it is.

**The manifest stays evidence.** It is the question being planned, not
an answer the planner finds missing part way, and every plan reads it
first; as a need it would cost a pass and save nothing.
[library-source](library-source.md), whose units have no manifest, decides
what a unit's input is there.

**The listing stays evidence.** Every folder and file the job's paths
hold, with its size and modification time, found by a walk that reads no
media; and intake's search of `raw/`. Join starts from it, the case's
analysis records it, and the executor checks it again before filing. It
is cheap.

**The measurements become needs**, each keyed by the file it measures:

| need | answers | read by |
|---|---|---|
| `Probe(path, size, mtime)` | ffprobe's lengths (container and video stream) and chapter starts, or why they couldn't be read | join, pairing; classify, runtime |
| `VideoMd5(path, size, mtime)` | the video stream's MD5 | classify, duplicates |
| `SubtitleCounts(path, size, mtime)` | each subtitle track's codec, language, flags, and event count | name and lay out, the subtitle flags |
| `DiscStructure(folder, listing)` | a raw folder's content hash, and a Blu-ray's playlists | join, disc identity and pairing |

The names are proposals. `listing` is the folder's every path, size, and
time, hashed, so a folder whose contents changed is a new need. Each
measurement keeps the form the analysis has today (`Video`,
`Unmeasured`, `BlurayDisc`, `DvdDisc`, and `UnreadDisc`).

Why it pays, from the 2026-12-14 corpus:

- 44 manifests reached classify, with 127 videos measured;
- 52 stopped before it, mostly on identity, the raw copy, or pairing, and
  their 256 videos had their MD5s and subtitle counts read regardless;
- 26 were leftovers and read no measurement.

So two-thirds of the byte-reading went on plans that never read it. The
time that saves isn't measured.

These are the design's `Measure` need, which hard-movie-cases needs for
fingerprints: a fingerprint is one more kind, built there.

## Answered from earlier cases

**A measurement's key is its file's path, size, and modification time.**
The cache answerer looks the need up among the case folder's earlier
cases of the same unit, `<case dir>/<source>-<id>/`, and answers from the
newest that holds it. A file is reused only from a case of the same
manifest, never from another manifest's case of the same path, so a
cached measurement can't leave its job. A need no case holds goes to the
live answerer, which measures it.

**A case records the measurement needs it was answered** among its
`answers`, as it records TMDB's, so the next run finds them, and replay
answers them as recorded with no more machinery. Cases are read at one
schema only (planner-needs), so a case from before this spec is no cache:
the first run on this code measures what its plans read, once.

**Not when the measuring has changed.** A measurement written by code
that measured differently is not one to reuse. That covers a field added
to a measurement, and a fix to how a length is read. So each recorded
measurement's answer carries a `measure_version`, an integer from
`reelbarrow.analyse`, raised by any change to what `analyse.measure`
records or how. It is in the answer, not the need: the need is what is
asked, the file, and the version is how it was answered. So the cache
answerer passes over an answer of another version, and the file is
measured afresh (Will, 2026-12-14, choosing it over the reelbarrow
version that wrote the case, which would re-measure everything at every
release), while replay still reads it as recorded.

Raising it by hand is the risk: a change to measuring that forgets to
raise it reuses stale measurements silently. Guard it with a test that
hashes `analyse/measure.py`, `analyse/__init__.py`, and `analysis/`
against a value recorded beside `MEASURE_VERSION`. Any change to them
fails the test until the version is raised or the change is declared not
to affect measurements, by updating the recorded hash alone. Either way it
is a deliberate act in the diff.

**Not before filing: the check every answer already has.** Will's
double-check needs no second plan. The executor already asks every
recorded need again before filing (option G, planner-needs), and stops
as `basis_changed` where an answer differs. Measurement needs are
recorded needs, so the same check measures them again, routed to the
live measurer and never to the cache of earlier cases. A measurement
that changed without its file's size or time changing stops the filing,
is reported, and the next run plans it again. That is a fault to look
into. Only what the plan read is measured again, not the job whole.

**A run measures a file once, and never files on a measurement from an
earlier run.** Will, 2026-12-16, of a run that measured, planned
automatic, and checks before filing:

> we might not want to re-measure a second time.

The double-check guards against a measurement carried over from a case
days old, of a file rewritten in place since. One this process made
minutes ago isn't that risk. So the live measurer is wrapped in the run
cache (`run_cache`), as TMDB's and TheDiscDB's clients are, keyed by the
need, its path, size, and time. The wiring gives the rule by itself:

- **Planning** answers a measurement need from earlier cases first, then
  from the live measurer, which keeps what it measures for the run.
- **The check before filing** answers it from the live measurer alone. A
  file measured while planning is in the run's cache and isn't read
  again. One answered from an earlier case isn't in it, so it is measured
  afresh.

`run_cache.cached_per_run` keys by a request string today, and wraps a
client's `get`. This spec widens its key to any hashable value, so a
need keys it, and wraps the live measurer, the one function that reads
media. Its warning holds for measurements as for replies: it is correct
only while a run is a process.

The live measurer stats the file first and refuses a need whose size or
time no longer match, rather than measuring the file's new content under
the old key. The check compares the analysis's listing before it asks a
need, so a file changed during the run stops the filing as
`basis_changed` before that; the refusal is the guard if it is ever
asked otherwise.

**Dry run checks the same way** (Will, 2026-12-16: *"I'm fine with
re-measuring for dry-runs if that keeps the dry-run code more similar to
the full run code"*). It re-measures what came from earlier runs, as a
live run would, so a dry-run night shows the filing's cost.

Size and time can't see a file rewritten in place to the same size within
the share's time resolution. Nothing on the share is known to do that, and
the fresh measurement before filing is the guard if something does.

## The corpus: a capture mode

A corpus is how a new rule is tested against every case (`docs/replay.md`),
and that works because a case holds every measurement, even one its plan
never read. Once measurements are needs, a plan that stopped at identify
records no MD5s, and a later rule that lets it reach classify replays as
`unanswerable` exactly where the rule reaches. E61 has met this already,
for library paths: two cases failed that way when `RUNTIME_TOLERANCE` was
widened, because a plan stopped at classify records no film folder's
state.

So the scheduled runs measure lazily, and a capture measures everything:
`reelbarrow plan --measure-all` (name to agree) answers every measurement
need of every file the listing holds, whether a stage asked or not, and
records them. `docs/replay.md`'s *Capturing* uses it. A replay of a
lazily-written case that reaches a measurement it doesn't hold fails as
`unanswerable`, as it does today for anything unrecorded.

## The report

To agree with Will before building. Proposed: one line on standard error
for each manifest that measured anything, and a total at the end.

```
arm 112-179656209914: measured 3 of 7 videos, the disc again: BDMV/ changed
measured 3 of 412 videos and 1 of 57 discs; reused the rest from 121 cases
```

With `--json`, each manifest's entry gains `"measured": {"videos": [..paths],
"discs": [..paths]}`.

## The cases

- **Nothing changed**: a run straight after another measures no video and
  no disc.
- **A new manifest**: measured as far as its plan reads, and no further.
- **A manifest rewritten by the exporter, its files unchanged**: nothing
  is measured. Its plan reads the new manifest.
- **A completed folder with a transcode replaced**: only that transcode is
  measured, as job 78's re-encode on 2026-12-11 would have been.
- **A raw folder gaining a file**: its disc is read again, and each video
  in it measured as its plan reads.
- **No case folder** (`REELBARROW_CASE_DIR` unset): every measurement a
  plan reads is measured, and nothing more.
- **An automatic plan, from earlier cases' measurements**: each
  measurement it read measured afresh by the check before filing, in dry
  run too.
- **An automatic plan, measured this run**: the check before filing
  measures nothing again.
- **A measurement that differs at the check**: the filing stops as
  `basis_changed`, and says which.
- **A capture**: every file measured, every measurement recorded.

## Done when

- Two runs of the CronJob, with no disc ripped between them: the second
  measured no video and no disc, by its own report, and took a few minutes,
  not 35. That is measured from the Job's start and end times, not from
  reelbarrow's report.
- The CronJob runs hourly.
- The cases the second run wrote, if any, replay `same` against the first
  run's.
- A corpus taken with the capture mode replays `same`, and a rule widened
  in a scratch checkout, as E61 widened `RUNTIME_TOLERANCE`, fails no case
  for a missing measurement.
- A manifest whose transcode was replaced in a test share is measured for
  that file alone, and its plan matches a plan measured whole.
- An automatic plan from earlier cases' measurements was measured afresh
  before filing, and one measured in the same run wasn't measured twice,
  which the report shows and tests hold.
