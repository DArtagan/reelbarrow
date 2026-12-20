# kept-cells: the manifest records which of a DVD title's cells MakeMKV kept

Optional, and not scheduled: nothing needs it yet. *When it is needed*,
below, says what would.

## Opening prompt

> Have the deployment's ARM patch record, for each DVD title MakeMKV
> extracted, which of the title's cells it kept, and carry that through the
> exporter into the manifest; then have join read it where it is recorded
> rather than infer it. Read `todos/kept-cells.md`, then *The raw copy's
> record* and *What a raw folder holds* in `docs/design.md`, and how join
> pairs a DVD image's titles (`stages/join.py`). The deployment half is in
> the deployment repository; this spec says what has to change there, not
> how. Agree the example below with Will before building it.

## Why

A DVD image's titles are paired with their transcodes through the MKVs
MakeMKV extracted into `titles/`: each MKV must be an unbroken stretch of the
cells of the `disc_title` the manifest names (*Confidence*, a transcode is
raw title X). MakeMKV doesn't always keep a title's every cell. It trims the
low-rate cells a copy protection pads a title with from its start and end,
and logs that (message 3037, *"Cells 1-30 were removed from title start"*,
and 3038, *"…from title end"*). It also counts as kept the tiny cells of a
few sectors that hold no frame, which the MKV then has nothing of. Measured
on the share's 27 image jobs (2026-12-20, `captures/dvd-images/`):

- join finds the stretch itself, from the image's cells and the MKV's
  length and chapters, for all 149 recorded transcodes;
- the stretch, with the frameless cells beside it, gives MakeMKV's own
  cell count and duration on 74 of the 79 titles whose ARM log is kept.
  The other 5 are Duel's (job 139), whose trimmed 5-sector cells are 1 s
  each, inside the TheDiscDB label's tolerance.

So inference is enough today. MakeMKV already prints the answer: its `info`
listing gives each title's kept cells as attribute 26 of `TINFO`, for
example `31-40,41-50` for *Around the World*'s disc 2 feature (job 124), and
`1,2-18,19` for *The Shack*'s (job 127). The patch reads that listing
already (`_arm_dvd_info`) and drops the attribute.

## When it is needed

Build it when one of these happens, and not before:

- **A transcode join can't place.** An MKV that is no unbroken stretch of
  its title's cells: MakeMKV cutting cells from a title's middle, which no
  disc has shown, or a stretch two places in the title fit equally. Such a
  plan goes to review on its pairing check, which names the title.
- **A TheDiscDB label that misses by its cells.** A disc TheDiscDB knows
  whose label length disagrees with the length counted over the stretch,
  where MakeMKV's own count would have agreed. Its plan names the extra by
  the fallback, which is safe but wrong.
- **A DVD image with no `titles/`**, a job that ended between the backup and
  the extraction, or a site that keeps only the image, where there is no MKV
  to infer from and the record is the only account of what MakeMKV would
  keep. library-source's backlog images are the likeliest first.
- **MakeMKV's behaviour changes.** A MakeMKV release (1.18.4 throughout,
  2026-12) whose trimming the inference stops reproducing, which replay over
  the corpus shows as pairing checks newly failing.

## What to build

1. **The deployment's patch** records each extracted title's kept cells, as
   MakeMKV's `TINFO` 26 gives them, in the raw copy's record. It is read
   from the `info` pass already made; nothing more is read from the disc.
2. **The exporter and the manifest** carry it through, as each DVD title's
   `cells`, 1-based like MakeMKV's and lsdvd's numbering. A title not
   extracted has none. Absent means not recorded, as in every other field,
   so every earlier manifest stays valid.
3. **Join** reads the recorded cells where they are, checks that the MKV is
   that stretch, and counts the title's TheDiscDB length over it. Where they
   aren't recorded, it infers the stretch as it does today.
4. **`disc.json`** doesn't take it: a title is opened by its `disc_title`,
   and another rip of the same disc may keep other cells.

## The example, to agree before building

A title in the manifest:

```json
{"disc_title": 1,
 "cells": [[31, 50]],
 "extracted": {"path": "…/titles/AROUND THE WORLD IN 80 DAYS DISC 2-B1_t00.mkv"},
 "transcode": {"path": "…/title_1.mkv"},
 "reason": null}
```

Whether the cells keep MakeMKV's grouping (`31-40,41-50` as two ranges,
which follow its segment map) or are merged into one stretch is for Will.

## Done when

- A new image rip's manifest records each extracted title's cells, matching
  MakeMKV's `TINFO` 26 in the job's ARM log.
- A fixture where the recorded cells are read, and one of a manifest without
  them, both plan as before.
- The corpus replays with no case `failed`.
