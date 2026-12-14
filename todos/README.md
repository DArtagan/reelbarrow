# Outstanding work

One self-contained spec per step, each meant to be opened cold in its own
session. A file here means the work has not been done. When it is, its permanent
facts go into `docs/`, the spec is deleted, and
[`docs/project_log.md`](../docs/project_log.md) gets a line. See *Project
workflow* in [`AGENTS.md`](../AGENTS.md).

The design every spec builds on is [`docs/design.md`](../docs/design.md). Specs
name the sections they depend on rather than restating them.

## In order

The order is Will's (2026-11-09): the smallest loop that runs end to end first,
then wider. One manifest planned, then filed, then every manifest, then the
service and its inbox, then the review UI, each *"building up from very simple
cases toward progressively harder ones"*. The design's fixtures table (*What is
waiting*) is the acceptance test, each spec taking the rows it names. Dry run
stays on until automatic-filing.
Specs are referred to by name, not number, so finishing one renumbers nothing.

| # | spec | what | needs |
|---|---|---|---|
| 7 | [extras](extras.md) | Built: TheDiscDB's content hash as the disc's identity, and extras named from TheDiscDB or by a fallback. Left: two rips checking ARM's recorded hash | — |
| 8 | [manifest-loop](manifest-loop.md) | Every manifest planned, in any order: the planner split into its stages, then extras filed, related copies chosen, and a pod run against the fixtures table; six pull requests | — |
| 9 | [plan-inbox](plan-inbox.md) | The service: a plan and its basis per manifest in the inbox, replanned when the basis changes, listed in the web UI | manifest-loop |
| 9a | [replay](replay.md) | The case, one `reelbarrow-<hash>.json` of a unit's every detail; checks that name their path; `REELBARROW_CASE_DIR` keeping a case for every plan; `reelbarrow replay` planning cases again against their recorded plan or a baseline; the pre-filing corpus captured; six pull requests | — |
| 10 | [automatic-filing](automatic-filing.md) | Dry run off: the service files what the gate passes, the table's other two films | plan-inbox, replay |
| 11 | [metrics](metrics.md) | What the service exports, so the cluster can alert on the absence of success | automatic-filing |
| 12 | [review-ui](review-ui.md) | Review page and Pushover for the inbox's review and hold plans: accept, correct, defer | automatic-filing |
| 13 | [editions](editions.md) | Prove the editions naming in Plex and Jellyfin before using it | — |
| 14 | [hard-movie-cases](hard-movie-cases.md) | Robin Hood, The Rescuers, Field of Dreams, Shrek the Third, Around the World's hold; wholes and parts no manifest records | automatic-filing, review-ui, editions |
| 15 | [episode-matching](episode-matching.md) | Inspect harness, reference text, the LLM matcher; Tweety season 1 | automatic-filing, review-ui |
| 16 | [case-photo](case-photo.md) | Photo at insert time, read by a vision model, used as evidence | review-ui, episode-matching |
| 17 | [library-conformance](library-conformance.md) | The existing library, filed by hand years ago, brought to today's conventions, tagged, and its extras moved where Plex sees them | hard-movie-cases, editions, extras |
| 18 | [superseded-sources](superseded-sources.md) | Sources with no manifest that the library already holds better, deleted | hard-movie-cases |

| — | [mutation-testing](mutation-testing.md) | Mutation testing as a standing check (what, how often, how a survivor is resolved), and the first runs' backlog, the planner's gate rules first | — |
| — | [prose-clarity](prose-clarity.md) | The repository's prose brought to *How it is phrased*: one job per comma, a list ending its clause, sentences with verbs. `docs/design.md` first | — |

editions, mutation-testing, and prose-clarity need nothing else and can run
whenever there is a free session.
extras came before manifest-loop, which plans the first films with extras
(Will, 2026-11-11); manifest-loop began with only extras' check of two new
rips left (Will, 2026-12-07).

## After these

The `unidentified/` and `raw/` backlog is Will's stated next project; see *The
backlog, roughly* and *Future work* in the design. It gets a spec once
hard-movie-cases has proven the pipeline on hard cases. superseded-sources
clears what of it the library already holds better, so the backlog is what
remains.

## Writing a spec

- **State what was verified and when.** Anything not checked says so.
- **Record why, not just what**, and record decisions Will made verbatim, so they
  are not relitigated.
- **Point at the design rather than restating it.** Two copies drift.
- **Show an example of each new thing the spec writes**, to the share or for a
  person to read: a file's contents, a folder's layout, a report. Agree it with
  Will before building it. On the executor, three things were redesigned once
  Will saw an example, after the code was written: `disc.json`'s shape, the
  ledger, and the filing record. Once something is in the library, changing its
  format is a migration.
- **End with done-when conditions measured on the share or in Plex**, never
  inferred from the service's own report.
- **Include the opening prompt.**
- **Correct in place.** When a finding is overturned, rewrite the passage and
  note the wrong turn if it could be repeated.
