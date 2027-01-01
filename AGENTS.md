# AGENTS.md

Guidance for coding agents working in this repository.

reelbarrow files automatic-ripping-machine's output into the video library Plex
reads. [`docs/design.md`](docs/design.md) is the design: the cases an ingest must
tell apart, the identity techniques that were measured to work, the confidence
gate, the testing strategy, and the target layout. Read the sections a spec names
before changing behaviour; most rules there exist because the obvious approach
was tried on real discs and failed.
[`docs/architecture.md`](docs/architecture.md) is the code as it stands, and
how far the design is built; [`docs/usage.md`](docs/usage.md) is how to run
it, including a branch's code in the cluster.

## Development environment

[devenv](https://devenv.sh/) provides Python 3.13, uv, ffmpeg, chromaprint, `gh`,
`jq`, and `skopeo`. `direnv` loads it on `cd`; otherwise `devenv shell`.

```bash
uv add <package>               # a runtime dependency; --group dev for a test one
pytest                         # the tests
treefmt                        # format the tree
devenv test                    # every hook over every tracked file, as CI runs it
reelbarrow plan                # plan every manifest; change nothing in the library
```

The hooks are the ones `git commit` runs, listed in `devenv.nix`: the formatters
through treefmt, ruff, ty, pytest, deptry, codespell, an offline lychee over the
Markdown's links, shellcheck, hadolint, actionlint, and `convco` on the commit
message. Files git does not track are invisible to them; `git add -N` a new file
first. CI also builds the image and runs the tests in it
(`.github/scripts/image-tests.sh`), on its tools rather than devenv's, then
runs its own command over a fixture's manifest, to check that it files in
dry run (`image-smoke.sh`).

### Working here as an agent

- **`git diff --no-ext-diff`.** The global git config sends `git diff` through
  difftastic, whose side-by-side output is several times the size.
- **Run a worktree's commands through its own environment**, with
  `direnv exec . <command>` from the worktree. A shell started in another
  checkout carries that checkout's devenv, whose venv installs *its* `src/`, so
  `pytest` there quietly tests the wrong code.
- **Edit files with the Edit tool**, not `sed` or a (Python) script. The Edit tool
  has better performance and accuracy. A bulk `sed` once rewrote compiled `.pyc`
  files along with the source.
- **Verify with `devenv test`, not by printing files back.**
- **Filter noisy commands** down to the lines that carry the result.
  `DIRENV_LOG_FORMAT= direnv exec . <command>` drops direnv's own lines,
  about 80 of every activation's 110; what remains is devenv's progress, each
  line starting `•` or `✓`, which `grep -v '^[•✓]'` removes.
- **`wt switch --create <slug> --yes`.** Without `--yes`, `wt` stops to ask
  approval for the post-start commands in `.config/wt.toml`. An agent has no
  terminal to answer in, so there it fails instead.

## Rules that protect the library

- **Dry run is the default, and it must be impossible to bypass by accident.**
  `REELBARROW_DRY_RUN` is true unless set to `false`. Every change to the share
  (a rename, a write, a tag, or a delete) goes through a single executor that
  checks it (`reelbarrow.executor.Writer`). No other code opens anything under
  the video root for writing or runs a tool that writes.
  `tests/test_write_guard.py` holds that line. A module fails it if it writes
  or starts a tool other than the analysis's readers. A test that builds a
  share takes the `guarded` fixture.
- **A misfile is a bug, not a tuning problem.** Per the design's *Confidence*
  section, the fix is a new rule plus a regression fixture, never a confirmation
  step.
- **Nothing on the share is evidence of identity by its name.** `title_N` numbering
  and `_<stage>` directory suffixes change between rips of the same disc.
- **Real media never enters the repository.** Tests run on frozen fixtures
  derived from the media: ffprobe JSON, fingerprints, transcripts, manifests.
  The repository is public, so a fixture holds what a decision needs and no more.
  Secrets live in the deployment repository, encrypted, and reach the service
  through the environment.

## Project workflow

Work is specified in [`todos/`](todos/README.md), one self-contained spec per
step, ordered in that README. A spec's filename without `.md` is its **slug**,
which names the branch it is worked on. Work happens on that branch, in a
worktree made with `wt switch --create <slug>`, and lands on `main` through a
pull request. [`.config/wt.toml`](.config/wt.toml) sets the worktree up; a plain
`git worktree add` skips that and shares git hooks with every other checkout.

Once the pull request is merged, the agent cleans up after it:

1. **It saves the worktree's captures.** Removing the worktree deletes its own
   `captures/`. Only `captures/design` is safe, since it links to the main
   checkout's copy. So the agent moves whatever else is still needed to the
   main checkout's `captures/<topic>/`.
2. **It pulls `main` in the main checkout** with `git pull --ff-only`, so the
   main checkout has the merge. Nothing is committed to `main` there, so a pull
   that can't fast-forward is something to look into, not to merge.
3. **It removes the worktree and its branch** with `wt remove <slug>`. `wt`
   deletes the local branch because a squash leaves the branch's tree the same
   as `main`'s. GitHub deletes the remote branch on merge, and
   `git fetch --prune` drops its tracking ref. Where `wt` calls a branch
   unmerged, the agent deletes it with `-D` only after confirming that its pull
   request was merged.

When a spec is done, whatever it leaves permanently true goes into `docs/`. The
spec is deleted in the same pull request, and a line is added to
[`docs/project_log.md`](docs/project_log.md). A retired slug is never reused.
The pull request that deletes it is titled `docs(todos): retire <slug> spec`,
since a squash's title is its line in the changelog.

Commits follow [Conventional Commits](https://www.conventionalcommits.org/);
Review comments on a pull request are answered by a reply on each thread,
saying what was changed or why not. The agent never resolves a thread: Will
resolves each when he has reviewed the response.

**CI is read afterwards, never waited for.** `devenv test` passes before a
push, and runs the hooks CI runs, so the work goes on without the result:

- **Push, and move on.** No `gh pr checks --watch`, and no sleeping until a
  build ends. A report says the checks are still running where they are. The
  exceptions are a next step that needs the result, as a change to CI itself
  does, and Will asking for it.
- **Read the past runs** when starting a task, before pushing again, and before
  calling a pull request ready to merge: `gh run list --limit 20`, on every
  branch. A run that passed on a later attempt failed first.
- **Look into a failure before building on it**, from
  `gh run view <id> --log-failed`, and tell Will which it was: the change, the
  runner or a service it downloads from, or a flaky test.
- **A flaky test is a bug.** One that fails and then passes on the same commit
  is fixed, or written up for Will with its log. It is never only rerun.

release-please builds versions and the changelog from them. A pull request's
description is not wrapped by hand: each paragraph and list item is one line,
and GitHub wraps it. Releasing and
deploying are in [`docs/releasing.md`](docs/releasing.md). A merge to `main`
deploys nothing until the release pull request is merged.

### The deployment half

reelbarrow runs on a Kubernetes cluster deployed by Flux from a separate GitOps
repository, called **the deployment repository** throughout this one. It holds
reelbarrow's manifests and secrets, the exporter's sidecar in ARM's pod, and
the alert rules. It has its own spec for that half and its own rules for
changing it. A spec here that needs a deployment change says what has to
change, not how that repository is laid out.

### Debugging captures

Anything pulled from a running system goes under `captures/<topic>/` at the
root of the checkout: ffprobe dumps, fingerprints, transcripts, or logs.
`.gitignore` excludes it. `captures/design/` holds the prototypes and results
from the design sessions; the experiments table in the design names what each
is. Whatever a conclusion rests on beyond the session
belongs in a spec or in `docs/` as quoted figures.

## How it is phrased

Comments and docs describe what is, in present tense, and carry the reason where
a reader could otherwise reintroduce a bug. Dates and history belong in specs and
commit messages. A fact lives in one place.

**Will's words stay in specs.** A spec quotes Will's decisions, since a
project spans sessions and the quote stops a settled question being
reopened. `docs/` states what was decided, plainly, and needs no quote of
him: once a spec is retired, its decisions are rules, not conversations.

- **The serial comma.** A list of three or more takes a comma before its
  `and` or `or`: "a rename, a write, and a delete".
- **One job per comma.** A sentence uses its commas for one job: to separate
  list items, to set off an aside, or to join two clauses. Where it needs a
  second job, give that job another mark: a spaced hyphen ` - ` for a turn or
  an aside ("add them, rewrite the prose, and then - as you say - write a
  spec"), a colon for what explains the clause before it, or parentheses.
  Or split it into two sentences. A list long enough to need asides of its
  own is a bulleted list.
- **A list ends its clause.** No comma follows a list's last item, since the
  reader can't tell that the list has ended. Put the list last, or move what
  follows into a sentence of its own.
- **Sentences have a subject and a verb.** Say what does what. Facts strung
  together as appositives ("its record, the stamp's, superseded") leave the
  reader to rebuild the verbs.
