# going-live: reelbarrow runs on a schedule, and files what the gate passes

## Opening prompt

> Make reelbarrow a scheduled command rather than a service: a Kubernetes
> CronJob that runs `reelbarrow file` over every manifest, then dry run
> turned off so that each automatic plan is filed. Read
> `todos/going-live.md`, then *The service*, *The manifest*, and
> *Confidence* in `docs/design.md`, and `docs/usage.md`. It builds on
> the planner's needs loop (`reelbarrow.gather`, in
> `docs/architecture.md`).
> Check every automatic plan with Will before the switch. The
> deployment's half is in the deployment repository, which has its own
> rules for changing it.

## Where it stands (2026-12-16)

This repository's half is built on branch `going-live`, rebased on `main`
after planner-needs (#66), and in review:

- `serve`, `reelbarrow.web`, `REELBARROW_DATA_DIR`, and the `fastapi`
  and `uvicorn` dependencies, removed.
- The image runs `reelbarrow file`, and its smoke test dry-runs a fixture.
- Nothing left, with `CarriedOut` and `FilingEvidence` answered by the
  case folder (`answerers.CaseFolderAnswers`), and in replay by the case's
  recording and the filing's case beside it.
- The tests for a provider down for one run, and a planner bug.
- The docs, the one-off pod for a branch's code among them.

The deployment's half has not been started.

## Decided 2026-12-15

Will answered the session's questions; each section below holds the
decision in place. In brief:

| question | decision |
|---|---|
| how nothing-left plans read and are listed | as the examples under *Nothing left*: *"Those look right."* |
| how the planner learns of carried-out cases | as evidence, a need the case records among its answers: *"Sounds reasonable."* |
| a manifest that changes after filing | decided by replay, through needs, not by its hash (*A changed manifest*) |
| needs | built in full first, as planner-needs (retired) |
| reelbarrow's alert | the deployment's existing `CronJobNotSucceeding`, at its daily budget of 26 hours: *"26 hours is fine."* |
| the exporter's liveness | a CronJob that checks `exporter.json`: *"That exporter liveness check sounds fine."* |
| when it runs | 03:00 America/Denver: *"Sounds fine."* |
| the image's command | `reelbarrow file`, the smoke test a dry run over a fixture: *"great."* |
| the corpus | taken again on the new code: *"Okay, I accept taking a new corpus."* |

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
  `REELBARROW_DATA_DIR`, which nothing reads. Done on the branch. The
  README, `docs/usage.md`, `docs/architecture.md`, `docs/releasing.md`,
  `docs/exporter.md`, and `AGENTS.md` lose the web UI.
- **The image runs `reelbarrow file`.** Its `CMD` is `reelbarrow file`,
  and `EXPOSE 8000` goes. `compose.yaml` becomes a one-shot example, run
  from cron or a systemd timer. `image-smoke.sh` runs the image's own
  command with the `failed-before-any-folder` fixture's manifest
  mounted, with no network and nothing set but the two keys, and checks
  that it exits 0 and its first line is `Dry run: every change is
  refused.` (Will, 2026-12-15: *"great."*). The exporter's container
  already sets its command, so it is unaffected.
- **Nothing left: a manifest whose files are all gone.** Every run plans
  every manifest, so once a film is filed its manifest is planned again
  every run. Today that plan is review: job 34's fails four checks
  (`recorded paths`, `completed folder`, `runtime`, and `raw copy`), its
  files having left `import/` (E62). Left so, every film filed would join
  the review plans, and the hard cases would be lost among the finished.
  So a manifest none of whose files is left on the share plans **nothing
  left**: gate automatic, no operations, and a passing check, a new rule
  `nothing left`, that says why. It widens what `stages.join.nothing_to_file` does for a failed
  job's empty folders to any manifest, whatever its state. A plan with no
  operations can't change the library, so it is safe to pass: a share
  that only seemed empty is planned again, in full, by the next run that
  sees the files. Agreed with Will, 2026-12-14, over a fourth gate and
  over rewriting job 34's old filing record as a case.

  What the run finds decides how the check reads:

  | the run finds | plan |
  |---|---|
  | a carried-out case of this manifest, the same manifest hash | nothing left: **filed** |
  | a carried-out case, the manifest changed since, and the filed case planned again with today's manifest gives the same plan | nothing left: **filed** (*A changed manifest*) |
  | a carried-out case, the manifest changed since, and the filing would differ | review, naming what would change: evidence the filing was wrong (*The manifest*) |
  | a carried-out case whose `result` is `incomplete` | review, naming it |
  | no carried-out case, and every file gone | nothing left: **gone**, with no record of where. Job 34 is one: filed before the case folder held filings, its case, `reelbarrow-aiunsasalzap.json` (schema 1, 0.10.0), stays in its film's folder as history |
  | some files gone, some not | review, as now |

  How each reads, agreed with Will on 2026-12-15 (*"Those look
  right."*):

  ```
  arm 34-178993082181: automatic
    ok   nothing left  gone: no file of the job's is on the share, and no case records carrying it out
  arm 121-…: automatic
    ok   nothing left  filed: case reelbarrow-abcdefghijkl carried this manifest out, filed 2026-12-16 10:04 UTC
  arm 121-…: review
    FAIL nothing left  case reelbarrow-abcdefghijkl filed it 2026-12-16 10:04 UTC, and the manifest has changed since: evidence the filing was wrong
  arm 121-…: review
    FAIL nothing left  case reelbarrow-abcdefghijkl was carried out incomplete, 2026-12-16 10:04 UTC
  ```

  The review sentence for a changed manifest names what the filing would
  now do differently, from replay's comparison of the two plans.

  In the 2026-12-14 corpus, 16 manifests have nothing left and so ask the
  case folder. Fifteen plan nothing left, gone:

  - the 10 failed jobs with no folders, which plan automatic with no
    operations today;
  - job 26, a failed job whose recorded folder is gone;
  - jobs 13 and 14, music discs with no folders;
  - job 34;
  - job 5, *The Rescuers*: a succeeded job whose completed folder is
    there and holds only an empty `extras/`. Its folders stay, since the
    plan does nothing. Deleting a succeeded job's empty folders is a rule
    no spec has asked for yet.

  The fifteenth is job 119, which stays in review, since the share won't
  say what its raw folder `Field of Dreams ` holds.

  The 15 failed jobs with empty folders still plan their deletions, and
  don't ask.

  - **Where the case is found: the case folder alone.** Carrying a plan
    out rewrites its case there with its `result` (*The case folder*, in
    the design). The gatherer lists `<case dir>/<source>-<id>/`, the
    manifest's own folder, which costs one listing on `/data` and nothing
    on the share. There is no fallback to the library's copy (Will,
    2026-12-14): without the case folder, a filed unit plans **gone**,
    which is still nothing left and buries nothing.
  - **The planner is given the carried-out cases naming its manifest**,
    as evidence, through a need, `CarriedOut(source, id)`, asked only by
    a manifest with nothing left on the share. Its answer is each
    carried-out case's hash, `result`, `finished`, and manifest hash. The
    case records it among its answers, as every answer, so replay answers
    it. Will, 2026-12-15: *"Sounds reasonable."*
  - **`file` and `plan` list nothing-left plans apart**, counted by
    reason, not among the automatic plans that do something. They are
    printed in full only with `--json`. The text ends with a line:

    ```
    Nothing left: 12 filed (arm 25, arm 29, …), 31 gone (arm 1, arm 4, …).
    ```

    `file` doesn't hand them to the executor, since they have nothing to
    do.

  #### A changed manifest, decided by replay

  A manifest's hash is of its content as reelbarrow reads it: the
  manifest model ignores fields it doesn't know and leaves out what was
  never recorded. The hash still changes on three kinds of change:

  - a value changing, such as a title corrected in ARM, which is what
    the rule in *The manifest* is for;
  - a field the running reelbarrow reads appearing. The exporter and the
    reader ship in one image, so every filed film's manifest gains it on
    the release that adds it;
  - a field's value becoming recorded where it was left out.

  Compared by hash, the second would send every filed film to review on
  such a release. Will, 2026-12-15: *"This is annoying. What options do
  we have?"* The options weighed:

  - a field-by-field comparison of the fields recorded in both;
  - a list of the fields the filing rests on;
  - a version bumped with each manifest field added, comparing only
    within one, which goes blind on exactly the release most likely to
    change something.

  Then Will asked: *"Can we utilize replay in some way?"* That is what
  is built. The question that matters isn't whether the manifest changed
  but whether today's manifest would have filed differently. So, where a
  filed case's manifest hash differs from today's:

  1. A second need, `FilingEvidence(hash)`, loads that case's evidence from
     the case folder. It is asked only then, so a normal run reads no
     more than one listing of `/data` per finished unit. Asked about
     limiting the replans, Will said: *"could we limit the scenarios in
     which we need to make this call?"*
  2. The planner plans the filed case's evidence twice on today's code:
     with the manifest the case recorded, and with today's in its place.
     The case's analysis, replies, and library answers are used for
     both. Nothing is asked of a provider or the share. The planner plans
     from evidence alone, so this is the filed case's evidence with
     today's manifest in place, planned by the gatherer's loop over the
     case's own recording.
  3. The two plans equal, apart from the basis's manifest hash: nothing
     left, **filed**. They differ, or the second can't be made because it
     asks something the case never recorded: **review**, naming the
     difference.

  Both plans are made on today's code, not compared with the plan the
  case recorded, so a release's new rule alone never sends a filed film
  to review. Whether filed films meet today's rules is
  [library-conformance](library-conformance.md)'s.

  The case records the `FilingEvidence` answer by the filing's case's
  hash, not a copy of its evidence, as the design says of evidence too
  large to copy (*The planner's structure*). Replay resolves the hash in
  the same `<case dir>/<source>-<id>/` folder, checking the file's
  content against its name, and `replay --export` copies that case
  beside the fixture. `CarriedOut`'s answer, each `Filing`, is recorded
  inline: a case's outcome isn't hashed, so its name can't vouch for it.
  Will, 2026-12-16, on whether four new types were needed, accepted two
  needs and one answer row: `CarriedOut` with `Filing`, and
  `FilingEvidence`, renamed from `FiledCase` so the two read as what they
  ask.

  After such an exporter release, step 2 runs for every filed film on
  every run, since the filed case never changes. Each is a small read
  and milliseconds of planning. [plan-cache](plan-cache.md) answers it
  from the case already planned with the same evidence.

  The design's rule in *The manifest* becomes: a manifest whose change
  would have changed the filing goes to review.
  - **A failed job's empty folders** plan as they do now: their deletion
    is its operations. Once deleted, the next run finds nothing left,
    as the corpus' ten such plans already do.
  - **"Nothing left" is the general outcome for dead-end manifests**, so
    old, failed, and abandoned jobs whose output has gone stop being
    planned for review, and the review plans are the hard cases.
- **The loop that stops**: planner-needs' guards (a repeated pass, a
  need asked again, and the pass cap) leave a manifest unplanned, and the
  run exits 1, so a planner bug fails the night's run and alerts.
- **Exit statuses, so that a failed run means something.** As they stand
  (`docs/usage.md`): 1 where a manifest was left unplanned or a filing
  didn't succeed, 2 where a setting is missing, 0 otherwise. A review plan
  isn't a failure, and stays so. Check that a provider that is down for
  one run fails that run, and that the next run plans the manifest again.
  That is the error policy for now: *A service that doesn't answer is not
  an answer*, in the design, with the next run as the retry. So one
  provider's bad minute alerts the next morning, and Will accepted that
  with the alert's budget.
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

Its spec is `todos/video-library-ingest.md` there. Its rules: work on a
branch in a worktree, reviewed by a pull request against a frozen
`review/<slug>-base` (`review-open`), and merged to `main` to deploy
(`deploy`). That spec's *Alerting* and *Secrets* sections still describe
the metrics and review-ui steps this one replaced, and are rewritten here.

- **The Deployment replaced by a CronJob** that runs `reelbarrow file`:
  daily, `concurrencyPolicy: Forbid`, `backoffLimit: 0`, and a few
  finished Jobs kept so their logs can be read. The Service and the
  Ingress (`reelbarrow.immortalkeep.com`) go with it.
- **Before the Deployment is deleted**, take stock of what dies with it,
  as the deployment's `docs/kubernetes.md` asks. Both claims stay:
  `reelbarrow-pvc` is the CronJob's `/data`, and `video-reelbarrow-pvc`
  its `/video`. Neither belongs to the Deployment, so neither is pruned. Daily, because until
  plan-cache is built each run reads every byte of every transcode (35
  minutes for the 123 manifests on 2026-12-14). Will, 2026-12-14: *"given
  that filing is very io intensive until the `plan-cache` spec lands,
  let's have it only run daily. And the later spec can increase the
  cadence to hourly."* It runs at **03:00 America/Denver**, by the
  CronJob's `timeZone`, after ARM's evening rips and after K8up's 01:00
  UTC backup of `apps` (Will, 2026-12-15: *"Sounds fine."*). The same
  environment, secrets, and `REELBARROW_CASE_DIR=/data/cases` as the
  Deployment, and the same uid, `fsGroup`, and read-only video mount.
- **The data volume, checked 2026-12-15.** `reelbarrow-pvc` is a
  `ReadWriteOnce` `openebs-hostpath` claim whose volume is pinned to
  `piraeus-worker-0` by node affinity. A Job's pod is scheduled there by
  that affinity, and a second pod on the same node can mount it beside
  the first, which the one-off pod for a branch's code relies on.
  K8up's backup of it still runs with no pod mounting it: in K8up
  v2.16.0's source (`operator/backupcontroller/executor.go`), a RWO
  claim no pod mounts takes its node from its volume's node affinity.
  Confirm it after the switch from the next night's snapshot of
  `/data/reelbarrow-pvc`.
- **The alert** is the deployment's existing `CronJobNotSucceeding`,
  keyed on the schedule: a daily CronJob falls in its 26-hour catch-all,
  so a single failed night alerts the next morning. That replaces the two
  days first asked for (Will, 2026-12-15: *"26 hours is fine."*).
  `CronJobHasNeverSucceeded` covers a CronJob that never succeeds after
  it is made. No new rule. plan-cache's hourly schedule moves it into the
  3-hour bucket by itself.

  Both rules skip a suspended CronJob (`unless ... kube_cronjob_spec_suspend
  == 1`), since beets-import is suspended for good. So **suspending the
  CronJob can't make its alert fire**, as this spec first said. Make it
  fire with a run that fails instead: point the CronJob at a missing
  token for a night, or lower the threshold for a test.
- **The exporter's liveness, alerted on in its own deployment** (Will,
  2026-12-14). A reelbarrow run can't tell a dead exporter from no new
  discs: it plans the manifests there are, and succeeds. And the exporter's
  container staying up doesn't mean it works, since a pass that fails (an
  ARM upgrade dropping a column it reads) logs and tries again. Its
  `exporter.json`'s `passed_at` is the measure (*Liveness*, in
  `docs/exporter.md`): older than two intervals means stopped or failing.

  It is a CronJob in ARM's namespace, every 15 minutes, on reelbarrow's
  image and image policy. It reads `exporter.json` through
  `video-arm-pvc`, read-only, and exits 1 where `passed_at` is more than
  two minutes old or the file can't be read. `CronJobNotSucceeding`'s
  sub-hourly budget then alerts after 90 minutes of failure, as the
  deployment's `cloudflare-ddns-record-check` does for DNS (Will,
  2026-12-15: *"That exporter liveness check sounds fine."*). A probe on
  the sidecar was turned down: readiness failing would mark ARM's whole
  pod unready and drop its web UI from the Service, and liveness would
  only restart a sidecar whose fault is usually ARM's schema.

  Stopping the exporter to make its alert fire rolls ARM's pod, which
  kills any rip, so do it while ARM is idle.

