# library-source: a library entry, and a backlog folder, as a unit with no manifest

## Opening prompt

> Give reelbarrow its second kind of input: a folder with no manifest,
> whose record intake builds from a scan, so that each entry in the
> library, and each folder of the `raw/` and `unidentified/` backlog, can
> be planned as a manifest's job is. Plan them read-only, and file
> nothing. Read `todos/library-source.md`, then *The manifest* and *Any
> order* in `docs/design.md`, `docs/replay.md`, and the specs this one
> leads into: `todos/library-conformance.md` and
> `todos/superseded-sources.md`. Agree the example with Will before
> building it.

## Why

Will, 2026-12-14: *"After that we can get into running reelbarrow against
the entire library - which doesn't all have manifests. This will be a new
kind of input for reelbarrow."* The design anticipated it: a manifest is
reelbarrow's own vocabulary, and *"a backlog folder has no producer and no
file, and intake can build the same record from a scan"* (*The manifest*).

[library-conformance](library-conformance.md) and
[superseded-sources](superseded-sources.md) each start from that scan, and
neither builds it. This spec builds it once, and stops at plans: what
those plans do is the two specs'.

## What to build

1. **A source, `scan`**, beside `arm`: a manifest made in memory from a
   folder's listing, never written to the share. Its `id` is stable for the
   folder, whatever is renamed inside it. Proposed: the folder's share
   path, hashed, since the path is the only name a folder has. A renamed
   folder is then a new unit, and its earlier cases keep the old id. Agree
   with Will. Its fields are what a scan can say: no `state`, no
   `identity` but what the folder's NFO or name proposes (each with a
   reason meaning just that), no `titles`. `raw` is what is found by
   structure: a `BDMV/`, a `VIDEO_TS/`, an image, or MKVs.
2. **What to scan**: `reelbarrow plan --scan <folder>` plans each child of
   the folder as one unit. With no folder given, the library's
   `movies/` and the backlog's two folders. A unit already named by a
   manifest (its paths among a manifest's) is skipped, so a job is never
   planned twice.
3. **Identity from a scanned folder, proposed and never trusted.** Nothing
   on the share is evidence of identity by its name (`AGENTS.md`). A
   library entry's NFO, or its folder's `{tmdb-N}`, proposes a film; the
   evidence that confirms it is library-conformance's to settle (*Identity*
   there), as is what counts for a backlog folder. Until then a scanned
   unit's identity check fails with the proposal named, and the plan goes
   to review. That is enough for plans that only delete, such as
   superseded-sources'.
4. **Cases for scanned units**, kept in the case folder under
   `scan-<id>/`, so replay and the measurements answered from earlier
   cases work on them unchanged.

## The example, to agree before building

One entry of the library and one backlog folder, scanned, each printed as
`reelbarrow plan` prints it. Draft from a real entry with a `disc.json`
(one filed by going-live), one 2024 entry with only an ISO, and one
folder of `raw/` with no manifest.

## Done when

- `reelbarrow plan --scan` over `movies/` plans every entry, in the pod,
  with nothing on the share changed. Every plan is review, and each names
  the check it failed.
- The same over `raw/` and `completed/unidentified/`.
- A second run with nothing changed measured nothing, by its report.
- The cases replay `same`.
