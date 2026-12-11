# mutation-testing: a standing check that the tests would catch a wrong rule

## Opening prompt

> Set up mutation testing as a standing check on reelbarrow's tests, and clear
> the backlog its first runs found, the planner's gate rules first. Read
> `todos/mutation-testing.md`; run `mutmut run` and `mutmut results` to see
> where things stand.

## Why

A misfile is a bug, fixed by a rule and a regression test (*Confidence*, in
the design). That only holds if the test would fail were the rule wrong.
Coverage can't tell: a line can run under a test that would pass whatever the
line did. Mutation testing measures it directly. mutmut changes the code one
small way at a time (`and` to `or`, `<=` to `<`, a value to `None`) and runs
the tests against each change, or *mutant*. A mutant the tests fail on is
*killed*; one they still pass on *survives*, and marks a rule no test holds.

This spec is two things: a **regime**, which makes that a standing check with a
way to act on what it finds, and a **backlog**, the survivors of the first
runs, to clear under it.

## What the first runs measured

mutmut 3.10.0, on `main` after #42, 2026-12-07, 20 workers. Configured in
`[tool.mutmut]` in `pyproject.toml`; nothing runs it yet but a person.

**Over `plan.py` and `manifest.py`**, the scope committed:

| module | mutants | killed | survived |
|---|---|---|---|
| `plan.py` | 1,118 | 865 | 253 |
| `manifest.py` | 42 | 35 | 7 |

Under a minute. The same survivors as on 0.8.0, before #42: its two new
mutants are both killed.

**Over all of `src/`**, run once to size the regime:

| module | mutants | killed | survived | no tests | timeout | score |
|---|---|---|---|---|---|---|
| `plan` | 1,118 | 865 | 253 | 0 | 0 | 77% |
| `cli` | 553 | 339 | 214 | 0 | 0 | 61% |
| `executor` | 789 | 642 | 147 | 0 | 0 | 81% |
| `exporter` | 624 | 509 | 104 | 11 | 0 | 83% |
| `analysis.udf` | 480 | 374 | 104 | 0 | 2 | 78% |
| `sidecars` | 368 | 306 | 62 | 0 | 0 | 83% |
| `analysis.probe` | 245 | 211 | 34 | 0 | 0 | 86% |
| `analyse` | 206 | 178 | 28 | 0 | 0 | 86% |
| `analysis.bluray` | 340 | 313 | 27 | 0 | 0 | 92% |
| `plex` | 98 | 75 | 23 | 0 | 0 | 77% |
| `thediscdb` | 261 | 201 | 23 | 37 | 0 | 90% |
| `tmdb` | 159 | 138 | 21 | 0 | 0 | 87% |
| `analysis.dvd` | 157 | 141 | 16 | 0 | 0 | 90% |
| `analysis.content_hash` | 80 | 65 | 15 | 0 | 0 | 81% |
| `extras` | 161 | 147 | 14 | 0 | 0 | 91% |
| `fanart` | 46 | 34 | 12 | 0 | 0 | 74% |
| `analysis.alignment` | 102 | 91 | 11 | 0 | 0 | 89% |
| `intake` | 104 | 95 | 9 | 0 | 0 | 91% |
| `analysis.fingerprint` | 112 | 102 | 8 | 0 | 2 | 91% |
| `manifest` | 42 | 35 | 7 | 0 | 0 | 83% |
| `disc_record` | 35 | 21 | 6 | 8 | 0 | 78% |
| `analysis.tools` | 56 | 50 | 6 | 0 | 0 | 89% |
| `names` | 54 | 49 | 5 | 0 | 0 | 91% |
| `web` | 6 | 3 | 3 | 0 | 0 | 50% |
| `analysis.segments` | 108 | 105 | 3 | 0 | 0 | 97% |
| `analysis.video` | 37 | 34 | 3 | 0 | 0 | 92% |
| all | 6,341 | 5,123 | 1,158 | 56 | 4 | 82% |

*Score* is killed over the mutants that have a test. What the runs showed
about running mutmut here, which the regime rests on:

- **It is cheap.** All of `src/` takes 130 s from nothing. Run again with
  nothing changed, 7 s; with one function added, 8 s, as mutmut reruns only
  the mutants whose function or tests changed. A full run costs about what CI
  already spends on one pull request.
