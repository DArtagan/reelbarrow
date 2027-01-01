# Outstanding work

One self-contained spec per step, each meant to be opened cold in its own
session. A file here means the work has not been done. When it is, its permanent
facts go into `docs/`, the spec is deleted, and
[`docs/project_log.md`](../docs/project_log.md) gets a line. See *Project
workflow* in [`AGENTS.md`](../AGENTS.md).

The design every spec builds on is [`docs/design.md`](../docs/design.md). Specs
name the sections they depend on rather than restating them.

## In order

The order is Will's (2026-12-14), set once the first films had filed and
the corpus replayed, when he chose to keep reelbarrow a command run on a
schedule rather than build a service:

> reelbarrow staying as a CLI tool may be perfectly sufficient. I think we
> can go pretty far with just that, and pinning down each new hard case
> that comes in - expanding reelbarrow to handle it.

Live and fast first, for *"high throughput of new cases get filed into the
library"*; then the library weighed against new copies; then TV; then the
library and the backlog as inputs. A plan that isn't automatic waits
unfiled until a rule or a source decides it: there is no review page. The
design's fixtures table (*What is waiting*) is the acceptance test, each
spec taking the rows it names. Specs are referred to by name, not number,
so finishing one renumbers nothing.

| # | spec | what | needs |
|---|---|---|---|
| 13 | [library-reconciliation](library-reconciliation.md) | A manifest's copies weighed against the library's, in tiers: identical copies, re-rips that lose, sets that win, images over MKVs, incomplete copies, and no disc identity | — |
| 14 | [second-disc](second-disc.md) | Another disc of a film the library holds, its extras and raw copy added to the entry: *KPop Demon Hunters*' disc two | library-reconciliation |
| 15 | [series-by-thediscdb](series-by-thediscdb.md) | A series' disc filed under `shows/` by TheDiscDB's season and episode labels: Downton Abbey, Cowboy Bebop | library-reconciliation, second-disc |
| 16 | [episode-matching](episode-matching.md) | The series discs TheDiscDB doesn't know: transcripts, reference text, the LLM matcher; Tweety season 1 | series-by-thediscdb |
| 17 | [hard-movie-cases](hard-movie-cases.md) | Robin Hood, The Rescuers, Field of Dreams, Around the World across two discs, Spider-Verse's split feature; wholes and parts no manifest records | library-reconciliation, editions |
| 18 | [library-source](library-source.md) | A second kind of input: a library entry or a backlog folder, planned from a scan with no manifest | — |
| 19 | [library-conformance](library-conformance.md) | The existing library brought to today's conventions, tagged, and its extras moved where Plex sees them; and a film in it ripped again | library-source, editions |
| 20 | [superseded-sources](superseded-sources.md) | Sources with no manifest that the library already holds better, deleted | library-source, library-reconciliation |
| — | [editions](editions.md) | Prove the editions naming in Plex and Jellyfin before using it | — |
| — | [mutation-testing](mutation-testing.md) | Mutation testing as a standing check (what, how often, how a survivor is resolved), and the first runs' backlog, the planner's gate rules first | — |
| — | [kinds-declare-behaviour](kinds-declare-behaviour.md) | Each kind says what it does, once: needs their source, measurements one registry with a version each, operations what they touch, share paths a value type; then the raw copy's forms | — |
| — | [prose-clarity](prose-clarity.md) | `docs/design.md` split into the design, its evidence, and the fixtures table, Will's quotes left in the specs; then the prose brought to *How it is phrased* | — |

hard-movie-cases is worked a row at a time, between the others, whenever
a row's rule is ready: each row is a hard case, and solving hard cases one
by one is the work from here on. editions, mutation-testing,
kinds-declare-behaviour, and prose-clarity need nothing else and can run
whenever there is a free session.

## After these

superseded-sources clears what of the backlog the library already holds
better, so the backlog is what remains: `unidentified/` and `raw/`, filed
by the same pipeline, with library-source's scan as their input.

Optional, built only when something calls for it, each spec saying what:

- [kept-cells](kept-cells.md): the manifest records which of a DVD
  title's cells MakeMKV kept, where join now infers them from the image
  and the MKV. Needed on a disc whose MKV isn't one stretch of its
  title's cells, a TheDiscDB label missed by its cells, an image with no
  `titles/`, or a MakeMKV release the inference stops matching.

Further out, in the design's *Future work*: a separate service to explore the
unfiled cases, and to help file a disc's facts upstream with TheDiscDB, so
that the next run files it; and media not ripped from a disc, such as
`youtube-dl`'s.

## Writing a spec

- **State what was verified and when.** Anything not checked says so.
- **Record why, not just what**, and record decisions Will made verbatim, so they
  are not relitigated. When the spec is retired, `docs/` takes the decision
  and its reason, not the quote (*How it is phrased*, in `AGENTS.md`).
- **Point at the design rather than restating it.** Two copies drift.
- **Show an example of each new thing the spec writes**, to the share or for a
  person to read: a file's contents, a folder's layout, a report. Agree it with
  Will before building it. On the executor, three things were redesigned once
  Will saw an example, after the code was written: `disc.json`'s shape, the
  ledger, and the filing record. Once something is in the library, changing its
  format is a migration.
- **End with done-when conditions measured on the share or in Plex**, never
  inferred from reelbarrow's own report.
- **Include the opening prompt.**
- **Correct in place.** When a finding is overturned, rewrite the passage and
  note the wrong turn if it could be repeated.
