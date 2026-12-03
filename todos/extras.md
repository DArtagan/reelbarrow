# extras: named from TheDiscDB, filed by kind where Plex sees them

## Opening prompt

> Settle how reelbarrow names and files a film's extras, in two phases with
> Will between them. Phase 1 measures and proves: which of TheDiscDB's disc
> ids reelbarrow can compute, how many of this collection's discs it knows,
> and whether Plex and Jellyfin show an extra filed in a kind folder. Phase 2
> builds the naming the planner calls. Read `todos/extras.md`, then *Decisions
> already made* (the two on extras), *Disc identity*, and *Extras* and
> *Sidecars and embedded metadata* under *Target layout* in `docs/design.md`.
> Everything on the share is read-only.

## Why

**Plex doesn't see the library's extras.** The 2024 entries keep them in
`extras/`, and Plex's list of extras folders has no `extras`. Of the 44 MKVs
in 14 film folders' `extras/`, Plex lists none (E40).

**Will chose how extras are named** (2026-11-11, the decision is in the
design): TheDiscDB's name and kind where it knows the disc, otherwise a
name made of the disc's label and the title's number in `Other/`, with
embedded tags made only of what is known. *Decisions* below refines it. Adding the case photo later, and contributing discs back to
TheDiscDB, are *Future work*.

This spec comes before [manifest-loop](manifest-loop.md), which plans the
first films with extras: *The Great Race* (job 29, a DVD, one extra) and *The
Polar Express* (job 25, a Blu-ray, three extras).

## The boundary with manifest-loop

- **This spec** settles the layout and the names, and builds the function
  that names one extra. It takes the film, the disc, the title's number and
  measurements, and TheDiscDB's data, and returns the extra's folder, its
  file name and its edit (segment title and tags).
- **manifest-loop** decides which titles are extras, pairs each one with its
  raw title, calls that function, and plans the renames and `disc.json`.

Until manifest-loop does that, the planner's `extras` check still sends any
film with titles besides its feature to review.

## Decisions

- **An extra's name uses the disc's own number where there is one, and
  MakeMKV's file name otherwise** (Will, 2026-12-01): *"If we can get a real
  track;playlist number that's critically best. Otherwise, using MakeMKV's
  raw file name as the fallback convention is fine with me."*
- **Old jobs' title numbers aren't recovered** (Will, 2026-12-02): *"For
  now then, we're not going to attempt to recover old job's title
  numbers."* ARM's job logs might hold them for a DVD ripped before the raw
  copy's record. Reading them would be a backfill in the deployment
  repository, like the one that gave Blu-ray jobs 7, 8, 23, 25 and 27 their
  records. reelbarrow doesn't read ARM's logs: its input is the manifest.
- **A TheDiscDB match needs the disc's id, by default** (Will, 2026-12-02,
  choosing *"c, with a as the default"*). A title takes TheDiscDB's name
  and type only when the disc matches by an id, and the title agrees in its
  number and in its length within a second (TheDiscDB keeps whole seconds).
  Matching by the film and its titles' lengths is decided once Phase 1 has
  counted what each rule would match. Until then it isn't a match. The
  fallback is always safe, so it never sends a plan to review; a wrong name
  from a wrong match is a misfile (*Confidence*).
