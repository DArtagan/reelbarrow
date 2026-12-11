# replay: plan the corpus again on today's code

## Opening prompt

> Add `reelbarrow replay`, which plans every recorded case again on the
> current code and reports what changed, and capture the dry run's corpus
> before automatic-filing starts emptying `import/`. Read `todos/replay.md`,
> then *Testing* and *The service* (the filing's record, and *Plans, their
> basis, and the inbox*) in `docs/design.md`. Agree the report's format with
> Will before building it.

## Why

Will, 2026-12-11: *"having this giant corpus of test cases to do dry-run
tests against gives us so much data to refine with. It's useful for
developing new features, improving old cases, and for regression testing."*
In dry run, every manifest can be planned again against the share, because
the share still holds what each job left. Filing ends that. A filed job's
files move and are edited, and its manifest's paths go stale. Leftovers are
deleted. From the first live filing, the share no longer holds the corpus,
so the corpus has to be recorded.

Three things keep it:

1. **A held snapshot of the share as it was before filing** (taken
   2026-12-11, and described under *Testing*, layer 3, in the design). It keeps the media
   for a rule that needs a measurement nobody has taken yet. It is the
   expensive route: the snapshot has to be cloned and mounted, and the
   analysis run again.
2. **Recorded cases**: each job's manifest, analysis, and providers'
   replies, plus the library as the plan saw it. This is everything
   `plan()` reads, so planning a case again needs no share and no network.
   The filing record already holds most of it, and the inbox will hold it
   for every plan.
3. **`reelbarrow replay`**, which plans every recorded case on today's code
   and reports the differences.

### Why the filing record doesn't replace the inbox

Will asked (2026-12-11) whether a fuller filing record would make the
inbox's copy unnecessary. It wouldn't, because a record is written only
when something is filed into the library:

- **Review and hold plans write none.** Those are most of the corpus and
  the cases with the most to teach (*The Hallelujah Trail*, the Rescuers,
  Robin Hood, and Tweety).
- **A plan that only deletes empty folders writes none** (`record` is null).
- **A record lives in the film's folder,** so the cases are spread across
  the library. Collecting them means walking it, and a record that a later
  filing supersedes goes with its folder.

So the two hold one shape. A *case* is the planner's inputs. The filing
record embeds it for a filed job. The inbox keeps it for every plan,
filed or not. Replay reads either. The record stays the library's own
history and the one thing undoing a misfile needs. The inbox becomes the
corpus.

## What a case holds

The planner's inputs, exactly:

- the manifest;
- the analysis;
- TMDB's, fanart.tv's, and TheDiscDB's replies, trimmed;
- **the library as the plan saw it**.

The record holds the first three already. For the library, `plan()` asks
two things. `stat` of the paths it targets is already kept in the plan's
basis. `movie_folders()` is not kept anywhere. Today's test of the record
replays against an empty library. That is right for a first filing, but
not once case 9 (filing into an existing folder) or the any-order rules
read what is filed. The record gains:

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

## Replay

```bash
reelbarrow replay [path ...]
```

Each path is one of these:

- a filing record;
- a case folder in `tests/fixtures/`'s layout;
- a folder holding either, searched recursively, which covers a library
  root and the pinned snapshot's;
- once plan-inbox lands, the inbox (the default when no path is given).

Each case is planned again from its recorded inputs. The providers answer
from the recorded replies, and the library from the recorded folders and
the basis's path states. Nothing
on the share is read or written, and no provider is asked. A question the
recording can't answer fails that case as `unanswerable`, naming what was
asked. That is how a new rule wanting new input shows up, and it is
reported, never guessed.

The comparison is with the plan recorded beside the inputs: the record's
plan, the inbox's last plan, or a fixture's `plan.json`. Differences are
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
filing record out as a case folder (`manifest.json`, `analysis.json`,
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
every manifest as a case folder:

- run the branch's code in the pod as a zipapp, read-only, as E58 did;
- for each manifest, write its analysis, replies, library folders, and
  plan;
- checksum the result in the pod and again after the copy;
- store it in `captures/corpus-<date>/`, which stays out of the
  repository because it names the whole library and every job.

`reelbarrow replay captures/corpus-<date>/` on the code that captured it
reports every case `same`. That is the baseline. If plan-inbox stores
cases by then, the inbox is the capture, and this step only copies it out.

## The deployment half

The deployment repository's backups documentation names the held snapshot
and why it is held, so a cleanup there doesn't release it.

## Done when

- The record carries `library`, and a test plans a record written by the
  executor against that library to the plan carried out, with the library
  holding a folder its check matches.
- `reelbarrow replay` over the pinned snapshot's `video/movies/` finds
  Monte Carlo's record and reports what the draft above shows, or the
  report Will agrees instead.
- The pre-filing corpus is in `captures/`, with one case per manifest the
  exporter wrote, counted against the manifest directory. Replay on the
  capturing code reports all of them `same`.
- A rule changed on purpose in a scratch branch shows up in the corpus's
  replay as the cases it should change, and only those.
- `tests/test_write_guard.py` passes with replay in it. Replay opens
  nothing under the video root for writing.
