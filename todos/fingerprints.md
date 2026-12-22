# fingerprints: classify's 40-minute stand-in replaced by audio overlap

## Opening prompt

> Replace classify's 40-minute stand-in with an audio comparison: a title
> as long as a film beside the feature is compared with the feature by
> Chromaprint fingerprints, and is an extra only where it shares under 5%
> of its audio with it and TheDiscDB labels it as something other than a
> film or an episode. Read `todos/fingerprints.md`, then *Title identity*
> 2 and *Confidence* in `docs/design.md`, and `docs/architecture.md`'s
> measurements. Dry run stays on, and the share is read-only in this
> session.

## Why

Will, 2026-12-20, choosing it as its own step before
library-reconciliation: *"That sounds great - I'd like to follow both of
your suggestions"*, the suggestions being to finish dvd-images without
fingerprints and then write this spec.

Classify sent a plan to review where a title beside the feature runs 40
minutes or more, since it could be another cut or another film, and only
fingerprints tell (*Classify by elimination*, in the design). Three plans
waited on it alone in the 2026-12-20 corpus: Field of Dreams job 120 (a
DVD image), Everything Everywhere All at Once job 125 (a Blu-ray backup),
and Robin Hood job 88 (a DVD image), each with every other check passing
but Robin Hood's raw copy.

## What was measured (2026-12-20)

Every title of 40 minutes or more beside another as long, in the
2026-12-20 corpus: 28 files, fingerprinted by the branch's
`analysis.fingerprint` in a one-off pod from the CronJob's template, the
share read-only, and copied out checksummed in the pod and after
(`captures/fingerprints/`). Every fingerprint's frame count matched its
container's length. Coverage is the share of the shorter's audio found in
the longer (`analysis.alignment`):

| title beside the feature | coverage | what it is |
|---|---|---|
| Robin Hood 35, 140.5 against 155.9 min | 94.9% | another cut: offset rising 0 → +15.5 min, 4 scenes reordered |
| Robin Hood 88, the same pair | 95.3% | the same |
| Mad Max 67 and 137, 93.1 against 93.1 min | 99.8% | one cut twice (the runtime check stops these first) |
| Field of Dreams 120 and 60, 88.8 against 105.6 min | 0.3% | one window. A documentary: frames at 2, 30, and 60 min are interviews, one of them James Earl Jones |
| Everything Everywhere 125, 40.8 against 139.3 min | 1.2% | two windows: the making-of quotes 30 s of the film. TheDiscDB labels it `Extra` |
| The Rescuers 27, `title_71` against the feature | 0.0% | another film, *The Rescuers Down Under* |
| Around the World 48 and 124 (8 titles), Cowboy Bebop 116 | 0.0% | |

**Field of Dreams' 88.8-minute title is not another cut.** The
deployment's disc-ripping evidence read it as one, by inference from its
cells and chapters; its audio and its frames overturn that. The earlier
version of this spec expected it filed as another cut.

**Low coverage doesn't tell an extra from another film.** Field of Dreams'
documentary scores 0.3% and *The Rescuers Down Under* 0.0%. So the
earlier spec's rule (an extra where its audio is found nowhere in the
feature) would file a second film as an extra once job 27 is identified,
situation 6. Will, 2026-12-21, agreeing it needs a second signal: *"Because
we have no second signal, right? And couldn't distinguish between Field of
Dream's case and The Rescuer's case?"*

Fingerprinting runs at 0.3 s a minute of audio in the pod: the 28 files'
39.7 hours took 11.7 minutes. Aligning two two-hour fingerprints takes
0.03 s.

## The rule, as decided

Will, 2026-12-21: *"Coverage under 5%: seems like a good rule"*, and
*"Maybe rules 2 & 3 should collapse into 'above 5%' and leave the rest of
the determinations about editions to a future spec."*

- **Under 5%:** not the film. It is an extra only where TheDiscDB labels
  it, and not `MainMovie` or `Episode`. Otherwise review: it could be
  another film.
- **5% or more:** review, as perhaps another cut. Naming its edition is
  [editions](editions.md)'s, or a later spec's.

The highest coverage of a title that isn't the film is 1.2%, and the
lowest of another cut 94.9%. A making-of quoting more of its film than 5%
is a review, never a misfile.

## What a case records

Will, 2026-12-21, on recording each fingerprint: *"Including the whole
fingerprint just about blows the case file's usability."* So a case
records the comparison, not the fingerprints: one need per pair,
`AudioOverlap`, keyed by both files' paths, sizes, and times.

The pair is two videos, not a title and a feature. Will, on the first
shape's `feature_` fields: *"Might this `AudioOverlap` technology be used
beyond just comparing against features?"* It will be: a whole and its
parts (hard-movie-cases), a library's copy against a new one
(library-reconciliation), and a transcode against its raw MKV. The
comparison has no direction, so the two are kept in path order, and any
rule comparing the same files asks the one need. Renamed before release,
since a case's fields, once written, change only by a migration.

```json
{"need": {"kind": "audio_overlap",
          "videos": [{"path": "…/extras/title_3.mkv", "size": 920195316, "mtime": "…"},
                     {"path": "…/title_1.mkv", "size": 1133301441, "mtime": "…"}]},
 "given": {"measure_version": 2, "measured": {"windows": 355, "matched": 1, "coverage": 0.0028}}}
```

**Asked by classify, not up front.** On the measuring cost, Will: *"We
would do it this way because of the earlier choice that every measurement
is run, at the start, in case any later check/stage ends up needing it? I
begin to dream that we made the measurement collection slightly more
lazy."* A pair exists only once classify has found the feature, so this
need is the first measurement a stage asks as it plans
(`needs.ASKED_BY_STAGES`), and only of a title of 40 minutes or more. A
run fingerprints those alone: 28 files on today's share, about 12 minutes
once, and nothing after while they are unchanged. A feature compared with
several titles is fingerprinted once a run. An old case replayed under a
rule that asks a pair it never recorded is `unanswerable`, as for a
library path. Making every measurement lazy is a spec of its own, not
written.

## The checks

```
    ok   extra   40.8 min: its video unlike any other title's, and as long as a film, and 1.2% of its audio is in the feature's, so it isn't another cut, and TheDiscDB labels it Extra
    FAIL extra   88.8 min: as long as a film, and 0.3% of its audio is in the feature's, so it isn't another cut, but it could be another film, and has no label
    FAIL extra   140.5 min: as long as a film, and 95.3% of its audio is in the feature's: perhaps another cut, whose edition needs a name
```

## The cases

- Field of Dreams job 120 plans review, on the check above alone.
- Everything Everywhere job 125 plans automatic, its 40.8-minute making-of
  filed as `Featurettes/Almost Everything You Ever Wanted To Know About
  Everything Everywhere All At Once.mkv`.
- Robin Hood job 88 plans review, its 140.5-minute cut never an extra.
- Jobs 35 and 60, held by hard-movie-cases as regression cases: review,
  never an extra.

## Done when

- Field of Dreams 120, Everything Everywhere 125, and Robin Hood 88 plan
  as above from their fixtures, each captured from the pod by the
  branch's code and checked against a fresh listing.
- No case in the corpus gains an extra 40 minutes or longer that its
  audio and its label don't clear.
- The corpus replays with no case `failed` but those measured again and
  settled.
