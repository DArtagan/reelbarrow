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

A **corpus** is a dated copy of a case folder, taken from wherever
reelbarrow runs, for replaying on a development machine.

**Principles**

- **A corpus is never edited.** It is evidence of what was planned. A case
  of an older `schema` is read through its upgrade, never rewritten.
- **It is checksummed twice**: where the cases are, and again after the
  copy. The list, `SHA256SUMS`, stays with the corpus, so a corpus can be
  checked again at any time.
- **It is counted against the manifests.** A finished job with no case means
  a plan wasn't recorded, and replay can't show what it can't read.
- **A newer pull replaces an older one.** A case folder only grows, so a
  new pull holds every case an older pull of the same folder held. A
  corpus captured anywhere else is in no later pull, and is kept for good.
  A one-off run, with `REELBARROW_CASE_DIR` pointed at a temporary folder,
  makes one.

**When**

- Before a change of what reelbarrow does to the share, such as turning dry
  run off: the cases planned before it are the record of the share as it
  was.
- When a kind of situation has been ripped that no corpus holds.
- When the newest corpus is older than the work it would measure.

**Steps**

1. **Find the cases.** They are in the folder `REELBARROW_CASE_DIR` names
   where reelbarrow runs. If it isn't set, there is nothing to pull. Set it
   and let the service plan, or make a one-off corpus: run `reelbarrow plan`
   there with `REELBARROW_CASE_DIR` set to an empty temporary folder. In
   dry run, `plan` changes nothing in the library and writes only cases.
2. **Checksum them where they are**, and keep the list:

   ```bash
   cd "$REELBARROW_CASE_DIR"
   find . -name 'reelbarrow-*.json' -print0 | sort -z | xargs -0 sha256sum > /tmp/SHA256SUMS
   ```

   The list goes outside the case folder, which holds only cases.
3. **Copy the folder and its list** into `captures/corpus-<date>/`, with
   the date in UTC (`date -u +%F`). Any copying tool will do.
4. **Check the copy:**

   ```bash
   cd captures/corpus-<date>
   sha256sum --check --quiet SHA256SUMS
   find . -name 'reelbarrow-*.json' | wc -l; wc -l < SHA256SUMS
   ```

   The check prints nothing, and the two counts are equal. A file that
   fails the check was rewritten during the copy, when its plan was carried
   out, so take the pull again. A case the list doesn't name was written
   after the checksums, so delete it from the copy: the next pull has it.
5. **Say where it came from** in `SOURCE`, one line: the machine and
   folder, the time of the checksums, and the reelbarrow version running
   there. For example: `media-server:/data/cases, 2026-12-14T03:00Z,
   reelbarrow 0.10.0`.
6. **Count it against the manifests.** Every manifest whose job isn't
   still running should have a folder of cases:

   ```bash
   jq -r 'select(.state != "running") | "\(.source)-\(.id)"' "$REELBARROW_MANIFEST_DIR"/manifest-*.json | sort > /tmp/expected
   find captures/corpus-<date> -mindepth 1 -maxdepth 1 -type d -printf '%f\n' | sort > /tmp/found
   comm -23 /tmp/expected /tmp/found
   ```

   Each job printed has no case. A manifest left unplanned writes none:
   one that can't be read, one the share refused part way through measuring,
   or one whose service didn't answer. Plan it again to see why. Settle
   each one before relying on the corpus.
7. **Replay it**, with `reelbarrow replay captures/corpus-<date>`.
   `failed` must be 0. On the version that wrote the cases, every case is
   `same`.
8. **Retire the older pull** of the same case folder, once every case it
   holds is in the new one. A case keeps its name when it is rewritten, so
   names are compared, not bytes:

   ```bash
   names() { find "$1" -name 'reelbarrow-*.json' -printf '%f\n' | sort; }
   comm -23 <(names captures/corpus-<older>) <(names captures/corpus-<date>)
   ```

   If nothing is printed, delete the older corpus and its `replays/`
   folder. A corpus captured outside the case folder is never retired.

### Baselines

A **baseline** is a corpus replayed on older code, kept as `replay --json`
writes it. Replaying against it shows only what has changed in the code
since then.

**Principles**

- **A baseline is named by the code that made it**: a short commit, or a
  release's tag. Never `main` or `latest`, which move.
- **A branch's baseline is made at its merge base** with main, not at
  main's tip. Then the comparison shows the branch's changes and nothing
  merged to main since the branch began.
