# AD-L-07: Delete the Nonexistent Counterparts That the Case-Collision Baseline Calls "Different Papers"

| Field                    | Value                                                                                                                         |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-07`                                                                                                                     |
| Severity                 | Medium                                                                                                                        |
| Category                 | scientific-accuracy                                                                                                           |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                          |
| Independent Verification | Not independently re-verified                                                                                                 |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity                                 |
| Suggested Issue Template | correction                                                                                                                    |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                    |
| Size                     | S                                                                                                                             |
| Suggested Assignee       | Low-level agent                                                                                                               |
| Wave                     | 2                                                                                                                             |
| Depends On               | None                                                                                                                          |
| Related                  | `AD-L-01`                                                                                                                     |
| Shares Files With        | `AD-E-01`, `AD-L-08`, `AD-L-10`                                                                                               |
| Owner Decision Needed    | No                                                                                                                            |
| Prior Coverage           | referenced in code as the "Expert Panel thread th_df9cc38016f4, 2026-12-04" baseline; the baseline's premise is what is wrong |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                |

## Locations

- `articles/The_Physics_of_Golf/golf_physics.bib` (lines 151-159)
- `references/impact-acoustics.bib` (lines 33)
- `references/proximal-distal-energy.bib` (lines 164, 187, 343)
- `scripts/check_bibliography_cross_file.py` (lines 62-66)

## Problem

The cross-file gate freezes six case-colliding key pairs as acceptable because they "turn out to describe
genuinely different papers". For three of the pairs the capitalised member is not a different paper: it is a
record of a publication that does not exist, sitting beside the real, DOI-bearing entry for the same work.

## Evidence

`scripts/check_bibliography_cross_file.py:62-66`: "`Zajac1989`/`zajac1989` in files loaded together are
_one_ key to pandoc, which folds case when resolving citations -- four such pairs turn out to describe
genuinely different papers, each a silent first-load-wins misprint waiting for the bibliography order to change".

| Baseline pair                   | Capitalised entry (`golf_physics.bib`)                                                                                                                                                                                       | Lower-case entry (real)                                                                                                                                                          |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Sprigings2000`/`sprigings2000` | `:161` "An Insight into the Importance of **Shaft Flexibility** in the Golf Swing", JAB 16(**3**):**313--323**                                                                                                               | `references/proximal-distal-energy.bib:164` "…wrist torque in driving the golfball: a simulation study", JAB 16(4):356--366, DOI 10.1123/jab.16.4.356                            |
| `Miura2001`/`miura2001`         | `:151` "Miura, **Kazumasa**", "Analysis of the Golf Swing Using Parametric Acceleration", **J. Applied Biomechanics** 17(4):359--371                                                                                         | `references/proximal-distal-energy.bib:187` "Miura, Koryo", "Parametric acceleration --- the effect of inward pull of the golf club at impact stage", Sports Engineering, 75--86 |
| `Tinmark2010`/`tinmark2010`     | `:823` "Tinmark, Fredrik and **Fernandez-Cuevas, Ivan and Bendersky, Gabriel and Cormack, Mark and Sillero-Quintana, Manuel**", "Review of Kinematic and Technical Factors for Competent Golf Performance", JSSM 9(1):12--23 | `references/proximal-distal-energy.bib:343` Tinmark, Hellström, Halvorsen, Thorstensson, Sports Biomechanics 9(4):236--244, DOI 10.1080/14763141.2010.535842                     |

Further uncited entries in the same file with the same signature (Plausible; verify by title query):
`Sprigings1994` (`:596`, "Sprigings, Eric J. and MacKenzie, **Stephen J.**", a 1994 J. Sports Sci. paper; the
collaborator is Sasho J. MacKenzie and their joint work starts in 2002), `Neal2008` (`:803`, "The Role of the
Shaft in the golf swing", JAB 24(2) — the title is Milne & Davis 1992, J. Biomech., recorded correctly at
`references/impact-acoustics.bib:33`), `Pandy2003` (`:548`, Annu. Rev. Biomed. Eng. 5:129–161, 2003 — the
review is 2001, vol. 3, as `pandy2001computer` records), `Piazza2001` (`:538`), `jorgensen1994physics`
(`:1969`, an "American Journal of Physics 62(11):991–999" article titled "Physics of Golf"), `Mackenzie2006`,
`Williams2000`, `Neptune2008`, `Gogu2008`, `Rieger2020`, `Putnam1993` ("Putnam, **Cheryl** A.", `:834`).
None is cited by key at HEAD (`cite_usage.json` count 0).

## Why It Is Wrong

The baseline's justification is factually wrong for these pairs, and it turns a defect ("this entry is
fabricated") into an accepted state ("two papers share a key up to case"). If the load order of
`_quarto.yml:377-389` changes, or the Physics of Golf book cites `Sprigings2000` (its own project loads
`golf_physics.bib` alone), the nonexistent reference is printed.

## Impact

Latent: an author or agent adding `[@Sprigings2000]` in the book gets a wrong title, issue and page range in
print. The gate will not object because the pair is frozen.

## Fix Specification

1. Verify each capitalised entry by Crossref title query; expected result: no match. Delete `Miura2001`, `Sprigings2000`, `Tinmark2010` from `golf_physics.bib` and remove their pairs from `BASELINE_CASE_COLLISIONS`. Check `Cochran1968`/`cochran1968` and `Zajac1989`/`zajac1989` the same way and merge to one spelling if they are the same work.
2. Verify the eleven uncited entries listed above; delete those without a match, correct those that are real with wrong fields (`Pandy2003` → 2001, vol. 3, pp. 245–273 if confirmed; `Putnam1993` first name).
3. Rewrite the docstring at `:62-66` to say what the baseline contains after the cleanup.
4. Do not move a fabricated entry to another key to dodge the collision check.

## Tests to Add

- In the cross-file test module: `BASELINE_CASE_COLLISIONS` members must both carry a `doi` or `isbn`, otherwise fail (a real paper pair can meet this; a fabricated member cannot).
- A test that no `@article` in `golf_physics.bib` lacks all of `doi`, `url`, `pmid` unless listed in a shrinking allow-list.

## Acceptance Criteria

- [ ] The three capitalised entries are gone and the baseline has at most three pairs
- [ ] Each remaining uncited no-locator entry is verified or removed (table in PR)
- [ ] `check_bibliography_cross_file` passes

## Size and Dependencies

S–M. Needs Crossref access. Independent of AD-L-01 but same method.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
