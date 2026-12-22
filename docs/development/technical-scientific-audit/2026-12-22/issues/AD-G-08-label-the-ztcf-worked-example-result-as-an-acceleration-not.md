# AD-G-08: Label the ZTCF Worked-Example Result as an Acceleration, Not the State Field

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-08`                                                                                                                    |
| Severity                 | Low                                                                                                                          |
| Category                 | scientific-accuracy                                                                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | correction                                                                                                                   |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                   |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 3                                                                                                                            |
| Depends On               | None                                                                                                                         |
| Related                  | `AD-G-05`                                                                                                                    |
| Shares Files With        | `AD-G-05`, `AD-M-24`                                                                                                         |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | overlaps TH-06 (fixed in `articles/theory-part2.qmd:117-119`; still present here)                                            |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `articles/zero-torque-counterfactual.qmd` (lines 105, 105-107)
- `resources/educator-resources.qmd` (lines 534, 537)
- `tests/test_worked_example_callouts.py` (lines 264)

## Problem

The worked example reports a three-component joint acceleration in rad/s² and calls it `f(x)`, the six-dimensional drift vector field of the three-link model.

## Evidence

`articles/zero-torque-counterfactual.qmd:105-107`:

```text
2. This solves $M(q)\ddot q=-h(q,\dot q)$ for the bias load $h$ (gravity plus Coriolis), giving the pointwise sample $f(x(t_b))$ from item 1 above.

**Result:** $f(x)\approx(-31.40,\ 29.98,\ 1.57)$ rad/s$^2$ — one pointwise sample at one achieved state.
```

## Why It Is Wrong

For `x = (q, q̇) ∈ ℝ⁶`, `f(x) = (q̇, −M⁻¹h)`. The printed vector is the acceleration block `a_d = −M⁻¹h` only (values verified: `GolfModel().drift_acceleration` = (−31.404522, 29.979235, 1.569142)). The same article defines the pointwise sample as `f(x(t_b))` in its family list, so the mislabel collides with its own definition.

## Impact

Dimension and units mismatch in the article's only numeric pointwise example; harmless numerically.

## Fix Specification

1. Line 105: replace "giving the pointwise sample $f(x(t_b))$ from item 1 above" with "giving the drift acceleration $a_d=-M^{-1}h$, the acceleration block of the pointwise sample $f(x(t_b))=(\dot q,\ a_d)$ from item 1 above".
2. Line 107: replace "$f(x)\approx(-31.40,\ 29.98,\ 1.57)$ rad/s$^2$" with "$a_d\approx(-31.40,\ 29.98,\ 1.57)$ rad/s$^2$; with $\dot q=0$ the full sample is $f(x)=(0,0,0,\ a_d)$".

## Tests to Add

- New `tests/test_ztcf_worked_example_labels.py::test_pointwise_result_is_labelled_as_acceleration` (no test currently pins this example: `grep -rl '31\.40' tests` is empty): assert the line of `articles/zero-torque-counterfactual.qmd` containing `(-31.40,\ 29.98,\ 1.57)` starts with `**Result:** $a_d`, and assert `GolfModel().drift_acceleration(zeros(3), zeros(3))` equals (−31.404522, 29.979235, 1.569142) within 1e-6 (value reproduced independently with Pinocchio in `work/AD-G/pin_check.py`).

## Acceptance Criteria

- [ ] No three-vector in rad/s² is labelled `f(x)` in the article.

## Size and Dependencies

S. Can ride with AD-G-05 (same file).

## Merged Report AD-M-39: Label the Rest-State Sample as a Drift Acceleration

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-39)

The worked example calls three joint accelerations f(x). In the same article f(x) is the full state derivative, a
six-component vector with mixed units.

### Evidence (AD-M-39)

`zero-torque-counterfactual.qmd:107`: "**Result:** $f(x)\approx(-31.40,\ 29.98,\ 1.57)$ rad/s$^2$".
`GolfModel().drift_acceleration(0, 0)` returns `[-31.40452157, 29.97923538, 1.56914225]`; the values are right.
`educator-resources.qmd:537`: "It is a single sample of the drift $f(x)$."

### Fix Specification (AD-M-39)

1. Use `a_d(x)` in both places for the three-vector and add: "the full state drift is $f(x)=(\dot q,a_d)$, here $(0,0,0,-31.40,29.98,1.57)$ in rad/s and rad/s²."
2. `tests/test_worked_example_callouts.py:264` captures the pattern `f\(x\)\\approx\(`. Update it to the new symbol in the same commit; do not loosen the numeric comparison.

### Tests to Add (AD-M-39)

- Extend `test_ztcf_pointwise_sample_at_rest` to assert that the result line does not use `f(x)\approx` for a three-vector.

### Acceptance Criteria (AD-M-39)

- [ ] Both pages use one symbol per quantity and the existing numeric check passes.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
