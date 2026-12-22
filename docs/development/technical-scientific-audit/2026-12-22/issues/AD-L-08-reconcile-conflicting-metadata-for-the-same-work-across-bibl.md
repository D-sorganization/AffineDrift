# AD-L-08: Reconcile Conflicting Metadata for the Same Work Across Bibliography Files

| Field                    | Value                                                                                                                                  |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-08`                                                                                                                              |
| Severity                 | Medium                                                                                                                                 |
| Category                 | scientific-accuracy                                                                                                                    |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                                   |
| Independent Verification | Not independently re-verified                                                                                                          |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity                                          |
| Suggested Issue Template | correction                                                                                                                             |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                             |
| Size                     | M                                                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                                                        |
| Wave                     | 2                                                                                                                                      |
| Depends On               | None                                                                                                                                   |
| Related                  | None                                                                                                                                   |
| Shares Files With        | `AD-C-07`, `AD-D-03`, `AD-E-01`, `AD-H-08`, `AD-K-02`, `AD-K-03`, `AD-L-01`, `AD-L-04`, `AD-L-07`, `AD-L-10`, `AD-L-12`, `AD-M-06`     |
| Owner Decision Needed    | No                                                                                                                                     |
| Prior Coverage           | overlaps repo issue #4547 (key/DOI duplication, partly fixed); these author-level and DOI conflicts are not caught by the current gate |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                         |

## Locations

- `_quarto.yml` (lines 377-389)
- `articles/The_Geometry_of_Motion/geometry_of_motion.bib` (lines 801-807, 967)
- `articles/The_Geometry_of_Motion/quarto/ch02_variational.qmd` (lines 127)
- `articles/The_Physics_of_Golf/golf_physics.bib` (lines 152, 1523, 2425-2434, 2612, 2679)
- `articles/proximal_distal_energy_transfer/references.bib` (lines 1149, 189)
- `articles/tangent-hyperplane-articles/references.bib` (lines 221)
- `references/affine-drift.bib` (lines 1302, 774)
- `references/proximal-distal-energy.bib` (lines 188, 355-361, 476, 850, 914-922)
- `research/alpha-war/references.bib` (lines 83-131)
- `scripts/check_bibliography_cross_file.py`

## Problem

Eleven bibliography files are merged for every site page, and 151 keys are defined in more than one of them.
The gate compares only normalised title and year, so the same key can carry different authors, and several
files are exempt from the duplicate-DOI check. The result is contradictory records for one work, a DOI
attached to two different papers, and at least one cited entry whose title is not the cited paper's.

## Evidence

| Work                                                                                                                         | Conflict                                                                                                                                                                                                                                                                                                                                                                                                                                                              |
| ---------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Glocker1995`                                                                                                                | "Ch. Glocker and F. Pfeiffer" (`affine-drift.bib:1302`) / "Pfeiffer, **Ferdinand**" (`geometry_of_motion.bib:967`) / "Pfeiffer, **Friedrich**" (`tangent-hyperplane-articles/references.bib:221`)                                                                                                                                                                                                                                                                     |
| `krakauer2019motor`                                                                                                          | "…Jing Xu and **Andrew** L. Wong and Adrian M. Haith" (`affine-drift.bib:774`) / "Hadjiosif, **Aristides** M. and Xu, **Jin H.** and Wong, Aaron L." with no fifth author (`golf_physics.bib:1523`)                                                                                                                                                                                                                                                                   |
| `werling2023`                                                                                                                | "Stingel, **Jon**" (`proximal-distal-energy.bib:850`, `golf_physics.bib:2679`) / "Stingel, **Julia**" (`proximal_distal_energy_transfer/references.bib:1149`)                                                                                                                                                                                                                                                                                                         |
| Miura 2001                                                                                                                   | first name Koryo (`proximal-distal-energy.bib:188`) / Ken (`proximal_distal_energy_transfer/references.bib:189`) / Katsumoto (`affine-drift.bib`, `miura2001parametric`) / Kazumasa (`golf_physics.bib:152`)                                                                                                                                                                                                                                                          |
| DOI `10.1055/s-2008-1038732`                                                                                                 | on `zheng2008golf` "Swing Kinematics for Male and Female Pro Golfers", 29(12):965--970 (`golf_physics.bib:2425-2434`) **and** on `zheng2008` "Kinematic analysis of swing in pro and amateur golfers", 487--493 (`proximal-distal-energy.bib:355-361`; cited 5 times)                                                                                                                                                                                                 |
| Tucker, Anderson & Kenny                                                                                                     | `tucker2013` vol. 12 (2013) vs `tucker2014` vol. 13, 2014, same pages 343--354 (`proximal-distal-energy.bib:914-922`)                                                                                                                                                                                                                                                                                                                                                 |
| `research/alpha-war/references.bib`                                                                                          | `han2019grf` authors "…Suk-Hoon Kim … Kunal Singhal…", pp. 498--511 vs `han2019` (`golf_physics.bib:2612`) seven authors, 18(2):115--134; `madrid2020axle` "Aaron Madrid and Ki Hoon Han and Young-Hoo Kwon" vs `madrid2020` "Madrid, Braden and Avalos, Marco A. and Levine … Kwon" (`proximal-distal-energy.bib:476`); `mackenzie2020amateur` "MacKenzie and Lindsay Robinson" vs `mackenzie2020energy` "MacKenzie, McCourt, Champoux" (`:795`), same title and URL |
| `BaakeSchlaegel2011` (cited in `articles/The_Geometry_of_Motion/quarto/ch02_variational.qmd:127` for the Peano–Baker series) | `geometry_of_motion.bib:801-807`: title "Spatial piecewise-smooth systems of ordinary differential equations", "Schlaegel, **Birger**", arXiv:1011.1775 — that arXiv number is "The Peano–Baker series" by M. Baake and U. Schlägel (Plausible; open the arXiv page)                                                                                                                                                                                                  |

