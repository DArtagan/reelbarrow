# Architecture

The code as it stands: its modules, the path a manifest takes through them,
and how far each piece of the [design](design.md) is built. The design's
*The planner's structure* is the target and the reasons for it. This page
says where the code has got to. [usage.md](usage.md) is how to run it.

## A manifest's path

```
exporter ──► manifests/manifest-arm-<id>.json
                 │
cli (the gatherer)
  intake         where the job's folders are
  analyse        what they hold, measured            ─► the analysis
  thediscdb      the disc's labels, by content hash  ─► the reply
  plan           the planner: pure, but for TMDB and the library
    join → identify → classify → corroborate → name → lay out → gate
                                                       ─► the plan
  case_dir       the case kept, where REELBARROW_CASE_DIR is set
  executor       an automatic plan carried out, by `file` alone
    sidecars, Writer, plex
```

There is no service loop yet. `reelbarrow plan` and `reelbarrow file` are
the gatherer, run by hand over every manifest
([plan-inbox](../todos/plan-inbox.md) makes it a service).

## Modules

| module | what it is |
|---|---|
| `cli` | the commands; for `plan` and `file`, the gatherer: it runs intake and analysis, asks TheDiscDB, calls the planner, keeps cases, and carries plans out |
| `config` | `Settings`, from the environment ([usage.md](usage.md#settings)) |
| `manifest` | the manifest's models, the contract with any producer; generates `manifest.schema.json` |
| `exporter` | ARM's database to manifests, run beside ARM ([exporter.md](exporter.md)) |
| `intake` | where a manifest's unit is on the share: the paths it records, checked, and for a job with no recorded raw copy, the MKVs written into `raw/` while it ran |
| `analyse` | the analysis document's types, which the planner imports; `analyse.measure` measures the share into it, and only the gatherer runs it |
| `analysis.*` | the measurements: `probe` and `video` (ffprobe, MD5), `bluray` (playlists, clips, HandBrake's predicted length), `dvd` (lsdvd), `content_hash` and `udf` (TheDiscDB's content hash), `segments` (what titles share), `fingerprint` and `alignment` (Chromaprint), `tools` (the one place a reading tool is started) |
| `model` | reelbarrow's own types: `Plan`, `Check`, `Rule`, `Gate`, the operations, `Step`, the copies and disc titles, tags. It imports nothing of reelbarrow's |
| `tmdb`, `thediscdb` | each source's types in the package, its HTTP client in `.client`, which records its replies trimmed; `python -m reelbarrow.tmdb.client <imdb id>` and `python -m reelbarrow.thediscdb.client <hash>` print a recording |
| `interfaces` | a `Protocol` for each outside service: `Tmdb`, `TheDiscDb`, `Library`, and those the sidecars ask |
| `plan` | the planner: runs the stages in order, gathers their checks, makes the basis, gates; `render` prints a plan |
| `stages.*` | `join`, `identify`, `classify`, `corroborate`, `name`, `lay_out`, `gate`, each its own module |
| `extras` | the extra names and their folders: from TheDiscDB's labels, or the fallback |
| `names` | folding a provider's name to one the share can hold |
| `library` | the library on the share, read only: which folders hold a film, and a path's state |
| `executor` | `Writer`, the one place the share is changed and dry run is checked; the `Executor` that carries a plan out; `Case` and `Report`; generates `case.schema.json` |
| `sidecars`, `fanart`, `plex` | rendering `movie.nfo` and the artwork; fanart.tv's client; asking Plex to scan |
| `disc_record` | `disc.json`'s models; generates `disc.schema.json` |
| `case_dir` | the case folder, written in dry run too |
| `atomic` | a file replaced whole, for the exporter's and the case folder's writes |
| `replay` | planning cases again and comparing ([replay.md](replay.md)) |
| `web` | the web UI: a status page and `/healthz` |

The schemas in `docs/` are generated: `python -m reelbarrow.manifest`,
`python -m reelbarrow.disc_record`, and `python -m reelbarrow.executor`
write `manifest.schema.json`, `disc.schema.json`, and `case.schema.json`.

## The planner, as built

`plan.plan(job, analysis, tmdb, library, movies, thediscdb)` plans one
manifest. It plans two kinds of unit, and sends everything else to review
with the checks that say why:

- **a film** whose copies are its feature and its extras, its raw copy
  either MKVs written while the job ran or a whole Blu-ray backup its
  manifest records;
- **nothing to file**: a failed job that left no file, whose named folders
  are deleted (`stages.join.nothing_to_file`).

The stages, as their signatures stand:

```python
join(job, analysis, reply)                  -> Step[Joined]
identify(identity, tmdb)                    -> Step[Work | None]
classify(copies, movie, titles_compared)    -> Step[list[Classified]]
corroborate(classified, movie, records)     -> Step[list[Classified]]
name(classified, movie, volume_label)       -> Step[Placed | None]
lay_out(job, movie, placed, joined, sha256, library, movies) -> Step[Layout]
gate(checks)                                -> Gate
```

Planning stops at the first stage with nothing to hand on, and the plan is
the checks made so far with no operations. `plan.assemble` sorts the
checks into `Rule`'s order, refuses two of one rule and path, and gates.

Where the code still falls short of the design's target:

| the design | as built |
|---|---|
| the planner asks nothing; needs go back to the gatherer | `identify` asks `Tmdb`, and `lay_out` asks `Library`, through their interfaces. `tests/test_planner_imports.py` names these two exceptions, and fails once either is unused |
| needs, `Measure`, hold | none yet: no stage returns a need, and no plan is held. A service that doesn't answer leaves the unit unplanned (`ServiceError`) |
| choose, and related copies | not built. A plan reads one manifest and the library. The first group of manifests sharing a disc, one of which files, brings it ([hard-movie-cases](../todos/hard-movie-cases.md)) |
| classify's rules by fingerprint | three stand-ins: every copy's video MD5 differs; wholes and parts are recorded by the manifest, or there are fewer than three titles, or no two Blu-ray titles play the same clip; no title beside the feature is 40 minutes or longer |
| a raw copy of any form | MKVs written while the job ran, and a Blu-ray backup the manifest records. A recorded DVD image plans for review ([dvd-images](../todos/dvd-images.md)) |
| situations 2–9 | none planned: each goes to review on a failed check |
| a check's copies and evidence | a check is its rule, its path, whether it passed, and its sentence ([review-ui](../todos/review-ui.md) adds the rest) |

## Tests that hold the architecture

- `test_write_guard.py`: only `executor`, `exporter`, and `case_dir` write,
  each where it is allowed, and only `analysis/tools.py` and the executor
  start a process. A test that builds a share takes the `guarded` fixture.
- `test_planner_imports.py`: the planner and its stages import only
  types, never a client, a measurement, or the executor.
- `test_replay.py`: every planner fixture in `tests/fixtures/<situation>/`
  replays `same`, and its `plan.txt` byte for byte.
- `test_any_order.py`: every fixture's manifest laid out on one synthetic
  share and filed as `file` would, in six shuffled orders, each repeated
  until a run changes nothing, ends in the same library (*Any order*, in
  the design). No fixture's disc is filed by another yet, so it holds the
  property as related copies arrive, and catches a plan that depends on an
  unrelated one's outcome.
- `test_plan.py`, `test_plan_extras.py`, `test_leftovers.py`: the fixtures
  table's rows through the whole planner; `test_stages.py`, each stage
  given only what it reads.
