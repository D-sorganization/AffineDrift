# AD-L-12: Extend the Citation-Resolution Gate to Every Rendered Tree

| Field                    | Value                                                                                         |
| ------------------------ | --------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-12`                                                                                     |
| Severity                 | Low                                                                                           |
| Category                 | validation-gap                                                                                |
| Auditor Confidence       | Confirmed-By-Reading                                                                          |
| Independent Verification | Not independently re-verified                                                                 |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity |
| Suggested Issue Template | Bug report                                                                                    |
| Suggested Labels         | `bug`                                                                                         |
| Size                     | S                                                                                             |
| Suggested Assignee       | Low-level agent                                                                               |
| Wave                     | 3                                                                                             |
| Depends On               | None                                                                                          |
| Related                  | None                                                                                          |
| Shares Files With        | `AD-D-03`, `AD-H-08`, `AD-K-02`, `AD-K-03`, `AD-L-08`, `AD-M-06`, `AD-M-07`                   |
| Owner Decision Needed    | No                                                                                            |
| Prior Coverage           | none                                                                                          |
| Baseline Commit          | `d3e1c0dd8822`                                                                                |

## Locations

- `_quarto.yml` (lines 13-21)
- `scripts/check_citation_resolution.py`

## Problem

The gate scans `articles`, `books`, `pages`, `resources` and `index.qmd`. The site also renders `models/**`,
`evidence/**` and `repositories/**` (`_quarto.yml:18-20`), and no gate covers `.tex` sources.

## Evidence

`_quarto.yml:13-21` render list includes `"models/**/*.qmd"`, `"evidence/**/*.qmd"`, `"repositories/**/*.qmd"`.
My independent scan (`../evidence/AD-L/cite_check.py.txt`) over all trees found 0 unresolved keys in `.qmd`/`.md` today, so the gap
is latent. Six `.tex` files have keys with no `.bib` entry: three use an inline `thebibliography`
(acceptable), three are unrendered fragments under `articles/bosch_integration/` (keys such as `Bosch2015`,
`HakenKelsoBunz1985`, `Hogan1984`, `RackWestbury1974`).

## Why It Is Wrong

A citation added to a `models/` or `evidence/` page with a typo would render as a bare key and pass CI.

## Impact

Small today; grows with the `evidence/` and `models/` trees.

## Fix Specification

1. Derive the scan roots from the `_quarto.yml` `render:` globs instead of a hard-coded tuple, or add `"models"`, `"evidence"`, `"repositories"`.
2. Leave `.tex` out of this gate; the LaTeX build already fails on missing keys for built books. Either delete the `articles/bosch_integration/*.tex` fragments or add their keys when they are integrated.
3. Do not broaden the scan to `docs/` or `critiques/` sources that are not rendered.

## Tests to Add

- A test that every non-negated `render:` glob root in `_quarto.yml` is covered by the scanner's roots.

## Acceptance Criteria

- [ ] A deliberately misspelled key in a `models/` page makes the gate fail (fixture test)

## Size and Dependencies

S. Independent.

## Reproduction Scripts

- [`cite_check.py.txt`](../evidence/AD-L/cite_check.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