- **About a third of the mutants change only text, and some of that text
  is a rule.** mutmut's string mutations (`"x"` to `"XXxXX"`, upper and lower
  case) make 1,435 of the 6,341. Without them, 4,906 mutants and 734
  survivors; in `plan.py`, the survivors fall from 253 to 144. Most of the
  rest change a check's detail or an operation's reason. But read one by one,
  `plan.py`'s string survivors also hold rules no test pins:
  `manifest_sha256`'s separators, which shape the hash in every
  `disc.json`; `".mkv"` in the Matroska check; the `". "` the name check
  strips; `"DVD"`, the raw folder's name for a disc without a label; the
  `"/"` `_emptied` sorts by, which orders deletion deepest first; and the
  checks' names, `"kind"`, `"ignore markers"`, `"tmdb record"`, which tests and
  the inbox select checks by. Leaving string mutations out would hide all of
  them, so they stay in.
- **It reaches no decorated function.** mutmut 3 mutates no function with a
  decorator other than `@staticmethod` or `@classmethod`: its trampoline
  can't wrap one safely. No pydantic `@model_validator` or `@field_validator`
  and no `@property` is changed. In `manifest.py` that is every rule:
  `_absent_not_null`, `ShareRef._plain`, `Raw._image_is_an_images`,
  `DiscKey._one_key`, `_reason_for_no_transcode` and
  `_titles_account_for_each_other`. In `plan.py`, `Edit._one_target_each`,
  `DiscIdentity.folder_id` and `_Checks.all_passed`. **`manifest.py`'s
  score says nothing about its rules.**
- **The write guard's static tests can't take part.** They read the source's
  text, and mutmut's copy holds every mutant's text at once, such as
  `open(path, None)`, which the guard rightly reads as a write. They fail every
  run whose scope holds an `open`, and kill nothing, so the configuration
  deselects them; the guard's runtime tests stay.
- **The property tests need a fixed seed.** Hypothesis draws new examples
  each run, so a mutant it catches only sometimes would flicker between killed
  and survived. With `--hypothesis-seed=0`, three runs over `segments.py` and
  `names.py` gave identical results, 152 killed and 10 survived each time.
- **ty can't yet filter mutants.** mutmut can drop a mutant the type checker
  rejects before running any test (`type_check_command`), but with ty it
  stops on the first error it can't attribute to a mutant, as it did at
  `plan.py:317`. Not used.
- **"No tests" is its own finding.** 56 mutants are in functions no test runs
  at all, chiefly the TheDiscDB client's network calls (37), the exporter's
  loop (11) and `disc_record.write_schema` (8).

## The regime

### What is mutated

**All of `src/`, with every mutation type.** At 130 s a run there is no reason
to sample.

The string mutations stay because some strings are rules (above). The
messages are kept out instead, by marking them: a check's detail, an
operation's `reason`, a log line, an exception's message. mutmut can skip
lines matching a pattern (`do_not_mutate_patterns`), but that skips every
mutation on the line, including its logic, and most messages share a line
with a condition (`f"…" if others else ""`). So a message is marked where it
stands, with `# pragma: no mutate` on its own line or a `start`/`end` block,
which costs a line of noise against a rule hidden by a pattern. Which is
better, after marking `plan.py`'s, is worth asking again: mutmut's
`string.*` mutations can also be turned off by type, and if pinning the
rule-strings first leaves no string survivor that isn't a message, turning
them off loses nothing and saves the pragmas.

**Each module in a tier**, by what a wrong rule there costs. The tier sets how
quickly a survivor must be resolved, not whether it is.

| tier | modules | why |
|---|---|---|
| 1, the library | `plan`, `manifest`, `executor`, `names`, `disc_record`, `analysis.segments` | they decide what is filed where, and change the share |
| 2, the evidence | `analysis.*`, `analyse`, `intake`, `exporter`, `extras` | they make the facts the planner's rules judge |
| 3, the rest | `cli`, `sidecars`, `tmdb`, `fanart`, `thediscdb`, `plex`, `web` | presentation and clients; a fault there is visible and recoverable |

A new module is put in a tier when it is added.

**The validators.** To reach them, each decorated rule's body would move into a
plain function that the decorator calls, unchanged in behaviour. It changes the
code's shape for a tool's sake, so it is Will's call. Until he makes it, the
validators are tier 1 code that mutation testing doesn't see, and that is
written down here rather than left to be assumed covered.

### How often

