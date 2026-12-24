# AD-M-48: Compare Replayed Branches With the Declared Tolerance

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-48`                                                             |
| Severity                 | Low                                                                   |
| Category                 | numerical-method                                                      |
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
| Shares Files With        | `AD-M-24`, `AD-M-49`, `AD-M-50`, `AD-M-51`                            |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-014 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `src/affine_control/ztcf_contract.py`
- `src/affine_control/ztcf_explorer.py` (lines 161)

## Problem

A branch record is accepted only when the replay equals the expected floats exactly.

## Evidence

`ztcf_explorer.py:161`: `if execute_ztcf_intervention(intervention) != intervention.expected:`. The contract test for
the same function uses `abs=1e-10`.

## Why It Is Wrong

Exact equality holds only while both sides run in one process with one linear-algebra library. A record loaded
from JSON written on another machine can differ in the last bit and be rejected.

## Impact

None today; it blocks sharing branch records.

## Fix Specification

1. Add a helper in `ztcf_contract.py`, `terminal_states_match(a, b, tolerance)`: frame and unit strings equal; `time`, `q`, `qd` and `clubhead_speed` within `tolerance` by `math.isclose(..., rel_tol=0.0, abs_tol=tolerance)`.
2. Use the record's own `integration.absolute_tolerance`. If that field holds something other than a replay tolerance, add `replay_tolerance: float = 1e-10` to `ParityContract` instead.
3. Keep raising `ValueError` on a mismatch, and change "to exactly `expected`" in the docstring (`:148-149`) to "to `expected` within the declared tolerance".

## Tests to Add

- `tests/test_ztcf_explorer.py::test_last_bit_difference_is_accepted` (`np.nextafter` on one coordinate) and `::test_micro_radian_difference_is_rejected` (1e-6).

## Acceptance Criteria

- [ ] Both tests pass and `test_branch_intervention_rejects_a_mismatched_expected_result` still passes.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
