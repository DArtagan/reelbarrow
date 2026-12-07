# mutation-testing: close the gaps mutmut found in the planner's tests

## Opening prompt

> Write the tests mutmut shows the planner is missing, starting with the gate
> rules no test trips. Read `todos/mutation-testing.md`; run `mutmut run` and
> `mutmut results` to see where things stand.

## What was run

mutmut 3.10.0 over `plan.py` and `manifest.py` (`[tool.mutmut]` in
`pyproject.toml`), on `main` after #42, 2026-12-07. The same survivors as on
0.8.0, before #42: its two new mutants are both killed. Each mutant is one small
change to the code, such as `and` to `or`, `<=` to `<`, or a value to `None`.
One that every test still passes on *survives*: a change nothing would notice.

| module | mutants | killed | survived |
|---|---|---|---|
| `plan.py` | 1,118 | 865 | 253 |
| `manifest.py` | 42 | 35 | 7 |

The run takes under a minute on 20 workers. `mutmut browse` lists the survivors,
and `mutmut show <name>` shows each one's change.

Of the 260 survivors, about 125 change only a message's text, such as a
check's detail or a reason. Those are expected and not worth a test each. The
rest change what the code does, and fall into the groups below.

## mutmut skips the validators

mutmut 3 doesn't mutate a function with a decorator other than
`@staticmethod` or `@classmethod`. Its trampoline can't wrap one safely. So
no pydantic `@model_validator` or `@field_validator`, and no `@property`, was
changed at all. In `manifest.py` that is every rule: `_absent_not_null`,
`ShareRef._plain`, `Raw._image_is_an_images`, `DiscKey._one_key`,
`_reason_for_no_transcode` and `_titles_account_for_each_other`. In `plan.py`
it is `Edit._one_target_each`, `DiscIdentity.folder_id` and
`_Checks.all_passed`. **`manifest.py`'s 42 mutants say nothing about its
rules.**

To reach them, each validator's body would move into a plain function that the
decorated method calls. That changes the code's shape for the tool's sake, so
it is Will's call, not this spec's.

## Gate rules no test trips

These matter most: a check that sends a plan to review, where flipping its
condition leaves every test passing. A misfile is a bug (*Confidence*, in the
design), and these are rules with no regression test.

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
  `_unmarked_raw` itself is tested. It is a safety net nothing exercises
  through `plan()`, so a test would need to plan operations in the wrong order
  on purpose.

## Records not pinned

Values written into the library or the inbox, whose form a later version could
change without a test failing:

- **`manifest_sha256`.** Dropping `sort_keys` or `separators` survives: the
  tests check that it is 64 hex digits, not its value. It is written into
  every `disc.json`, and the executor compares it with the basis, so changing
  its form changes every recorded hash. A test should pin one manifest's hash.
- **A plan's JSON.** `Plan.to_json` survives without `by_alias`, which writes
  `schema_` for `schema`.
- **A plan's `record`.** It survives as `""` rather than `None` on a review
  plan.

## The basis and nested folders

The fixtures' completed folder has no subfolders, so:

- `_entries` survives with a subfolder's `present`, `path` or `mtime` changed,
  and a folder's `mtime` dropped. The executor skips a basis entry's mtime
  when it is `None`, so a folder changed after planning would go unnoticed.
- `_emptied` survives every change to its ordering, so nothing checks that
  folders are deleted deepest first. Out of order, the filesystem refuses to
  delete a parent that isn't empty, and the filing stops partway.
- `ShareLibrary.stat` survives with `follow_symlinks=True`. No test has a
  symlink in the library.

## Boundaries

`<=` made `<` survives at `RUNTIME_TOLERANCE`, `FULL_SUBTITLES` and
`HANDBRAKE_LAST_CHAPTER`: no test sits exactly on a threshold. These matter
less than the groups above, but each is a single test.

## Not worth a test

- Messages: the text of a check's detail or an operation's reason.
- Equivalent changes: `paths += …` made `paths = …` where `paths` is still
  empty, and `leftovers` likewise; `model_json_schema`'s `by_alias=True` and
  `mode="validation"`, which are its defaults.
- `render`'s lines for each operation, and `write_schema`'s indent. They are
  for a person and a developer, and have no rules in them.

## Done when

- Every survivor in *Gate rules no test trips*, *Records not pinned* and *The
  basis and nested folders* is killed by a test, or is written down here as
  one that can't be.
- Will has decided whether the validators move into plain functions so that
  mutmut can reach them, and that is done or recorded.
- Whether mutmut runs regularly is decided: by hand, as now, or as a scheduled
  CI job that reports survivors without failing.
