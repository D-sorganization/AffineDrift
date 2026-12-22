# AD-M-59: Remove the Personal Windows Path From find_magic_numbers.py

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-59`                                                             |
| Severity                 | Low                                                                   |
| Category                 | implementation-bug                                                    |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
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
| Prior Coverage           | F-AD-028 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `scripts/create_issues.py` (lines 57)
- `scripts/find_magic_numbers.py` (lines 14-17)
- `tests/test_find_magic_numbers.py`

## Problem

The script scans two absolute paths on one person's Windows machine, so it finds nothing anywhere else.

## Evidence

`find_magic_numbers.py:14-17`: a list of two raw strings beginning `C:\Users\`, ending in
`articles\The_Physics_of_Golf` and `articles\The_Geometry_of_Motion`. `scripts/create_issues.py:57` and
`tests/test_find_magic_numbers.py` refer to the script; the tests exercise only its line functions.

## Why It Is Wrong

On any other machine the directories do not exist and the script reports no findings, which reads as a clean result.

## Impact

An uncited-number scan silently does nothing.

## Fix Specification

1. `REPO_ROOT = Path(__file__).resolve().parents[1]`; `directories = [REPO_ROOT / "articles" / "The_Physics_of_Golf", REPO_ROOT / "articles" / "The_Geometry_of_Motion"]`.
2. Exit 2 with a message when a directory is missing.
3. Keep the script; it has tests and a caller.

## Tests to Add

- `tests/test_find_magic_numbers.py::test_default_directories_exist`.

## Acceptance Criteria

- [ ] No absolute user path in `scripts/`; the script scans files on Linux.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