- **Weekly, scheduled in CI**, over all of `src/`, from `main`. It reports and
  never fails: a mutation score is a measure, and a check that fails on a
  measure is either ignored or gamed. Its report is the run's job summary and
  `mutmut export-cicd-stats`'s JSON, uploaded as an artifact.
- **On a pull request, by hand**, before asking for review: `mutmut run`, then
  `mutmut results` for the functions the change touched. With the cache, that
  is seconds. A pull request that adds or changes a tier 1 rule says in its
  description that its new mutants are killed, or which survive and why.
- **Not in the commit hooks.** The run is cheap, but a hook that reports
  without failing is noise, and one that fails trains people to work round it.

Whether the weekly job should instead run on every push to `main` is worth
asking once it has run for a while: it costs no more than the CI already run.

### Resolving a survivor

Each survivor is resolved one of four ways. None is "ignore".

1. **A test.** The default. The test fails with the mutant applied
   (`mutmut apply <name>` on a scratch checkout, or `mutmut run <name>`) and
   passes without it. For a tier 1 rule it is a regression test in the
   design's sense: it names the rule, and a fixture holds the case if one
   doesn't already.
2. **Equivalent.** The mutant can't change behaviour: `paths += x` made
   `paths = x` where `paths` is still empty. Marked in the code with
   `# pragma: no mutate` and the reason beside it, so the next run doesn't
   ask again and the next reader knows why.
3. **Dead code.** The mutant survives because nothing can reach what it
   changes. Remove the code. A safety net that can't be exercised, such as
   `_unmarked_raw` behind `_operations`, is not dead: it is tested by calling
   it with the case it guards against.
4. **Accepted.** Real, and not worth a test: a log line's wording, `render`'s
   layout. Marked as for equivalent, with the reason.

`# pragma: no mutate` is the only way a survivor leaves the list. A count of
pragmas, per tier, is part of every report, so a growing number of exceptions
is seen.

How quickly:

- **Tier 1:** resolved before the work that introduced it merges. A survivor
  found by the weekly run in tier 1 is a bug in the tests, and gets an issue.
- **Tier 2:** resolved when the module is next changed, or within a month.
- **Tier 3:** resolved when the module is next changed.

**No tests** is resolved the same way: a test, or the function accepted as
untested with its reason, as for the network clients, whose tests replay
recorded replies and never call the network.

**Timeouts** are investigated, not counted as kills. A mutant that loops
forever is killed in substance, but the four found, in `udf._iso9660` and
`Fingerprint.from_text`, are where a malformed disc image or fingerprint
could make the analysis hang.

### What is recorded

- **The weekly report**: per module and tier, the counts above and the
  number of pragmas.
- **The score is never a target.** It is reported to show a trend. A test
  written to kill a mutant rather than to hold a rule, such as one asserting a
  message's exact text, is worse than the survivor.
- **`docs/`**, once the regime is running, so the rules outlive this spec. A
  short section of the design's *Testing*, or a page of its own, says how to
  run mutmut and gives the tiers, the four resolutions, and the deselected
  tests.

## The backlog: the first run's survivors