- **A baseline belongs to one corpus**, and lives beside it in
  `captures/replays/<corpus>/`.
- **A release's baseline is kept**, since what each later change did is
  measured from it. A merge base's is deleted once its branch merges.

**When**

- When starting work on a branch that could change a plan.
- After rebasing that branch, since its merge base moves.
- When a release is tagged.

**Steps**

1. **Pick the corpus**: the newest under `captures/`, unless the work is
   about one an older corpus holds.
2. **Find the merge base:**

   ```bash
   git fetch origin
   base=$(git rev-parse --short=7 "$(git merge-base HEAD origin/main)")
   ```

3. **Reuse or make the baseline.** If
   `captures/replays/<corpus>/$base.json` exists, it is the baseline.
   Otherwise make it:

   ```bash
   scripts/replay-baseline "$base" captures/corpus-<date>
   ```

   The script builds `src/reelbarrow` at that commit into a zipapp, in a
   temporary folder, and runs it on this environment's Python. The checkout
   isn't switched. It prints the baseline's path and its counts. It stops
   in two cases:

   - *the locked dependencies differ*: the commit locked other packages
     than this checkout. Check the commit out in a folder of its own
     (`git worktree add <folder> "$base"`), and run its copy of the script
     there, in an environment built from its own lock: `uv run --locked
     scripts/replay-baseline "$base" <corpus>`.
   - *no reelbarrow replay*: the commit is older than replay. No baseline
     can be made from it, so compare with the recorded plans instead.

4. **Replay against it:**

   ```bash
   reelbarrow replay captures/corpus-<date> --baseline captures/replays/corpus-<date>/$base.json
   ```

5. **After a rebase**, make the new merge base's baseline, and delete the
   old one unless it is a release's.
6. **After the branch merges**, delete its merge base's baseline unless it
   is a release's.
7. **When a release is tagged**, make its baseline from the tag and name it
   for the tag, as `captures/replays/<corpus>/v<version>.json`. The script
   names its output by short commit, so rename the file afterwards. Keep
   it.

### Developing and merging

Replay measures a change to the planner against every job a corpus holds,
before anything is filed by it.

**Principles**

- **Every `gate to automatic` is checked by a person**, whatever the gate's
  rules say. A case newly filing itself is either the goal of a rule or a
  misfile, and only a check tells which. A misfile is a bug, fixed by a
  rule and a regression fixture, never accepted.
- **Every other change is expected**, or it is a bug. A change shows in
  cases it shouldn't when a rule reaches further than meant.
- **Each newly handled situation becomes a fixture**, in the same pull
  request, so CI holds it from then on.
- **A corpus stays private.** It names every film in someone's library,
  and the repository is public. A pull request gives only the corpus's
  date, the baseline's commit, and the counts, never a job's id or title.
  The case-by-case account goes to the reviewer privately.
- **`unanswerable` means a rule reads something no case recorded.** The new
  input is recorded from then on, by the change that adds the rule.

**When**

- Each time a change to the planner is to be measured, while developing.
- Again before asking for review, on the branch as it is to merge.

**Steps**

1. **Make or reuse the baseline**, and replay against it (*Baselines*).
   Keep the run, with `--json`, to compare later runs with.
2. **Read each block** in the report. Every check and operation changed
   should follow from the change. Treat one that doesn't as a bug.
3. **Check each `gate to automatic` against its case**: the plan's
   evidence, its TMDB match, the runtimes, the pairing, and the labels
   usually settle it. Go to the media only when they can't. Write down
   each conclusion for the reviewer.
4. **Confirm each `gate from automatic`.** Each one is a filing a person
   now does by hand.
5. **Settle each failure:**

   - *unreadable*: the file isn't a case, or a newer reelbarrow wrote it in
     a `schema` this one can't read.
   - *planner_error*: a bug in the planner. Its traceback is in `--json`.
   - *unanswerable*: the rule reads something no case recorded. Record
     that input in the case, from the change that adds the rule. Older
     jobs can only be measured from a copy of the media as it was then,
     where one is kept (*Testing*, layer 3, in the design).

6. **Export a fixture** for each newly handled situation, from a case
   that shows it:

   ```bash
   reelbarrow replay <case file> --export tests/fixtures/<situation>
   ```

   Name it for the situation, not the job. Commit its `reelbarrow.json`
   and `plan.txt`. A fixture is published with the repository, so choose a
   case whose title can be.
