# library-reconciliation: a copy weighed against what the library holds, and the lesser deleted

## Opening prompt

> Teach reelbarrow's planner to weigh a manifest's copies against the
> library's copies of the same film and disc: keep the better copy, delete
> the lesser, and fold a new rip into an existing entry. Shrek the Third
> is the first case. Read `todos/library-reconciliation.md`, then *Any
> order*, *Situation 9: folding into an existing entry*, *Confidence* (best
> copy, filing into an existing folder, which transcode is the film, which
> raw survives), and *The planner's structure* (choose, related copies) in
> `docs/design.md`. Agree each example with Will before building it.

## Why

Will, 2026-12-14: *"We need to handle soon the reconciling of films
already in the library, against copies that haven't been filed yet (and
deleting the lesser)."* This comes after going-live, plan-cache,
dvd-images, and fingerprints, and before episode-matching.

The design is settled (*Any order*, *Situation 9*, and *Confidence*'s best
copy rows), but none of it is built. Today a film already in the library
fails `library` and goes to review. reelbarrow files automatically since
2026-12-16, so the library fills, and this becomes the common case: every
re-rip of a filed disc, and every disc of a film filed by hand in 2024. In
the 2026-12-14 corpus, three manifests fail only this way, all of *Shrek
the Third* (jobs 28, 44, and 105). Ten more films were filed when it went
live, after which every manifest of the same disc meets it. The first
night already had two: jobs 126 and 128, *The Great Race* and *Pale
Rider* ripped again, each a DVD image, both for review.

## The groups it has to decide, from the corpus

The corpus groups manifests by film (2026-12-14). Each group below is
either one disc ripped more than once, or a film whose library entry
predates reelbarrow:

| film | manifests | what the library holds | expected |
|---|---|---|---|
| *Shrek the Third* | 28 and 44 (MKVs), 105 (a DVD image) | a 2013 entry: a `.iso`, a 1.07 GB `.m4v`, a trailer, and sidecars | the fold of *Situation 9* |
| *Spider-Man: Across the Spider-Verse* | 121 ok; 117 and 118 failed | nothing, until going-live files 121 | 117's and 118's empty folders are deleted by their own plans already |
| *The Rescuers* | 27 ok; 5 ok; 7, 8, and 23 failed backups | nothing | 27 is situation 6, which isn't this spec's; its other backups are the same disc, and are leftovers once 27 files |
| *Le Mans* | 3 ok, 61 ok (tt1179062, a wrong IMDb id); 2 failed | nothing | 3's one raw MKV has 61's video MD5 (measured 2026-12-11); a leftover once 61 is filed, which waits on its identity |
| *Field of Dreams* | 60 and 120 ok; 30, 31, and 119 failed | nothing | the best of two discs' raw copies (60's MKVs, 120's image), once its 88.8-minute documentary, which no label vouches for, is decided |
| *Cowboy Bebop*, *Downton Abbey* | several discs, each ripped once or more (jobs 82/83, 99–103, and 112/115/116 are the same disc) | nothing | series: [episode-matching](episode-matching.md)'s, using what this spec builds |

So *Shrek the Third* is the acceptance case, and the others say what the
rule must not do.

Its three manifests show the hard parts:

- **Job 105's image and the library's ISO are different files of one
  disc.** Their content hashes differ (`90F7DA4B…` against `6B00703B…`,
  E54): the 2009 image was re-authored, and every file in it is stamped the
  night it was made (*Situation 9*). So the disc identity can't join them.
  Structure can (*Confidence*, which raw survives).
- **Jobs 28 and 44 are MKVs of the same disc** (CRC64 `1e6b40d952fd6649`).
  Job 105's image makes them redundant, being a superset.
- **The transcode is decided by a rule Will gave** (*which transcode is
  the film*): the newer, current-preset transcode wins where the cut and
  the source's resolution match. That needs fingerprint coverage, which
  isn't built.

## What to build

The first three are the design's *Introduced when a situation needs it*
pieces, which this spec introduces:

1. **The library's copies as evidence.** Join gains each copy the
   library's entry for the film holds: its files, measured as a manifest's
   are, and its `disc.json` where it has one. Today the library answers
   only which folders hold the film (`FilmFolders`). The basis records the
   new answer, so replay can answer it and the executor can check it.
2. **The library looked up by disc identity**, from each filed `disc.json`,
   so a re-rip of a filed disc is related whatever its manifest's identity
   says. For a 2024 entry with no `disc.json`, the disc's identity is
   measured from its image (`analysis.content_hash`), and E54's survey of
   the library's raw copies says which can be (*library-conformance*).
3. **Choose**: for each place a copy competes for (its work, cut, and
   disc), the best of the manifest's and the library's copies by
   *Confidence*'s rules, in order. A copy that loses is a leftover. Two the
   rules can't order go to review. Choose never consults arrival or a job's
   age.
4. **The fold's operations.** A plan that replaces a library file deletes
   it. A plan that renames the library's folder to carry `{tmdb-N}` asks
   Plex to scan the old path as well as the new one, which keeps its
   watched state (E48). The executor's `delete_file` exists; deleting a
   media file in the library is new, so its check before deleting
   (its size and time as in the basis) is held by a test.
5. **Fingerprint coverage**, the first measurement taken as a need
   (*Needs* in the design), for *which transcode is the film*. This may be
   large enough to be its own spec first. Decide with Will once the
   example is agreed.

## Still to decide, each with an example agreed first

From hard-movie-cases, where they were first raised:

- **What makes two raw copies equal.** Analysis takes no raw copy's video
  MD5, since it reads every byte of the disc. Le Mans' two raw MKVs have
  equal MD5s, measured by hand. Two complete backups of one disc by content
  hash being interchangeable is a rule the design doesn't have yet.
- **A failed job's empty folder that a `running` manifest also names** is
  left, not deleted, since it reads another manifest. The gap: a new job
  given the folder a failed job named, as jobs 2 and 3 were both given
  `completed/movies/Le Mans (1971)`.
- **Choose ranks a backup's checks**: `hashes` `passed` above `not_run`
  (*Confidence*, best copy, rule 3).
- **A 2024 entry's sidecars**: replaced by a fresh set (*Situation 9*), or
  kept where reelbarrow writes none of that kind.

## The example, to agree before building

*Shrek the Third*, jobs 28, 44, and 105, as *Situation 9* has it, written
out as the folder after the fold and each job's plan, in `plan.txt`'s
form. Draft it from the corpus cases: dvd-images has landed, and files an
image as the `.iso` and `disc.json` in `raw/<LABEL> {thediscdb-<hash>}/`,
`titles/` deleted (*Target layout*). Job 105's plan reviews today on
`library` alone: the library holds `movies/Shrek the Third (2007)`.

## Done when

- *Shrek the Third*'s entry in the library is the fold, listed on the
  share: ARM's transcode as the film, one raw copy of the disc with
  `disc.json`, and the old `.m4v` and every other job's copies gone.
- In Plex, the film keeps its watched state and rating, and plays the new
  transcode.
- Each of the three manifests, planned after the fold, plans to delete
  only what it still holds, or nothing.
- `tests/test_any_order.py` holds fixtures whose disc is filed by another,
  and every order ends in the same library.
- No plan anywhere deleted a copy that wasn't equal to or worse than one
  kept: checked against the case of every deletion this spec's runs made.
