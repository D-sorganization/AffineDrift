# AD-M-61: Correct the Executable-Cell Claims in CLAUDE.md

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-61`                                                             |
| Severity                 | Low                                                                   |
| Category                 | docs-vs-code                                                          |
| Auditor Confidence       | Confirmed-Reproduced                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | None                                                                  |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-034 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `CLAUDE.md` (lines 11)
- `scripts/check_quarto_render_coverage.py`

## Problem

The instructions describe interactive code cells and executable fences. No `.qmd` file has one.

## Evidence

`CLAUDE.md:11`: "Combines narrative text, interactive code cells, mathematical visualizations, and executable
control-theoretic models." `:97`: "Executable cells use `{python}` or `{javascript}` fenced blocks."
A search for lines starting ` ```{python `, `{ojs`, `{javascript` or `{r` in all `.qmd` files returns 0 files.

## Why It Is Wrong

Reproducibility here comes from `src/` modules and tests, not from cells run at render time.

## Impact

An agent may add the first executable cell, which the render lane is not set up for.

## Fix Specification

1. Line 11: "Combines narrative text, mathematical visualizations, browser widgets, and tested control-theoretic models in `src/`."
2. Line 97: "Do not add executable cells; put code in `src/`, test it, and quote its output. The inline-code guard stays in force."
3. Keep `scripts/check_quarto_render_coverage.py` and the inline-code rule.

## Tests to Add

- `tests/test_no_executable_quarto_cells.py`: no `.qmd` file contains an executable fence.

## Acceptance Criteria

- [ ] The instructions match the corpus and a test keeps them so.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
