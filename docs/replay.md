# Replay

`reelbarrow replay` plans cases again on the code it runs, from their
recorded inputs alone, and reports what changed. A case is reelbarrow's
one file of a unit of work: what the planner was given, the plan it made,
and what carrying it out did (*The service*, step 7, in the
[design](design.md)). The case folder, `REELBARROW_CASE_DIR`, keeps one for
every plan made, so a corpus of cases outlives the share it was planned
against. Filing moves and edits a job's files, so a filed job can't be
planned again from the share.

```bash
reelbarrow replay [path ...] [--baseline <file>] [--json] [--all] [--brief] [--export <dir>]
```

Each path is a case file, or a folder searched for them
(`reelbarrow-<hash>.json`, and a fixture's `reelbarrow.json`). With no path
it reads `REELBARROW_CASE_DIR`, and fails if that is unset. Replay needs no
token, asks no provider, and reads and writes nothing on the share.

## Planning a case again

Each question the planner asks is answered from the case:

- **TMDB and TheDiscDB** answer from the case's `replies`.
- **The library** answers which of its folders hold the film from the
  basis's `library.films`. A path's state comes from the basis's `paths`.
  A path under a folder recorded absent is absent, since a file can't
  exist inside a folder that didn't. A path in a folder for this film,
  where the recorded answer held none, is absent too.
- **A question the case can't answer** fails the case as `unanswerable`,
  naming what was asked. That is how a rule wanting new input shows up,
  and it is reported, never guessed.

An answer is replayed as recorded, so a change to how a client answers
(TMDB's trimming, or `library.holds_film`) is tested in that client's own
unit tests, not here.

## What it compares with

- **By default, the plan recorded in the case**, made by the code that
  captured it. That shows everything changed since capture, including every
  pull request merged since.
- **With `--baseline <file>`, the plans of an earlier `replay --json` run**
  of the same cases, matched by each case's hash. Made at a branch's merge
  base, it shows only what the branch changes. A baseline is compared with,
  never filtered by: where main changed a detail from A to B and the branch
  to C, the report shows B → C.

Checks are matched by rule and path. Operations are matched by the fields
that name what each acts on:

| operation | matched by |
|---|---|
| `edit` | its `path`, the copy as ARM left it |
| `rename` | its `source` |
| `write` | its `sidecar`, then the artwork's `kind` or the file's name |
| `make_folder`, `delete_folder`, `delete_file` | its `path` |

Where exactly one operation of a kind is left unmatched on each side, the
two are one changed operation. Otherwise an unmatched operation is reported
removed and added, so a matching that fails makes a change noisier and
never hides it. The longest run of matched operations in the same order on
both sides is kept. Every other matched operation is reported moved, with
its old and new positions. **`same`** is decided only by the two plans
being equal as canonical JSON: matching explains a difference and can't
make one.

## Classes

Each case is in exactly one, tested in this order, so the counts add up:

| class | the case | why it matters |
|---|---|---|
| **failed** | couldn't be planned again: unreadable, the planner raised, or `unanswerable` | the corpus has a hole |
| **gate to automatic** | was review or hold, and is automatic | a new automatic decision: the goal of a rule, or a misfile, and only a check tells which |
| **gate from automatic** | was automatic, and is review or hold | automation lost, at the cost of a person's time |
| **plan changed** | anything else differs: a check, an operation, its order, or the basis. Review to hold is here, since neither files | the expected result of improving a rule |
| **same** | nothing differs | |
| **new** | with `--baseline`, a case the baseline doesn't hold | not compared |

The exit status is 1 when any case is `gate to automatic` or `failed`, and 0
otherwise.

## The report

The 5-minute experiment, with classify's `FEATURE_LENGTH` lowered from 40
minutes to 5, replayed against Downton Abbey's fixture. `C` stands here
only for `import/automatic-ripping-machine/completed/movies/Downton-Abbey
(2019)`:

```
replay: 1 case on reelbarrow 0.10.0 (checkout 4f1c2ab), against each case's recorded plan
  gate to automatic      0
  gate from automatic    1
  plan changed           0
  same                   0
  failed                 0

arm 79-179276153586  automatic → review
  from          tests/fixtures/bluray-film-extras-labelled/reelbarrow.json
  written by    0.9.0, planned 2026-11-10T11:59:00Z, not carried out

  checks
    C/extras/title_76.mkv
      extra             ok → FAIL
                        7.4 min: its video unlike any other title's, and shorter than a film's 40 min
                     →  7.4 min: as long as a film, so perhaps another cut or another work
    - labels            the extra: Featurette 'Upstairs Cast' for 01227.mpls
    - matroska          Matroska, so it can carry its identity
    …
    (3 more copies' checks changed alike: title_77.mkv, title_80.mkv, title_83.mkv)

  operations            30 of 40 no longer planned: 8 edits, 11 renames, 4 make folders, 3 writes, 4 deletes
    - edit              C/extras/title_76.mkv
    …
      basis             18 paths removed
```

- **The header** names the version, the commit where replay runs from a
  checkout (read from `.git`, without running git), and what each plan is
  compared with.
- **A block** is listed for each case in `gate to automatic`, then `gate
  from automatic`, then `plan changed`. Cases that came out `same` are only
  counted, unless `--all` is given. Failures come last, one each, with
  the file read.
- **Checks** come before operations: those about the whole plan first, then a
  group for each path with a change. A changed check shows old above `→
  new`, and `ok → FAIL` or `FAIL → ok` where it turned. An added check is
  `+`, and a removed one `-`. Of several copies changed alike, the first is
  printed in full, and a line names the rest.
- **Operations** show only a matched one's changed fields, `+` and `-` for
  the unmatched, and an `order` line for those moved. More than 10 added or
  removed are counted by kind first. With `--brief`, only that count is printed.

`--json` writes the structured comparison the report is a view of, whole:
every case, every check and operation with its `change` (`same`, `changed`,
`added`, or `removed`) and `matched_by`, each operation whole on both
sides, the basis by path, and both plans. A failure's `error` has a `kind`
(`unreadable`, `unanswerable`, or `planner_error`), what was `asked`, a
`detail`, and the planner's `traceback`.

## Fixtures

`--export <dir>` writes one case as a fixture. `<dir>/reelbarrow.json` is the
case without `result`, `started`, `finished`, and `steps`.
`<dir>/plan.txt` is its plan as `plan.render` prints it. `<dir>` must be
outside the video root, which the write guard holds. `sidecar_replies` is
kept, so a test can carry the plan out.

Every planner fixture in `tests/fixtures/<situation>/` is these two files,
and `tests/test_replay.py` replays them all: every case `same`, and each
`plan.txt` byte for byte. That is the planner's regression test, so CI
exercises replay, which the corpus can't, since the corpus names the
library. A change to a fixture's plan is a change to what is filed, made
by exporting the fixture again in the change that means it. `plan.txt`
makes its diff readable, in sentences.

Nothing raw is kept. A case holds what the planner reads. Parsing a
provider's or a tool's raw output is tested on its own, against fuller
replies (*Testing*, layer 1, in the design).

## Practices

```
captures/
  corpus-2026-12-14/            a dated folder of case files
    SOURCE                      one line: where it came from
    SHA256SUMS
    arm-34-178993082181/reelbarrow-<hash>.json
  replays/
    corpus-2026-12-14/
      v0.10.0.json              a release tag's run; kept
      4f1c2ab.json              a merge base's; deleted once its branch merges
```

Both are under `captures/`, which git ignores, since a corpus and a replay
name the library's every film. A worktree reaches them by path, as
`../../captures/…` (Will, 2026-12-13: no link into each worktree).

### Capturing

1. **A corpus folder is never edited.** Older cases are read through their
   upgrades, never rewritten.
2. **Checksum twice**: in the pod, and after the copy. `SHA256SUMS` stays
   with the folder.
3. **Pull `/data/cases` into a new corpus** when a new kind of situation
   has been ripped, or the newest pull is old. The case folder only grows,
   so a new pull holds an older pull's cases. Check that by hash, then
   delete the older pull. The pre-filing corpus is kept for good.
4. **Count each pull against the manifest directory.** A finished job with
   no case means something wasn't recorded.

### Baselines

5. **A baseline is named by the code that made it**: a tag or a short
   commit, never `main` or `latest`, which move.
6. **It is made at the branch's merge base**, not main's tip, so only the
   branch's changes show. It is made again after a rebase:

   ```bash
   scripts/replay-baseline "$(git merge-base HEAD origin/main)" ../../captures/corpus-2026-12-14
   reelbarrow replay ../../captures/corpus-2026-12-14 \
     --baseline ../../captures/replays/corpus-2026-12-14/<commit>.json
   ```

   The script takes `src/reelbarrow` at the commit with `git archive`,
   builds it into a zipapp in a temporary folder, and runs it on the
   current environment's Python. It writes
   `captures/replays/<corpus>/<commit>.json`, beside the corpus. A commit
   whose locked dependencies differ from the environment's stops the
   script, which says so. A commit from before replay existed can't make a
   baseline.
7. **A release's baseline is kept**, since what that release changed is
   measured from it. A merge base's is deleted once its branch merges.

### Developing and merging

8. **Every `gate to automatic` is checked**, whatever the gate's rules say.
   Will, 2026-12-13: *"It is also potentially exactly what we're building
   for"*. It is either a rule's goal or a misfile, and only a check tells which.
   Check each against its case first: the plan's evidence, its TMDB match,
   runtimes, pairing, and labels usually settle it. Go to the media (on
   the share or the held snapshot) only when they can't.
9. **Each newly handled situation is exported as a fixture**, named for the
   situation, in the same pull request.
10. **A pull request gives only the corpus's date, the baseline's commit,
    and the counts.** No job ids and no titles. Will, 2026-12-13: *"I'd
    rather not too much of my families media choices be publicly
    published."* The case-by-case account is given in the session, before
    Will approves the merge.
11. **An `unanswerable` case means a rule reads something no case
    recorded.** The new input is captured with the rule that reads it, and
    old jobs are measured from a read-only clone of the held snapshot
    (*Testing*, layer 3, in the design).

### Health

12. **When a feature pull request is ready to merge**, the newest corpus is
    replayed without a baseline. `failed` must be 0, or explained in the
    session. That is also how a schema upgrade is proven: every older case
    still loads. A release pull request depends only on CI (Will,
    2026-12-13: *"Ideally the release PRs only have CI checks and don't
    depend on my local environment."*). The fixtures' replay is CI's part.
