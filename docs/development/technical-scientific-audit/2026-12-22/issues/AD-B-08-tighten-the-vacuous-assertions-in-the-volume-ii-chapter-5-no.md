# AD-B-08: Tighten the Vacuous Assertions in the Volume II Chapter 5 Notebook

| Field                    | Value                                                                                               |
| ------------------------ | --------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-08`                                                                                           |
| Severity                 | Low                                                                                                 |
| Category                 | validation-gap                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                |
| Independent Verification | Not independently re-verified                                                                       |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks |
| Suggested Issue Template | Bug report                                                                                          |
| Suggested Labels         | `bug`                                                                                               |
| Size                     | S                                                                                                   |
| Suggested Assignee       | Low-level agent                                                                                     |
| Wave                     | 3                                                                                                   |
| Depends On               | None                                                                                                |
| Related                  | `AD-B-05`                                                                                           |
| Shares Files With        | None                                                                                                |
| Owner Decision Needed    | No                                                                                                  |
| Prior Coverage           | Not covered.                                                                                        |
| Baseline Commit          | `d3e1c0dd8822`                                                                                      |

## Locations

- `notebooks/geometry_of_motion/vol2_ch5_underactuation_and_passive_dynamics.ipynb` (lines 128)

## Problem

The notebook's physics is right for the configuration it uses, but two assertions would pass if it were wrong, and gravity is silently omitted while the run is called "completely unforced".

## Evidence

```python
assert results[-1][2] > results[0][2] - 50.0  # passive release dynamics
```

Executed values: distal acceleration 80.16 rad/s² at +50 N·m and 305.16 rad/s² at −50 N·m, so the claim holds with a margin of 225 while the assertion allows it to fail by 50. The Section 3 check `wrist_accelerations[-1] > wrist_accelerations[0]` is offered as evidence that the acceleration "increases quadratically with proximal speed". `solve_underactuated_dynamics` uses `bias = C @ qd` with no gravity term. Refutation attempt: I derived the sign of each term for `q₁ − q₂ = 0.3π`; the stated directions are correct there, which is why this is Low.

## Why It Is Wrong

The comment says the test verifies that braking increases distal acceleration; the `− 50.0` slack removes that meaning. A two-point monotonicity check does not test a quadratic law. The claims are also configuration-dependent (`M_ua ∝ cos(q₁ − q₂)`, bias `∝ sin(q₁ − q₂)`), which the text does not say.

## Impact

A future change to the dynamics could reverse the effect without failing the notebook.

## Fix Specification

1. Replace the first assertion with strict monotonicity over all five torques: `assert all(a[2] < b[2] for a, b in zip(results, results[1:]))`.
2. Replace the second with a quadratic fit: fit `qü = c0 + c2 ω²` to the eight samples and assert the maximum residual is below 1e-9 of the range and `c2 > 0`.
3. State in the Section 1 markdown that gravity is omitted, and in Sections 2 and 3 that the signs hold for `0 < q₁ − q₂ < π/2`.

## Tests to Add

- None beyond the notebook execution test; the tightened assertions are the tests.

## Acceptance Criteria

- [ ] Reversing the sign of `M[1, 0]` in a scratch copy makes the notebook fail.
- [ ] The markdown states the gravity omission and the configuration range.

## Size and Dependencies

S. Same file set as AD-B-05.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
