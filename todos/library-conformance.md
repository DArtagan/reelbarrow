# library-conformance: the existing library, brought to today's conventions

## Opening prompt

> Run reelbarrow over what is already in the library, most of it filed by hand
> years ago, and bring each entry to the conventions of *Target layout*. Read
> `todos/library-conformance.md`, then *The library's conventions*, *Situation 9*,
> *Target layout* and *Any order* in `docs/design.md`. Nothing here has been
> designed beyond this spec's outline; settle the open questions with Will
> before building.

## Why

Proposed by Will on PR #15 (2026-11-09): *"it might be useful to run reelbarrow
on the existing library, ensuring that previously filed entries in the
library, often done manually many years ago, are compliant with our present
best-practice conventions."* It also makes *Any order* cheaper: an entry with a
`disc.json` compares on everything, while one without compares only on what can
be measured from its files.

## Scope

- **A source with no manifest**, built by [library-source](library-source.md):
  each library entry is one unit of work, planned from a scan. This spec
  decides what those plans do.
- **`.ignore` in every `raw/` before Jellyfin sees the library.** Jellyfin
  keeps an item once indexed: a raw MKV it scanned without `.ignore` stayed
  a film after `.ignore` was written, through rescans and the library
  recreated (E52). The 2024 entries' flat
  `raw/` folders get it first, ahead of anything else here.
- **Plans of conformance only**: the folder renamed to carry `{tmdb-N}`, the
  flat `raw/` split into `raw/<VOLUME LABEL> {thediscdb-<content hash>}/` with
  `disc.json` where the disc's identity can be measured, sidecars and ignore
  markers written, and names folded to ASCII. No media is replaced or
  deleted here.
- **A film here ripped again**, which has a section of its own below.
- **The library's raw copies and their content hashes** (E54, in
  `captures/extras/rb-hash2.jsonl`). Its 4 Blu-ray backups, 96 DVD images,
  and 1 `VIDEO_TS` folder can be hashed. Its 11 Blu-ray images can't yet:
  they hold UDF 2.50 alone, whose directory is in a metadata partition that
  `analysis.udf` doesn't read (*The Dark Knight*, the Ghost in the Shell
  discs). *I Love Lucy - Disc 3* has no file system at its start, so it is
  no disc image as made. Reading UDF 2.50 is this spec's to add, if these
  are to get disc folders. Of the library's images, only *Fellowship of the
  Ring*'s discs 1 and 2 are in TheDiscDB, so most of its extras take the
  fallback (*Disc identity*, in the design).
- **Embedded tags** on each entry's transcodes, through the `tag` operation
  (*Sidecars and embedded metadata*), since the 2024 entries were
  filed before reelbarrow tagged anything (Will, 2026-11-11, moving tagging
  ahead of first-filing so this is the only retrofit). Raw copies stay
  untagged.
- **Extras out of `extras/`**, which Plex doesn't read: 44 MKVs in 14 film
  folders, none shown by Plex as an extra (measured 2026-11-11). Each moves to
  its extra type folder, named by TheDiscDB where it knows the disc, otherwise to
  `Other/`, as the design's *Extras* says. Proposed, not yet put to Will: a
  2024 extra's file name may be all that's known of it, so where TheDiscDB
  has nothing the name is kept rather than replaced by the fallback
  name, unless the disc's number can be measured. A better copy
  arriving is *Situation 9*'s fold, through an ordinary manifest.
- **The same gate.** A plan files automatically only when its identity meets
  the bar in *Confidence*; anything else is review. A misfiled entry is a bug.
- **A filed film's manifest, changed since its filing.** A nightly run
  notes that a filed unit's manifest has changed and plans it nothing
  left, filed, all the same: a filing is of the unit, not of one version
  of its manifest (*What identifies a manifest*, in the design). Whether
  today's manifest would have filed it otherwise is asked here, of each
  filed film with a case in its folder: that case's evidence planned again
  on today's code, with its own manifest and with today's in its place.
  The two plans differing, a title corrected in ARM say, is evidence the
  filing was wrong. Will, 2026-12-16, choosing this over deciding it every
  run by replaying the filing from the case folder:

  > Is there an approach where we could take, that changed manifests are
  > detected but ignored - if they've already been filed?

  The same plan made again on today's code also says whether the filed
  film meets today's rules, which is what the rest of this spec asks of
  every entry.