7. **Write the pull request's account**: the corpus's date, the
   baseline's commit, and the counts of each class. Give the reviewer the
   case-by-case account, with each check of step 3, privately.

### Health

A corpus is only useful while today's code can still read and plan all of
it.

**Principles**

- **Every case in a corpus loads and plans again.** A change that leaves a
  case unreadable, or unanswerable, makes a hole in what replay can
  measure.
- **An upgrade is proven on the corpus.** When a document's `schema` is
  raised, every older case must still load through its upgrade.
- **A release depends only on CI**, never on someone's local corpus. CI
  replays the fixtures, so that is the part of this that a release needs.

**When**

- When a feature pull request is ready to merge.
- When a document's `schema` is raised.
- After capturing a new corpus (*Capturing*, step 7).

**Steps**

1. **Replay the newest corpus against its recorded plans**, without a
   baseline:

   ```bash
   reelbarrow replay captures/corpus-<date>
   ```

2. **Make `failed` 0**, or explain each failure to the reviewer before the
   merge. Changed plans are expected here: they are everything merged since
   the cases were written, and *Developing and merging* is where they are
   judged.
3. **For a release pull request, do nothing here.** CI's replay of the
   fixtures is its check.

## Why it is built this way

Will, 2026-12-11: *"having this giant corpus of test cases to do dry-run
tests against gives us so much data to refine with. It's useful for
developing new features, improving old cases, and for regression
testing."* The decisions below were his, and each was reached after
something else was tried or drafted. They are recorded so they aren't
taken again.

- **reelbarrow stays a command.** Will, 2026-12-11: *"it would be nice to
  keep reelbarrow capable of being a simple CLI command, one that can be
  arbitrarily filed off and doesn't have the feel of a "service" with an
  explicit data directory."* So the case folder is the one fixed folder,
  and only when it is set. Three places for cases were dropped:
  - the service's inbox, which made the corpus depend on the service;
  - beside its manifest, which made reelbarrow a second writer in the
    exporter's folder;
  - beside the job's files in `import/`, which a delete-only plan deletes,
    or which `rmdir` then refuses.
- **The case asks the library one question.** Will, 2026-12-13: *"I am not
  putting a list of my whole movie (and soon tv) library into every single
  plan. That's an infinitely growing cycle and makes one thing dependent
  on others."* Keeping only the folder names that matched, with the
  planner still matching, was dropped too. Replay would hand back the short
  list, and a rule that matched more widely would plan against it silently,
  never `unanswerable`.
- **The case folder is written wherever it is set**, the video root
  included. Will, 2026-12-14: *"If someone has taken the time to specify
  where they want Case files written, it's hardly our place to disagree."*
  Setting it is the one way to keep a deletion's case (Will, 2026-12-11).
  It was drafted as `REELBARROW_RECORD_DIR`, and "record" is taken several
  times over.
- **A case is named by its evidence, not by anything in its plan.** The
  plan once named where its case went, and that repeated what its
  operations said. A plan holding the name would change with how the
  evidence serializes, though no decision did. Replay takes a file's name
  as the case's identity and never computes it again, since a field added
  to the analysis would change it for a case written before.
- **Lowercase base32, not base58**: the share is SMB's, which takes two
  names differing only in case for one.
- **A check's `path` is only a share path.** A general reference such as
  `source: "tmdb:535544"` was dropped (2026-12-13): it is a small language
  inside a string, and writers drift apart in it. Something judged that has
  no share path gets a field of its own, such as `disc_title`, when the
  rule that needs it is built.
- **An older document is rewritten, not upgraded**, while there is only
  one. Monte Carlo's 0.7.1 filing record was rewritten as today's case on
  2026-12-14. Will, 2026-12-13: *"why would we care what the past had, if
  the present matches?"*
- **A baseline, beside the recorded plans.** The recorded plan shows every
  change since capture. A branch's own change is lost among everything
  merged since, so a baseline at its merge base shows the branch alone. It
  is compared with, never filtered by.
- **Every `gate to automatic` is checked.** Will, 2026-12-13: *"It is also
  potentially exactly what we're building for."*
- **A pull request gives only counts.** Will, 2026-12-13: *"I'd rather not
  too much of my families media choices be publicly published."*
- **A release depends only on CI.** Will, 2026-12-13: *"Ideally the
  release PRs only have CI checks and don't depend on my local
  environment."*
- **A worktree reaches `captures/` by path**, with no link into each
  worktree (Will, 2026-12-13).
