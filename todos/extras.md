# extras: TheDiscDB's disc identity, and extras named and filed from it

## Opening prompt

> Make TheDiscDB's content hash reelbarrow's disc identity, migrate what
> already uses the old ones, and name and file a film's extras from
> TheDiscDB, or by the fallback where it doesn't know the disc, in the kind
> folders Plex reads. Read `todos/extras.md`, then *Decisions already made*
> (the two on extras), *Disc identity*, *The raw copy's record*, and
> *Extras* and *Sidecars and embedded metadata* under *Target layout* in
> `docs/design.md`. The share is read-only until the migration's step says
> otherwise.

## Why

**Plex doesn't see the library's extras.** The 2024 entries keep them in
`extras/`, and Plex's list of extras folders has no `extras`. Of the 44 MKVs
in 14 film folders' `extras/`, Plex lists none (E40).

**Will chose how extras are named** (2026-11-11, in the design): TheDiscDB's
name and kind where it knows the disc, otherwise a name made of the disc's
volume label and the disc title's number, in `Other/`, with embedded tags made only of
what is known. *Decisions* below refines it.

**Naming from TheDiscDB needs its disc id**, and measuring which of its ids
reelbarrow can compute (*What was measured*) showed that its content hash
does everything reelbarrow's own disc ids do, and more. So the disc's
identity moves to it, here, before anything else is filed under the old
ones.

This spec comes before [manifest-loop](manifest-loop.md), which plans the
first films with extras: *The Great Race* (job 29, a DVD, one extra) and *The
Polar Express* (job 25, a Blu-ray, three extras).

## Decisions

Will's, recorded verbatim where he gave words.

- **An extra's name uses the disc's own number where there is one, and
  MakeMKV's file name otherwise** (2026-12-01): *"If we can get a real
  track;playlist number that's critically best. Otherwise, using MakeMKV's
  raw file name as the fallback convention is fine with me."*
- **Old jobs' disc title numbers aren't recovered** (2026-12-02): *"For now
  then, we're not going to attempt to recover old job's title numbers."*
  ARM's job logs might hold them for a DVD ripped before the raw copy's
  record; reelbarrow doesn't read ARM's logs, its input being the manifest.