- **TheDiscDB's types map to Plex's folders** (Will, 2026-12-02: *"we need
  to have a mapping from TheDiscDB's types to Plex's types, so we know what
  folders to file them in"*). The mapping is in *Types to folders*; its
  open rows are for Will.
- **The fallback name is the label and the number, the number named for
  its numbering** (Will, 2026-12-02, choosing option B, *"Leading zeroes
  are fine"*): `<label>_disc_title_<n>.mkv`, `<label>_playlist_<nnnnn>.mkv`
  or `<label>_<MakeMKV's stem>.mkv`. The film's name isn't in it, since the
  file is filed inside its film's folder. `title_<n>`, the 2026-11-11 form,
  would read as ARM's `title_N.mkv`, HandBrake's number.
- **The disc's id isn't in the name; two names that meet send the plan to
  review** (Will, 2026-12-02, choosing option C, *"Unless there are any
  other options to identify a 'disc number'"*). None was found (*A disc's
  number in a set*).
- **An extra's tags hold its film at 70 and itself at 50** (Will,
  2026-12-02, choosing option B), as an episode's hold its show at 70.
  See *Tags*.

## Three numberings

A disc holds several videos, and three things number them. The records name
each number after what counts it (*The raw copy's record*), and so does this
spec.

- **The disc's own number**, fixed when the disc is made and the same on
  every rip. A DVD's is its `disc_title`, the title number in its IFOs that
  `lsdvd` lists. A Blu-ray's is its `playlist`, a file such as
  `00083.mpls`. TheDiscDB keys its titles by this number. The manifest's
  `titles` and `disc.json` hold it from job 76 onwards.
- **MakeMKV's file name**, the `extracted` MKV such as `B1_t03.mkv`. MakeMKV
  keeps only titles of seven minutes or more and counts the ones it keeps
  from zero, so `_t03` isn't the disc's number. It is stable for a given
  rip's raw copy.
- **HandBrake's number**, the *N* in ARM's `title_N.mkv`. It changes
  between rips of the same disc, and the exporter replaces it with the
  transcode's path, so it never names anything in the library.

## What is known

### Players, read from their documentation (2026-11-11)

- **Plex** reads these folders for extras: `Behind The Scenes`,
  `Deleted Scenes`, `Featurettes`, `Interviews`, `Scenes`, `Shorts`,
  `Trailers` and `Other`. It also reads a suffix such as `-featurette` on a
  file beside the film
  (<https://support.plex.tv/articles/local-files-for-trailers-and-extras>).
- **Jellyfin** reads the same names in lowercase, plus `extras` and `clips`.
- **Kodi** v21 reads a single `Extras` folder, and only with *Ignore video
  extras on scan* turned off (<https://kodi.wiki/view/Video_extras>).

None of these has been tried on this library or its CIFS mount.

### TheDiscDB, read from its data repository (2026-12-02)

The data is <https://github.com/TheDiscDb/data>, MIT-licensed, at commit
`9586ddb` (2026-11-29). A copy of its JSON alone, 263 MB, is in
`captures/extras/thediscdb/`. Its images make the full repository 1.7 GB.

- **It is under `data/movie`, `data/series` and `data/sets`**, as
  `<Title (Year)>/<release>/discNN.json`. Each release has a `release.json`
  holding its UPC, year and locale.
- **7,071 disc files**: 4,396 Blu-ray (its `Format` is spelled `Blu-ray`,
  `Blu-Ray` or `blu-ray`), 1,517 DVD and 1,158 UHD.
  - 5,152 have a `GlobalDiscId` and 6,514 a `ContentHash`.
  - 268 have a `Fingerprint`, which is the Matrix256 hash of each file's
    relative path and size.
  - 549 have none of these, so nothing but their titles can match them.
- **817 discs also have a newer `discNN.odm.json`**, which follows a
  published schema (*optical-disc-manifest*, version 1). It holds:
  - the disc's identifiers by kind: `dvd-disc-id`, `aacs-disc-id`,
    `matrix256` and `thediscdb-content-hash`;
  - every file's path and size;
  - its titles, each with its source path, its length in seconds and its
    chapters.

  ImportBuddy, the tool that wrote the older files, has been retired, so the
  newer format is where the data is heading.
- **A title** has a `SourceFile`, a `SegmentMap`, a `Duration` in whole
  seconds (`1:39:54`), a `Size`, and an `Item` holding its `Title` and
  `Type`. `Item` is null where nobody labelled the title, which is 266,991
  of 322,418 titles.
  - A DVD title's source is its title number (`01`).
  - A Blu-ray title's source is either a playlist (`00083.mpls`) or a single
    clip (`00086.m2ts`). On the Polar Express Blu-ray below, 2 of its 20
    extras are playlists and 18 are clips.
  - ARM's transcodes are numbered by playlist, so an extra listed by its
    clip can be matched only through a playlist that plays that one clip.
    `analysis.bluray.playlists` already reads which clips each playlist
    plays.
- **The labelled titles' types:**

  | type | titles |
  |---|---|
  | `Episode` | 17,973 |
  | `Extra` | 17,653 |
  | `DeletedScene` | 5,758 |
  | `Trailer` | 4,129 |
  | `MainMovie` | 3,714 |
  | `Featurette` | 3,072 |
  | `Other` | 1,752 |
  | `Interview` | 545 |
  | `Short` | 367 |
  | `Music` | 315 |
  | `Scene` | 149 |

  `Extra`, the generic type, is the most common label after `Episode`, so how
  it maps decides where most extras go.

### The fixtures table's films, by name (2026-12-02)

Matching by name gives an upper bound only: a release listed under the film
need not be the disc that was ripped.

- **TheDiscDB lists some release of 5 of the table's films:**
  - *The Polar Express*: two 2006 DVDs, each with 1 extra labelled, and a
    2022 4K set whose Blu-ray (*Bluray + Bonus*) has 20.
  - *Field of Dreams*: a 2012 DVD with 3 extras labelled.
  - *Robin Hood (2010)*: only a 2018 4K set.
  - *Shrek the Third*: a 2018 DVD with 27 extras labelled.
  - *Le Mans*.
- **It lists none of these:** *The Great Race*, *The Hallelujah Trail*,
  *The Rescuers*, *Around the World in 80 Days*, *Monte Carlo or Bust!* and
  *The Sylvester & Tweety Mysteries*.
- *The Great Race*, the first film manifest-loop plans with an extra, will
  therefore take the fallback.

### What the share says about the fallback (2026-12-02)

- **A label doesn't always tell a disc apart.** Job 24's Polar Express
  Blu-ray has the label `LOGICAL_VOLUME_ID`
  (`tests/fixtures/manifests/backfilled-bluray-misidentified`), and 48 other
  folders in `raw/` have that name with a suffix. Its extras' fallback names
  are `LOGICAL_VOLUME_ID_playlist_<nnnnn>.mkv`, which say nothing about the
  disc but are filed inside the film's folder.
- **A DVD ripped before the raw copy's record has no disc number for its
  transcodes.** That covers every DVD in the fixtures table, *The Great
  Race* included. The manifest has no `titles`, and these discs have no
  image to read a `disc_title` from. By the decisions above, their extras
  are named by MakeMKV's file name.

## Not known

- **Which of TheDiscDB's DVD ids reelbarrow can compute.**
  - `GlobalDiscId` / `dvd-disc-id` is 128 bits, and ARM's pydvdid CRC64 is
    64 bits, so the two aren't the same value.
  - The guess is libdvdread's `DVDDiscID`, the MD5 of the disc's first IFO
    files. That would need an image, which none of the table's DVDs has.
  - Read TheDiscDB's own source to find out how it computes the id, and how
    it computes `ContentHash`.
- **Whether a Blu-ray backup matches.** ARM moves `AACS/` into `MAKEMKV/`, so
  a Matrix256 hash over every file probably differs from TheDiscDB's. Some
  ways round that:
  - Compare the file list (paths and sizes) under `BDMV/` with an
    `.odm.json`'s directly.
  - Compute `aacs-disc-id` from what `MAKEMKV/` keeps.
  - Find out what `ContentHash` is computed from.
- **Whether a DVD's title numbers there are `lsdvd`'s**, which are the
  manifest's `disc_title`.
- **How many of the collection's discs it knows by identity**, as opposed to
  by name.
- **Whether Plex and Jellyfin show an extra in a kind folder over the CIFS
  mount**, and what Kodi does with one.

## Phase 1: measure, prove, propose

Nothing in this phase changes reelbarrow's behaviour or the share.

1. **Disc ids.** For each kind of id, find out how TheDiscDB computes it
   (from its source or its site), and whether reelbarrow can compute it from:
   - a DVD image (job 76's, or the Shrek ISO's);
   - a DVD kept as MKVs;
   - a Blu-ray backup (job 25's or job 83's).

   Test each on a disc TheDiscDB holds, where there is one. Run in the pod
   and copy out only the results (*Testing*, layer 1).
2. **Where reelbarrow reads the data from.** Choose between:
   - a pinned commit, built into a small index that ships with the image or
     is fetched at startup;
   - TheDiscDB's website or API, recording each reply as TMDB's are.

   Weigh tests that run without the network, the image's size, how fresh the
   data is, and keeping the MIT notice. A test fixture is the matched disc's
   record cut down to the fields the naming reads.
3. **Coverage.** Look up every disc in the fixtures table and every
   non-empty folder in the raw backlog. Count how many TheDiscDB knows by
   identity and how many only by name, and how many of each disc's titles
   are named. Record the counts here.
4. **The players.** In a scratch library section, not the production one,
   make a throwaway film folder holding one short MKV in `Other/` and one in
   `Featurettes/`. Write them by hand, outside reelbarrow, as E48 did. Then:
   - check that Plex shows each one as the film's extra, of its kind;
   - check that Jellyfin does the same, using the throwaway Jellyfin that
     [editions](editions.md) needs too;
   - record what Kodi v21 shows with its default settings, and with *Ignore
     video extras on scan* off;
   - name the files as the fallback would (`GREAT_RACE_B1_t03.mkv`) and
     record the title each player shows for them.

   If Kodi scans the kind folders as films, that is a portability problem.
   Take it to Will rather than settling it here.
5. **Matching by film and lengths.** From the coverage counts, show Will
   how many more discs a match by the film and its titles' lengths would
   name than a match by id, and on how many of those two releases tie. He
   decides whether it counts as a match.
6. **The mapping's open rows**, below, put to Will with the counts and
   examples from the coverage.

## Types to folders

Each of TheDiscDB's types and the Plex folder it files into. The settled
rows are the one-to-one ones.

| TheDiscDB | titles | folder |
|---|---|---|
| `Featurette` | 3,072 | `Featurettes` |
| `DeletedScene` | 5,758 | `Deleted Scenes` |
| `Trailer` | 4,129 | `Trailers` |
| `Interview` | 545 | `Interviews` |
| `Scene` | 149 | `Scenes` |
| `Short` | 367 | `Shorts` |
| `Other` | 1,752 | `Other` |
| unlabelled, or no match | 266,991 | `Other` |
| `Extra` | 17,653 | **open** |
| `Music` | 315 | **open** |
| `MainMovie`, `Episode`, on a film's disc | | **open** |

The open rows, for Will:

- **`Extra`** is TheDiscDB's generic type, used more than all the specific
  ones together. Every extra on the Polar Express Blu-ray is one: *Flurry
  of Effects*, *A Genuine Ticket to Ride*, *Behind The Scenes of
  "Believe"*. The choices: `Other`, which says no more than the type does;
  `Featurettes`, which most of them are; or a guess from the name, else
  `Other`.
- **`Music`** holds songs and performances: Polar Express's deleted song
  and a concert. `Other` or `Featurettes`.
- **`MainMovie` or `Episode`** on a film's disc, other than the feature, may
  be a second film (*The Rescuers*, case 6). The proposal: not an extra, so
  the plan goes to review.

Plex has a `Behind The Scenes` folder that no TheDiscDB type maps to, so it
holds nothing unless a guess from the name fills it.

## A disc's number in a set

Will asked whether anything else identifies a disc within a set, so that two
discs with one label don't meet. Nothing reliable does:

- **The label often holds it already**: `SYLVESTER_TWEETY_MYSTERY_D1`,
  `DOWNTON_ABBEY_SEASON_2_D2`. Where it does, the names don't meet.
- **TheDiscDB numbers a release's discs** (`disc01`, `disc02`), but only for
  a disc it matches, and then each extra takes TheDiscDB's name instead.
- **ARM records none.** Its title for the disc is the film, and MakeMKV's
  `B1` in `B1_t03` is MakeMKV's, not a disc number.
- **The disc's id** tells discs apart, but Will chose not to put it in the
  name.

So two extras whose names meet, the same label and the same number, send
the plan to review. The library check already refuses a target that
exists; the naming adds the same check between the extras of one plan, and
between two discs filed into one film.

## Examples

**Fallback names.** The label is folded as `reelbarrow.names` folds every
name. The number takes the field name `disc.json` holds it under:

| what is known | name |
|---|---|
| a DVD's `disc_title` | `PINKY_AND_THE_BRAIN_D2_disc_title_4.mkv` |
| a Blu-ray's `playlist` | `LOGICAL_VOLUME_ID_playlist_00083.mkv` |
| only the `extracted` MKV, a DVD ripped before the raw copy's record | `<label>_B1_t03.mkv` |

**The Polar Express, job 25, with no match.** The film has three extras;
one is shown.

```
movies/The Polar Express (2004) {tmdb-5255}/
  The Polar Express (2004).mkv
  Other/
    LOGICAL_VOLUME_ID_playlist_00083.mkv
  raw/
    LOGICAL_VOLUME_ID {bd-<nav hash>}/
      disc.json
```

If TheDiscDB matched it, the extra would be:

```
  <its folder for Extra>/
    Flurry of Effects.mkv
```

TheDiscDB's names are folded as every name is, and the file takes its
extension.

**Tags**, for that extra with no match:

| level | type | tags |
|---|---|---|
| 70 | `COLLECTION` | `TITLE` *The Polar Express*, `IMDB` `tt0338348`, `TMDB` `movie/5255` |
| 50 | `MOVIE` | `TITLE` `LOGICAL_VOLUME_ID_playlist_00083` |

With a match, the level-50 `TITLE` is *Flurry of Effects*, unfolded, and
`CONTENT_TYPE` is TheDiscDB's type, `Extra`. The segment title, which
players show as the file's name, is the level-50 `TITLE`. The 70's are the
feature's tags at 50 (*Sidecars and embedded metadata*), without
`DATE_RELEASED`.

## Phase 2: build

Once Will has settled the open rows and matching by lengths:

- A module that reads the chosen data source, matches a disc by the ids
  Phase 1 found computable, and gives each title's name and type. Its tests
  use trimmed fixtures of the matched discs.
- The naming function from *The boundary with manifest-loop*, covering the
  agreed rules. Its tests cover:
  - a title TheDiscDB names, by playlist and by a clip played by one
    playlist;
  - a title whose length disagrees with TheDiscDB's, which falls back;
  - a disc it doesn't know;
  - a DVD with no disc number, named by its MKV;
  - a Blu-ray named by its playlist, leading zeros kept;
  - two extras whose names meet, on one disc or on two discs filed into one
    film, which send the plan to review.
- The design's *Extras* section rewritten to say what was settled and
  measured. Its *Experiments* table gains the Phase 1 measurements.
- `disc.json` needs no change: a filed extra's `transcode` is its path in its
  kind folder, which manifest-loop records.

The 44 files in the 2024 entries' `extras/` are
[library-conformance](library-conformance.md)'s to move.

## Done when

- This spec records, for the fixtures table and the raw backlog, how many
  discs TheDiscDB knows by identity, how many only by name, and how many of
  their titles it names.
- In Plex, one extra filed in `Other/` and one in a kind folder each show as
  their film's extra, of that kind, in a scratch section. Jellyfin shows the
  same. Kodi's handling is recorded in the design.
- Will has settled the open rows of *Types to folders* and matching by
  lengths, and the design's *Extras* section states every decision here.
- Tests show the naming function naming an extra TheDiscDB knows and falling
  back for each case in Phase 2's list.
