# Using reelbarrow

How to run each command, what it reads, and how to read what it prints.
What it decides, and why, is the [design](design.md). How the code is laid
out is [architecture.md](architecture.md).

## Commands

```bash
reelbarrow plan    [path] [--json]   # plan and gate manifests; change nothing in the library
reelbarrow file    [path] [--json]   # plan, then carry out each automatic plan
reelbarrow analyse <manifest>        # measure a manifest's files, as JSON
reelbarrow replay  [path ...] …      # plan recorded cases again: docs/replay.md
reelbarrow arm-export-manifests …    # ARM's jobs as manifests: docs/exporter.md
```

`path` is a manifest, or a folder searched for `manifest-*.json`. Given no
path, `plan` and `file` take every manifest in `REELBARROW_MANIFEST_DIR`.

### `plan`

`plan` shows what `file` would do with each manifest, and changes nothing
in the library, in dry run or not. Each plan is printed as
[*Reading a plan*](#reading-a-plan) describes, or with `--json` they are
printed as one JSON array. With `REELBARROW_CASE_DIR` set, each plan's
case is written there before it is printed.

A manifest none of whose files is left on the share plans **nothing
left**, filed or gone, with nothing to do. Those plans aren't printed;
the text ends with a line that counts them by why:

```
Nothing left: 12 filed (arm 25, arm 29, …), 31 gone (arm 1, arm 4, …).
```

`--json` gives each in full. Filed means a case in `REELBARROW_CASE_DIR`
carried the manifest out, so without the case folder every finished unit
is gone.

Each plan measures its job's files first: every video's properties, a
transcode's packets, and a raw folder's disc. Once the feature is found, a title of 40 minutes or more beside it
has its audio compared with the feature's, which decodes both files' audio.
The report counts the files read, so a title read for its comparison is
one more video. A measurement is taken from the manifest's earlier cases in
`REELBARROW_CASE_DIR` where its file's size and time are unchanged, so a
run reads only what is new, changed, measured by older code, or failed
last time. A plan that read the share says so, and why, under its checks:

```
  measured  3 of 7 videos: 2 new, 1 changed since its last case
```

The run's last line totals it:

```
Measured 3 of 412 videos and 0 of 57 discs; the rest from earlier cases.
```

A run that read nothing of the share prints neither, so a night with no
new rips ends with its plans.

With `--json`, each plan gains `measured`, each path read and why. With no
case folder set, every run measures every file, reading every byte of each
transcode, which over the whole share takes most of an hour. To see one
job, give its manifest:

```bash
reelbarrow plan /video/import/automatic-ripping-machine/manifests/manifest-arm-29-178977980949.json
```

It needs `REELBARROW_TMDB_TOKEN`, since a plan asks TMDB for the film.

A manifest is left unplanned, with the reason on standard error, where:

- it can't be read;
- the share refuses to measure its files part way;
- TMDB or TheDiscDB doesn't answer;
- the planner doesn't settle (reported as a bug);
- its case would be written over another case's file.

The rest are planned regardless, and the next run plans it again. A job
still `running` is reported and not planned, and isn't a failure.

| exit | |
|---|---|
| 0 | every manifest planned or running |
| 1 | at least one left unplanned |
| 2 | `REELBARROW_TMDB_TOKEN` isn't set |

### `file`

`file` plans as `plan` does, then carries out each automatic plan. A review or hold plan
is printed, followed by `left for review`. In dry run, which is the default,
every change is refused before it touches the share, and the report says
so step by step: `refused  edit …`, `refused  make_folder …`. The first line
says which mode it is in: `Dry run: every change is refused.` or `Filing is
live.`

It needs `REELBARROW_TMDB_TOKEN` and `REELBARROW_FANART_KEY`, since every
sidecar is rendered before the first operation. Live, it also needs the
three Plex settings, so that a filing ends with Plex scanning the folder.
With `--json`, each manifest gives `{"plan", "report", "case_kept",
"measured", "measured_again"}`.

Before a plan's first operation, `file` checks that what the plan was
made from is still today's: the manifest, every path the analysis found,
and every need the planner was given, asked again. The report's first
step, `basis`, says how many of each matched, or what changed. TMDB's and
TheDiscDB's replies are kept for the run, so asking them again doesn't
reach them; the library is asked afresh. So are the measurements: one this
run made isn't made again, and one taken from an earlier case is measured
afresh, in dry run too. The `basis` step says so, as `measured again: 2
videos and 1 disc from earlier cases`, and the run's last line counts them,
`and 3 again before filing`.

A report's `result`:

| result | |
|---|---|
| `filed` | every operation done, the case written, Plex asked to scan |
| `dry_run` | every change refused; the share as it was |
| `basis_changed` | the evidence changed since planning, so nothing was done; plan again |
| `not_checked` | a source couldn't be asked again before filing, so nothing was done; plan again |
| `not_rendered` | a sidecar couldn't be rendered, so nothing was done |
| `incomplete` | an operation failed; each step says whether it was done, and nothing is undone |

Exit 1 where a plan was left unplanned or a filing didn't succeed, 2 where a
setting it needs is missing, and 0 otherwise.

Where a disc was ripped again, `plan` reads what the library holds of it too:
each transcode, and last, where the job's transcodes and the library's leave one
set the better, both raw copies in full. For a Blu-ray that is tens of
gigabytes: 27 GB, about three minutes, for *The Polar Express*. For a DVD's
image over filed MKVs, it is each of those MKVs and the job's own extracted one:
16 GB, about three minutes, for *The Great Race*. A failed job's whole Blu-ray
backup that passed its hash check is read in full too, beside the library's.

A plan that only deletes, a failed job's folders or a re-rip the
library already holds, files nothing into the library, so it writes no case
there. Its report ends `no case kept`
unless `REELBARROW_CASE_DIR` is set.

### `analyse`

`analyse` prints one manifest's files as the planner's stages read them: the
completed folder and each raw folder intake found, every file's size and
modification time, and every measurement made afresh, reusing no case:

- what each video's container says: its lengths, chapter starts, tracks, how it
  is encoded, and what wrote it and when;
- each of a transcode's streams' packets, hashed and counted;
- for a disc's structure, its content hash, a Blu-ray's playlists or a DVD's
  titles, and of a DVD image, its CRC64 and whether it is whole.

It reads every byte of each transcode, for the hashes and the subtitle
counts. It writes nothing. A case records the same unit apart: its
`analysis` is the listing alone, and each measurement is among its
`answers`.

## Settings

All of them are read from the environment, prefixed `REELBARROW_`
(`reelbarrow.config.Settings`). An empty value counts as unset.

| variable | default | |
|---|---|---|
| `DRY_RUN` | `true` | anything but `false` keeps every change to the share refused |
| `VIDEO_ROOT` | `/video` | the share: ARM's output and the libraries, one filesystem, since filing is `rename()` |
| `MANIFEST_DIR` | `/video/import/automatic-ripping-machine/manifests` | where the exporter writes manifests |
| `ARM_RAW` | `import/automatic-ripping-machine/raw` | ARM's raw folders, from `VIDEO_ROOT`; searched for a job whose manifest records no raw copy |
| `MOVIES` | `movies` | the film library, from `VIDEO_ROOT` |
| `CASE_DIR` | unset | keeps a case for every plan made, in dry run too: the corpus replay reads ([replay.md](replay.md)) |
| `TMDB_TOKEN` | unset | TMDB's API Read Access Token; `plan` and `file` need it |
| `FANART_KEY` | unset | fanart.tv's personal API key; `file` needs it |
| `PLEX_URL`, `PLEX_TOKEN` | unset | Plex, asked to scan each filed folder; live filing needs them. The token is made as the [README](../README.md#plexs-token) says |
| `PLEX_PATHS` | `{}` | JSON, each library's path under `VIDEO_ROOT` to where Plex's container mounts it: `{"movies": "/data/movies"}` |

Locally, the secrets come from the system keyring through `secretspec`
(see the README). The deployment's come from its own repository.

**Live or dry run** is two settings changed together: `REELBARROW_DRY_RUN`,
and whether the video mount is writable. Whenever dry run is on, the
deployment mounts the share read-only, so a bug in the flag's handling meets
`EROFS`.

## Reading a plan

A plan opens with its unit and its gate:

```
arm 29-178977980949: automatic
```

| gate | |
|---|---|
| `automatic` | every check passed; `file` carries it out without a person |
| `review` | a check failed; a person decides |
| `hold` | something it needs can't be had yet, such as a disc not yet ripped |

Then the checks: first those about the whole plan, then a group for each
share path a check is about, in the order the paths first appear. Each check
is `ok` or `FAIL`, its rule, and a sentence:

```
  ok   runtime             1 of The-Great-Race (1965).mkv 160.0 min (-0.0%), title_2.mkv 15.5 min (-90.3%) within 3% of TMDB's 160 min
  import/automatic-ripping-machine/completed/movies/The-Great-Race (1965)/extras/title_2.mkv
    ok   extra             15.5 min: its video unlike any other title's, and shorter than a film's 40 min
    ok   pairing           THE GREAT RACE-B2_t01.mkv is its source: lengths 0.009 s apart, 1 chapters within 0.000 s
    ok   name              Other/THE_GREAT_RACE_B2_t01.mkv, by its disc title's number
```

One failed check sends the whole plan to review. A plan that stops early,
at a stage that has nothing to hand on, has only the checks made until
then and no operations. The rules, in the order a plan's JSON lists them,
are `model.Rule`:

| rule | judges |
|---|---|
| `state` | the job succeeded; or it failed, and left no file, or nothing the library lacks |
| `recorded paths` | every path the manifest records is on the share, and the share says so |
| `completed folder` | the completed folder holds videos and nothing else |
| `kind` | ARM says movie; a series isn't planned yet |
| `identified` | ARM has an IMDb id, looked up or set by a person |
| `tmdb`, `tmdb record` | TMDB has one film for it, with a year and a runtime |
| `runtime` | exactly one title within 3% of TMDB's runtime: the feature |
| `wholes and parts` | no whole and its parts left to decide among the titles |
| `extra` | each other title is an extra: not a duplicate, and shorter than a film; or as long, sharing under 5% of its audio with the feature, and labelled an extra by TheDiscDB |
| `labels` | each copy agrees with its TheDiscDB label |
| `matroska` | a copy can carry its identity inside the file |
| `subtitles` | each subtitle track's flags, a full track not forced |
| `disc identity` | the disc's content hash, or a DVD's CRC64; neither is needed to delete a rip whose every stream a filed image holds |
| `thediscdb` | TheDiscDB answered for the content hash, known or not |
| `raw copy`, `raw folder` | the job's raw copy, found and whole, holding nothing else |
| `pairing` | each copy is its raw title's transcode |
| `name` | the film's folder name, and each copy's name in it |
| `ignore markers` | `raw/`'s `.ignore` written before anything moves in |
| `choose` | the library's copy is the same as the job's, the better, or the lesser, and by which rule; the two raw copies are the same byte for byte, or the job's replaces the filed one; or the job's image holds the MKVs filed, and replaces them; or the library's image is this disc, whole, and holds the job's MKVs; or the library holds the disc whole that a failed job left a raw copy of. It fails where neither set can be taken over the other, saying why |
| `library` | the film isn't in the library already; or it is, with a copy as good or better of everything the job has; or the job has one as good or better of everything the library does, and replaces it |
| `leftovers` | a failed job's folders are empty |
| `nothing left` | none of the job's files is on the share: **filed**, by a case in the case folder; or **gone**, with no record of where. A failed job's folders, empty and changed since it finished, are a later job's. A manifest changed since the filing is still filed, and the check says it changed. It fails where the filing was carried out incomplete |

Then the operations, in the order the executor carries them out:

| operation | |
|---|---|
| `edit` | the copy's segment title, tags, and subtitle flags, set where ARM left it, before anything moves |
| `make folder` | a folder in the library |
| `rename` | a file or folder moved into the library, `to` its place |
| `write` | a sidecar: `movie.nfo`, artwork, `raw/`'s markers, or `disc.json` |
| `rewrite` | a sidecar already there, written afresh. Where its source has nothing now, the one there stays |
| `delete` | a leftover: an emptied folder, a stamp `disc.json` supersedes, or a copy the library already has, the same or better; or a library file, under `movies/`, just before the better one that replaces it. A file changed since it was listed isn't deleted, and stops the filing |

`--json` gives the same plan as data. Its case, in the case folder, holds
what it was made from: the manifest, the analysis, and every need the
planner was given with its answer.

## Running a branch's code in the cluster

To measure or plan the share with code not yet released, run the branch's
`src/reelbarrow` as a zipapp in a one-off pod made from the CronJob's own
template, so it has the deployment's image, environment, secrets, and
volumes. The pod sleeps rather than files, and its share is mounted
read-only whatever the CronJob's mount is, so it can't change the share.
It lands beside the CronJob's runs on the node that holds `/data`, which
is `ReadWriteOnce` and pinned there.

```bash
kubectl -n apps get cronjob reelbarrow -o json | jq '{
  apiVersion: "v1", kind: "Pod",
  metadata: {name: "reelbarrow-branch", namespace: "apps"},
  spec: (.spec.jobTemplate.spec.template.spec
    | .restartPolicy = "Never"
    | .activeDeadlineSeconds = 14400
    | .containers[0].command = ["sleep", "14400"]
    | .containers[0].args = []
    | .containers[0].volumeMounts |= map(
        if .mountPath == "/video" then .readOnly = true else . end))
}' | kubectl apply -f -
kubectl -n apps wait --for=condition=Ready pod/reelbarrow-branch

work=$(mktemp -d)
cp -r src/reelbarrow "$work/"
git rev-parse --short=7 HEAD > "$work/reelbarrow/COMMIT"
printf 'from reelbarrow.cli import main\n\nmain()\n' > "$work/__main__.py"
python -m zipapp "$work" --output "$work/rb.pyz"
sha256sum "$work/rb.pyz"
kubectl -n apps exec -i reelbarrow-branch -- sh -c 'cat > /tmp/rb.pyz && sha256sum /tmp/rb.pyz'
kubectl -n apps exec reelbarrow-branch -- python /tmp/rb.pyz plan --json > plans.json
kubectl -n apps delete pod reelbarrow-branch
```

The pod deletes nothing of the share and ends itself after four hours if
left. Run `plan` in it, which changes nothing in the library: `file`
there would be refused by the read-only mount, and two `file` runs at once
could both pass one plan's check before filing (*One run at a time*,
below).

`COMMIT` names the code, so a case the zipapp writes records it as
`0.10.1+gfee1b67`, its commit after the image's release, and not as the
release, which can't have written it (`reelbarrow.provenance`). Commit
first: a change not committed isn't in the name.

The two checksums must agree. Checksum what comes out the same way: hash it
in the pod, then again after the copy, since a stream through `kubectl
exec` has been cut short before (E30). A dependency the image doesn't have
yet can't be used this way. Results go under `captures/<topic>/`, which git
ignores. Any measurement copied out is checked against a fresh listing from
the pod, with file counts, sizes, and durations, before anything rests on
it.

`REELBARROW_CASE_DIR` is `/data/cases` in the deployment, so a branch's
`plan` there writes its cases among the service's. For a one-off corpus,
point it at an empty folder in `/tmp` instead
(`REELBARROW_CASE_DIR=/tmp/corpus python /tmp/rb.pyz plan`), as
[replay.md](replay.md)'s *Capturing* says. A branch's `plan` with the
case folder in `/tmp` finds no filing there, so every finished unit plans
nothing left, gone, where the service's plans it filed.

## One run at a time

reelbarrow takes no lock. The CronJob forbids two of its runs at once,
but a run started by hand beside it isn't stopped by that: two `file`
runs could both pass one plan's check before filing in the seconds its
sidecars take to render, then both edit the same transcode. So while
filing is live, a run by hand is `plan`, which changes nothing in the
library, or the CronJob is suspended first
(`kubectl -n apps patch cronjob reelbarrow -p '{"spec":{"suspend":true}}'`),
and resumed after.