### Measured (2026-12-16)

The branch (`b77cabf`'s planner, as a zipapp checksummed in the pod and
after the copy) ran `plan` over all 125 manifests in the deployed pod,
with an empty case folder in `/tmp`, beside the deployed 0.10.1's cases
in `/data/cases`. It exited 0, with nothing left unplanned. By each
unit's gate:

| 0.10.1 | the branch | units |
|---|---|---|
| automatic | automatic | 25, every one's operations the same |
| automatic | nothing left, gone | 10, the failed jobs with no folder |
| review | nothing left, gone | 5: jobs 5, 13, 14, 26, and 34 |
| review | review | 83, job 119 among them |
| none | review | 2, ripped since 0.10.1's run |

Its last line: `Nothing left: 15 gone (arm 10, arm 11, arm 12, arm 13,
arm 14, arm 20, arm 24, arm 26, arm 32, arm 34, arm 37, arm 4, arm 5, arm
81, arm 9).` The case folder held no filing, so none plans filed.

### The switch

The pre-filing corpus is captured (E61, `captures/corpus-2026-12-14/`),
since filing empties the folders a case is planned from. Before the
switch:

1. **The CronJob in dry run** for at least a day. The 2026-12-14 corpus
   is schema 1, which reelbarrow no longer reads (planner-needs), so the
   first dry-run night's cases are the corpus from then on (Will,
   2026-12-15: *"Okay, I accept taking a new corpus."*). Check the
   manifests with nothing left by hand in them: *Nothing left* lists what
   to expect, and the branch's run in the pod measured it (*Measured*,
   below).
2. **Every automatic plan listed and checked with Will.** The corpus
   replayed on 0.10.1 has 35 of 123 automatic:
   - **10 films**: *Across the Spider-Verse* (job 121), *The Polar
     Express* (25), *The Great Race* (29), *Meat Loaf: Three Bats Live*
     (43), *The Sandlot* (47), *Pale Rider* (55), *Memphis Belle* (56),
     *Fievel Goes West* (62), *When Worlds Collide* (68), and *Downton
     Abbey* (79).
   - **15 failed jobs** whose plans only delete their empty folders.

   The 10 failed jobs with nothing left to delete plan nothing left now,
   and are listed apart.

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
  fire once by a run made to fail, and then cleared. The exporter's
  alert was made to fire once by stopping it, and then cleared.
- `/data/reelbarrow-pvc`'s nightly K8up snapshot was taken after the
  Deployment went.
- A branch's code ran against the share by the new *Running a branch's
  code* recipe.
