# AD-M-36: Remove Budget Entries for Files That Do Not Exist

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-M-36`                                                                                                                |
| Severity                 | Low                                                                                                                      |
| Category                 | architecture                                                                                                             |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews                                                    |
| Suggested Issue Template | Bug report                                                                                                               |
| Suggested Labels         | `bug`                                                                                                                    |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 3                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | None                                                                                                                     |
| Shares Files With        | None                                                                                                                     |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | F-AD-016 (partly fixed: the documentation now defers to the config, `docs/development/agent-design-principles.md:46-53`) |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `config/module_size_budget.json` (lines 10-11)
- `js/bibliography.js`
- `scripts/check_module_size_budget.py`

## Problem

Two explicit limits name files that are not in the repository, so they protect nothing.

## Evidence

`config/module_size_budget.json:10-11`: `"src/js/bibliography.js": 500, "src/core/contracts.py": 450`. The live
files are `js/bibliography.js` and the package `src/core/contracts/`.

## Why It Is Wrong

The moved files fall back to the 700- and 750-line defaults without anyone deciding that.

## Impact

Small. A tighter limit was lost during a move.

## Fix Specification

1. Rename the first key to `js/bibliography.js` and keep the limit of 500 (the file has 465 lines today).
2. Remove the second key; add a key for the largest module in `src/core/contracts/` only if the owner wants a tighter limit there.
3. Make `scripts/check_module_size_budget.py` exit 1 when an `explicit_limits` key does not exist.

## Tests to Add

- `tests/test_check_module_size_budget.py::test_missing_explicit_path_fails`.

## Acceptance Criteria

- [ ] Every `explicit_limits` key exists and the checker enforces it.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
