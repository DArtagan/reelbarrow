# series-by-thediscdb: a series' discs filed by TheDiscDB's episode labels

## Opening prompt

> Teach reelbarrow to file a TV series' disc whose episodes TheDiscDB
> labels with their season and episode numbers: identified as the series
> by its content hash, each transcode paired with its playlist, filed under
> `shows/` as *Target layout*'s TV section says. Downton Abbey and Cowboy
> Bebop are the cases. Read `todos/series-by-thediscdb.md`, then *Target
> layout* (*TV*, *Extras*), *Confidence* (the episode row, and which of a
> whole and its parts is kept), and *Disc identity* in `docs/design.md`,
> and `docs/architecture.md`. Agree the example with Will before building
> it.

## Why

Will, 2026-12-14: TV is near-term, before running reelbarrow over the
library. In the 2026-12-14 corpus, 37 of 123 manifests fail `kind`
because ARM says `series`. That is the largest single reason a plan goes to
review.

**TheDiscDB already answers most of it.** Its `Item` carries `season` and
`episode` beside `title` and `type`. reelbarrow's query doesn't ask for
them (`thediscdb.client.QUERY`). Asked by hand on 2026-12-14:

- *Cowboy Bebop* disc 1 (`2FB5F64E…`): `00009.mpls` to `00017.mpls` are S1E1
  to E9, by name, and `00008.mpls`, *Episodes 1 - 9*, has episode `1-9`, a
  play-all.
- *Downton Abbey* season 2 disc 2: `00001`–`00004.mpls` are S2E4–E7, and
  `00006.mpls`, *Play All*, is `4-7`.
- *Downton Abbey* season 6 disc 3: `00354.mpls` is S6E8, and `00317.mpls`,
  *Christmas Day*, is S0E11, a special.

The corpus's replies say which discs TheDiscDB knows:

| series | jobs | TheDiscDB |
|---|---|---|
| *Downton Abbey* (TMDB 33907) | 80, 83, 84, 93, 98, 103, 104, 106–108; and 85, 86, 94–97, which ARM looked up as a film, *Downton Abbey Season 4 Promo* (tt2708164, which TMDB has no film for) | every disc: 16 succeeded jobs over seasons 1 to 6 |
| *Cowboy Bebop* (TMDB 30991) | 109, 110, 111, 116 | discs 1 to 4 of the complete series |
| *The Sylvester & Tweety Mysteries*, *Pinky and the Brain*, *Sherlock Holmes in the 22nd Century*, *Sherlock*, *The Mummy* | 21, 22, 33, 49–54, 63, 74–77, 89–92 | none: DVDs ripped to MKVs, which have no content hash, or images TheDiscDB doesn't know. [episode-matching](episode-matching.md)'s |

So about 20 manifests can file by labels alone, with no transcript and no
LLM. The six Downton Abbey discs ARM misidentified show the content hash
outranking ARM's lookup: TheDiscDB names the series and the disc, where
ARM's identity names a promo that isn't a film.

## What to build

1. **TheDiscDB asked for `season` and `episode`**, kept in its trimmed
   reply. The corpus's replies lack them, so replaying a series case after
   this answers `unanswerable`. The series cases are re-planned from the
   share, which still holds them.
2. **Identify a series.** A disc is the series where TheDiscDB's release
   records for its content hash agree on one media item with a TMDB id,
   and its labels hold episodes. TMDB's TV API (`/tv/{id}`, and each
   season's episodes) is asked as a second client beside the film one. The
   series' name and year, and each episode's name, come from TMDB. Where
   ARM's identity disagrees, as the six promo discs' does, TheDiscDB's hash
   decides, since a content hash is the disc. Agree with Will whether ARM
   naming a film where the hash names a series is passed or sent to review.
3. **Episodes, by a new path through *Confidence*'s episode row**, to
   agree with Will before building, since the row now names only the LLM
   matcher. Proposed: TheDiscDB's label for the disc title names its
   season and episode, matched to the disc title by number and length as
   extras already are, **and** the length agrees with TMDB's runtime for
   that episode within a tolerance the corpus sets. Where TMDB gives no
   episode runtime (it often doesn't), a second signal is still needed:
   perhaps two TheDiscDB release records agreeing, or the episode's order
   on the disc matching TMDB's order. One-to-one within the season, and no
   two copies the same episode. The agreed rule goes into the design's
   row.
4. **Play-alls and multi-episode labels.** An episode range (`4-7`) is a
   whole of the episodes in it: its transcode, where ARM made one, is a
   leftover, and its raw stays (*Confidence*, which of a whole and its
   parts is kept: a series keeps the parts). Where ARM compared the titles
   (`raw.titles_compared`), there is no play-all transcode.
5. **Specials**: season 0 files under `Season 00/`, as Plex reads it.
6. **The layout** under `shows/`, as *Target layout*'s TV section shows,
   with a `REELBARROW_SHOWS` setting beside `REELBARROW_MOVIES`. Sidecars:
   `tvshow.nfo` and each episode's `.nfo`, the series' artwork from TMDB
   and fanart.tv. Embedded tags as for a film, per episode. Extras of a
   series disc go to the series' extra type folders.
7. **A series in the library already**, its seasons filed by another disc,
   is the common case from the second disc on. Each disc files only its
   own episodes into the series' folder, which the first disc made. The
   folder is the series' by its TMDB id. Two discs of one series in one run
   must plan into the same folder whatever their order (*Any order*). Its
   sidecars are written once and left alone by later discs, unless
   [library-reconciliation](library-reconciliation.md)'s rules say
   otherwise.

Several jobs ripped one disc (82 and 83; 99–103; 112, 115, and 116).
Every successful one but one is a duplicate, which library-reconciliation
decides, so this spec comes after it.

## The example, to agree before building

*Cowboy Bebop* disc 1, job 109, filed into an empty `shows/`:

```
shows/Cowboy Bebop (1998) {tmdb-30991}/
  tvshow.nfo · poster.jpg · fanart.jpg · …
  Season 01/
    Cowboy Bebop - S01E01 - Asteroid Blues.mkv
    Cowboy Bebop - S01E01 - Asteroid Blues.nfo
    …
    Cowboy Bebop - S01E09 - Jamming with Edward.mkv
  raw/
    .ignore · .nomedia
    COWBOY_BEBOP_D1 {thediscdb-2FB5F64EA672E635F0292F53D8B7A1BC}/
      BDMV/ …
      disc.json
```

The volume label and the episode names here are illustrative. The
example is drafted from job 109's case and TMDB's reply, agreed, and then
built.

## Done when

- *Cowboy Bebop*'s four discs and every *Downton Abbey* disc TheDiscDB
  knows are filed, each episode once, and Plex shows each series with its
  seasons and specials, matched, without a manual scan.
- A spot-check of one episode per disc plays the episode its name says.
- The six discs ARM misidentified are filed as the series' discs.
- Each duplicate rip of a disc filed nothing and deleted only what
  library-reconciliation's rules allow.
- A series disc TheDiscDB doesn't know still plans for review, on a check
  that says so.
