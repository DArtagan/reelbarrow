# case-photo: evidence captured while the disc is in hand

## Opening prompt

> Add the insert-time case photo to reelbarrow: a Pushover link when ARM finds a
> disc, a one-button camera page, and a vision model that turns the photo into
> evidence the gate can use. Read `todos/case-photo.md`, then *The case photo*
> and *Confidence* in `docs/design.md`.

## Why

It captures evidence for situations 2–6 (disc numbers, bonus discs, edition names,
episode lists) at the one moment it is cheap. That answers Will's concern about
*"not losing opportunity to access information (e.g. while the original disc is
in hand)"*. A photo is welcome *"as long as the process is as straight-forward as
possible"* (2026-10-03). It is optional: a job with no photo proceeds on the
other evidence.

## Scope

- Triggered by the job's first manifest, which the
  [exporter](../docs/exporter.md) writes within one interval of "Found disc",
  before the rip starts: job 104's appeared 18 seconds after ARM created its
  row (2026-11-09).
- A page that is a camera button and nothing else. The photo is stored with the
  job.
- Vision extraction through the same model interface as
  [episode-matching](episode-matching.md): the film's name, year, disc number, edition
  names, and episode lists per disc.
- Feed the extraction into the gate as one signal among others. It is never
  enough to file on alone.

## Done when

- The Inspect evaluation over a dozen cases of films already filed passes.
  Will's brother photographs them, and their answers are known.
- One real disc goes from insert to photo to a plan that cites the photo's
  evidence.
