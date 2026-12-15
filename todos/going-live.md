# going-live: reelbarrow runs on a schedule, and files what the gate passes

## Opening prompt

> Make reelbarrow a scheduled command rather than a service: a Kubernetes
> CronJob that runs `reelbarrow file` over every manifest, then dry run
> turned off so that each automatic plan is filed. Read
> `todos/going-live.md`, then *The service* and *Confidence* in
> `docs/design.md`, and `docs/usage.md`. Check every automatic plan with
> Will before the switch. The deployment's half is in the deployment
> repository, which has its own rules for changing it.

## Why

Will, 2026-12-14, re-assessing the roadmap once the corpus replayed:

> reelbarrow staying as a CLI tool may be perfectly sufficient. I think we
> can go pretty far with just that, and pinning down each new hard case
> that comes in - expanding reelbarrow to handle it.

> So the inbox isn't really necessary. It's a way of manually handling
> what hasn't been solved for yet in `reelbarrow` or its sources.

> We could probably suffice with a kubernetes cron job for `reelbarrow`
> for now.

He put this step first (*"I think that sets us up the best for having high
throughput of new cases get filed into the library"*). It replaces four
specs that are now deleted:

- plan-inbox, the long-running service and its SQLite inbox;
- automatic-filing, dry run off inside that service;
- metrics, a `/metrics` endpoint for it;
- review-ui, the page where a person decided a review plan.

What they were for is met another way:

| was | now |
|---|---|
| the inbox, the record of plans not yet carried out | the case folder, `/data/cases`, which already keeps a case for every plan made, each with its gate and its checks' sentences |
| replanning when a basis changes | every run plans every manifest again; plan-cache makes that cheap |
| the review UI | none. A plan that isn't automatic stays unfiled: it is a hard case, solved by a new rule or by a source learning the disc, after which a later run files it. On cases nothing seems to decide, Will said (2026-12-14): *"these are just another form of hard cases that we will eventually solve for. No reason to decide now"* |
| `/metrics` and its alerts | the CronJob's last success, which the cluster already measures; the exporter's liveness, alerted on in its own deployment |

A visual explorer of the unfiled cases may come later as a separate
service that reads the case folder (*Future work*, in the design). Nothing
here builds toward it beyond keeping `case.schema.json` the contract.

## Scope

### In this repository

- **`serve` and `reelbarrow.web` removed**, with the `/healthz` probe and
  `REELBARROW_DATA_DIR`, which nothing reads. `image-smoke.sh` instead
  runs `reelbarrow plan` in the built image over a fixture's manifest and
  share, or whatever smaller command proves the image runs, if a fixture
  can't be laid out there. The README, `docs/usage.md`, and
  `docs/architecture.md` lose the web UI.
- **Nothing left: a manifest whose files are all gone.** Every run plans
  every manifest, so once a film is filed its manifest is planned again
  every run. Today that plan is review: job 34's fails four checks
  (`recorded paths`, `completed folder`, `runtime`, and `raw copy`), its
  files having left `import/` (E62). Left so, every film filed would join
  the review plans, and the hard cases would be lost among the finished.
  So a manifest none of whose files is left on the share plans **nothing
  left**: gate automatic, no operations, and a passing check that says
  why. It widens what `stages.join.nothing_to_file` does for a failed
  job's empty folders to any manifest, whatever its state. A plan with no
  operations can't change the library, so it is safe to pass: a share
  that only seemed empty is planned again, in full, by the next run that
  sees the files. Agreed with Will, 2026-12-14, over a fourth gate and
  over rewriting job 34's old filing record as a case.

  What the run finds decides how the check reads:

  | the run finds | plan |
  |---|---|
  | a carried-out case of this manifest, the same manifest hash | nothing left: **filed** |
  | a carried-out case, the manifest changed since | review: a manifest that changed after filing is evidence the filing was wrong (*The manifest*) |
  | a carried-out case whose `result` is `incomplete` | review, naming it |
  | no carried-out case, and every file gone | nothing left: **gone**, with no record of where. Job 34 is one: filed on 0.7.1, before the case, its filing record (`filing-arm-34-178993082181.json`) stays in its film's `raw/` folder as history |
  | some files gone, some not | review, as now |

  - **Where the case is found: the case folder alone.** Carrying a plan
    out rewrites its case there with its `result` (*The case folder*, in
    the design). The gatherer lists `<case dir>/<source>-<id>/`, the
    manifest's own folder, which costs one listing on `/data` and nothing
    on the share. There is no fallback to the library's copy (Will,
    2026-12-14): without the case folder, a filed unit plans **gone**,
    which is still nothing left and buries nothing.
  - **The planner is given the carried-out cases naming its manifest**,
    as evidence: each one's `result` and manifest hash. The case records
    them, so replay answers them.
  - **`file` and `plan` list nothing-left plans apart**, counted by
    reason, not among the automatic plans that do something.
  - **A failed job's empty folders** plan as they do now: their deletion
    is its operations. Once deleted, the next run finds nothing left,
    as the corpus' ten such plans already do.
  - **"Nothing left" is the general outcome for dead-end manifests**, so
    old, failed, and abandoned jobs whose output has gone stop being
    planned for review, and the review plans are the hard cases.
