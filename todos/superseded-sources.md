# superseded-sources: clear out what the library already has better

## Opening prompt

> Plan the deletion of sources on the share that are fully superseded by what
> the library already holds: old, duplicate and incomplete rips under `raw/`
> and `completed/unidentified/` that have no manifest. Read
> `todos/superseded-sources.md`, then *Any order*, *Confidence* and *The
> backlog, roughly* in `docs/design.md`.

## Why

Proposed by Will on PR #15 (2026-11-09): *"we should also support plans that
delete sources that are fully superseded by what's already in the library.
Letting us clean-up old/duplicate/incomplete rips."* A manifest's re-rips
already clean themselves up (*Any order*); this does the same for the sources
that have no manifest. `raw/` holds 2.14 TB, and `LOGICAL_VOLUME_ID` alone has
48 suffixed siblings (*The backlog, roughly*).

## Scope

- **A source with no manifest.** Intake builds the record from a scan of each
  folder under `raw/` and `completed/unidentified/`, as *The manifest* allows.
- **Deletion only, and only of the fully superseded.** A folder is deleted
  when every file in it has its place in the library (work, cut and disc, by
  *Confidence*'s identity rows) filled by a copy equal or better by *Any
  order*'s rules. A folder with one file that isn't superseded is left whole
  for the backlog. Empty folders are leftovers, among them the empty
  `transcode/` and `raw/` folders of ARM's failed jobs, which no manifest
  names; a failed job's empty folders that its manifest names are
  manifest-loop's (*Confidence*, a failed job's folders). On 2026-12-08
  each such folder had last changed during exactly one job's run (E55).
- **No identification of new work.** A folder whose content isn't in the
  library is not this spec's: filing it is the backlog's.
- **A re-encoded job's old output.** The deployment's re-encode tool moves a
  job's new transcodes into a completed folder of its own and its `--finish`
  deletes the ones its record named, but a folder from before the record,
  as job 79's `completed/movies/Downton-Abbey (2019)/` (a feature and eight
  extras, 2026-10-23, padded duplicates among them), is no manifest's and is
  left. Each file is superseded once job 79's re-encode is filed (Will,
  2026-12-09: *"Leave it for superseded-sources."*).

## Partial Blu-ray copies

A scan of every raw copy in the deployment repository's `handbrake-preset`
project (2026-11-30) found thirteen Blu-ray copies under `raw/` whose
`BDMV/CLIPINF/` lists clips that `BDMV/STREAM/` doesn't hold, so HandBrake
reads some disc titles with *error opening file BDMV/STREAM/<clip>.m2ts* and three
not at all. Clips without a stream, of those listed:

| folder | missing |
|---|---|
| `Scott Vs World R_170830686107` | 129 of 157 |
| `X-Men Days Of Future Past` | 81 of 112 |
| `Downton Abbey_179416168414` | 21 of 31; no disc titles at all |
| `The-Polar-Express` | 21 of 27; no disc titles at all |
| `Despicable Me` | 8 of 887 |
| `Alien3 Ww` | 7 of 116 |
| `X-Men - Days Of Future Past` | 6 of 537 |
| `Mummy 3Tode` | 5 of 62 |
| `Edge Of Tomorrow` | 2 of 49 |
| `Now You See Me` | 2 of 111 |
| `Aliens Ww` | 1 of 119 |
| `Downton Abbey_179416290776` | 1 of 31 |
| `Dune` | 1 of 16; no disc titles at all |

Only the two `Downton Abbey` copies have manifests (jobs 101 and 102, both
`failed`, checks `not_run`), and the planner already sends those to review on
the job's state. The rest predate the record, so nothing yet says they're
partial. *Confidence*'s best-copy rule counts missing files as incomplete;
for a Blu-ray copy without a manifest the measure is this one, a `.clpi`
with no `.m2ts` of its stem, and a stream shorter than its clip info
declares, as ARM's `sizes` check does for new copies. One missing clip may be
an unused extra; what matters is whether a disc title the library keeps plays it.

This spec deletes a partial copy only when a complete copy of the same disc
supersedes it. A partial copy with no complete one is the backlog's, and a
re-rip of that disc is Will's call. `The-Polar-Express` is already a leftover
in *ARM's current output — the fixtures*, as a 0.4 GB partial beside the
complete backup.

## Bindings

- *The Rescuers* "duplicate" was two films (*Correction: the Rescuers
  "duplicate"*): near-identical length is not identity. Supersession needs
  the same identity rows as filing, never size or a name.
- Deleting is acceptable only because the media dataset has snapshots (Will,
  2026-10-04). Check they are current before the first run.

## Done when

- Every folder under `raw/` and `completed/unidentified/` has a plan: delete,
  or left for the backlog with the file that kept it.
- Each partial Blu-ray copy above is either deleted as superseded or named in
  the backlog as partial, so a re-rip can be decided.
- The automatic deletions are carried out, and for a sample of them, the
  superseding copy in the library was opened and played in Plex.
