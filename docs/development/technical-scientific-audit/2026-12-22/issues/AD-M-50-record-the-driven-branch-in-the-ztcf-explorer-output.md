# AD-M-50: Record the Driven Branch in the ZTCF Explorer Output

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-50`                                                             |
| Severity                 | Low                                                                   |
| Category                 | architecture                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | `AD-M-48`                                                             |
| Related                  | None                                                                  |
| Shares Files With        | `AD-M-48`                                                             |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-033 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `src/affine_control/ztcf_explorer.py` (lines 54-58, 55-58)

## Problem

An explorer run compares a driven trajectory with a zero-torque branch. The saved record describes only the
branch; the torque, horizon and step count of the driven run are module constants.

## Evidence

`ztcf_explorer.py:55-58`: `DECLARED_TORQUE … = (40.0, 15.0, 3.0)`, `HORIZON = 0.2`, `STEPS = 200`. `ExplorerRun` has
fields `intervention_step, actual, branch, difference, record`; none holds the torque.

## Why It Is Wrong

The reported difference cannot be reproduced from the record alone.

## Impact

Low; the constants are visible in the source.

## Fix Specification

1. Add a frozen dataclass `ActualBranch(torque, horizon, steps, solver)` and a field `actual_branch` on `ExplorerRun`, filled in `explore()` from the arguments actually used.
2. Write the same object to the widget parity fixture through `scripts/generate_widget_parity`, and update the JavaScript mirror only if the fixture schema requires it.
3. Do not put the torque in `ZTCFIntervention.retained.controls`; that field must stay empty for a zero-torque branch.

## Tests to Add

- `tests/test_ztcf_explorer.py::test_run_is_reproducible_from_its_record`: rebuild the driven trajectory from `actual_branch` and compare `difference` to 1e-12.

## Acceptance Criteria

- [ ] Every number in an `ExplorerRun` can be recomputed from fields of that run.

## Size and Dependencies

S. After AD-M-48.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
