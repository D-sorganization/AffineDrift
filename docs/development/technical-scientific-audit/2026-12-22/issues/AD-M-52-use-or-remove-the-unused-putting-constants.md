# AD-M-52: Use or Remove the Unused Putting Constants

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-52`                                                             |
| Severity                 | Low                                                                   |
| Category                 | scientific-accuracy                                                   |
| Auditor Confidence       | Confirmed-Reproduced                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | correction                                                            |
| Suggested Labels         | `content-correction`, `needs-verification`                            |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | `AD-A-05`                                                             |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-029 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `src/core/constants.py` (lines 114-118)
- `src/golf_simulation/putting.py` (lines 439-440)
- `tests/test_medium_wave2.py` (lines 49)
- `tests/test_no_magic_numbers.py` (lines 22)

## Problem

`HOLE_CAPTURE_SPEED_MS` and `STIMPMETER_CALIBRATION_FACTOR` are used only by tests that check their values. The
putting simulation uses its own literal 1.5.

## Evidence

`putting.py:439-440`: "# Maximum capture speed: ~1.5 m/s (empirical)" / `max_capture_speed = 1.5`.
`tests/test_no_magic_numbers.py:22` says the constant "should be used instead of 1.5 for capture speed", yet the
test does not catch the literal. No source is cited for 1.5 or 1.285.

## Why It Is Wrong

Two copies can drift apart, and "empirical" without a citation cannot be checked. For comparison, the free-fall
estimate for a centred putt, (2R_h − r)·√(g/2r) with R_h = 0.054 m and r = 0.021335 m, is 1.314 m/s.

## Impact

Low. If 1.5 m/s is too high, the simulation holes some putts it should not.

## Fix Specification

1. In `putting.py` import and use `HOLE_CAPTURE_SPEED_MS`; delete the literal. This changes no result.
2. Delete `STIMPMETER_CALIBRATION_FACTOR` and its two test references; nothing uses it.
3. Extend the docstring of `HOLE_CAPTURE_SPEED_MS`: state that 1.5 m/s is an unsourced modelling choice and give the 1.314 m/s free-fall value for comparison. Change the value only in a separate PR with a citation.
4. Fix `tests/test_no_magic_numbers.py` so that it inspects assignments as well as comparisons.

## Tests to Add

- `tests/test_golf_simulation/test_putting.py::test_capture_uses_shared_constant`: monkeypatch the constant to 0.5 and check that a 1.0 m/s putt is no longer captured.

## Acceptance Criteria

- [ ] One definition of the capture speed is used by the simulation; the unused factor is gone.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