The groups below are `plan.py`'s logic survivors from the scoped run, in the
order to clear them. Since this run, `plan.py`'s rules have moved, unchanged,
into `reelbarrow/stages/` (manifest-loop's second pull request), which
`only_mutate` now covers; the names below are where each was then. They are tier 1, so under the regime each needs a
resolution; the first two groups are rules with no regression test.

### Gate rules no test trips

A check that sends a plan to review, where flipping its condition leaves every
test passing.

- **The completed folder.** `bool(videos) and not others and not unread`
  survives with either `and` made `or`. No test has a file that isn't a video
  in the completed folder, or a video that couldn't be measured.
- **The raw folder.** The same is true of `bool(files) and not unpaired and not
  folder.folders`, and of `f.video is None or <not .mkv>`. No test has a
  non-MKV, an unmeasured file or a subfolder in the raw folder.
- **Two discs' raw folders.** `len(measured) > 1` survives as `> 2`. No test
  has two raw folders with different content hashes.
- **A Blu-ray.** `DiscIdentity.__post_init__` survives with
  `not content_hash and not crc64` made `content_hash and not crc64`, which
  refuses every disc that has a content hash and no CRC64. No test plans a
  disc without a CRC64: the one fixture is a DVD.
- **The TMDB record.** `bool(movie.runtime) and movie.year is not None`
  survives as `or`. No test has a TMDB record missing its year or runtime.
- **No identity.** The kind check's `identity is not None and …` survives as
  `or`, which raises rather than reviewing. No test has a manifest without an
  identity.
- **Subtitles.** The loop's `continue` past a track that isn't forced survives
  as `break`. Every test lists its forced tracks first, so a track that isn't
  forced, ahead of a forced full one, would leave the full one forced, which is
  the bug subtitle-flags fixed.
- **Ignore markers.** `unmarked = _unmarked_raw(operations)` survives as
  `unmarked = None`, which passes the check always. `_operations` always
  writes the markers first, so `plan()` can't fail the check, and only
  `_unmarked_raw` itself is tested. A test plans operations in the wrong order
  on purpose.

### Rules held in strings

String survivors that are rules, not messages:

- `".mkv"`, which the Matroska check compares a feature's suffix with.
- `". "`, what the name check strips before deciding nothing writable is left.
- `"DVD"`, the raw folder's name for a disc that has no label.
- `"/"`, which `_emptied` counts to delete folders deepest first (and see
  *The basis and nested folders*).
- The checks' names. `"kind"`, `"ignore markers"` and `"tmdb record"` survive
  being changed: tests select checks by name, but not these. The review UI
  will read them too.

### Records not pinned

Values written into the library or the inbox, whose form a later version could
change without a test failing:

- **`manifest_sha256`.** Dropping `sort_keys` or `separators`, or changing a
  separator's string, survives: the tests check that it is 64 hex digits, not
  its value. It is written into every `disc.json`, and the executor compares
  it with the basis, so changing its form changes every recorded hash. A test
  pins one manifest's hash.
- **A plan's JSON.** `Plan.to_json` survives without `by_alias`, which writes
  `schema_` for `schema`.
- **A plan's `record`.** It survives as `""` rather than `None` on a review
  plan.

### The basis and nested folders

The fixtures' completed folder has no subfolders, so:

- `_entries` survives with a subfolder's `present`, `path` or `mtime` changed,
  and a folder's `mtime` dropped. The executor skips a basis entry's mtime
  when it is `None`, so a folder changed after planning would go unnoticed.
- `_emptied` survives every change to its ordering, so nothing checks that
  folders are deleted deepest first. Out of order, the filesystem refuses to
  delete a parent that isn't empty, and the filing stops partway.
- `ShareLibrary.stat` survives with `follow_symlinks=True`. No test has a
  symlink in the library.

### Boundaries

`<=` made `<` survives at `RUNTIME_TOLERANCE`, `FULL_SUBTITLES` and
`HANDBRAKE_LAST_CHAPTER`: no test sits exactly on a threshold. Each is a single
test.

### Equivalent or accepted

Pragma candidates, under the regime's second and fourth resolutions:

- Equivalent: `paths += …` made `paths = …` where `paths` is still empty, and
  `leftovers` likewise; `model_json_schema`'s `by_alias=True` and
  `mode="validation"`, which are its defaults.
- Accepted: `render`'s lines for each operation, and `write_schema`'s indent.
  They are for a person and a developer, and hold no rule.

### The other tier 1 modules

`executor` (147 survivors), `names` (5), `disc_record` (6, and 8 with no
tests) and `analysis.segments` (3) were run only in the full sweep and are not
yet read. They are read and grouped as `plan.py`'s are, `executor` first, as
the one module that changes the share.

## Done when

- **The regime runs.** `[tool.mutmut]` mutates all of `src/`. A weekly CI job
  runs it from `main` and reports per module and tier, with the pragma count,
  without failing.
- **The tiers are recorded**, beside the configuration or in `docs/`, so a new
  module is placed when it is added.
- **How messages are kept out is settled**: marked line by line, or string
  mutations turned off once the rule-strings are pinned, as *What is mutated*
  weighs.
- **The tier 1 backlog is resolved:** every survivor above, and those the
  other tier 1 modules turn up, has a test, a pragma with its reason, or has
  been removed as dead.
- **The four timeouts are investigated**, and any hang a malformed input
  could cause is a bug filed against the analysis.
- **Will has decided about the validators**: moved into plain functions so
  mutmut can reach them, and that done; or left, and recorded as tier 1 code
  mutation testing doesn't see.
- **What the regime leaves permanently true is in `docs/`**, and this spec is
  retired.