## A film here ripped again

Was library-reconciliation's seventh tier, dropped for this spec to consider
anew (Will, 2027-01-01: *"Let's drop T7. I'll consider it anew with the
library-conformance project."*). 64 of the library's 124 film folders have no
`{tmdb-N}` and hold one image, most with a 2013 `.m4v` beside it. When one's
disc is ripped again, the job stays in review on `library`:

| film | jobs | fails beside `library` |
|---|---|---|
| *Avatar* | 141 | nothing |
| *The Princess Bride* | 164 | nothing |
| *Shrek the Third* | 105; 28 and 44, MKVs | 105 on three pairs of titles that are one ([hard-movie-cases](hard-movie-cases.md)) |

**Measured 2027-01-01**, in one-off pods, the share read-only
(`captures/library-reconciliation/zoom-out/` and `t6-t7/`):

- **The old image is the new rip's disc**, though neither its content hash nor
  its CRC64 says so. Their titles are the same, sector for sector, once the
  navigation packs are left out: they hold disc addresses, which the 2009 and
  2010 rips rewrote. Of the three discs' 75 titles four differ, all Shrek's,
  and the old image has 4 or 8 sectors of each: a ripper blanked them. Those
  rips also left out menus (Shrek's has no `VIDEO_TS.VOB`).
- **The `.m4v` pairs by its length and chapters** with the new transcode, no
  fingerprint needed: within 0.12 s and 0.18 s, each file's chapters counted
  from its own first. HandBrake 0.9.9 wrote that one at a negative time. The
  new transcode is the better by its container (*Which transcode is better*,
  rule 3).

**Why the planner leaves them:** lay out files only a film the library lacks,
and choose looks for the disc in `raw/<LABEL> {thediscdb-<hash>}/`, where the
old image isn't. Choose also refuses a folder not named as a filing names it.

**What Will has said of it**, none of it final: the new rip's image is kept (*"we
need to build a rule around keeping the new rip, at least in these
circumstances. Or maybe we always keep the new rip."*), and moving files already
in the library is this spec's work.

**The ways weighed**, to decide here:

- **File the new rip as if the film weren't there, then delete the old entry**,
  once its image is found to be the same disc and its transcode the lesser. Plex
  has to scan both folders, which keeps the watched state (E48), and the
  executor scans only folders it writes into. A trailer fetched from elsewhere
  (`Avatar (2009)-trailer.mp4`) is in neither rip.
- **Conform the entry first**, and then weigh the new rip as any other. The
  image still has another content hash than the rip's, so comparing the two by
  what they hold is needed either way before one is deleted.

## Identity: the disc's name and the runtime (proposed, not yet decided)

Nothing on the share is evidence of identity by its name (`AGENTS.md`), and
that includes a folder name chosen by hand. Plex's match (E16: 91 of 96
online-matched) came from the folder's name, so it isn't independent of it
either. A name may *propose* a candidate; the evidence has to come from
elsewhere.

The proposed bar is the film row of *Confidence* as it stands: an
identification from the **disc's own name**, and exactly one disc title within ±3%
of TMDB's runtime. A disc's name is set when it is mastered, not by whoever
filed it, and it is what ARM's identification starts from (the volume label, through
OMDb). Under this bar the `AGENTS.md` rule stays as written. Will called the
choice *"very tough"*; settle it with him before building. The alternatives
were measured only as far as below.

**Measured 2026-11-09**, read-only from the reelbarrow pod over the 105 folders
in `/video/movies`. The scripts and results are in
`captures/library-identity/` in Will's checkout, gitignored.

- **Runtime.** The longest file outside `raw/` and `extras/` that isn't a
  trailer, against the `<runtime>` in the entry's NFO, which is TMDB's for the
  NFO's ID. 78 within ±3%, 4 within 10% (*Attack the Block*, *On Any
  Sunday*, *Sinbad*, *Sintel*), 7 beyond, 5 with no runtime in the NFO, 12
  with no transcode to measure. Of the 7 beyond, the three *Lord of the Rings*
  films are each split across two files (situation 4), *Guns, Germs and Steel* is a
  three-part series, *Animusic 2* and *Phil Collins* are a performance and a
  concert, and *X-Men: First Class* is 15% long, unexplained.
