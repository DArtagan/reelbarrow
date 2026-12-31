# kinds-declare-behaviour: each kind says what it does, once

## Opening prompt

> Take the next step of `todos/kinds-declare-behaviour.md` not done: move
> each kind's behaviour onto the kind, so code that handles kinds asks
> the kind rather than listing them. Read the spec, then *The planner's
> structure* and *Imports point inward* in `docs/design.md`, and
> `docs/architecture.md`. Each step is a refactor and its own pull
> request: every plan before and after is the same, held by replay and
> the fixtures, and a step that changes what a case records says how its
> cases upgrade.

## Why

Adding one measurement, the stream hashes (#84), touched seven places
that each list every kind of measurement in their own form:

| where | what it lists |
|---|---|
| `needs.MEASUREMENTS`, `needs.ASKED_BY_STAGES` | the kinds asked up front, and by a stage |
| `needs.AnyNeed`, `needs.KINDS` | every need class, as a union and as a tuple |
| `answerers._routed` | each need class's answerer |
| `analyse.measure.measure()` | a `match`, one case for each kind |
| `analyse.measure.unchanged()` | a `match`, one case for each input's shape |
| `stages.measure` | joining each answer into `Video` |
| `analyse.MEASURE_VERSION` | one number for every kind |

A kind missed in one of them fails somewhere else, at run time or in a
test; `unchanged()` was missed in #84 and caught by a test. The same
shape is in the other needs (`answerers._routed`, `_gap`, and
`executor._changed` each list them), in the operations (22 `match` or
`isinstance` sites across `executor.py`, `plan.py`, `lay_out.py`, and
`cli.py`), and in the raw copy's forms (`RawForm`, branched on seven
times in join and three in lay out).

Will, 2026-12-29, on the measurement design: *"That makes sense. And
moving in this direction for `Measure`... measurements are a kind of
need. Does this pattern imply improvements/standardization across other
portions of the codebase?"*, and agreeing the steps below: *"Wonderful.
Yes please, write this up as a spec"*.

## The pattern

When code says "for each kind, do X", X belongs on the kind. Each kind
is a small frozen class, its behaviour its methods, and one registry, a
tuple written out by hand, replaces the lists:

```python
MEASURES: tuple[type[Measure], ...] = (VideoProperties, VideoPackets, DiscStructure, AudioOverlap, FileHash)
```

Everything else is derived from it: what is asked up front, the
dispatch, the check that a file is unchanged, the routing, the case's
schema, and the run's report. Not self-registering
(`__init_subclass__`): a class registers only where its module is
imported, and a kind in a module nothing imports would silently not
exist.

`AnyNeed`, the union pydantic reads a case's answers through, stays
written out: `ty` can't see a union built in a loop, and would lose its
narrowing of a need by its class. A test holds it equal to the registry,
as `test_measurements.py` holds `KINDS` today.

Two lines it never crosses:

- **What reads the world stays out of the planner.** A need may say
  where it is answered; only answerers answer it, and
  `test_planner_imports.py` keeps holding that.
- **What writes stays behind `Writer`.** An operation's `apply` takes
  the `Writer` as its argument, and never holds one; the write guard
  holds that only the executor and `Writer` change the share.

## The steps

Each its own pull request, in this order, smallest risk first.

### 1. Needs declare their source and their words

Each need declares the source that answers it (`tmdb`, `thediscdb`,
`library`, `case_folder`, `share`), how a gap in a case is said, and how
a changed answer is said before filing. Routing becomes
`answerers[need.source]`; `_gap` and `_changed` become the need's own
methods. A measurement is a need whose source is the share.

### 2. Measurements as one registry

- **Each `Measure` declares** its kind, its version, its input (one
  file, a folder by its contents, a pair of files), its selector over a
  listing (or none: asked by a stage, as `AudioOverlap` is), how it is
  counted, and `run`, which returns the model a case records. Readers in
  `analysis/` stay pure helpers that `run` calls, each tested alone.
- **A version for each kind**, in place of `MEASURE_VERSION`: changing
  one measurement re-measures that kind alone. `test_measure_version.py`
  hashes each kind's code. A case can then hold answers of several
  versions, which replay and the run's report say.
- **One failure type**, `Failed(error)`, generic, in place of each kind's
  union with `Unmeasured`; never reused from an earlier case, as one rule.
- **Typed views in place of `Measured`'s optional fields.** A stage reads
  a `Transcode`, its properties and packets required, or a
  `RawMkv`, its properties alone, so `None` stops meaning both "not measured"
  and "a raw copy". Stages' signatures change type and
  stay explicit.

### 3. Operations declare what they touch, and how they are shown and done

Each operation declares `acts_on` (its path, a rename's source),
`writes` (its target, or none for a deletion), `render()` (its lines in
`plan.txt`), and `apply(writer)`. The executor's loop, its scan, its
check of where a plan may write, the renderer, and lay out's targets ask
the operation.

### 4. Share paths as a value type

`ShareRef` promoted from the manifest to `SharePath`, used for every
share path in the planner, the operations, and the case: `/`, `.parent`,
`.name`, and `is_under`, in place of plain strings and the prefix tests
scattered through the code (`startswith(f"{lib}/")`, `"/completed/" in`).
Not `pathlib`: `Path` is a process's own filesystem, whose mount differs
between the pod, ARM, and a workstation, and `PurePosixPath` drops the
share's rules (no leading `/`, no `..`, the name exactly as on the
share). Raised on #84 (Will: *"Just double checking, it's preferable to
have this as a string and not a filepath?"*).

### 5. The raw copy's forms as kinds

A `RawCopy` for each form (`bluray-backup`, `dvd-image`, `mkv-titles`),
each saying how its titles pair, what is filed, what is a leftover, and
what `disc.json` records, in place of `RawForm` branches in join and lay
out. Built only when a fourth form or [kept-cells](kept-cells.md) calls
for it: it is the planner's hardest code, and the branches are
contained today. The library's raw copy, which choose reads, is
[library-reconciliation](library-reconciliation.md)'s, with its fifth tier.

## What stays as it is

- **`Rule`.** A rule is a check's label, made by the stage that decides
  it, with no behaviour of its own: a plain enum.
- **`Sidecar`.** Two modules read it, and rendering a sidecar is the
  sidecar module's job.
- **The stages.** An explicit pipeline, each stage called once in a fixed
  order with the inputs it reads (*Stages take what they read*, in the
  design). A registry of stages would give them one signature, everything
  passed to every stage, and make the order something looked up rather
  than read. The steps above change what flows through the stages, not
  how they are wired; step 2 tightens their inputs' types, and steps 3
  and 5 take branching out of join and lay out.

## Done when

Each step, when merged:

- every planner fixture replays `same`, its `plan.txt` byte for byte;
- the corpus replays with no gate or plan changed against the step's
  merge base, every `unanswerable` explained by what the step changed in
  a case;
- the step's lists are gone: the search for the kind names it removes
  (`match need:`, `case LibraryEntries(`, `isinstance(op, Rename)`, and
  so on) finds them only in the kind's own class and the registry;
- `test_planner_imports.py` and `test_write_guard.py` pass as they are.

The spec is retired when steps 1 to 4 are done and step 5 is built or
moved to a spec of its own.
