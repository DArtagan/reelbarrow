# automatic-filing: the service files what the gate passes

## Opening prompt

> Turn dry run off for reelbarrow's service, so that a plan the gate marks
> automatic is filed without a person. Read `todos/automatic-filing.md`, then
> *The service* (*Plans, their basis, and the inbox*) and *Confidence* in
> `docs/design.md`. Confirm the inbox's gates with Will before the switch.

## Why

The service's half of the fourth step in [README](README.md): from here an
automatic plan goes straight to the executor, and only review and hold plans
wait in the inbox. The review UI is never a confirmation step for what the
gate passed (Will, 2026-11-09, agreeing that automatic plans don't wait for
it). Of the fixtures table's automatic rows, *Monte Carlo or Bust!* (job 34)
was filed by first-filing, one deliberate run (E49); this files the other two.

## Scope

- **The basis check.** The executor (step 7 of *The service*) compares a plan's basis
  with the share immediately before its first operation, and when anything
  differs executes nothing and reports `basis_changed`. What remains is the
  service's half: such a report replans the manifest into the inbox.
- **Every film filed is tagged**: the `tag` operation (step 7 of *The
  service*) is in every automatic plan.
- **Automatic plans go to the executor** as the scan makes them. Review and
  hold plans stay in the inbox.
- **Notify**: Pushover "filed", once [review-ui](review-ui.md) exists to link
  to; until then the web UI's inbox is the record.

## The switch, in the deployment repository

The pre-filing corpus is captured (E61, `captures/corpus-2026-12-14/`),
since filing empties the folders it is planned from. It holds a case for
every finished manifest but job 119. Its manifest records a raw folder,
`Field of Dreams `, that ARM never made, and SMB answers a name ending in a
space with `EIO` rather than as absent. Job 119 now plans for review
(`recorded paths`), so the case folder holds its case from the next plan
of it on. The deployment sets `REELBARROW_CASE_DIR` to `/data/cases`, so the
case folder carries the corpus on from there.

Then confirm in the inbox that only *The Great Race* and *The Polar
Express* are automatic, and every other plan review or hold.

**Not true on 0.7.1** (2026-11-30, `reelbarrow plan` over all 105
manifests): neither of those is automatic yet, and five films outside the
fixtures table are. *The Sandlot* (job 47), *Pale Rider* (55), *Memphis
Belle* (56), *An American Tail: Fievel Goes West* (62) and *When Worlds
Collide* (68) each plan automatic, every check passing and each looking
right. Will, 2026-11-30, on first-filing finding them: filing every
automatic plan when no path is given is to stay, *"this outcome is
interesting - we'll use it in future phases."* So this step is to list the
automatic plans and check each one, not to expect two. Among them are
failed jobs' plans that only delete their empty folders (E55); the first
live run of those goes in three steps (Will, 2026-12-08): a dry run, then
one representative unit, then the whole set. Then set `REELBARROW_DRY_RUN` to `"false"`, drop `readOnly` from the
video mount, in one commit. `REELBARROW_CASE_DIR` must still be set:
without it, a deletion keeps no case (*The case folder*, in the design).

## Done when

Measured on the share and in Plex:

- Each of the two is visible in Plex without a manual scan.
- Each `raw/` holds the right disc, with `disc.json`.
- `completed/movies/` holds nothing for those jobs, and *The Polar Express*'
  0.4 GB partial raw, `raw/The-Polar-Express`, is gone.
- Each one's case, `reelbarrow-<hash>.json` in its film's folder, matches
  the share, and the case folder's copy is the same bytes.
- A failed job's empty folders, deleted live, leave their case in
  `/data/cases`, carried out, and nothing new on the share. This is the
  check replay's spec couldn't make while dry run was on.
- A plan whose basis was changed between planning and execution, in a test,
  was replanned and not executed.
