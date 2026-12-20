# plan-cache: measurements are needs, answered from earlier cases

## Opening prompt

> Make the analysis's measurements needs: the planner asks every
> measurement of the analysis (a file's probe, video MD5, and
> subtitle counts, and a disc's structure) before it plans, and the
> gatherer answers each from an earlier case where the file is unchanged,
> measuring only what is new. So a run over every manifest reads almost
> no media, and every case still holds every measurement. A plan that
> would be filed is measured afresh first. Read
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
increase the cadence to hourly"*).

This spec was first to move the CronJob to hourly once a run read no
media. Will took that out of it on 2026-12-18: *"I'd like to back-off on
the hourly schedule. Let's remove that scope from the spec and just leave
the job as daily."* The CronJob stays daily, and nothing changes in the
deployment.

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

| need | answers | asked of | read by |
|---|---|---|---|
| `VideoProbe(path, size, mtime)` | ffprobe's lengths (container and video stream) and chapter starts, or why they couldn't be read | every video | join, pairing; classify, runtime |
| `VideoMd5(path, size, mtime)` | the video stream's MD5 | the completed folder's videos | classify, duplicates |
| `SubtitleTracks(path, size, mtime)` | each subtitle track's codec, language, flags, and event count | the completed folder's videos | name and lay out, the subtitle flags |
| `DiscStructure(path, contents)` | a raw folder's content hash, and a Blu-ray's playlists | every raw folder | join, disc identity and pairing |

`contents` is the folder's every path, size, and time, hashed, so a
folder whose contents changed is a new need. Each measurement keeps the
form the analysis had (`Unmeasured`, `BlurayDisc`, `DvdDisc`, and
`UnreadDisc`), and the planner's first stage joins them back into the
form the stages read, so no stage changed.

**Names.** A case records the analysis's types under the names they
always had (`File`, `Folder`, `RawFolder`), and the measured forms, held
in memory alone, take a `Measured` prefix (`MeasuredFile`,
`MeasuredFolder`, `MeasuredRawFolder`), so the case schema reads as
before. The subtitle need was first named `SubtitleCounts`; Will asked,
on the pull request on 2026-12-19, *"It's named 'SubtitleCounts' but
it's much more than 'counts'?"*, and it is `SubtitleTracks`, its answer
`Tracks`: each track's codec, language, flags, and events, as before.

**Every run measures everything, from earlier cases.** This spec was
first written to measure lazily, asking a measurement only where a stage
read it, with a capture mode (`--measure-all`) measuring everything for a
corpus. Asked whether the capture mode was still worth adding, this was
proposed instead, and Will agreed on 2026-12-18 (*"Agreed, this is a
better way."*): the planner asks every measurement of the listing before
it plans, and the gatherer answers each from earlier cases where its file
is unchanged. Once measurements are cached, laziness saves only the first
measuring of a file whose plan stops early, and those plans are mostly
waiting for a rule that will read them anyway. It cost a flag, and a
corpus whose cases fail replay as `unanswerable` where a new rule reaches.

"Everything" is mechanical (Will: *"It would be even better if there was
a more mechanical way to determine what constituted 'everything' for a
given input set"*): each kind of measurement says which entries of a
listing it is asked of (the *asked of* column), one function gives the
set, and a test holds that every measurement a stage reads is in it. A
rule that read a measurement no kind asks fails the test.

The set is what `reelbarrow analyse` measured before (Will, 2026-12-18:
*"that set seems reasonable"*): a raw MKV's MD5 and subtitles aren't
taken, since no rule reads them and they would multiply the first run's
time. Every video's probe takes its video stream's length, a raw MKV's
too, since one need has one answer whoever asks; the view leaves a raw
MKV's out, as pairing reads its length and chapters alone.

The 2026-12-14 corpus showed what laziness would have saved on a run
that measured from scratch: 52 manifests stopped before classify, and
their 256 videos had their MD5s and subtitle counts read regardless.
With earlier cases answering, each is read once, when it first appears.

These are the design's `Measure` need, which hard-movie-cases needs for
fingerprints: a fingerprint is one more kind, built there.

## Answered from earlier cases

**A measurement's key is its file's path, size, and modification time.**
The cache answerer looks the need up among the case folder's earlier
cases of the same unit, `<case folder>/<source>-<id>/`, and answers from the
newest that holds it. A file is reused only from a case of the same
manifest, never from another manifest's case of the same path, so a
cached measurement can't leave its job. A need no case holds goes to the
live answerer, which measures it.

**A case records the measurement needs it was answered** among its
`answers`, as it records TMDB's, so the next run finds them, and replay
answers them as recorded with no more machinery.

**A case from before this spec is read through an upgrade** (Will,
2026-12-18, agreeing). Nothing-left reads a filed unit's case, so the
case folder's schema-2 cases must still load. Case schema 3 reads a
schema-2 case by moving its analysis's measurements into its answers at
`measure_version` 0, which no run reuses, and keeps the name its file
has, the hash of its evidence as written. So the corpora and the case
folder replay as they did, and the first run on this code measures each
file once.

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

**A failed measurement is measured again on the next run** (Will,
2026-12-18: *"yes, absolutely"*), as a service that didn't answer is
asked again: an `Unmeasured` file or an `UnreadDisc` is never reused, so
one hiccup on the share doesn't hold a unit in review until its file
changes.

## The report

Agreed with Will on 2026-12-18. A run's log was 2,700 lines of plans that
never said where its 36 minutes went. The report says what each plan
measured and why, which is what the done-when conditions read and what a
slow run needs explained, and whether the check before filing measured
again. It is on standard output beside the plan it is about: standard
error is for a unit left unplanned, which fails the run.

```
Filing is live.

arm 112-179656209914: review
  ok   state               the job succeeded
  …
    FAIL pairing           no title's transcode in the manifest
  measured  3 of 7 videos: 2 new, 1 changed since its last case
  left for review

arm 129-179712004418: filed
  done     basis
           the manifest, 41 paths, and 33 answers as planned; measured again: 4 videos from earlier cases
  done     edit          import/…/Some Film (2001).mkv
  …

Nothing left: 24 filed (arm 114, …), 15 gone (arm 10, …).
Measured 3 of 412 videos and 0 of 57 discs, and 4 again before filing; the rest from earlier cases.
```

- **The `measured` line** appears only under a plan that read media, each
  with why no earlier case answered: *new*, *changed since its last
  case*, *measured by older code*, or *failed last time*.
- **The check before filing** says on its `basis` step what it measured
  again.
- **The last line** is the run's total. A run that read nothing prints
  neither line (Will, on the PR, 2026-12-18: *"Is this useful or is it
  overly chatty?"*), so most nights end with their plans.
- **With `--json`**, each entry gains `"measured": {path: "new" |
  "changed" | "version" | "failed"}`, and `file`'s `"measured_again":
  [paths]`.

## The cases

- **Nothing changed**: a run straight after another measures no video and
  no disc.
- **A new manifest**: every measurement of its listing made.
- **A manifest rewritten by the exporter, its files unchanged**: nothing
  is measured. Its plan reads the new manifest.
- **A completed folder with a transcode replaced**: only that transcode is
  measured, as job 78's re-encode on 2026-12-11 would have been.
- **A raw folder gaining a file**: its disc is read again, and a video it
  gained probed.
- **No case folder** (`REELBARROW_CASE_DIR` unset): every measurement is
  made every run.
- **A measurement that failed**: made again on the next run.
- **A case from before this spec**: read through its upgrade, replayed as
  planned, and none of its measurements reused.
- **An automatic plan, from earlier cases' measurements**: each
  measurement it read measured afresh by the check before filing, in dry
  run too.
- **An automatic plan, measured this run**: the check before filing
  measures nothing again.
- **A measurement that differs at the check**: the filing stops as
  `basis_changed`, and says which.

## Done when

- Two runs of the CronJob, with no disc ripped between them: the second
  measured no video and no disc, by its own report, and took a few minutes,
  not 35. That is measured from the Job's start and end times, not from
  reelbarrow's report.
- The cases the second run wrote, if any, replay `same` against the first
  run's.
- The case folder's corpus replays as it did, and a rule widened in a
  scratch checkout, as E61 widened `RUNTIME_TOLERANCE`, fails no case for
  a missing measurement.
- A manifest whose transcode was replaced in a test share is measured for
  that file alone, and its plan matches a plan measured whole.
- An automatic plan from earlier cases' measurements was measured afresh
  before filing, and one measured in the same run wasn't measured twice,
  which the report shows and tests hold.
