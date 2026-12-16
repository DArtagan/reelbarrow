# planner-needs: the planner asks nothing, every question is a need, and a case records every answer once

## Opening prompt

> Make the planner pure: every question it asks (TMDB, TheDiscDB, and the
> library) is a need the gatherer answers, in a loop that stops on its
> own. Then record every answer once, in the case, and check every one
> again before filing. Read `todos/planner-needs.md`, then *The planner's
> structure* in `docs/design.md`, `docs/architecture.md`, and
> `docs/replay.md`. Every case in the 2026-12-14 corpus must replay `same`
> on the new code. Follow object-oriented and functional practice: this
> is the planner's lasting shape, not a patch for going-live.

## Where it stands (2026-12-16)

Two phases, each a branch reviewed apart:

1. **Needs, the loop, and the case's types**, on branch
   `planner-needs`, PR #66. Built and in review; *What phase 1 built*,
   below, is its account.
2. **Every answer once, and every answer checked before filing**, on a
   branch off `planner-needs` whose pull request is based on it. Not
   started; *Phase 2* is its spec. Once it is reviewed it merges into
   `planner-needs`, and #66 is reviewed whole and merged into `main`.

[going-live](going-live.md) builds on both.

## Why

[going-live](going-live.md) needs to plan a filed case's evidence again
with today's manifest, to tell whether a manifest's change would have
changed the filing (*A changed manifest, decided by replay*, there).
That is only possible if the planner plans from evidence alone. It
didn't:

- `identify` asked TMDB through the `Tmdb` interface;
- `lay_out` asked the library through the `Library` interface;
- the gatherer asked TheDiscDB before planning, whether the plan read the
  reply or not.

