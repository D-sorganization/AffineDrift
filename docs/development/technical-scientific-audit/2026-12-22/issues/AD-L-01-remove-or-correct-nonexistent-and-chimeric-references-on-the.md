# AD-L-01: Remove or Correct Nonexistent and Chimeric References on the Public Bibliography

| Field                    | Value                                                                                                                                                                                                            |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-01`                                                                                                                                                                                                        |
| Severity                 | High                                                                                                                                                                                                             |
| Category                 | scientific-accuracy                                                                                                                                                                                              |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                                                                                                             |
| Independent Verification | Confirmed by independent verifier                                                                                                                                                                                |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity                                                                                                                    |
| Suggested Issue Template | correction                                                                                                                                                                                                       |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                                                                                       |
| Size                     | M                                                                                                                                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                                                                                                                                  |
| Wave                     | 1                                                                                                                                                                                                                |
| Depends On               | None                                                                                                                                                                                                             |
| Related                  | `AD-L-04`, `AD-L-10`                                                                                                                                                                                             |
| Shares Files With        | `AD-L-04`, `AD-L-08`, `AD-L-09`, `AD-L-10`                                                                                                                                                                       |
| Owner Decision Needed    | No                                                                                                                                                                                                               |
| Prior Coverage           | overlaps the class recorded in repo issues #3611/#4547 (fixed for other keys) and the 2026-12-02 scope note "author/year/DOI fields were not independently authenticated" (open); these specific entries are new |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                                                                   |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

Web searches confirm the four main entries are wrong as cited. The `meister2011kinematic` title belongs to Nesbit and McGinnis (2009). The Sprigings and Neal title ends "driving the golfball: A simulation study". Cheetham's X-Factor chapter is from a 2001 book. Pinocchio's paper is SII 2019, not ICRA. For the other thirteen, searches found no match for the cited title. Treat them as **unresolved, not proven nonexistent**: Crossref was unreachable. Some had near matches: Kwon 2012 (swing planarity), Hatton and Choset 2011 (_IJRR_ 30(8)), Manchester et al. ("Stable Dynamic Walking over Rough Terrain"), Butler and Winfield (1994, not 1998). Correction: not every entry lacks a DOI and is exempt. `sprigings2000insight` has a DOI, and it, `pinocchio_lib` and `block2007control` are not on the exemption list. Only the Sprigings entry is cited in an article; the rest appear in the public bibliography. Look up each unresolved title before deleting it.

## Locations

- `articles/The_Physics_of_Golf/golf_physics.bib` (lines 678)
- `articles/proximal-distal-energy-transfer-bibliography.md` (lines 251)
- `articles/the-seat-and-the-pedals-drift-and-control.qmd` (lines 96)
- `config/bibliography_quality_budget.json` (lines 31)
- `data/bibliography.json` (lines 1274-1284)
- `data/bibliography.yaml` (lines 127, 1355-1356)
- `references/affine-drift.bib` (lines 123-130, 688-694)
- `references/proximal-distal-energy.bib` (lines 164-170, 295-301)

## Problem

The reference list served by the public "Interactive Bibliography" (`resources/bibliography.qmd` →
`data/bibliography.json`) and mirrored in `references/affine-drift.bib` contains entries that do not describe
a real publication as recorded. One is provably chimeric from the repository's own files; three more are
contradicted by correct entries for the same work elsewhere in the repository; about a dozen further entries
match no publication I can identify. None of them has a DOI or URL, and each is on the DOI exemption list,
so the bibliography gate passes.

## Evidence

`references/affine-drift.bib:688-694`:

```bibtex
@article{meister2011kinematic,
  title     = {A kinematic analysis of the golf swing hub path and its role in golfer/club kinetic transfers},
  author    = {David W. Meister and Amanda Ladd and Eleanor Butler and Boyi Zhao and Cara Bhatt and Casey Fardeau and Melissa Odermatt},
  year      = {2011},
  journal   = {Journal of Sports Science and Medicine},
```

The same title belongs to a different paper in `references/proximal-distal-energy.bib:295-301`
(`nesbit2009hub`: "Nesbit, Steven M. and McGinnis, Ryan … Kinematic analyses of the golf swing hub path and its
role in golfer/club kinetic transfers … Journal of Sports Science and Medicine … 235--246"), and the real
Meister 2011 author list is given in `articles/proximal-distal-energy-transfer-bibliography.md:251`:
"Meister, David W., Ladd, Amy L., Butler, Erin E., Zhao, Betty, Rogers, Andrew P., Ray, Conrad J., & Rose,
Jessica". So the entry joins Nesbit & McGinnis's title and journal to Meister's surname, and six of its seven
author names appear nowhere else in the repository (`grep -rl "Amanda Ladd"` → only this `.bib` and
`data/bibliography.json`).

Contradicted by the repository's own correct entry:

| Key (affine-drift.bib)            | Recorded                                                                                                                             | Correct entry in repo                                                                                                                                                                                                                  |
| --------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `sprigings2000insight` (`:123`)   | "Eric J. Sprigings and **David G. Neal**", title "…in driving the **golfhead for maximum clubhead speed**", DOI 10.1123/jab.16.4.356 | `references/proximal-distal-energy.bib:164-170`: "Sprigings, Eric J. and Neal, **Robert J.** … driving the golfball: a simulation study … 356--366" (same DOI)                                                                         |
| `cheetham2008importance` (`:704`) | year **2008**, "Proceedings of ISBS"                                                                                                 | `articles/The_Physics_of_Golf/golf_physics.bib:678` `Cheetham2001`, an `@incollection` dated 2001 with the same four authors                                                                                                           |
| `pinocchio_lib` (`:544`)          | "Pinocchio: An efficient and rigid multi-body dynamics library", "IEEE ICRA"                                                         | the library's own citation is the 2019 IEEE/SICE SII paper "The Pinocchio C++ library – A fast and flexible implementation of rigid body dynamics algorithms and their analytical derivatives" (Plausible; check the Pinocchio README) |

`sprigings2000insight` is cited in a published article (`articles/the-seat-and-the-pedals-drift-and-control.qmd:96`),
so a reader sees the invented co-author and title in the rendered reference list.

No matching publication known to me (Plausible; each needs one Crossref/Scholar title query):

| Key                                                                                                                                                                                                                                            | Recorded                                                                                                                                                              | Why doubtful                                                                                                                                                                       |
| ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `kwon2012kinematic` (`:680`)                                                                                                                                                                                                                   | Kwon, "Jae Woo Lee", "Insik Shin", "Byung-Moon Kwon", "Kinematic and kinetic comparisons of golf swings of elite and high-handicap golfers", Sports Biomechanics 2012 | Kwon's 2012 Sports Biomechanics paper is the swing-plane planarity study (Kwon, Como, Singhal, Lee, Han); the YAML source lists only "et al." (`data/bibliography.yaml:1355-1356`) |
| `manchester2017variational` (`:496`)                                                                                                                                                                                                           | key says 2017, `year = {2011}`, "Variational Stabilization of Hybrid Periodic Orbits", IEEE TAC                                                                       | the four authors match the 2011 IJRR paper "Stable dynamic walking over uneven terrain"; title and venue do not                                                                    |
| `hatton2011geometric` (`:480`)                                                                                                                                                                                                                 | "Geometric mechanics of locomotion in limbless organisms", J. Nonlinear Science                                                                                       | Hatton & Choset's 2011 paper is "Geometric motion planning: The local connection, Stokes' theorem, and the importance of coordinate choice" (IJRR)                                 |
| `vaughan1982biomechanics`, `hellstrom2009kinematic`, `sharp2009influence`, `williams2013correlation`, `butler1998effect`, `sandhu2020systematic`, `macpherson2019effects`, `coburn2017kinematics`, `gluck1999biomechanics`, `block2007control` | see `data/bibliography.json`                                                                                                                                          | no volume, pages, DOI or URL; titles not known; `gluck1999biomechanics` has a key naming one author and an author field naming another ("Ronald L. Linscheid and et al.")          |

Gate result at HEAD: `python -B -m scripts.check_bibliography_quality` → `Bibliography quality check passed
(170 entries, 0 violations).`

## Why It Is Wrong

A bibliography entry is a factual claim that a named group published a named work. `meister2011kinematic`
is false by the repository's own evidence. Entries of this shape (real surname, plausible title, real
journal, no locator) are the signature of generated references; the repository's own tooling notes say the
same about earlier cases (`scripts/check_bibliography_metadata.py:8-17`).

## Impact

The site markets itself as a research platform with an evidence-governance apparatus. A reader who follows
one of these entries finds nothing, or a different paper, and reasonably discounts every other citation. The
entries also seed downstream documents: `references_out_ids` graphs and "top five readings" lists in
`articles/*-bibliography.md` name several of them (`articles/theory-part2-bibliography.md:166,247`;
`articles/affine-nature-golf-swing-bibliography.md:207`).

## Fix Specification

1. For each of the 16 keys above, run one Crossref query by title (`https://api.crossref.org/works?query.bibliographic=<title>&rows=5`) and one by DOI where a DOI exists. Record the result in the PR description as a table: key, query, top hit, decision.
2. If a real work is clearly intended (expected: `sprigings2000insight`, `cheetham2008importance`, `pinocchio_lib`, `manchester2017variational`, `hatton2011geometric`): replace the entry with the verified record, including `doi` or `url`, volume and pages, in all three places: `data/bibliography.yaml`, `data/bibliography.json`, `references/affine-drift.bib`. Prefer deleting `sprigings2000insight` and re-pointing its one citation to `sprigings2000`.
3. If no real work is found: delete the entry from all three files, delete its id from `config/bibliography_quality_budget.json`, and remove every mention in `articles/*-bibliography.md` (`grep -rn "<id>" articles data`).
4. For `meister2011kinematic`: delete it; if the Meister 2011 "Rotational biomechanics of the elite golf swing" paper is wanted, add it under a new key with the author list at `articles/proximal-distal-energy-transfer-bibliography.md:251` after confirming by DOI.
5. Do **not** "repair" an entry by adjusting fields until it looks plausible, do not keep an unverifiable entry by adding a Scholar search URL as its `url`, and do not add new ids to the exemption list.
6. Run `python3 -m scripts.regenerate_claim_audit_evidence` afterwards (the `.bib` files are bound evidence).

## Tests to Add

- `tests/test_bibliography_no_unverifiable_papers.py`: every `type: paper` entry in `data/bibliography.json` has a `doi` matching `^10\.\d{4,9}/\S+$` or a non-Scholar `url`; the exemption list is empty or shrinking (assert `len(exempt_ids) <= N` with N lowered in the same PR).
- A regression test asserting none of the deleted ids is present in the three files.
- A test that no two entries in the union of all `.bib` files share a normalized title while having disjoint author surnames (this catches `meister2011kinematic` vs `nesbit2009hub`).

## Acceptance Criteria

- [ ] All 16 keys are either verified against Crossref (record in PR) or removed
- [ ] `grep -rn "Amanda Ladd\|David G. Neal\|Byung-Moon Kwon" .` returns nothing
- [ ] `articles/the-seat-and-the-pedals-drift-and-control.qmd` renders a correct Sprigings & Neal reference
- [ ] New tests pass; `check_bibliography_quality` still passes with a shorter exemption list

## Size and Dependencies

M. Needs network access to Crossref (not available in this audit). Do before AD-L-04 and AD-L-10.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
