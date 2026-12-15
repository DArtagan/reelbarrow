# plan-cache: a run reuses what earlier cases measured

## Opening prompt

> Make a run of `reelbarrow plan` or `file` reuse the measurements that
> earlier cases in `REELBARROW_CASE_DIR` hold for files that haven't
> changed, so that a run over every manifest reads no media unless
> something is new, and the CronJob can run hourly. A plan that would be filed is measured afresh
> first. Read `todos/plan-cache.md`, then *The service* (step 2, and *The
> case folder* under step 7) in `docs/design.md`, and `docs/replay.md`.
> Agree the report's example with Will before building it.

## Why

Will, 2026-12-14:

> it does require a lot of time/compute/disc-io/etc. to re-plan everything
> in the provided manifest directory. … If the input file's time/size
> hasn't changed, and there's already a record of a plan in the Cases
> directory, then there's no reason to re-do that plan. Until, that is,
> the plan has cleared all gates and is being filed for real - then maybe
> double-checking all hashes is worthwhile. … In short: can we use our
> collection of planned cases to speed-up future planning runs?

Once [going-live](going-live.md) has made reelbarrow a CronJob, each run
plans every manifest, and each plan measures the share again. A pass over
123 manifests took 35 minutes on 2026-12-14 (E61), and most of it went on
video MD5s and subtitle counts, which read every byte of each transcode.
So going-live runs it daily (Will, 2026-12-14: *"the later spec can
increase the cadence to hourly"*), and this spec, once a run reads no
media, moves the CronJob to hourly and its alert from two days to a few
hours. That is a change in the deployment repository.

## What is reused, and what isn't

**The measurements, not the plan.** Planning is cheap and measuring isn't.
If a plan were reused whole, it would miss the two things a later run is
for:

- **a source learning the disc**: TheDiscDB adding a disc, or TMDB
  correcting a film;
- **a release's new rules**, which change what the same evidence plans to.

So every run still asks TMDB and TheDiscDB, and plans again. What it
doesn't do again is measure a file that hasn't changed. Where the evidence
is unchanged too, the case's hash is unchanged, and the case folder already
writes nothing (*The case folder*: "unless that file is there with the same
evidence").

**What a case holds is enough.** A case's `analysis` records each file's
path, size, and modification time beside its measurement (`analyse.File`).
A raw folder's disc structure (its content hash, and a Blu-ray's
playlists) is measured from the files under it, which the analysis lists
with their sizes and times. So the cache needs no store of its own:

- **A file's measurement** (`video`) is reused where an earlier case of the
  same manifest recorded the same path, size, and modification time.
- **A raw folder's `disc`** is reused where every file and folder under it
  is listed as it was, the same paths with the same sizes and times, none
  added and none gone.
- **Everything else is measured as now**: the listing itself (a walk that
  reads no media), intake's search of `raw/` for a job's MKVs, and every
  file that is new or changed.

The earlier case is the newest of `<case dir>/<source>-<id>/`, by its
`planned`. A file is reused only from a case of the same manifest, never
from another manifest's case of the same path, so a cached measurement
can't leave its job.

**Not when the measuring has changed.** A measurement written by code
that measured differently is not one to reuse. That covers a field added
to the analysis, and a fix to how a length is read. So the analysis
records a `measure_version`, an integer from `reelbarrow.analyse`, raised
by any change to what `analyse.measure` records or how. A case of another
version is measured afresh whole (Will, 2026-12-14, choosing it over the
reelbarrow version that wrote the case, which would re-measure everything
at every release). A case written before the field has none, and counts as
another version.

Raising it by hand is the risk: a change to measuring that forgets to
raise it reuses stale measurements silently. Guard it with a test that
hashes `analyse/measure.py`, `analyse/__init__.py`, and `analysis/` against
a value recorded beside `MEASURE_VERSION`. Any change to them fails the
test until the version is raised or the change is declared not to affect
measurements, by updating the recorded hash alone. Either way it is a
deliberate act in the diff.

**Not before a live filing.** Will's double-check. Where filing is live
and a plan from cached measurements gates automatic, the gatherer measures
the manifest afresh with no cache and plans again. It files only if that
plan is automatic too. A plan that differs is reported and not filed,
since a measurement that changed without the file's size or time changing
is a fault to look into. The executor's own basis check stays as it is. Dry
run re-measures nothing, since it files nothing.

Size and time can't see a file rewritten in place to the same size within
the share's time resolution. Nothing on the share is known to do that, and
the fresh measurement before filing is the guard if something does.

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
- **A new manifest**: measured whole, as now.
- **A manifest rewritten by the exporter, its files unchanged**: nothing
  is measured. Its plan reads the new manifest.
- **A completed folder with a transcode replaced**: only that transcode is
  measured, as job 78's re-encode on 2026-12-11 would have been.
- **A raw folder gaining a file**: its disc is read again, and each video in
  it measured as now.
- **No case folder** (`REELBARROW_CASE_DIR` unset): every manifest is
  measured whole, as now.
- **Live, an automatic plan**: measured afresh and planned again before
  filing.

## Done when

- Two runs of the CronJob, with no disc ripped between them: the second
  measured no video and no disc, by its own report, and took a few minutes,
  not 35. That is measured from the Job's start and end times, not from
  reelbarrow's report.
- The CronJob runs hourly, and its alert fires after a few hours without
  a success.
- The cases the second run wrote, if any, replay `same` against the first
  run's.
- A manifest whose transcode was replaced in a test share is measured for
  that file alone, and its plan matches a plan measured whole.
- Live, an automatic plan was measured afresh before it was filed, which the
  report shows and a test holds.