- **A TheDiscDB match is by content hash only** (2026-12-03: *"For now,
  Option a. Content hash only. Correctness matters. If we add a feature to
  start submitting to TheDiscDB, then we may want to open that back up."*).
  An extra takes a TheDiscDB label only when the disc matches by its
  content hash and an entry matches the extra's disc title in number and
  in length within a second (TheDiscDB keeps whole seconds). Matching by
  the film and its disc titles' lengths is not done. The fallback is always safe, so it never
  sends a plan to review; a wrong name from a wrong match is a misfile
  (*Confidence*).
- **Where several TheDiscDB release records share a content hash, an
  entry takes only the label they agree on** (2026-12-03: *"Take titles that are agreed
  upon across matching records, fallback for the rest."*). An entry is
  labelled when every release record that labels it gives the same name
  and type; an entry only one labels takes that one's label; an entry
  they label differently has none, and its extra takes the fallback.
- **An extra whose TheDiscDB label is `MainMovie` or `Episode`, which
  the planner would file as a film's extra, sends the plan to review** (2026-12-03:
  *"Yes, that's a conflict and should be reviewed."*). It may be a second
  film (case 6) or another version of the feature (Dredd's `00800.mpls`
  *Dredd (3D)* beside `00801.mpls` *Dredd*).
- **`Music` files as a featurette, as `Extra` does** (2026-12-03: *"Let's
  go with Featurettes, as for Extra."*).
- **reelbarrow reads TheDiscDB through its API** (2026-12-03: *"Option C,
  let's use their API."*), each reply recorded as TMDB's are. See
  *Reading TheDiscDB*.
- **An MKV-only DVD's fallback is its volume label, then MakeMKV's
  numbering**
  (2026-12-03, option A): `THE_GREAT_RACE_B2_t01.mkv` from
  `THE GREAT RACE-B2_t01.mkv`, the part after MakeMKV's last `-`.
- **TheDiscDB's types map to Plex's folders** (2026-12-02: *"we need to
  have a mapping from TheDiscDB's types to Plex's types, so we know what
  folders to file them in"*). See *Types to folders*.
- **The fallback name is the volume label and the disc title's number,
  named for its numbering** (2026-12-02, option B, *"Leading zeroes are fine"*):
  `<volume label>_disc_title_<n>.mkv`, `<volume label>_playlist_<nnnnn>.mkv`,
  or `<volume label>_<MakeMKV's numbering>.mkv`. `title_<n>`, the 2026-11-11
  form, would read as ARM's `title_N.mkv`, a HandBrake title number.
- **The disc's id isn't in an extra's name; two names that meet send the
  plan to review** (2026-12-02, option C, *"Unless there are any other
  options to identify a 'disc number'"*). None was found (*A disc's number
  in a set*).
- **An extra's tags hold its film at 70 and itself at 50** (2026-12-02,
  option B), as an episode's hold its show at 70. See *Examples*.
- **TheDiscDB's content hash is the disc's identity, computed at rip time
  from now on; ARM's CRC64 stands in only where no content hash exists**
  (2026-12-03, choosing *"options 2 & 3 together"*). *"A migration is
  acceptable. We're still forming the system, now is the time to build the
  right thing."* It is folded into this spec, not one of its own (*"We can
  fold all of this into the present spec."*).
- **The raw folder's tag is `{thediscdb-<hash>}`** (2026-12-03: *"`thediscdb`
  as the prefix please"*). A disc with no content hash keeps
  `{dvd-<crc64>}`.
- **Extras are laid out for Plex and Jellyfin; Kodi isn't designed for**
  (2026-12-03): *"we do not need to presently design for Kodi - let's
  focus on Plex & Jellyfin. If Kodi compatibility comes up, we'll launch a
  new project for it at that time."* What Kodi does with the layout is
  recorded in *The players*, for that project.
- **TheDiscDB down holds a plan, as TMDB down does** (2026-12-04): *"As
  one would be retried, as exceptions would be handled, so too should the
  other. If TheDiscDB is down, we may want to consider holding off from
  filing - as there's not another opportunity for us to know the most
  'correct' way for the extras to be filed."* A disc TheDiscDB doesn't
  know is still an answer: it gives no TheDiscDB labels, and reelbarrow's naming
  gives each extra without one its fallback name.
- **The migration is planned here, and old rips may be migrated too**
  (2026-12-03: *"Include plans in the spec for a migration. If useful, we
  can also consider migrate old rips"*).

## Three numberings

A disc holds several videos, and three things number them. The records name
each number after what counts it (*The raw copy's record*), and so does this
spec.

- **The disc's own number**, fixed when the disc is made and the same on
  every rip. A DVD's is its `disc_title`, the title number in its IFOs that
  `lsdvd` lists. A Blu-ray's is its `playlist`, a file such as
  `00083.mpls`. TheDiscDB keys most of its entries by this number. The manifest's
  `titles` and `disc.json` hold it from job 76 onwards.
- **MakeMKV's file name**, the `extracted` MKV such as `B1_t03.mkv`. MakeMKV
  keeps only disc titles of seven minutes or more and counts the ones it keeps
  from zero, so `_t03` isn't the disc's number. It is stable for a given
  rip's raw copy.
- **HandBrake's number**, the *N* in ARM's `title_N.mkv`. It changes
  between rips of the same disc, and the exporter replaces it with the
  transcode's path, so it never names anything in the library.

## What was measured

Scripts and results are in `captures/extras/`, each result checksummed in
the pod and after the copy.

### TheDiscDB's data (2026-12-02)

<https://github.com/TheDiscDb/data>, MIT-licensed, read at commit `9586ddb`
(2026-11-29); its JSON alone is 263 MB, its images make it 1.7 GB.

- **7,071 disc files** under `data/movie`, `data/series` and `data/sets`,
  as `<Title (Year)>/<release>/discNN.json`: 4,396 Blu-ray, 1,517 DVD,
  1,158 UHD. 6,514 carry a `ContentHash`. 817 also have a newer
  `discNN.odm.json` in a published format, the *optical-disc-manifest*
  v1, which lists its identifiers by kind and every file's size; it is
  where the data is heading, ImportBuddy, which wrote the older files,
  having been retired.
- **An entry**, under `Titles` in its files, has a `SourceFile`, a
  `Duration` in whole seconds, and an `Item` with its `Title` and `Type`,
  null where nobody labelled it (266,991 of 322,418). A DVD entry's source
  is its disc title number (`01`); a Blu-ray entry's is a playlist
  (`00083.mpls`) or a single clip
  (`00086.m2ts`).
- **The labelled types:** `Episode` 17,973, `Extra` 17,653,
  `DeletedScene` 5,758, `Trailer` 4,129, `MainMovie` 3,714, `Featurette`
  3,072, `Other` 1,752, `Interview` 545, `Short` 367, `Music` 315, `Scene`
  149.
- **One content hash can be several disc files**: 97 of its 6,416 hashes
  are. Pacific Rim's matches a 2014 Blu-ray and a Mexican 3D release, which
  label one 62-minute playlist `Featurette` and `Extra`.

### Its ids (2026-12-02)

The *optical-disc-manifest* specification
(<https://github.com/TheDiscDb/optical-disc-manifest>, section 4) defines
them:

| id | from |
|---|---|
| `thediscdb-content-hash`, its lookup key | MD5 over each media file's size as an 8-byte little-endian integer, sorted by bare file name: `BDMV/STREAM/*.m2ts` (not `BACKUP/`, not `.ssif`), or a DVD's `VIDEO_TS/*.VOB`, `.IFO`, `.BUP`. Uppercase hex |
| `matrix256` | SHA-256 over every file's path and size |
| `aacs-disc-id` | SHA-1 of `AACS/Unit_Key_RO.inf` |
| `dvd-disc-id` | libdvdread's `DVDDiscID()`, MD5 of the first IFOs |

### Every raw copy on the share (2026-12-02/03)

Each id computed in the reelbarrow pod, read-only, for every Blu-ray backup,
DVD image and `VIDEO_TS` folder under `import/`, `movies/` and `shows/`:
87 Blu-ray backups, 158 images, 1 folder. 20 images, all outside ARM's
`raw/`, couldn't be read by the first survey's ISO 9660 reader; what they
are is below (*reelbarrow's own*).

- **A Blu-ray's content hash can be computed from its `.clpi` files.**
  Each clip's `.clpi` gives its packet count, and 192 bytes a packet is
  its `.m2ts`'s size (ARM's patch checks a backup's sizes so). On all 74
  complete backups every clip agreed, and the hash from the `.clpi`s equals
  the hash from the `.m2ts`s. On the 13 partial backups it gives the
  complete copy's hash: the 0.4 GB `raw/The-Polar-Express` joins the
  misnamed Mary-Kate folder, the partial Scott Pilgrim, X-Men and Downton
  Abbey copies their whole twins.
- **It divides the 87 backups into the same 74 discs the nav hash does**,
  none split, none merged. So it can replace the nav hash as the Blu-ray's
  identity.
- **A DVD's content hash** is computed from the sizes in the image's
  directory, which MakeMKV writes first, so a partial image gives the whole
  disc's: shown on the synthetic image cut short after its directories
  (`tests/test_content_hash.py`). No partial image of a real disc was at
  hand.
- **libdvdread's DVD id isn't stable across our images of one disc**: two
  Robin Hood images of one content hash have different ones, and so do two
  of its bonus disc. Matching by it found nothing. The DVD ids here were
  checked against libdvdread itself on four images.
- **`AACS/Unit_Key_RO.inf` survives in every backup**, in `MAKEMKV/AACS/`,
  but only 3 backups matched by it, TheDiscDB's older files not recording
  it.
- **An MKV-only DVD has no content hash**: its `VIDEO_TS` sizes weren't
  kept. That is every DVD ripped before 2026-10-21, and in ARM's `raw/` 79
  of 162 non-empty folders.

### What TheDiscDB knows of it (2026-12-03)

By content hash, counting each disc once:

| raw copies | discs | in TheDiscDB |
|---|---|---|
| Blu-ray backups (hash from `.clpi`s) | 74 | **42**: Dredd, both Dark Knight discs, Dark Knight Rises and its bonus disc, Batman Begins, Alien, Skyfall, Quantum of Solace, Casino Royale, Howl's, The Mummy and The Mummy Returns, 20 Downton Abbey discs… |
| DVD images | 134 | **3**: The Princess Bride, Fellowship of the Ring discs 1 and 2 |
| MKV-only DVDs | 79 folders | none can be looked up |

- **None of the fixtures table's discs is known**: not the Rescuers or Polar
  Express Blu-rays, nor the Pinky and the Brain, Shrek the Third or Robin
  Hood images. Of the table's films, TheDiscDB lists other releases of
  Polar Express, Field of Dreams, Robin Hood, Shrek the Third and Le Mans,
  and nothing of The Great Race, Hallelujah Trail, The Rescuers, Around the
  World in 80 Days, Monte Carlo or Bust! or Tweety.
- **26 DVD images in the library are of films TheDiscDB lists as DVDs, with
  no hash matching**: other pressings or regions, presumably. With matching
  by content hash only, their extras take the fallback.
- **Its labels against our disc titles**, on the 41 Blu-ray copies matched
  before the `.clpi` hash: of 511 labelled entries, 169 agree with our playlist by
  number and length within a second, and 272 are a clip that exactly one of
  our playlists plays alone, at its length. 441, 86%, would take
  TheDiscDB's name. 23 have the playlist's number but not its length
  (Downton Abbey's `00008.mpls`, 901 s, is 90 s there), and 45 are clips
  played alone by several playlists or by none: those fall back.

### The players (2026-12-03)

Plex 1.43.5.11029, production's version, and Jellyfin 12.4, the latest, each
in podman on the desktop, and Kodi 21.3 headless under Xvfb, each with its
own throwaway configuration, read one scratch folder on a local disk
(`captures/extras/players/`, with `kodi.sh`). Nothing touched the cluster,
Plex's production library or the share. The folder:

```
movies/.plexignore                              */raw/
movies/Night of the Living Dead (1968) {tmdb-10331}/
  Night of the Living Dead (1968).mkv           60 s
  movie.nfo                                     added for Kodi, below
  Behind The Scenes/Making Of.mkv
  Deleted Scenes/PINKY_AND_THE_BRAIN_D2_disc_title_4.mkv
  Featurettes/Flurry of Effects.mkv             segment title "Flurry of Effects"
  Other/GREAT_RACE_B1_t03.mkv                   no segment title
  Other/LOGICAL_VOLUME_ID_playlist_00083.mkv    segment title "Segment Title Of Playlist 83"
  Trailers/Theatrical Trailer.mkv
  raw/.ignore  raw/.nomedia
  raw/NOTLD {thediscdb-0123456789ABCDEF0123456789ABCDEF}/B1_t00.mkv, disc.json
```

| | Plex 1.43.5 | Jellyfin 12.4 | Kodi 21.3 |
|---|---|---|---|
| the film | matched, `plex://movie/5d77…` | matched, TMDB 10331, IMDb tt0063350 | one movie, from `movie.nfo` |
| the six extras | all six, under the film, none as a film | all six, under the film, none as a film | none; each logged *"No information found … won't be added"*, with *Ignore video extras* on or off |
| their kinds | `Trailers` trailer, `Deleted Scenes` deletedScene, `Behind The Scenes` behindTheScenes, `Featurettes` featurette, `Other` other | `Trailers` a local trailer; the rest Featurette, DeletedScene, BehindTheScenes, and `Other` Unknown | |
| an extra's title | its file name without its extension, segment title or none: `GREAT_RACE_B1_t03`, `LOGICAL_VOLUME_ID_playlist_00083` | the same, except a trailer's: `Theatrical Trailer.mkv` shown as *Theatrical* | |
| `raw/` | not indexed (`.plexignore`) | not indexed with `.ignore`; without it, `B1_t00.mkv` became a second film | skipped for its `.nomedia` (logged) |
| `{thediscdb-…}` in a raw folder | unseen | unseen | unseen |

- **Kodi sees extras only in an `Extras/` folder, only with *Ignore video
  extras on scan* off** (its default is on), and then as a version of the
  film, not by kind: a copy in `Extras/Kodi Extra.mkv` was listed as the
  film's *Kodi Extra*, `itemType` 1 in its `videoversion` table. With the
  setting on, it was skipped like the rest. It never scanned a kind folder
  as a film, so the layout costs Kodi its extras, not its library.
- **Kodi needs `movie.nfo` or a scraper to add the film at all**: without
  either, its local scraper added nothing. Every filed film gets one.
- **Jellyfin keeps an item once indexed**: after `.ignore` was removed and
  restored, the raw MKV stayed a film through two rescans and a library
  recreated, and went only with a fresh database. `.ignore` must be in
  `raw/` before Jellyfin first scans the folder, which the executor's order
  gives, sidecars being written in the same filing.
- **The title is the file name, in both servers**: an extra's segment title
  is ignored. So TheDiscDB's name has to be in the file name, folded, for a
  player to show it; the unfolded one is in the tags.
- **Jellyfin cuts a trailer's name at its last space-separated word**:
  *Theatrical Trailer* became *Theatrical*, reading ` Trailer` as a suffix.
  Other kinds kept their full names.
- **Not tried**: the CIFS mount, production Plex, and Jellyfin's lowercase
  folder names (`featurettes/`), which this layout doesn't use.

## Disc identity

**A disc is known by TheDiscDB's content hash.** For a Blu-ray it is
computed from the `.clpi`s, so a partial backup is known as its disc; for a
DVD, from the `VIDEO_TS` file sizes on the disc or in its image. **ARM's
CRC64 stands in only for a DVD with neither**, a rip that kept only MKVs.

- **At rip time**, the deployment's ARM patch computes it from the disc,
  beside the CRC64 it computes already, so every rip has one, an MKV-only
  rip included, and records it in the raw copy's record.
- **The exporter** carries it into the manifest's `disc` as
  `thediscdb_content_hash`. The manifest's `crc64` stays, as ARM's own
  record.
- **reelbarrow computes it from the raw copy** where the manifest lacks
  it: every job ripped before the patch. The planner compares the two where
  both exist, and a mismatch sends the plan to review.
- **The raw folder** is `<volume label> {thediscdb-<hash>}`, the full 32
  hex digits; a disc with no content hash keeps
  `<volume label> {dvd-<crc64>}`.
  TheDiscDB's hash is uppercase hex; the tag keeps it so, so it can be
  searched for as it is there.
- **`disc.json`** holds the content hash, and the CRC64 where ARM gave one.
- **The nav hash** (`analysis.bluray.hashes`) is retired: the content hash
  divides the share's backups exactly as it does. The listing hash, which
  told a partial copy from a whole one, is covered by `raw.check`.

A content hash is a hash of sizes alone, so two different discs could share
one. None of the share's 74 Blu-ray discs do. A collision would show as two
discs whose disc titles differ under one hash; the planner treats a disc
whose structure (its playlists' or disc titles' lengths) differs from another filed
under the same hash as a different disc, and sends it to review.

## The migration

Each step is a pull request of its own, in order. Nothing is filed under a
new id before its step lands.

1. **reelbarrow computes the content hash** from a Blu-ray backup's `.clpi`s
   and from a DVD image or `VIDEO_TS` folder, reading UDF images as
   libdvdread does. Tests on the synthetic image in `tests/fixtures/dvd/`
   and on `.clpi` fixtures, with one partial backup. **Done**:
   `analysis.content_hash` and `analysis.udf`, and `reelbarrow analyse`
   records a raw folder's `disc.content_hash`, or why it has none. On the
   share, see *reelbarrow's own*.
2. **The manifest and `disc.json` gain `thediscdb_content_hash`**; the
   schemas are regenerated. The exporter passes it on from the raw copy's
   record when the record has it. **Done**: `disc.thediscdb_content_hash`,
   left out when not recorded, from the record's top-level
   `thediscdb_content_hash` (*The raw copy's record*, in the design).
3. **The deployment's ARM patch records it at rip time** (the deployment
   repository's change, asked for here): from the mounted disc, as pydvdid
   reads it for the CRC64, into the raw copy's record. Verified on one DVD
   and one Blu-ray rip, against reelbarrow's computation from the raw copy.
   **Written, not deployed** (2026-12-04): the deployment repository's
   `video-library-ingest` branch, commit `9cfe4661`. ARM's identify step
   hashes the mounted disc, for every rip method, and the record takes it
   as the rip starts. The function, run in ARM's pod over three raw copies,
   gave reelbarrow's hashes. The two rips that verify it wait on Will.
4. **The planner names raw folders by it**, and falls back to
   `{dvd-<crc64>}`. Every fixture and test that names a raw folder changes.
   **Done**: `plan.disc_identity`. The hash as ripped and the hash from the
   raw copy are both used, and their disagreeing sends the plan to review,
   as do raw folders of two discs. `disc.json` records the hash it was
   filed under, beside ARM's CRC64. No fixture changed: job 34, the one
   filing case, is an MKV-only DVD and keeps its CRC64.
5. **Job 34's filed raw folder is renamed** to the form step 4 gives it, its
   `disc.json` rewritten to hold the hash, by one deliberate run, dry first.
   Job 34 is an MKV-only DVD, so its folder is expected to keep
   `{dvd-ef68a3c769a42a4f}`; then only `disc.json` changes, gaining nothing,
   and this step is a check that nothing else changes. **Checked, nothing
   to do** (2026-12-04): on the share its folder is
   `THOSE_DARING_YOUNG_MEN {dvd-ef68a3c769a42a4f}`, and its `disc.json`'s
   `disc` is the one the planner gives it now, `type`, `label` and `crc64`
   with no content hash. No run was needed.
6. **The design's *Disc identity*, the flowchart, *Target layout*'s examples
   and the manifest's documentation** are rewritten to say it. **Done**
   (2026-12-04), with the measurements as E50–E54 in its *Experiments*.
   The nav hash, `analysis.bluray.hashes`, is removed with its tests.
   Job 87's manifest in *The manifest* stays as exported, before the hash.

**Old rips**, as Will invited:

- **Blu-ray backups and DVD images in ARM's `raw/`** (74 backups of 61
  discs, and 9 images) need nothing: reelbarrow computes their hash when it plans them.
- **MKV-only DVDs** (79 folders in ARM's `raw/`, and every DVD in the
  fixtures table) can gain a content hash only by being ripped again, now
  that ARM records it. Not proposed: a re-rip is a person's time at the
  drive. Where one is re-ripped anyway, the new job's image supersedes the
  old MKVs as the raw copy.
- **The library's 2024 entries** keep flat `raw/` folders with no
  `disc.json`. Their 4 Blu-ray backups, 108 images (12 of them UDF) and 1
  `VIDEO_TS` folder get content hashes
  when [library-conformance](library-conformance.md) gives them disc
  folders; that spec is told so.

## Extras

### The boundary with manifest-loop

- **This spec** builds the function that names one extra: given the film,
  the disc, the disc title's number and measurements, and its TheDiscDB
  label, it
  gives the extra's folder, file name and edit (segment title and tags).
- **manifest-loop** decides which disc titles are extras, pairs each with
  its raw copy, calls the function, and plans the renames and `disc.json`.

Until then the planner's `extras` check still sends any film with disc
titles besides its feature to review.

### Types to folders

| TheDiscDB | folder |
|---|---|
| `Featurette` | `Featurettes` |
| `DeletedScene` | `Deleted Scenes` |
| `Trailer` | `Trailers` |
| `Interview` | `Interviews` |
| `Scene` | `Scenes` |
| `Short` | `Shorts` |
| `Extra` | `Featurettes` |
| `Other`, unlabelled, or no match | `Other` |
| `Music` | `Featurettes` |
| `MainMovie`, `Episode`, on a film's disc | not an extra: review |

- **`Extra` files as a featurette** (Will, 2026-12-03: *"Good call, let's
  do that"*). It is TheDiscDB's generic type, 233 of the 511 labelled
  entries on our matched discs, and most of what it labels are featurettes.
  `Other` shows as *other* in Plex and *Unknown* in Jellyfin (*The
  players*), the least a person can be told, so it is kept for the
  fallback, where nothing is known.
- **`Music`**, songs and performances, files as a featurette too: 315
  entries in all of TheDiscDB, none on our matched discs.
- **`MainMovie` or `Episode`** on a film's disc, where the planner found
  an extra, is a conflict between the two, and goes to review.

Plex's `Behind The Scenes` has no TheDiscDB type, so nothing files there.

### Which match, where TheDiscDB has several

A content hash can be several releases' disc, each recorded by its own
contributor: 97 of the repository's 6,416 hashes are. Of the 45 hashes we
matched, 2 are:

- **Pacific Rim** (`539095A0…`): in the repository at `9586ddb` its 2014
  Blu-ray labels 16 entries and a Mexican 3D release 2, disagreeing on
  `00214.mpls` (*All Featurettes*, `Featurette`, against *Focus Points*,
  `Extra`). Through the API on 2026-12-04 both label the same 2, and agree.
- **Despicable Me** (`AF111CC0…`): in the repository a Blu-ray combo pack
  labels 11 and a 2017 4K set's Blu-ray 1; through the API both label 11.

The decision is in *Decisions*. Which records a hash has is read from the
API (*Reading TheDiscDB*), and there they agreed (*The API's records*).

### The API's records (2026-12-04)

TheDiscDB's GraphQL, asked for every record holding each of the 45 matched
hashes (`captures/extras/api/gql/`, the query `by-hash.graphql`):

- **All 45 answered.** 6 hashes are held by two records: two Downton Abbey
  season 2 discs, each in two UK releases; Alien's Blu-ray in its 2013 and
  40th-anniversary releases; Pacific Rim; Dune's 4K disc; Despicable Me.
- **Every entry they label, they label alike**: 510 entries, none in
  disagreement. So the agreed-labels rule labels every labelled entry of the
  matched discs, and its fallback for a disagreement is, on these discs,
  never reached. It stays, the repository showing records can disagree.
- **The API and the repository differ** for Pacific Rim and Despicable Me
  (*Which match*), so counts taken from the repository (*What TheDiscDB
  knows of it*) are approximate; the API's are what reelbarrow reads.

### A disc's number in a set

Nothing reliable numbers a disc within a set, so that two discs with one
volume label don't meet:

- **The volume label often holds it**: `SYLVESTER_TWEETY_MYSTERY_D1`,
  `DOWNTON_ABBEY_SEASON_2_D2`.
- **TheDiscDB numbers a release's discs** (`disc01`), but only for a disc
  it matches, whose extras then take its names.
- **ARM records none.** MakeMKV's `B1` in `B1_t03` is MakeMKV's.

So two fallback names that meet send the plan to review: between the
extras of one plan, and between two discs filed into one film.

### A name a person sees

Plex and Jellyfin show an extra's file name, not its segment title or tags
(*The players*), so the file name is the name, and the tags are for other
readers. Agreed by Will, 2026-12-03:

- **TheDiscDB's name is folded** as every library name is
  (`reelbarrow.names.fold`, 255 bytes at most). The tags hold it unfolded.
- **A kind word at its end is dropped** (*"stripping the category from the
  filename is okay because the file has been placed into its category
  directory"*). Jellyfin cuts ` trailer` and ` sample` (after a space,
  `.`, `_` or `-`) and `-featurette`, `-scene`, `-clip`, `-interview`,
  `-short`, `-extra`, `-other`, `-deleted`, `-deletedscene` and
  `-behindthescenes` off a name (`CleanStrings` in its `NamingOptions`), so
  *Theatrical Trailer* showed as *Theatrical*. Dropping the word first makes
  both servers show the same name. 2,030 of TheDiscDB's 33,740 extras'
  names end so, 1,321 of them in *Trailer*. A name that is nothing but the
  word (*Trailer*) keeps it.
- **A name repeated within a disc takes the disc's number** (*"Sounds
  good"*): 202 of TheDiscDB's 4,296 discs with extras repeat one, over
  1,442 entries (*Deleted Scene*, *Warning*, *Previews*). Each extra sharing
  it gets ` (playlist_00014)` or ` (disc_title_5)`; one that doesn't keeps
  its bare name. A fallback name that meets another still sends the plan
  to review, as decided.

### Ignore markers come first

Jellyfin keeps what it has indexed: a raw MKV it saw without `.ignore` stayed
a film after `.ignore` came back, through rescans and the library recreated
(*The players*). Agreed by Will, 2026-12-03:

- **The planner requires `.ignore` in every `raw/` it files into**, an
  existing film's included, written in the same filing as the files.
  **Done**: written among the folders, before any move, and the `ignore
  markers` check refuses a plan that moves into a `raw/` first.
- **[library-conformance](library-conformance.md) writes `.ignore` into the
  2024 entries' flat `raw/`** before Jellyfin is pointed at the library;
  that spec is told so.
- **`.nomedia` stays**, being Kodi's and costing nothing.

### Examples

**Fallback names**, each from a real disc. The volume label is folded; the number
takes the field name `disc.json` holds it under.

- **A Blu-ray, by its playlist.** *The Polar Express*, job 25: volume label
  `LOGICAL_VOLUME_ID`, its extras `00019.mpls`, `00026.mpls` and
  `00027.mpls`, unknown to TheDiscDB:

  ```
  movies/The Polar Express (2004) {tmdb-5255}/
    The Polar Express (2004).mkv
    Other/
      LOGICAL_VOLUME_ID_playlist_00019.mkv
      LOGICAL_VOLUME_ID_playlist_00026.mkv
      LOGICAL_VOLUME_ID_playlist_00027.mkv
    raw/
      .ignore  .nomedia
      LOGICAL_VOLUME_ID {thediscdb-99A2FE4CD098CF02A7368BB007F882B1}/
        disc.json
  ```

- **A DVD, by its disc title.** *Robin Hood*'s bonus disc, job 87, an
  image: label `ROBIN_HOOD`, its featurettes disc titles 5 and 17, filed
  with *Robin Hood (2010)*:

  ```
    Other/
      ROBIN_HOOD_disc_title_5.mkv
      ROBIN_HOOD_disc_title_17.mkv
  ```

- **A DVD with no disc number, by MakeMKV's file.** *The Great Race*, job
  29, MKVs only: volume label `THE_GREAT_RACE`; its extra, `extras/title_2.mkv`,
  pairs with one of the raw folder's two MKVs, `THE GREAT RACE-A1_t00.mkv`
  and `THE GREAT RACE-B2_t01.mkv`. MakeMKV names each file
  `<its name for the disc>-<segment>_t<NN>`; the part after the last `-`
  is its numbering, and follows the volume label:

  ```
    Other/
      THE_GREAT_RACE_B2_t01.mkv
  ```

  Which of the two it pairs with is manifest-loop's to measure; `B2_t01`
  is for illustration.

**TheDiscDB's names.** *Dredd*'s Blu-ray, in ARM's `raw/` from the backlog,
content hash `6DB57584AE61EF31C06C76232A619B7D`, TheDiscDB's 2013 Blu-ray.
Each entry agrees with our playlist in number and length (`00452.mpls`
867.9 s, there 14:27):

| playlist | TheDiscDB | type | filed as |
|---|---|---|---|
| `00452.mpls` | *Mega-City Master - 35 Years of Judge Dredd* | `Extra` | `Featurettes/Mega-City Master - 35 Years of Judge Dredd.mkv` |
| `00453.mpls` | *Day Of Chaos - The Visual Effects Of Dredd* | `Extra` | `Featurettes/Day Of Chaos - The Visual Effects Of Dredd.mkv` |
| `00454.mpls` | *Dredd Featurette* | `Extra` | `Featurettes/Dredd.mkv`, its kind word dropped |
| `00455.mpls` | *Dredd's Gear* | `Extra` | `Featurettes/Dredd's Gear.mkv` |
| `00459.mpls` | *Theatrical Trailer* | `Trailer` | `Trailers/Theatrical.mkv`, its kind word dropped |

**A name repeated on one disc.** *The Shield*'s 2018 Blu-ray set labels the
entries of four playlists of one disc *Deleted Scene 01*:

```
Deleted Scenes/
  Deleted Scene 01 (playlist_00014).mkv
  Deleted Scene 01 (playlist_00015).mkv
  Deleted Scene 01 (playlist_00016).mkv
  Deleted Scene 01 (playlist_00017).mkv
```

**Tags**, for Dredd's `00454.mpls`:

| level | type | tags |
|---|---|---|
| 70 | `COLLECTION` | `TITLE` *Dredd*, `IMDB` `tt1343727`, `TMDB` `movie/49049` |
| 50 | `MOVIE` | `TITLE` *Dredd Featurette*, `CONTENT_TYPE` `Extra` |

A fallback's level-50 `TITLE` is its file name's stem, and it has no
`CONTENT_TYPE`. The segment title is the level-50 `TITLE` in both.

### Reading TheDiscDB

Tried 2026-12-03, against `thediscdb.com`, source read at `web` commit
`5c7f667`.

- **`GET /api/dischash/<content hash>`** is anonymous and read-only, made
  for external tools (*"MakeMKV/Jellyfin naming, re-extraction"*, its
  source says). It answers the film with its TMDB and IMDb ids, the
  release, the disc, and every entry with `source_file`, `duration`,
  `size` and `item` `{title, type}`; 404 for a hash it doesn't know; a hash
  in either case. Dredd's reply is 24 kB, in 0.4 to 2.2 s.
- **It answers one record only**: the first by its database id
  (`DiscLookupQuery.LookupByDiscHashAsync`). For Pacific Rim it gave the 3D
  release's 2 labels, not the 2014 Blu-ray's 16. So it can't serve the
  agreed-labels rule alone.
- **Its GraphQL (`POST /graphql`, anonymous)** filters media items by a
  disc's content hash and gives every release holding it
  (`captures/extras/api/by-hash.graphql`). It gave both Pacific Rim
  records, and both Despicable Me's.
- **Its data differs from the repository's.** For Pacific Rim's 2014
  Blu-ray, GraphQL gave 2 labelled entries, `00214.mpls` as *Focus Points*,
  `Extra`; the repository at `9586ddb` has 16, `00214.mpls` as *All
  Featurettes*, `Featurette`. For Despicable Me's 2017 set, 11 against 1.
  The other 43 hashes' labels were identical between the API and the
  repository. The site's database, not the repository, is what the API
  serves, and edits land there first.
- **Limits**: the source sets a rate limit only on submitting identifiers
  (10 a minute); lookups have none. One of 45 lookups made one a second
  timed out at 30 s and succeeded on retry. The GraphQL endpoint can be put
  behind an API key by configuration (`ApiKeyAuthentication:Enabled`); it
  isn't now.

So reelbarrow asks GraphQL for every record holding a hash. A disc it
doesn't know gives no labels, and reelbarrow's naming gives its extras the
fallback names; TheDiscDB not answering holds the
plan, as TMDB not answering does (Will, 2026-12-04, below). A plan records
the reply it was made from, in its basis, so a plan made again from the
same reply names the same, and a changed reply replans, as a changed
manifest does. Tests replay recorded replies, trimmed. TheDiscDB is asked
only for a disc's content hash: nothing else about the collection leaves.

### reelbarrow's own (2026-12-03)

`analysis.content_hash` run in the pod over the same 246 copies, read-only,
its result checksummed in the pod and after the copy
(`captures/extras/rb-hash2.jsonl`):

- **All 87 Blu-ray backups and the `VIDEO_TS` folder** gave the hashes
  measured above.
- **133 of 158 images** gave the first survey's hash.
- **5 images gave another**, because UDF is read first, as libdvdread
  does: *Skiing in the 70s*, both later *Pirates of the Caribbean*, *The
  Prestige* and *Iron Man 2*. On each, ISO 9660 lists some IFOs and BUPs a
  few sectors longer than UDF does, and UDF's equal what each IFO records
  of its own length. None was matched in TheDiscDB either way, and the API
  knows neither hash.
- **18 images are Blu-ray images**, 21 to 44 GB with UDF 2.50 alone (*Ex
  Machina*, *The Dark Knight*, the Ghost in the Shell discs), whose
  directory is in a metadata partition, not read here. They say so.
- **2 have no file system at their start**: *Last Exile 2* begins with an
  MPEG pack header and *I Love Lucy - Disc 3* with neither, so neither is a
  disc image as made. They say so.

None of these 25 is in ARM's `raw/`: all are 2024 or older, outside ARM,
for [library-conformance](library-conformance.md) to meet. Reading a
Blu-ray image's UDF 2.50 is left until a case needs it.

## Phase 2: build

**Built** (2026-12-04): `reelbarrow.thediscdb`, the GraphQL client with
recorded replies and the agreed-labels rule, and `reelbarrow.extras`, the
naming. Their tests, `tests/test_extras.py`, replay Dredd's, Pacific Rim's
and The Princess Bride's replies, trimmed, and an unknown hash's. The
design's *Extras* states every decision, and Kodi is out of it and of
[editions](editions.md).

Left to manifest-loop, which first plans a film with extras: calling the
naming for each extra it classifies, putting the TheDiscDB reply in the
plan's basis so a changed reply replans, a TheDiscDB that doesn't answer
holding the plan, and the extras' renames, edits and `disc.json` entries.
`name_extras` taking `None` for "didn't answer" goes then, that case being
a hold before naming is reached.

Built as listed:

- A module asking TheDiscDB's GraphQL for every record holding a content
  hash, its reply recorded in the plan's basis, giving each entry the
  TheDiscDB label its release records agree on.
- The naming function from *The boundary with manifest-loop*. Its tests
  cover:
  - an extra a TheDiscDB label names, by playlist and by a clip one playlist plays
    alone;
  - an extra whose length disagrees, which falls back;
  - a hash TheDiscDB holds twice, agreeing and disagreeing, from
    Pacific Rim's reply;
  - a disc it doesn't know, falling back;
  - an extra whose TheDiscDB label is `MainMovie` or `Episode`, where the planner found an
    extra, which sends the plan to review;
  - a DVD with no disc number, named by its MKV's numbering;
  - a Blu-ray named by its playlist, leading zeros kept;
  - TheDiscDB labels' names folded, a kind word dropped from the end, and a
    name that is only the kind word kept;
  - a TheDiscDB label's name repeated on one disc, each extra taking its
    disc title's number;
  - two fallback names that meet, which send the plan to review;
  - `.ignore` required in every `raw/` filed into.
- `Extra` and `Music` filed into `Featurettes`.
- The design's *Extras* section rewritten to state what was settled, and
  its *Experiments* table gaining this spec's measurements. Kodi comes out
  of the design's *Extras* and *Sidecars* and of
  [editions](editions.md)' checks (Will, 2026-12-03, *"Yes"*), leaving a
  pointer to *The players* for a Kodi project.

The 44 files in the 2024 entries' `extras/` are
[library-conformance](library-conformance.md)'s to move.

## Done when

- reelbarrow computes the content hash from a Blu-ray backup, a DVD image
  and a `VIDEO_TS` folder, and on the share its values equal those in
  `captures/extras/` for every copy. **Done** (E54), the 25 it can't read
  saying why.
- A DVD and a Blu-ray ripped after the deployment's patch carry the content
  hash in their manifests, equal to reelbarrow's from the raw copy.
- Raw folders are planned as `{thediscdb-<hash>}`, or `{dvd-<crc64>}` with
  no hash, and job 34's filed folder and `disc.json` are as step 5 leaves
  them, checked on the share. **Done.**
- In Plex, an extra in `Other/` and one in a kind folder each show as their
  film's extra, of that kind, in a scratch section; Jellyfin likewise.
  **Measured** (E52).
- The design states every decision here. **Done.**
- Tests show the naming function naming an extra TheDiscDB knows and falling
  back for each case in Phase 2's list. **Done.**
