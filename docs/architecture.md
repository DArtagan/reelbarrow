# Architecture

The code as it stands: its modules, the path a manifest takes through them,
and how far each piece of the [design](design.md) is built. The design's
*The planner's structure* is the target and the reasons for it. This page
says where the code has got to. [usage.md](usage.md) is how to run it.

## A manifest's path

```
exporter ──► manifests/manifest-arm-<id>.json
                 │
cli (the gatherer)
  intake         where the job's folders are
  analyse        what they hold, listed              ─► the evidence
  gather         plan, answer its needs, plan again  ─► the plan, its evidence
    plan         the planner: pure, its evidence alone
      measure → join → identify → classify → corroborate → name → lay out → gate
    answerers    the measurements, TMDB, TheDiscDB, the library, and the case folder
  case           the plan and its evidence recorded  ─► the case
  case_folder    the case kept, where REELBARROW_CASE_DIR is set
  executor       an automatic plan carried out, by `file` alone
    sidecars, Writer, plex
```

`reelbarrow plan` and `reelbarrow file` are the gatherer. Each run goes
over every manifest once. The deployment runs `file` nightly, as a
CronJob.

## Modules

| module | what it is |
|---|---|
| `cli` | the commands; for `plan` and `file`, the gatherer: it runs intake and analysis, plans through `gather`, records each plan as its case (`Case.made`), keeps cases, and carries plans out |
| `needs` | the planner's evidence and what it can need: `Evidence`, `Answers`, and one frozen pydantic dataclass for each kind of need, tagged by its `kind` as a case records it (`AnyNeed`). The measurements are needs too (`Measurement`), each kind saying which entries of a listing it is asked of, and `measurements` giving the set. Types alone, which the planner imports. `Need` and `Answer` themselves are in `model`: a need makes its `Answer`, which names the need, holds what the source gave as a case records it, and reads it into the planner's form |
| `gather` | the loop: `Gatherer.settle` plans, has an answerer meet the needs, and plans again until a plan needs nothing, stopping with `Unsettled` on a repeated pass, a need asked again, or the pass cap. It gives the plan and its evidence, and records nothing |
| `answerers` | answering needs, each answerer one source behind one shape, `answer(needs)`. Live: a service's replies by request (`ReplyAnswers`), and the share's library (`LibraryAnswers`), routed by `live` for `reelbarrow plan` and for the executor's check before filing. Recorded: a case's own answers (`RecordedAnswers`), a library path it didn't record answered where its answers imply it, routed by `Recording` for replay, going-live's replan of a filed case, and the tests, which plan each fixture's case so with a library of their own. `Answerers` routes each need to the one for its kind |
| `run_cache` | what a run asks once and keeps, a run being one process (`cached_per_run`): TMDB's and TheDiscDB's replies, on each HTTP client's `get`, and the measurements, on the measurer. Never the library |
| `config` | `Settings`, from the environment ([usage.md](usage.md#settings)) |
| `manifest` | the manifest's models, the contract with any producer; generates `manifest.schema.json` |
| `exporter` | ARM's database to manifests, run beside ARM ([exporter.md](exporter.md)) |
| `intake` | where a manifest's unit is on the share: the paths it records, checked, and for a job with no recorded raw copy, the MKVs written into `raw/` while it ran |
| `analyse` | the types of the analysis (`Analysis`), the job's folders listed; its measurements; and the analysis measured, which the stages read (`Measured`), which the planner imports; `analyse.measure` lists the share and makes each measurement, and only the gatherer runs it. `MEASURE_VERSION` is raised by any change to measuring, which `test_measure_version.py` holds |
| `analysis.*` | the measurements: `probe` (ffprobe), `video` (its streams' packets, hashed and counted), `bluray` (playlists, clips, HandBrake's predicted length), `dvd` (lsdvd), `content_hash`, `crc64`, and `udf` (a disc's ids, from what is kept of it), `matroska` (what wrote a file, and when), `segments` (what titles share), `fingerprint` and `alignment` (Chromaprint, and how much audio two videos share), `tools` (the one place a reading tool is started) |
| `model` | reelbarrow's own types: `Plan`, `Check`, `Rule`, `Gate`, the operations, `Step`, the copies and disc titles, tags. It imports nothing of reelbarrow's |
| `tmdb`, `thediscdb` | each source's types in the package, its HTTP client in `.client`, which records its replies trimmed; `python -m reelbarrow.tmdb.client <imdb id>` and `python -m reelbarrow.thediscdb.client <hash>` print a recording |
| `interfaces` | a `Protocol` for each outside service: `Tmdb` and `TheDiscDb`, each a source of `TrimmedReplies` by request, and `Library`. The answerers and the executor use them, never the planner |
| `plan` | the planner: runs the stages in order, gathers their checks, gates; `render` prints a plan |
| `stages.*` | `join`, `identify`, `classify`, `corroborate`, `name`, `lay_out`, `gate`, each its own module |
| `stages.choose` | a package: whether the library holds a job's every copy, the same or better; in `sets`, which of two sets of one disc's copies is kept, and the operations that replace the library's; in `filed_raw`, the library's raw copy of the disc, a kind for each form it is filed in, which says how the job's compares with it and what of it is deleted where the job's replaces it; in `failed`, whether the library holds the disc a failed job left a raw copy of; in `outcome`, the four ways a rule of choose's can end, and what they decide; in `same`, whether two files or folders are the same by what they hold; and in `transcodes`, which of two transcodes of one disc title is the better, by rules in order (*Confidence*, in the design) |
| `extras` | the extra names and their folders: from TheDiscDB's labels, or the fallback |
| `names` | folding a provider's name to one the share can hold |
| `library` | the library on the share, read only: every folder holding a film (`FilmKey.matches`, in `model`), each listed as a job's folders are |
| `case` | the case, the one record of a unit of work: `Case`, its steps and outcomes, its name and hash; generates `case.schema.json`. Every part reads or writes it, so it lives apart from each |
| `executor` | `Writer`, the one place the share is changed and dry run is checked; the `Executor` that carries a plan out, and its `Report` |
| `sidecars`, `fanart`, `plex` | rendering `movie.nfo` and the artwork; fanart.tv's client; asking Plex to scan |
| `disc_record` | `disc.json`'s models; generates `disc.schema.json` |
| `case_folder` | the case folder, written in dry run too: `CaseFolder`, `REELBARROW_CASE_DIR` itself, which keeps a case; and `UnitFolder`, one unit's folder in it, whose `cases` and `carried_out` are read afresh each time. A unit is `model.Unit`, its `source` and `id`, which a manifest and a case each give (`.unit`) |
| `atomic` | a file replaced whole, for the exporter's and the case folder's writes |
| `replay` | planning cases again and comparing ([replay.md](replay.md)) |
| `provenance` | which reelbarrow is running: a release, or a release and the commit after it, which a case, the exporter, and replay record |

The schemas in `docs/` are generated: `python -m reelbarrow.manifest`,
`python -m reelbarrow.disc_record`, and `python -m reelbarrow.case`
write `manifest.schema.json`, `disc.schema.json`, and `case.schema.json`.

A case reads each answer through its need, so pydantic alone would type an
answer's `given` as any JSON. Each kind of need declares the form its
answer takes (`Need.given_form`): the reader reads through it, and
`case.case_schema` types each kind's `given` from it, so the schema
documents every answer and can't differ from what is read. The
measurements' and the library's and case folder's forms are their own
types, strict, so a value the schema refuses the reader refuses too. A
service's reply, TMDB's or TheDiscDB's, is its own JSON, trimmed, and
typed as JSON. `test_case_schema.py` validates every fixture against the
schema, and every corpus in `captures/` where a checkout has one.

## The planner, as built

`plan.plan(evidence, movies)` plans one manifest from its evidence alone,
and returns its `Plan`, or the needs its evidence doesn't answer
(`Needed`). `gather.Gatherer` answers them and plans again. It plans six
kinds of unit, and sends everything else to review with the checks that
say why:

- **a film** whose copies are its feature and its extras, its raw copy
  MKVs written while the job ran, or a whole Blu-ray backup or DVD image
  its manifest records;
- **a copy the library already holds**: a film whose every copy the library
  has, the same or better (`stages.choose`, library-reconciliation's first two
  tiers, and its sixth). The job's copies are deleted and nothing is filed. Choose reads what
  lay out found the library holding of the film (`LibraryEntry`), and weighs it
  by its listing and its files' measurements alone, never by what a file in it
  says, such as `disc.json`. Its case is the case folder's, as a failed job's
  is. There are two ways to have nothing to add:
  - **every copy the same**, at the place it would be filed at: a video by its
    every stream's packets (`VideoPackets`), and any other file by its bytes
    (`FileHash`);
  - **every copy bettered**, for a DVD ripped to MKVs alone. A whole image in
    the library has the job's CRC64 (`DvdDisc.crc64`) and holds each of its
    MKVs. Where the disc has no CRC64, the image is found by holding every stream
    of each MKV (`TitleStreams`, `CellStreams`). One of the library's transcodes is of each title the job
    transcoded, and is the better by `choose.transcodes`,
    each by its properties. Where one of these fails, a `choose` check says which,
    and the plan goes to review;
- **a set weighed against the library's**: a disc ripped again whole, to a
  Blu-ray backup or a DVD image, where the library holds it in the same form,
  or a DVD as MKVs that the job's image holds (`stages.choose.sets`,
  library-reconciliation's third and fourth tiers). The set that is as
  good or better copy for copy is kept, and the other deleted (*A set replaced
  for a better one*, in the design). Where the job's is, its operations are lay
  out's, less the folders already there. Each library file it replaces is
  deleted just before the job's moves into its place, but MKVs an image
  replaces only once the image and its `disc.json` are there, since they have a
  folder of their own. Each sidecar there is
  written again (`Write.replaces`). The executor renders every sidecar before the
  first operation, so one whose source has nothing leaves the old one. It deletes
  a file only at the size and time it was listed with, looked at again as it goes
  (`Writer.delete_file`), and refuses a plan that deletes a path it never listed;
- **a failed job's raw copy**, all the job left, of a disc the library holds
  whole (`stages.choose.failed`, library-reconciliation's fifth tier). It is
  weighed once the film is identified, before classify, since it has no copy to
  classify. Its files and folders are deleted, and the library doesn't change;
- **nothing to file**: a failed job that left no file, whose named folders
  are deleted (`stages.join.nothing_to_file`);
- **nothing left**: no file of the job's on the share, filed or gone, with
  nothing to do (`stages.nothing_left`, *Nothing left* in the design).
  It asks the case folder for the unit's filings, its cases that were
  carried out (`CarriedOut`, answered with a `Filing` for each).
  `CaseFolderAnswers` answers it, never cached, since the run writes the
  case folder. A filing is of the unit, so a manifest changed since is
  still filed, its check saying so. A case records the filings inline, so
  it replays from its own file alone.

The stages, as their signatures stand:

```python
measure(analysis, answers)                  -> Step[Measured | None]
join(job, measured, answers)                -> Step[Joined | None]
identify(identity, answers)                 -> Step[Work | None]
classify(copies, movie, titles_compared, answers) -> Step[list[Classified]]
corroborate(classified, movie, records)     -> Step[list[Classified]]
name(classified, movie, volume_label)       -> Step[Placed | None]
lay_out(job, movie, placed, joined, sha256, answers, movies) -> Step[Layout | None]
choose(job, operations, joined, entry, answers) -> Outcome[NothingToAdd | Replaces]
gate(checks)                                -> Gate
```

First, `measure` needs every measurement of the analysis
(`needs.measurements`), whatever stage reads it, so a case holds them all
wherever its plan stops, and a rule added later finds them recorded. It
joins them into the analysis measured (`Measured`), which the later stages
read: each video with its measurements, each raw folder with its disc.
`Case.measured` gives a case's, for replay and the tests. A transcode any of whose
measurements failed is `Unmeasured`, so it is no copy. Each kind of
measurement says which entries it is asked of, so "every" is mechanical,
and `test_measurements.py` holds that a stage reads none it doesn't ask:

| need | asked of |
|---|---|
| `VideoProperties(path, size, mtime)`: what the video says of itself, by one ffprobe and one `mkvmerge -J`: its lengths, chapter starts, subtitle tracks, and how it is encoded (`Encoding`: its picture, its audio tracks, what wrote it, and when) | every video |
| `VideoPackets(path, size, mtime)`: what its streams hold, the whole file read: each video, audio, and subtitle stream's packets, hashed with SHA-256 and counted, the video first | the completed folder's videos |
| `DiscStructure(path, contents)`: its content hash, and a Blu-ray's playlists and which of its clips are short, or a DVD's titles with their cells; of an image, also its CRC64, how far it is short of whole, and where each title lies | every raw folder, keyed by the hash of every path under it with its size and time |

A file or a disc is one measurement for each way of reading it, not for each
rule that asks. `VideoProperties` is what a video says of itself and its
streams, read in under a second. `VideoPackets` is what those streams hold,
and reads the whole file. So a raw MKV, or each of a film's videos in the
library, is paired without reading gigabytes. Filing edits a video's
properties and never its packets. A part that can't be read says why in a field
of its own (`encoding_unread`, `directory_unread`), so it fails only the rule
that reads it. The measurements of a single file share one base,
`FileMeasurement`.

Four kinds of measurement are asked by a stage as it plans, not up front
(`needs.ASKED_BY_STAGES`). One is `AudioOverlap(videos)`, how much audio two
videos share, by their Chromaprint fingerprints (`analysis.fingerprint`
and `analysis.alignment`). Its two videos are each keyed by path, size,
and time, and kept in path order: the comparison has no direction, so a
rule that compares the same two files asks the one need, and which is the
feature is the asker's to know. Classify asks it of each title of 40
minutes or more and the feature, once it has found the feature; a whole
and its parts, and a library's copy against a new one, are the same
question of other pairs. A case records the coverage and the windows
counted, never the fingerprints: a film's is about 200 KB compressed, and
a case is read by people too. Each file's fingerprint is kept for the run,
so a video compared with several others is decoded once. A run's report
counts a comparison as the two videos it read. It is answered from
earlier cases while neither file has changed, as every measurement is.
The cost is a library path's: an old case replayed under a rule that
compares a pair it never compared is `unanswerable`.

Another is `FileHash(path, size, mtime)`, a file's bytes hashed whole
(`analysis.whole.file_hash`), which choose asks of a job's raw file and the
library's file at its place. Choose asks `VideoPackets` of the library's
videos too, which are in no job's listing, and of each MKV extracted from the
job's image that is as long as one filed. A video's stream alone isn't
enough to call two copies the same: a preset changing only the audio
leaves the video's packets as they were. Filing's edit writes tags and
flags, never packets, so a filed copy hashes as it did before. Each reads
its whole file, an image several gigabytes, and is answered from earlier
cases while its file is unchanged.

Two are of a Blu-ray backup, each keyed by its folder's contents
(`FolderMeasurement`, as `DiscStructure` is). `FolderHash(path, contents)` is one
hash over a folder's every file, which choose asks of each top folder of the
job's backup and of the library's, once the two listings agree in every path and
size. `PlaylistTracks(path, contents, playlist)` is a playlist's audio and
subtitle tracks, by `mkvmerge -J`, the tracks a transcode of it could have kept.
Choose asks it only of the playlists whose transcodes it compares, at two seconds
each, where a disc can have hundreds.

Two more are of a DVD's title, for a disc with no CRC64. `TitleStreams(path,
size, mtime)` is each stream of a job's MKV, hashed with the closed captions left
out of its picture. `CellStreams(path, size, mtime, sectors)` is the same of the
sectors of a filed image that the title's cells play. Python reads those sectors
and gives them to ffmpeg (`tools.feed`), which can't be told to read part of a
file. ffmpeg holds what it reads while it looks for the streams, so that is
bounded at 200 MB.

Of the library's files, choose also asks `VideoProperties` of its transcodes
and `DiscStructure` of the folder holding its image. It asks for a video's
packets last, once both have been found, since only `VideoPackets`, `FileHash`,
`FolderHash`, `TitleStreams`, and `CellStreams` read so much.

Before join, `nothing_left(job, measured, answers)` decides
whether anything of the job's is on the share. Five stages more need answers:
nothing left the case folder's, join TheDiscDB's reply for a disc with a
content hash (`DiscLabels`), identify TMDB's films for the IMDb id and then
the film's record (`TmdbFind`, `TmdbMovie`), classify each long title's
audio against the feature's (`AudioOverlap`), and lay out what the library
holds of the film (`LibraryEntries`): every folder holding it by
`FilmKey.matches`, each listed as a job's folders are, which says whether
each path it writes is taken. Where lay out finds the library holding
the film, choose asks its pairs' measurements. A stage missing one
returns its needs, and planning stops there. A film's plan takes five passes, a failed
job's leftovers two, and nothing left three.

A plan is its decision alone: its gate, checks, and operations. Its case
holds what it was decided from, each fact once: the manifest, the
analysis, and every need with its answer (`answers`). Before filing, the
executor checks that this evidence is still today's
(`executor.differences`): the manifest, every path the analysis found,
and every recorded need, asked again of the live answerers. TMDB's and
TheDiscDB's answers are cached for the run (`run_cache`), so asking them
again doesn't reach them; the library is asked afresh. A measurement is
asked of the measurer alone (`answerers.Measurer`), never of earlier
cases: one this run made is in the run's cache, and one taken from an
earlier case is measured afresh, in dry run too. Where the listing
changed, nothing is measured, since a changed file would be measured
under the key it was listed by. The evidence matching, the plan is the
one today's would make.

A source's answers are cached only as long as nothing can change them
unseen:

| source | cached for | why |
|---|---|---|
| the library | never | the run changes it: a later manifest must see an earlier filing, and the check before filing the share as it is |
| TMDB, TheDiscDB | the run, one process | nothing reelbarrow does changes them, and two manifests of one film ask once. Never longer: a source corrected between runs is seen by the next |
| the case folder | never | the run writes it as it files |
| a measurement, made | the run, one process | keyed by its file's path, size, and time, so a file is read once a run, the check before filing included. The measurer refuses a file whose size or time no longer match its need (`ShareChanged`), so its new content is never kept under the old key |
| a measurement, from earlier cases | while planning, as long as its file's size and time are unchanged and its `measure_version` is today's | answered from the newest of the unit's own cases holding it (`EarlierCases`), never another unit's. One that failed is made again. The check before filing never takes one from an earlier case |

While planning, `answerers.Measuring` answers each measurement from earlier
cases, else from the measurer, and keeps what it read and why for the
run's report: *new*, *changed since its last case*, *measured by older
code*, or *failed last time*.

A case of an older schema is read through its upgrades, each to the next,
and keeps the name its file has (`case._from_schema_1`, `_2`, `_3`, `_4`).
Schema 1 kept its replies and library answers apart from its needs;
schema 2 held its measurements in its analysis, which become answers at
`measure_version` 0, which no run reuses; schema 3 asked the library a
path at a time and took a video's MD5. Its library answers become
`LibraryEntries` where the library held none of the film, and are
dropped where it held a folder, of which they recorded no listing; its
MD5s are dropped, as a SHA-256 can't be made from one. Schema 4
measured a video as its probe, its streams' hashes, and its subtitle tracks
with their events: the tracks go to its properties, and the events to its
packets, as their count. The upgrades read JSON in each schema's own form,
never through today's models. So the case
folder's filed units, which nothing left reads, still load, and a replay
of a case with a transcode reports the packets it lacks.

Planning stops at the first stage with nothing to hand on, and the plan is
the checks made so far with no operations. `plan.assemble` sorts the
checks into `Rule`'s order, refuses two of one rule and path, and gates.

Where the code still falls short of the design's target:

| the design | as built |
|---|---|
| `Measure`, hold | the measurements are needs, answered before planning, but for the audio comparison classify asks. No plan is held: a service that doesn't answer leaves the unit unplanned (`ServiceError`), and the next run asks again |
| choose, and related copies | its six tiers: a job whose every copy the library holds, the same or better, deletes its own, as does a failed job that left a raw copy alone of a disc the library holds whole; and one whose set is the better replaces the library's. Better is weighed for a DVD ripped to MKVs alone against the disc's image, known by its CRC64 or, where the disc has none, its streams; for a disc kept whole against the same disc kept in the same form; and for a DVD's image against the MKVs filed of it. Every other weighing of a job against the library goes to review on `library`: another disc of the film ([second-disc](../todos/second-disc.md)), and an entry from before reelbarrow ([library-conformance](../todos/library-conformance.md)) |
| classify's rules by fingerprint | two stand-ins: every copy's video stream hash differs; no DVD image title's transcode holds 95% of another's cells, and then wholes and parts are recorded by the manifest, or there are fewer than three titles, or no two Blu-ray titles play the same clip, nor two DVD image titles the same cell. A title of 40 minutes or more beside the feature is compared by its audio, but another cut and another work aren't told apart: each goes to review, and an edition isn't named |
| a raw copy of any form | MKVs written while the job ran, and a Blu-ray backup or DVD image the manifest records. A DVD image's title is paired through its MKV, which must be one unbroken run of the title's cells; which cells MakeMKV kept is inferred so, and not recorded ([kept-cells](../todos/kept-cells.md)) |
| situations 2–9 | none planned: each goes to review on a failed check |
| a check's copies and evidence | a check is its rule, its path, whether it passed, and its sentence |

## Tests that hold the architecture

- `test_write_guard.py`: only `executor`, `exporter`, and `case_folder` write,
  each where it is allowed, and only `analysis/tools.py` and the executor
  start a process. A test that builds a share takes the `guarded` fixture.
- `test_planner_imports.py`: the planner and its stages import only
  types, never a client, a service interface, the gatherer's loop, a
  measurement, or the executor.
- `test_gather.py`: the loop answers until a plan needs nothing, and each
  of its guards stops a planner written to misbehave.
- `test_measurements.py`: every measurement a stage reads is one the
  planner asks up front, every fixture holds every measurement of its
  listing, a kind a stage asks is asked of no listing, and a schema-1 or schema-2 case reads through its upgrades and plans as it
  did. `test_measure_version.py`: any change to the measuring code fails
  until `MEASURE_VERSION` is raised, or the change is declared not to
  measure differently by recording its hash alone.
- `test_plan_cache.py`: `plan` and `file` on a share of real media, run
  twice, counting every tool started. A run after another reads nothing; a
  replaced transcode is read alone; a measurement from an earlier case is
  made afresh before filing, and one made this run isn't.
- `test_replay.py`: every planner fixture in `tests/fixtures/<situation>/`
  replays `same`, and its `plan.txt` byte for byte.
- `test_any_order.py`: every fixture's manifest laid out on one synthetic
  share and filed as `file` would, in six shuffled orders, each repeated
  until a run changes nothing, ends in the same library (*Any order*, in
  the design). One disc is filed by another's manifest, *Von Ryan's
  Express*'s re-rip, whose folders reach the share once the first filing
  has freed their names: whichever is planned first, the library ends
  holding the first filing alone. Another, *The Shack*'s, was ripped before
  the job that files it, and deletes itself once that one has, as does
  *Everything Everywhere All at Once*'s failed rip. *The Polar
  Express*'s two rips both file, and whichever is first, the library ends with
  the better's transcodes. *The Great Race*'s re-rip reaches the share once the
  first filing has freed its folders' names, and its image replaces the MKVs
  filed. The test catches, too, a plan that depends on an unrelated one's
  outcome.
- `test_plan.py`, `test_plan_extras.py`, `test_leftovers.py`: the fixtures
  table's rows through the whole planner; `test_stages.py`, each stage
  given only what it reads.
