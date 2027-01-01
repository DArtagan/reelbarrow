# second-disc: another disc of a film the library holds, added to it

## Opening prompt

> Teach reelbarrow to add a film's second disc to the entry its first made:
> its extras beside the film, its raw copy beside the first's, and nothing
> replaced. *KPop Demon Hunters*' second disc, job 167, is the case. Read
> `todos/second-disc.md`, then *The situations* (2), *Confidence* (a bonus
> disc), *Extras*, and *Target layout* in `docs/design.md`, and
> `stages/choose/` and `stages/classify.py`. Agree the example with Will
> before building it.

## Why

Found on 2027-01-01, going through the jobs in review on `library`. Every rule
[library-reconciliation](library-reconciliation.md) built weighs two copies of
one disc. Job 167 is of a disc the library doesn't have, of a film it does:
nothing competes, and nothing in the planner adds to an entry without
replacing something. Will, 2027-01-01: *"Put the second-disc handling as a
whole new spec."*

[series-by-thediscdb](series-by-thediscdb.md) needs the same step (its item 7:
each disc files its own episodes into the folder the first disc made), so this
comes before it.

## The case, as job 167 plans today

`KPOP_DEMON_HUNTERS_DISC_TWO`, content hash `48C41856…`, a Blu-ray backup, both
checks passed. Job 161 filed disc one (`FF2D6FF3…`), which holds the film and
no extras. TheDiscDB knows disc two, and labels its five entries; four have a
transcode:

| playlist | length | TheDiscDB's label |
|---|---|---|
| `00004.mpls` | 95.4 min | Other, *Animatic* |
| `00005.mpls` | 49.0 min | Featurette, *KPop Demon Hunters - The Journey* |
| `00006.mpls` | 11.9 min | Extra, *How It's Done - The Airplane Sequence* |
| `00007.mpls` | 13.4 min | Featurette, *Song & Story* |

It fails two checks:

- **`labels`**: the animatic is as long as the film, so classify takes it for
  the feature. TheDiscDB's label alone says it isn't. A disc like it that
  TheDiscDB didn't know, ripped before disc one, would file an animatic as
  the film.
- **`library`**: the film is there already.

## What to build

1. **A disc with no feature.** Today every disc has one title within 3% of
   TMDB's runtime, or goes to review. Proposed: where TheDiscDB knows the disc
   and labels no title `MainMovie`, none is the feature, and each is an extra
   by its label. *Confidence*'s bonus disc row asks that no title be near the
   film's runtime, which this disc breaks, so the row changes. To agree with
   Will.
2. **The film has to be in the library.** An extra files beside its film. A
   second disc ripped first waits in review until the first has filed, and the
   next run files it. `test_any_order.py` holds the two in both orders.
3. **Adding to an entry.** The library's answer already lists the entry. The
   job's raw copy goes into a disc folder of its own, its extras into the extra
   type folders, and its case beside the first's. Nothing there is deleted or
   written again. An extra whose name is taken goes to review, as two of one
   name on one disc do.
4. **The sidecars are left alone**, since the film's are there and say nothing
   of a disc.

## What else is a second disc

- *Robin Hood*'s bonus disc, jobs 36 and 87: TheDiscDB doesn't know it, and its
  film waits on editions. It is [hard-movie-cases](hard-movie-cases.md)'s, and
  needs a source saying it is a bonus disc, then steps 2 to 4 here.
- *Around the World in 80 Days* and *The Ten Commandments* (1956) are each one
  film over two discs, situation 4, which is hard-movie-cases' too: neither disc
  holds a whole film, so neither adds to the other's entry this way.
- **Another disc of the same feature**, a Blu-ray beside a DVD's entry, is
  neither: two features compete, by library-reconciliation's rule 2 (the
  higher-resolution source), which isn't built. No job is a case.

## The example, to agree before building

Job 167 filed after job 161:

```
movies/KPop Demon Hunters (2025) {tmdb-803796}/
  KPop Demon Hunters (2025).mkv                         as it was
  movie.nfo · poster.jpg · …                            as they were
  Featurettes/
    KPop Demon Hunters - The Journey.mkv                new
    How It's Done - The Airplane Sequence.mkv           new
    Song & Story.mkv                                    new
  Other/
    Animatic.mkv                                        new
  raw/
    KPOP_DEMON_HUNTERS {thediscdb-FF2D6FF3…}/           as it was
    KPOP_DEMON_HUNTERS_DISC_TWO {thediscdb-48C41856…}/  new
  reelbarrow-xslkcj4vz2em.json                          as it was
  reelbarrow-<hash>.json                                new
```

## Done when

- Job 167 is filed as the example, disc one's files unchanged, listed before
  and after, and Plex shows the four extras under the film.
- The two discs' cases, planned in either order, end in the same library.
- A disc TheDiscDB doesn't know still goes to review, on a check that says so.
