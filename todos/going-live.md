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
| `/metrics` and its alerts | the CronJob's last success, which the cluster already measures |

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
- **A filed unit is known as filed.** Every run plans every manifest, so
  once a film is filed its manifest is planned again every run. Today that
  plan is review: job 34's fails four checks (`recorded paths`, `completed
  folder`, `runtime`, and `raw copy`), its files having left `import/`
  (E62). Left so, every film filed would join the review plans, and the
  hard cases would be lost among the finished. How it is told, proposed:
  - **The evidence is a carried-out case's outcome.** Carrying a plan
    out rewrites its case with its `result`, `filed` or `incomplete`,
    beside the unit's `source` and `id` and its manifest's hash
    (`plan.basis.manifest_sha256`). The case is written in two places:
    into the film's folder in the library, and over the plan's file in
    the case folder (*The case folder*, in the design).
  - **The case folder first** (Will, 2026-12-14: *"part of that outcome
    should be whether something was successfully filed. As a fall-back,
    we can also check the contents of the case file in the library."*).
    The gatherer reads `<case dir>/<source>-<id>/`, the manifest's own
    folder, so finding it costs one listing on `/data` and nothing on the
    share. A case there with a `result` is the unit carried out.
  - **The library as the fallback**, for a filed unit whose case the case
    folder doesn't hold: a case folder unset, or lost, or its rewrite
    after filing failed (`its case isn't kept`, in the report). The
    library's copy is the authority, since it is the one in the share's
    snapshots. It is read only where the case folder holds no carried-out
    case **and** the manifest's recorded paths are gone from `import/`,
    which is how a filed unit looks. A unit not yet filed still has its
    files, so the library isn't read for it every run. Only the film's
    folder is read, never the whole library (Will, 2026-12-14). Which
    folder that is comes from the plan that filed it:
    - **Where the case folder holds that plan's case without its
      outcome** (the rewrite failed), its operations name the folder
      (`executor.case_folder`).
    - **Otherwise**, from the manifest's identity: the library's
      existing question, which of its folders hold this film by name or
      TMDB id (`Library.film_folders`). The replan can't name the folder
      itself, since with its files gone it stops before lay out.

    Then the gatherer keeps the cases in that folder whose `source` and
    `id` are the manifest's. A manifest whose identity was corrected in
    ARM after filing names another film's folder and finds nothing, so
    it plans review on its missing files. That is the outcome *The
    manifest* asks for, since a corrected identity is evidence the
    filing was wrong.
  - **The planner is given the carried-out cases naming its manifest**,
    as evidence: each one's path, where it was found (the case folder or
    the library), its `result`, and its manifest hash. The basis records it as
    the library's answer, as it does `film_folders`, so replay answers it
    and the executor asks it again.
  - **Join decides it first.** A case whose `result` is `filed`, of the
    same manifest hash, makes the plan a filed one: a passing `filed`
    check, gate automatic, and no operations, which `file` and `plan`
    print as `filed`, not with the automatic plans that do something.
    A fourth gate, `filed`, is the alternative: plainer to read, but a
    new value for `Gate`, the case's schema, and replay's classes. Settle
    which with Will. A case of another manifest hash goes to review, since a
    manifest that changed after filing is evidence the filing was wrong
    (*The manifest*). A case whose `result` is `incomplete` goes to
    review, naming it.
  - **A failed job's deletions need none of this.** Its folders are gone,
    so its next plan finds nothing left and is already automatic with no
    operations, as the corpus' ten such plans are.
  - **Job 34 has no case.** It was filed on 0.7.1, which wrote a filing
    record, in its film's
    `raw/THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}/` folder as
    `filing-arm-34-178993082181.json`, before the case
    replaced it. It is the only one, and neither the case folder nor the
    library's fallback finds it. Either the fallback also reads a
    `filing-<source>-<id>.json` by its name, or job 34 is left planning
    review. Agree with Will.
- **The exporter's liveness checked by the run.** Without it, a dead
  exporter looks like no new discs, and no alert can fire. `reelbarrow
  file` reads `exporter.json` from the manifest folder, as *Reading the
  manifests* in `docs/exporter.md` says. Where its `passed_at` is older
  than a setting (proposed: 10 minutes, twenty of the exporter's
  intervals), the run plans as usual and exits non-zero, naming the age.
  A missing `exporter.json` is the same failure.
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
  covers a run that fails, a run that never starts, and, through the check
  above, the exporter. Match how the deployment's other scheduled jobs are
  alerted on.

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
- The next run plans each of those units as filed, and none of them for
  review.
- The CronJob's runs since the switch all succeeded. The alert was made to
  fire once by stopping the exporter, or by suspending the CronJob, and
  then cleared.
- A branch's code ran against the share by the new *Running a branch's
  code* recipe.
