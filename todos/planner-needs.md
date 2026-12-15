# planner-needs: the planner asks nothing, and every question is a need

## Opening prompt

> Make the planner pure: every question it asks today (TMDB, TheDiscDB,
> and the library) becomes a need that the gatherer answers, in a loop
> that stops on its own. Read `todos/planner-needs.md`, then *The
> planner's structure* in `docs/design.md`, `docs/architecture.md`, and
> `docs/replay.md`. Every case in the 2026-12-14 corpus must replay `same`
> on the new code. Follow object-oriented and functional practice: this
> is the planner's lasting shape, not a patch for going-live.

## Why

[going-live](going-live.md) needs to plan a filed case's evidence again
with today's manifest, to tell whether a manifest's change would have
changed the filing (*A changed manifest, decided by replay*, there).
That is only possible if the planner plans from evidence alone. Today it
doesn't:

- `identify` asks TMDB through the `Tmdb` interface;
- `lay_out` asks the library through the `Library` interface;
- the gatherer asks TheDiscDB before planning, whether the plan reads the
  reply or not.

Replay gets round this with `RecordedTmdb` and `RecordedLibrary` in
`reelbarrow.replay`, which the planner can't import:
`tests/test_planner_imports.py` names the two interfaces as the only
exceptions, and they are meant to shrink to none. The design has always
meant needs to close that gap (*Needs: how the planner gets evidence it
doesn't have*). They were to arrive with the first fingerprint pairing,
in hard-movie-cases. going-live brings them sooner.

Will chose this on 2026-12-15. He first agreed to a minimal loop, for
going-live's two new questions alone:

> I think this is a great time for the minimal needs loop.

Then, asked whether TMDB and the library should move too, so that a
filed case can be planned again without a third import exception:

> Yes, let's do the full move now as its own PR, with going-live
> building on it.

And on how it is built:

> When implementing the code for this, please follow Object Oriented and
> Functional Programming best practices. We're looking to build the
> correct solution, not just one that's sufficient for our current needs.

## The shape

### Needs and evidence

- **A need is a value**: frozen, hashable, and comparable, saying what is
  missing. One type for each kind of question, in a module of types alone
  (`reelbarrow.needs`, importing only `model` and the sources' types):

  | need | asked by | answered by | recorded in the case as |
  |---|---|---|---|
  | `TmdbFind(imdb_id)` | identify | TMDB's `find/<imdb id>`, trimmed | `replies.tmdb["find/<imdb id>"]`, as now |
  | `TmdbMovie(tmdb_id)` | identify | TMDB's `movie/<id>`, trimmed | `replies.tmdb["movie/<id>"]`, as now |
  | `DiscLabels(content_hash)` | join | TheDiscDB's reply, trimmed | `replies.thediscdb[<hash>]`, as now |
  | `LibraryFolders(name, tmdb_id)` | lay out | the library's folders for the film (`model.FilmFolders`) | `plan.basis.library.films`, as now |
  | `LibraryPath(path)` | lay out | a library path's size and time, or its absence (`model.PathState`) | `plan.basis.paths`, as now |
  | `CarriedOut(source, id)` | join | the case folder's carried-out cases of the unit | `replies.cases`, new: [going-live](going-live.md) |
  | `FiledCase(hash)` | join | one carried-out case's evidence, by its hash | nothing copied: the hash names the file |

  The last two are going-live's, and are built there on this spec's loop.
- **`Evidence` is immutable**: the manifest, the analysis, and the
  answers, by need. `with_answers(answers)` returns new evidence and never
  changes the old. The planner reads answers by need and never sees a
  client. An answer is the trimmed reply, the same data a case records,
  so a planner fixture is its evidence and nothing else.
- **A stage's `Step` gains its needs** beside its value and its checks
  (`model.Step` already says *"Needs join them with the first stage that
  has one"*). A stage that needs something returns the need, and planning
  stops at the first stage with an unmet need. A stage asks for
  everything it can name at once: lay out needs every target's state and
  the film's folders in one pass, not one at a time.
- **The planner** is `plan(evidence, movies) -> Planned | Needed`, a
  function of its evidence alone. `Planned` holds the plan. `Needed`
  holds the needs left, as a frozenset. Both are frozen values.

### The gatherer's loop

- **Answerers** meet needs. One `Answerer` protocol, with
  `answer(needs) -> answers`, is met by a strategy for each source:
  - live: TMDB's client, TheDiscDB's client, the share's library, and
    (going-live's) the case folder;
  - recorded: from a case, for replay, holding `RecordedLibrary`'s
    inference for cases written before this spec (a path inside a folder
    recorded absent is absent, and so on).

  A composite answerer routes each need to the strategy for its type, and
  a need no strategy takes is a programming error, not a service failure.
- **The loop** is a `Gatherer` holding an answerer and its limits. It
  plans, answers what is needed, and plans again with the answers, until
  the plan needs nothing.
- **It stops on its own** (Will, 2026-12-15):

  > Regarding how often the plan steps get looped: we could hash/cache the
  > resulting plan and its needs. And when another loop produces the same
  > output set as a prior loop (we should track all loops in case of big
  > cyclics) then abort. Also could have an high iteration counter,
  > just-in-case (e.g. new random, insufficient evidence data being passed
  > in every time or something)

  So the loop keeps a hash of every pass's output, the plan or the set of
  needs, and stops with an error naming the passes when one repeats any
  earlier pass. It also stops when a need already answered is asked
  again, which is the same fault seen a pass sooner, and at a pass cap set
  well above any real plan's depth (say 32). Evidence only grows, so a
  well-behaved planner never repeats itself. A stop is a bug in the
  planner, and the manifest is left unplanned, naming the loop, so the run
  exits 1.
- **A service that doesn't answer** leaves the manifest unplanned, as now
  (a `ServiceError`). Holding a plan for it, as the design describes, is
  still the first spec's whose unit has to be held.

### What isn't changing

- **The case's format.** Every answer is recorded where it is today, so
  every case written before keeps its hash, and its plan replays from it.
  `replies` gains `cases` in going-live, left out when empty.
- **The executor's basis check.** It asks the library again before the
  first operation, as now, through `ShareLibrary`.
- **What a plan says.** No check, operation, or sentence changes.

One thing does change in what is recorded. TheDiscDB is asked only where
join needs it, so a failed job with nothing to file no longer records
TheDiscDB's reply for its disc. In the 2026-12-14 corpus, jobs 117 and 118
plan their leftovers and recorded a reply. Their plans don't change, so
they replay `same`, but their next cases have other hashes.

### Imports

`tests/test_planner_imports.py`'s `ALLOWED` ends empty: the planner and
its stages import no interface. `reelbarrow.interfaces` keeps the
protocols the gatherer and the executor use. `RecordedTmdb` and
`RecordedLibrary` move out of `replay` into the recorded answerer.
`replay.replan(case)` becomes the gatherer's loop over the recorded
answerer.

## Testing

- **The corpus replays `same`.** `reelbarrow replay
  captures/corpus-2026-12-14` on this branch: 122 cases `same`, as on
  0.10.1 (E61). This is the refactor's acceptance test.
- **The fixtures replay `same`**, and their `plan.txt` byte for byte, as
  CI holds today.
- **Each stage, given evidence lacking an answer, returns its need**, and
  given it, its value. `test_stages.py` holds both.
- **The loop's guards**, each made to fire on a planner written to
  misbehave: one that asks the same need forever, one that cycles between
  two sets of needs, and one that asks a fresh need each pass, which only
  the cap stops.
- **Property**: planning one evidence twice gives the same result, and
  answering needs in any order gives the same plan.
- **The tests that call `plan(job, analysis, tmdb, library)` today** build
  evidence instead, through one helper in `tests/cases.py`, so no test
  builds an answer by hand that a fixture holds.

## Docs

- The design's *The planner's structure*: needs are built; the table
  *Introduced when a situation needs it* says so, and `Measure` stays
  hard-movie-cases'. The import rule's one exception is gone.
- `docs/architecture.md`: the stages' signatures, the loop, and the
  answerers; the gap table loses its first two rows.
- `docs/replay.md`: replay answers needs from a case.

## Done when

- The corpus and the fixtures replay `same`.
- `ALLOWED` in `tests/test_planner_imports.py` is empty.
- A `reelbarrow plan` over the share, run by *Running a branch's code*,
  plans every manifest, and the plans equal 0.10.1's on the same day's
  share.
