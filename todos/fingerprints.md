# fingerprints: audio fingerprints measured, and classify's 40-minute stand-in replaced

## Opening prompt

> Make an audio fingerprint a measurement need, as the probe and the MD5
> are, and replace classify's 40-minute stand-in with fingerprint coverage:
> a title as long as a film beside the feature is an extra only where its
> audio is found nowhere in the feature and the feature's nowhere in it.
> Read `todos/fingerprints.md`, then *Title identity* 2 and *Confidence*
> in `docs/design.md`, `docs/architecture.md`'s measurements, and
> `analysis.fingerprint` and `analysis.alignment`, which are built and
> called by nothing. Agree the example below with Will before building it.
> Dry run stays on, and the share is read-only in this session.

## Why

Will, 2026-12-20, choosing it as its own step before
library-reconciliation: *"That sounds great - I'd like to follow both of
your suggestions"*, the suggestions being to finish dvd-images without
fingerprints and then write this spec.

Classify sends a plan to review where a title beside the feature runs 40
minutes or more, since it could be another cut or another film, and only
fingerprints tell (*Classify by elimination*, in the design). Two plans
wait on it alone:

- **Field of Dreams, job 120** (a DVD image): its 88.8-minute title, 4:3
  with 31 chapters, beside the 105.6-minute feature. Every other check of
  the plan passes (2026-12-20, E65).
- **Robin Hood, job 88** (a DVD image): its 155.9-minute director's cut
  beside the 140.5-minute theatrical. *Title identity* 2 measured the two
  cuts at 94.9% coverage with a rising offset, so it is another cut, and
  filing it waits on [editions](editions.md) too.

The later specs need it as well: library-reconciliation's *which
transcode is the film* (same cut by coverage ≥ 90%), hard-movie-cases'
wholes and parts where only MKVs survive (Tweety, Robin Hood job 36), and
a disc without a manifest naming its titles (library-source), where two
whole titles of one length are told apart only by what they play (dvd-images
found Robin Hood job 87's titles 13 and 18 so, 2026-12-20).

## What exists

- `analysis.fingerprint`: `fpcalc -raw -length 0` over a file's first audio
  track at 11,025 Hz, refused where its frame count doesn't match the
  container's length (E30's short reads).
- `analysis.alignment`: the shorter cut into 15-second windows, each voting
  for its offset in the longer; coverage is the share matched.
- *Title identity* 2's table: the two Robin Hood cuts 94.9%, the Rescuers'
  two films 0.0%, and unrelated controls at most 0.3% (one window of
  silence).
- The measurements as needs (plan-cache, retired 2026-12-21; *The planner,
  as built* in `docs/architecture.md`): a fingerprint is one more kind,
  keyed by its file's path, size, and time, answered from earlier cases
  where unchanged.
- ffmpeg 7.1 in the image reads a DVD image's title directly
  (`-f dvdvideo -title N`), so an image title can be fingerprinted without
  an MKV, which library-source would need. Not measured for fingerprints.

## What to build

1. **`AudioFingerprint(path, size, mtime)`**, a measurement need of every
   transcode. Decoding its audio reads the whole file, as the MD5 does.
   Whether the fingerprint itself is recorded in the case, or only what a
   rule reads of it, is for the example: a two-hour film's is about
   19,000 integers.
2. **Classify's 40-minute rule replaced**: a title as long as a film is an
   extra where coverage between it and the feature is under a threshold in
   both directions; another cut where coverage is 90% or more with a
   rising offset, which goes to review on its edition's name; and review
   between the two.
3. **Its thresholds set from the share**, measured on every film disc with
   a title of 40 minutes or more, as *Testing* says thresholds are set,
   not chosen.

## The cases

- Field of Dreams job 120 plans automatic, or review on a named
  fingerprint check, whichever the measurement shows. The deployment's
  disc-ripping evidence reads its 88.8-minute title as another cut.
- Robin Hood job 88 plans review on its edition, never as an extra.
- Jobs 35 and 60, which hard-movie-cases holds as regression cases for
  this rule: both must come out as an edition or for review, never as an
  extra.

## The example, to agree before building

To be drafted with the measurements: a plan's check for a long title, and
what of the fingerprint a case records.

## Done when

- Field of Dreams job 120 and Robin Hood job 88 plan as above from their
  fixtures, each captured from the pod and checked against a fresh listing.
- No case in the corpus gains an extra 40 minutes or longer that its
  fingerprints don't clear.
- The corpus replays with no case `failed` but those measured again and
  settled.