- **What an entry records.** 103 of 105 have an NFO with an IMDb or TMDB ID;
  22 carry `{tmdb-N}` in the folder name. *2022 Laguna Seca* and *Porter
  Robinson – Worlds* have neither.
- **The disc's name**, from the headers alone, nothing mounted:
  - **79 ISOs**: 74 DVD images with an ISO 9660 volume label, 5 UDF-only
    Blu-ray images with a UDF volume label. 72 name a film
    (`SHREK_THE_THIRD`, `NARNIA_1_LION_WITCH_AND_WARDROBE`); 7 are cryptic or
    generic (`PI30NNW1`, `PRE0NNW1`, `PR41NNE1`, `GS_DVD`,
    `VIDEO_DVD`, `CDROM` twice).
  - **The Blu-ray embedded name** in `BDMV/META/DL/bdmt_eng.xml`: present in
    all 4 `BDMV` folders (*Pacific Rim*, *Quantum of Solace*, *Skyfall*,
    *"MARVEL'S THOR: RAGNAROK"*), and found in 2 of the 5 UDF ISOs by scanning
    their first 0.5–1 GB, among them *On Stranger Tides*, whose volume label is
    `PR41NNE1`.
  - **MakeMKV's Matroska `TITLE` tag** in the 12 MKVs under `raw/`: only *Django
    Unchained* and *Dune*. The rest, ARM-style `C1_t00.mkv`, have none.
- **Both together: 57 of 105** have the runtime within ±3% and a disc name
  that identifies the film, judged by eye rather than by a TMDB search of the
  normalised name, which the rule itself would use. About 5 more could pass
  once the runtime is measured from the disc where an entry has only an ISO
  (three *Pirates of the Caribbean*, *The Pixar Shorts*), so about 62 is this
  bar's ceiling.
- **What remains.** 21 pass the runtime with no disc name to check: 13 are
  2024 `{tmdb-N}` entries with no raw or untitled raw MKVs (*Dredd*,
  *Gladiator*, *The Shawshank Redemption*…), 2 have generic volume labels (*My
  Neighbor Totoro*, *Redline*), and 6 have no disc (*Ip Man*, *Summer Wars*…).
  15 have a disc name but no runtime pass, mostly the split films, series,
  concerts and shorts above.
- **The DVD CRC64.** Only 18 of the 74 DVD images kept the disc's own file
  timestamps (*The Matrix*'s read 1999-07-30); 56 were re-stamped when the
  image was made, one timestamp for every file, as Shrek's was (E24). pydvdid
  can match a pressed disc only for the 18, which would join a later ARM
  re-rip of the same disc by `crc_id`. It is computed from
  the unmounted ISO (`analysis.crc64`), exactly on every one of ARM's images
  (E74).

**Worth a look by hand**, found by these measurements: *The Return of the
King*'s folder holds an ISO labelled `FELLOWSHIPOFTHEKING1` beside
`RETURNOFTHEKING2`, either a volume label quirk or a *Fellowship* disc in the wrong
folder; and *X-Men: First Class*'s 15% surplus.

## Open questions

- **The bar above**, and what becomes of the entries it can't pass: review,
  or a content signal first (a title card, the film's name on screen, read by a vision model, or a
  dialogue window against OpenSubtitles), neither measured.
- **TV entries**, whose layout is *Target layout*'s TV section and whose
  episodes were matched by hand. By the time this spec is started,
  [series-by-thediscdb](series-by-thediscdb.md) and
  [episode-matching](episode-matching.md) have filed series, so how a TV
  entry is confirmed can follow theirs.

## When done

The design's *Target layout* says the 2024 entries keep their flat `raw/` and
are not migrated. That line is replaced by what this spec does.

## Done when

- Every movie entry in the library has a plan, and each automatic one is
  carried out.
- Plex shows each changed entry, with its watched state intact, without a
  manual scan.
- No media file in the library was lost: its count and total size before and
  after, by folder, match apart from sidecars.