- **Exit statuses, so that a failed run means something.** As they stand
  (`docs/usage.md`): 1 where a manifest was left unplanned or a filing
  didn't succeed, 2 where a setting is missing, 0 otherwise. A review plan
  isn't a failure, and stays so. Check that a provider that is down for
  one run fails that run, and that the next run plans the manifest again.
  That is the error policy for now: *A service that doesn't answer is not
  an answer*, in the design, with the next run as the retry.
- **One run at a time, without a lock** (Will, 2026-12-14: *"No
  locking"*). The CronJob forbids overlap. A run started by hand beside it
  isn't stopped by that, and two `file` runs could both pass one plan's
  basis check within the seconds its sidecars take to render, then both
  edit the same transcode. So while filing is live, a run by hand is
  `plan`, which changes nothing in the library, or the CronJob is
  suspended first. `docs/usage.md` says so where it says how to run a
  branch's code.
- **Running a branch's code in the cluster.** *Running a branch's code in
  the pod*, in `docs/usage.md`, does `kubectl exec deploy/reelbarrow`, and
  there is no Deployment left to exec into. Write its replacement: a
  one-off pod from the CronJob's template that sleeps, read-only on the
  share whatever the CronJob's mount is.

### In the deployment repository

- **The Deployment replaced by a CronJob** that runs `reelbarrow file`:
  daily, `concurrencyPolicy: Forbid`, `backoffLimit: 0`, and a few
  finished Jobs kept so their logs can be read. Daily, because until
  plan-cache is built each run reads every byte of every transcode (35
  minutes for the 123 manifests on 2026-12-14). Will, 2026-12-14: *"given
  that filing is very io intensive until the `plan-cache` spec lands,
  let's have it only run daily. And the later spec can increase the
  cadence to hourly."* Schedule it at night, when nothing is ripping or
  streaming. The same environment, secrets, and
  `REELBARROW_CASE_DIR=/data/cases` as the Deployment.
- **The data volume.** Check how the Deployment's `/data` is provisioned
  (access mode and node), and that a Job's pod can mount it wherever it is
  scheduled.
- **The alert**: the CronJob's last successful run, from kube-state-metrics'
  `kube_cronjob_status_last_successful_time`, older than two days, so a
  single failed night alerts by the next evening. plan-cache shortens it
  with the cadence. It
  covers a run that fails and a run that never starts. Match how the
  deployment's other scheduled jobs are alerted on.
- **The exporter's liveness, alerted on in its own deployment** (Will,
  2026-12-14). A reelbarrow run can't tell a dead exporter from no new
  discs: it plans the manifests there are, and succeeds. And the exporter's
  container staying up doesn't mean it works, since a pass that fails (an
  ARM upgrade dropping a column it reads) logs and tries again. Its
  `exporter.json`'s `passed_at` is the measure (*Liveness*, in
  `docs/exporter.md`): older than two intervals means stopped or failing.
  How the deployment alerts on it (a probe on the sidecar reading the
  file, or its logs) is the deployment repository's to choose.

### The switch

The pre-filing corpus is captured (E61, `captures/corpus-2026-12-14/`),
since filing empties the folders a case is planned from. Before the
switch:

1. **The CronJob in dry run** for at least a day, its cases compared with
   the corpus by `reelbarrow replay`: every case `same`, apart from
   manifests new since.
2. **Every automatic plan listed and checked with Will.** The corpus
   replayed on 0.10.1 has 35 of 123 automatic:
   - **10 films**: *Across the Spider-Verse* (job 121), *The Polar
     Express* (25), *The Great Race* (29), *Meat Loaf: Three Bats Live*
     (43), *The Sandlot* (47), *Pale Rider* (55), *Memphis Belle* (56),
     *Fievel Goes West* (62), *When Worlds Collide* (68), and *Downton
     Abbey* (79).
   - **15 failed jobs** whose plans only delete their empty folders.
   - **10 failed jobs** with nothing left to delete, whose plans have no
     operations.

   On 0.7.1, Will said of the five films outside the fixtures table that
   planned automatic: *"this outcome is interesting - we'll use it in
   future phases."* This is that phase.
3. **Live in three steps** (Will, 2026-12-08, for the failed jobs'
   deletions, here for every plan): a dry run, then one representative unit
   by `reelbarrow file <manifest>`, then the CronJob. Before the first
   step, check that the media dataset's snapshots are current.
4. **One commit** in the deployment repository sets `REELBARROW_DRY_RUN` to
   `"false"` and drops `readOnly` from the video mount.
   `REELBARROW_CASE_DIR` must stay set, or a deletion keeps no case (*The
   case folder*, in the design).

## Done when

Measured on the share and in Plex, not read from reelbarrow's report:

- Each of the 10 films is visible in Plex without a manual scan. Each
  plays, and its extras are under the film.
- Each film's `raw/` holds the right disc with `disc.json`, and each case,
  `reelbarrow-<hash>.json` in the film's folder, is the same bytes as the
  case folder's copy.
- `completed/movies/` holds nothing of those jobs, and *The Polar
  Express*' raw folder is where *Target layout* puts it.
- Each failed job's empty folders are gone, and its case in `/data/cases`
  records what was done.
- The next run plans each of those units nothing left, the films as
  filed, and none of them for review. Job 34 plans nothing left, gone.
- The CronJob's runs since the switch all succeeded. Its alert was made to
  fire once by suspending the CronJob, and then cleared. The exporter's
  alert was made to fire once by stopping it, and then cleared.
- A branch's code ran against the share by the new *Running a branch's
  code* recipe.