Replay got round this with recorded stand-ins for TMDB and the library,
which the planner couldn't import: `tests/test_planner_imports.py` named
the two interfaces as the only exceptions, meant to shrink to none. The
design always meant needs to close that gap (*Needs: how the planner gets
evidence it doesn't have*), arriving with the first fingerprint pairing in
hard-movie-cases. going-live brings them sooner.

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

## Decided in review (2026-12-15 and 12-16)

Each settled on #66 or in the session beside it; each is built in phase 1
unless it says phase 2.

- **The loop stops on its own** (Will):

  > Regarding how often the plan steps get looped: we could hash/cache the
  > resulting plan and its needs. And when another loop produces the same
  > output set as a prior loop (we should track all loops in case of big
  > cyclics) then abort. Also could have an high iteration counter,
  > just-in-case (e.g. new random, insufficient evidence data being passed
  > in every time or something)

  Every pass's outcome, the plan or the set of needs, is kept by its
  hash; a pass repeating any earlier one stops it, as does a need answered
  and asked again, and a cap of 32 passes.
- **An answer names its need.** Will asked *"what about reversing the
  relationship: an Answer states the Need it was based on? … why does the
  `Answers` mapper need to exist?"* An `Answer` holds its need and what
  the source gave, made only by the need (`Need.answered`), which reads it
  as it is made, so a wrong form fails where an answerer makes it. `read`
  stays on the need: every answer to one kind of question has one form.
  `Answers` stays, thinned to a lookup of answers by their need, since a
  stage, the loop's guard, and the case's filing each find an answer by
  its need.
- **A service reply's fixed name.** `ServiceReply.service` is a
  `ClassVar[Final[str]]` on each kind, behind an abstract property on the
  base; `recorded_as` (not `request`) names the key a case records the
  reply under.
- **Answering lives in `answerers`**, not the loop's module: the
  `Answerer` protocol, the router `Answerers`, and `Unanswered`.
- **No wrapper that only holds one thing.** Will, of `gathered.planned.plan`:
  *"Why this `Planned.plan` pattern? Why can't `Gathered` just have the
  plan directly?"* The planner returns `Plan | Needed`.
- **The tests plan as the application plans.** Will:

  > Why does `tests/cases.Case` take an `executor.Case` and reshape it,
  > flatten it, etc. and eventually even return it as a `Case` all over
  > again. Do we need to overhaul how we're doing our test fixturing - to
  > more closely align with the application?

  A fixture is its case. `tests/cases.py` is functions over it, through
  the application's own loop and a case's own recording
  (`answerers.Recording`), varied with `model_copy` as another input
  would arrive. Will: *"it's good for us to keep alignment between the
  mechanics of the tests and the application."* `cases` stays one module
  (a split into two was *"worse"*), and each helper is named for what it
  gives: `cases.plan` a `Plan`, `cases.settled` the `Evidence`, and
  `cases.made` a `Case`. Will, on `planned` returning a `Case`: *"a bit
  ergonomically unintuitive."*
- **The recorded sources have the live ones' shape.** Will: *"You're
  welcome to further evolve the `Recorded...` set to streamline and
  standardize with the shape of everything else."* `Recording` lives in
  `answerers` (*"they align with providing information like
  LibraryAnswers, TheDiscDbAnswers, TmdbAnswers"*).
- **Evidence, Plan, and Case are three things.** Will: *"what is the
  difference between a Case and a Plan?"* `Evidence` is what the planner
  reads; a `Plan` is what it decides; a `Case` is the record of both, with
  who made it, when, and the outcome. The gatherer does evidence to a
  plan (`Gatherer.settle`) and records nothing: `Case.made` is the one
  place a case is made, by the command line, and by the tests that carry
  a plan out.
- **The case is its own module**, `reelbarrow.case`, apart from the
  executor, since every part reads or writes it.
- **Every answer once, every answer checked before filing** (phase 2).
  Will, of the case keeping its evidence in two places: *"This cost is
  starting to feel like a real discontinuity in how things are
  handled."* Of the options laid out (*Phase 2*), he chose to check every
  answer again before filing, with a cache on the clients:

  > Could we do G, but add an optional caching layer on the clients? So
  > clients aren't re-asked within the execution run sessioni of
  > `reelbarrow`? (Session might be a problem, if a manifest was written
  > to the library, and a future manifest wanted to write to the same
  > place. So maybe that client doesn't have caching, but the TMDB client
  > does.)

  > The cache could literally sit on the client, maybe as a decorator or
  > somesuch, because after a run of manifests has completed -
  > `reelbarrow` is completely torn down. So we don't need a smarter
  > mid-level "passed in explicitly". Though that may get us in trouble
  > with tests, but that's probably something that can be monkey-patched
  > out with a all-cases fixture

  And on where the work goes (2026-12-16):

  > Rather than write the case-answers spec (which I feel we've mostly
  > implemented already here), it feels like the ultimate conclusion of
  > the `planner-needs` effort.

## What phase 1 built

On `planner-needs`, #66:

- **`reelbarrow.needs`**, types alone, which the planner imports:
  - `Need` and `Answer` (in `model`): a need is a frozen, hashable
    question; an answer names its need, holds what the source gave as a
    case records it, reads into the planner's form (`value`), and says how
    it was come by (`how`: asked, recorded, or how a case's basis implies
    it);
  - the kinds of need: `TmdbFind`, `TmdbMovie`, `DiscLabels`
    (`ServiceReply`s, with `service` and `recorded_as`), `LibraryPath`,
    and `LibraryFolders`;
  - `Answers`, the answers by need, immutable; `Evidence`, the manifest,
    the analysis, and the answers, which alone holds that the analysis is
    the manifest's.
- **The planner** is `plan(evidence, movies) -> Plan | Needed`. join needs
  TheDiscDB's reply, identify TMDB's films and then the film's record,
  lay out every library path it writes and the film's folders at once.
- **`reelbarrow.gather`**: `Gatherer.settle(evidence) -> (Plan, Evidence)`
  and its guards (`Unsettled`).
- **`reelbarrow.answerers`**: `Answerer`, `Answerers`; `ReplyAnswers`,
  one answerer for any service's replies by request, from a client
  (`trimmed`) or a case's (`RecordedReplies`); `LibraryAnswers` and
  `BasisAnswers` for the library; `Recording(case).answerer(library)`; and
  `live(tmdb, thediscdb, library)`.
- **`reelbarrow.case`**: `Case`, `Case.made`, `Case.evidence` (the
  planner's `Evidence`), `Case.hashed` (what the hash covers), and the
  schema.
- **`replay.replan(case) -> Plan`**, through `settled`, reading how each
  library path was answered from the answers.
- **`tests/cases.py`** as above; `test_gather.py`, `test_answerers.py`.

The case's file format didn't change. Measured 2026-12-15 and 12-16: the
corpus replays 122 of 122 `same`, its `replay --json` identical before
and after the review's refactors; and run in the pod beside 0.10.1 over
every manifest, `plan --json` was byte-identical, the cases named alike
but for jobs 117, 118, and 119, which no longer record TheDiscDB's reply
(failed jobs that ask it nothing; their plans equal).

## Phase 2: every answer once, every answer checked before filing

### The discontinuity

A case keeps its evidence in two places:

- `replies`: TMDB's and TheDiscDB's trimmed replies, by service and
  request;
- `plan.basis`: the manifest's hash, every path join read, and the
  library's answers (each library path lay out asked about, and the
  folders holding the film).

`Plan.basis` holds three different things. The manifest's hash can be
derived from the manifest the case holds. The paths join read are the
analysis's listing, held twice. And the library's answers are answers to
`LibraryPath` and `LibraryFolders` needs, while answers to `TmdbFind`,
`TmdbMovie`, and `DiscLabels` are in `replies`. The split is one
property of a need, whether the executor checks it again before filing,
made into where it is stored. So `Case.made` sorts answers into
`replies` and trusts the plan to have copied the library's into its
basis; `Recording` reads two places; the executor has its own stat and
compare (`executor.differences`); and every new kind of need would have
to choose a side.

`BasisAnswers`' inference (a path inside a folder recorded absent is
absent) is not this cost. It is how a rule that asks a path no case
recorded still replays, and it stays, as answering from recorded
answers.

### The options weighed (2026-12-16)

- **A.** Leave it, documented. Every new need picks a side.
- **B.** Unify in code alone: `Case` gives one view of its answers over
  `replies` and `plan.basis`. The writing side still scatters.
- **C.** Move the basis from `Plan` to `Case`: the plan a decision alone,
  the answers still in two places.
- **D.** Keep the basis, and the answers, the basis derived from them:
  one fact twice in one file.
- **E.** A log of passes. Order means nothing, since answers in any order
  plan alike, so it records noise.
- **F.** Every answer once, keyed by its need, in the case; the plan a
  decision alone; the executor checking again the needs a flag on each
  kind marks.
- **G.** F, every need checked again before filing: one rule, *file only
  where today's evidence is the plan's evidence*.

A variant was turned down: plan again live before filing, and file only
where the plan is the same. Equal plans aren't equal evidence: a
transcode rewritten in place at its size yields the same checks and
operations, and only the evidence sees it.

**Chosen: G, with each source's answers cached as long as they hold**
(Will, above).

### What phase 2 builds

- **One list of answers in the case.** `Case` holds `answers`, each
  answer's need and what the source gave; `replies` goes. `Plan` holds its
  decision alone, gate, checks, and operations, and `Basis` goes. The
  hash covers the manifest's hash, the analysis, and the answers: what it
  covers today, each fact once. `Case.evidence` is the complete
  `Evidence`, so a case plans again without the loop, and replay uses the
  loop only where a changed rule asks something new.
- **The check before filing is one rule.** The executor compares the
  manifest's hash; walks the listing again and compares it with the
  analysis's; and asks every recorded need again, through the same live
  answerers the gatherer used, comparing each answer. Anything differing
  is `basis_changed`, naming it. `executor.differences` and the
  executor's own stat go. A library that can't be read stops the filing,
  nothing done, as a sidecar that can't be rendered does.
- **Each source's answers hold as long as its row says**, so a need
  asked again before filing reaches its source only where it could have
  changed:

  | source | answers good for | why |
  |---|---|---|
  | the library | never cached | reelbarrow changes it during the run: a later manifest must see an earlier filing, and the check before filing the share as it is |
  | TMDB, TheDiscDB | the process | nothing reelbarrow does changes them, and two manifests of one film ask once |
  | the case folder (going-live's `CarriedOut`) | never cached | reelbarrow writes it during the run |
  | a filed case, by its hash (going-live's `FiledCase`) | always | the hash names its contents |
  | measurements ([plan-cache](plan-cache.md)) | while the file's size and time are unchanged | plan-cache's to build |

- **The process cache sits on the HTTP clients**, as a decorator on each
  client's `get`, the one place it asks its service. A run of
  `reelbarrow plan` or `file` is one process, torn down at its end, so
  the process is the run and nothing passes the cache about. It keys on
  the request alone, one store a process, since the command line makes a
  client for each manifest so that each case records its own replies:
  `functools.cache` on a method keys on `self`, and would share nothing.
  A failure raises out, so isn't cached, and the next ask tries the
  service again. It holds the raw reply, which the client trims into a
  new dict each time. The recorded clients don't take it. A comment on
  the decorator says it is correct only while a run is a process: were
  reelbarrow a service again, it would never expire.
- **Tests clear it**: an autouse fixture in `conftest.py` clears it
  before each test, so one test's cached reply can't reach the next, and
  the cache stays under test: a second ask of one request never reaches
  the transport.
- **Case schema 2**, read from schema 1 by an upgrade (*The manifest*'s
  rule for documents, applied to the case): TMDB's replies become
  `TmdbFind` and `TmdbMovie` answers; TheDiscDB's, `DiscLabels`;
  `basis.library` and the basis's paths under the film library,
  `LibraryFolders` and `LibraryPath`; the basis's other paths are the
  listing, which the upgrade checks against the analysis rather than
  assumes. A schema 1 file keeps its name, which replay takes as its
  identity; a new case is named by the new hash. Nothing in the library is
  rewritten.
- **Replay** compares answers where it compared bases, each with its
  `how`.

A case, as an example to agree before it is built:

```json
{
  "schema": 2,
  "source": "arm", "id": "34-178993082181",
  "version": "0.11.0", "planned": "2026-12-16T10:00:00Z",
  "manifest": { … },
  "analysis": { … },
  "answers": [
    {"need": {"kind": "tmdb_find", "imdb_id": "tt0064688"},
     "given": {"movie_results": [{"id": 38792}]}},
    {"need": {"kind": "tmdb_movie", "tmdb_id": 38792},
     "given": {"id": 38792, "title": "Monte Carlo or Bust!", … }},
    {"need": {"kind": "library_folders",
              "name": "Monte Carlo or Bust! (1969)", "tmdb_id": 38792},
     "given": {"name": "Monte Carlo or Bust! (1969)", "tmdb_id": 38792,
               "folders": []}},
    {"need": {"kind": "library_path",
              "path": "movies/Monte Carlo or Bust! (1969) {tmdb-38792}"},
     "given": {"path": "movies/…", "present": false}}
  ],
  "plan": {"gate": "automatic", "checks": [ … ], "operations": [ … ]},
  "result": "filed", "started": …, "finished": …, "steps": [ … ],
  "sidecar_replies": { … }
}
```

`sidecar_replies` may later be answers to sidecar needs, written with the
outcome; not here.

### Testing phase 2

- **Every schema 1 case upgrades without loss**: the corpus and the
  fixtures each load as schema 2, replay `same`, and the facts the
  executor would check again equal their schema 1 basis.
- **The check before filing** stops a filing on each kind of change: the
  manifest, a listed file, a library path, the film's folders, and a TMDB
  or TheDiscDB answer; and stops one, nothing done, on a library that
  can't be read.
- **The cache**: a second ask of one request never reaches the
  transport; a failure is asked again; the library is never cached.

## Done when

- The 2026-12-14 corpus and the fixtures replay `same` on phase 2's code,
  each case read through the upgrade.
- `ALLOWED` in `tests/test_planner_imports.py` is empty.
- A `reelbarrow plan` over the share, run by *Running a branch's code*,
  plans every manifest, and the plans equal 0.10.1's on the same day's
  share; the run asks TMDB once for each request, whatever the number of
  manifests asking it.
- A filing run in the pod's dry run reports each automatic plan's check
  before filing done, by every recorded need asked again.
