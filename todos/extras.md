# extras: TheDiscDB's content hash as disc identity, and extras named from it

## Opening prompt

> Finish the extras spec: check that discs ripped since ARM's patch carry
> TheDiscDB's content hash, equal to what reelbarrow computes from their raw
> copies, then retire the spec. Read `todos/extras.md`, then *Disc identity*
> and *Extras* in `docs/design.md`. Everything else this spec set out is
> built and in the design.

## Where it stands

Will chose (2026-11-11) to name extras from TheDiscDB where it knows the disc
and file them in the extra type folders Plex reads. Measuring which of TheDiscDB's
ids reelbarrow could compute showed its content hash does everything
reelbarrow's own disc ids did, so the disc's identity moved to it too (Will,
2026-12-03: *"A migration is acceptable. We're still forming the system, now
is the time to build the right thing."*). The design states every decision
in Will's words, with the measurements as E50–E54. They are under *Disc
identity*, *Extras*, *Sidecars and embedded metadata*, and *Decisions already
made*.

Built, in PR #40:

- `analysis.content_hash` and `analysis.udf`: the content hash of a Blu-ray
  backup (from its `.clpi` records, so a partial backup is known as its
  disc), a DVD image (its UDF, else its ISO 9660) or a `VIDEO_TS` folder.
  `reelbarrow analyse` records it for each raw folder, or why it has none.
- `disc.thediscdb_content_hash` in the manifest and `disc.json`, carried by
  the exporter from the raw copy's record.
- `plan.disc_identity`: a raw folder named `{thediscdb-<hash>}`, or
  `{dvd-<crc64>}` for an MKV-only DVD; the hash as ripped and from the raw
  copy disagreeing sends the plan to review. The nav hash is removed.
- `reelbarrow.thediscdb` and `reelbarrow.extras`: TheDiscDB's GraphQL with
  recorded replies and the agreed-labels rule, and the naming of a disc's
  extras, each case tested against recorded replies (`tests/test_extras.py`).
- A plan writes `raw/`'s `.ignore` before anything moves in, and its
  `ignore markers` check refuses one that wouldn't.

In the deployment repository (its `video-library-ingest`, reviewed in its
#50): ARM's identify step hashes the mounted disc, for every rip method,
and the raw copy's record takes it. Deployed 2026-12-04; ARM's log reads
`source-patches: applied content-hash-identify` at 18:46 UTC. The last job
then, 109, ripped that morning, before it.

Taken up by [manifest-loop](manifest-loop.md), as *The planner's structure*
in the design lays out: classifying extras, corroborating with TheDiscDB
labels, TheDiscDB's lookups as needs, and calling the naming. Moving the
library's 2024 extras, and writing `.ignore` into their flat `raw/`, is
[library-conformance](library-conformance.md)'s.

## Left

- **One DVD and one Blu-ray ripped after the deploy** carry
  `thediscdb_content_hash` in their raw copy's record and manifest, equal to
  what `reelbarrow analyse` computes from their raw copies. Run in the pod,
  read-only. Where they differ, the cause goes into the design before
  anything is filed under either.

## What was measured, kept for a later spec

The design holds what a rule rests on. These are kept for the specs that
will meet them, and go with this spec when it is retired unless one of them
has taken them up.

- **The library's DVD images not in TheDiscDB.** 26 are of films TheDiscDB
  lists as DVDs, with no hash matching: other pressings or regions,
  presumably. Matching by film and lengths would try them, and isn't done
  (Will, 2026-12-03: *"If we add a feature to start submitting to
  TheDiscDB, then we may want to open that back up."*).
- **Images reelbarrow can't hash**, all outside ARM's `raw/`, for
  library-conformance: 18 Blu-ray images of UDF 2.50 alone, whose directory
  is in a metadata partition (*Ex Machina*, *The Dark Knight*, the Ghost in
  the Shell discs), and 2 with no file system at their start (*Last Exile
  2*, *I Love Lucy - Disc 3*).
- **Old rips' content hashes.** Blu-ray backups and images in ARM's `raw/`
  (74 backups of 61 discs, 9 images) need nothing: reelbarrow computes
  their hash when it plans them. Backfilling it into the 38 raw copy
  records from before ARM's patch was considered and declined (Will,
  2026-12-04: *"no need for us to do a backfill then"*): the planner's hash
  from the raw copy is the same value and the same TheDiscDB lookup key, a
  backfilled one would pass for a hash taken as ripped, and the one thing
  it would add, finding a disc's other copies from manifests alone, isn't
  needed yet. MKV-only DVDs (79 folders in ARM's `raw/`,
  every DVD in the fixtures table) gain one only by a re-rip, not proposed:
  a re-rip is a person's time at the drive. The library's (4 Blu-ray
  backups, 96 images, 1 `VIDEO_TS` folder, by E54) get theirs when
  library-conformance gives them disc folders.
- **Kodi**, for a project of its own if one comes (Will, 2026-12-03): it
  shows no extra in the extra type folders, with *Ignore video extras on scan* on
  or off; it reads one `Extras/` folder, only with that setting off, and
  lists what is there as versions of the film, not by extra type; and it adds no
  film without `movie.nfo` or a scraper. It never scanned an extra type folder as
  a film. Measured on Kodi 21.3 (E52, `captures/extras/players/kodi.sh`).

## Done when

- A DVD and a Blu-ray ripped after the deploy carry the content hash in
  their manifests, equal to reelbarrow's from the raw copy.
- The spec is retired: deleted, with a line in `docs/project_log.md`.