Reproduction: `../evidence/AD-L/bib_dups.py.txt` → "892 keys in the 11 global files, 151 defined in more than one"; `../evidence/AD-L/bib_lint.py.txt`
lists the shared DOI.

## Why It Is Wrong

At most one of each set of conflicting records can be correct. For `zheng2008` the reader who follows the DOI
reaches a different study from the one cited. For `BaakeSchlaegel2011` the printed reference names a paper
that does not match the sentence it supports.

## Impact

Wrong author names and a wrong DOI in rendered reference lists; which variant prints depends on file order.

## Fix Specification

1. For each row, resolve against Crossref/arXiv and write the verified record once. Expected corrections: Pfeiffer, Friedrich; Krakauer, Hadjiosif (Alkis M.), Xu (Jing), Wong (Aaron L.), Haith (Adrian M.); Stingel, Jon; one Miura first name everywhere; the correct DOI for the pro/amateur Zheng paper; one Tucker entry; `BaakeSchlaegel2011` title "The Peano-Baker series" and first name per arXiv.
2. Replace the three wrong `research/alpha-war/references.bib` entries with copies of the verified records and keep the keys.
3. Extend `scripts/check_bibliography_cross_file.py`: for keys shared by two files compare the normalised set of author surnames as well as title and year; for DOIs, drop the file-level exemption and instead allow a duplicate DOI only when normalised title and year agree.
4. Do not "fix" by deleting whichever duplicate fails; a page-local bibliography may need its own copy (see the script docstring).

## Tests to Add

- Unit tests for the author-surname comparison (initials vs. full names equal; different surnames differ).
- A regression test listing the eight rows above as must-agree fixtures.

## Acceptance Criteria

- [ ] `../evidence/AD-L/bib_lint.py.txt` reports no DOI on two different titles
- [ ] Shared keys agree on author surnames across all loaded files
- [ ] `ch02_variational.qmd` renders the Peano–Baker title for its Baake–Schlägel citation

## Size and Dependencies

M. Needs Crossref/arXiv access.

## Reproduction Scripts

- [`bib_dups.py.txt`](../evidence/AD-L/bib_dups.py.txt)
- [`bib_lint.py.txt`](../evidence/AD-L/bib_lint.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
