# AD-A-12: Use the Accurate Logarithm Near Π and a Wider Series Range in the SE(3) Module

| Field                    | Value                                                 |
| ------------------------ | ----------------------------------------------------- |
| Audit ID                 | `AD-A-12`                                             |
| Severity                 | Low                                                   |
| Category                 | numerical-method                                      |
| Auditor Confidence       | Confirmed-Reproduced                                  |
| Independent Verification | Not independently re-verified                         |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel |
| Suggested Issue Template | Bug report                                            |
| Suggested Labels         | `bug`                                                 |
| Size                     | S                                                     |
| Suggested Assignee       | Low-level agent                                       |
| Wave                     | 3                                                     |
| Depends On               | None                                                  |
| Related                  | None                                                  |
| Shares Files With        | None                                                  |
| Owner Decision Needed    | No                                                    |
| Prior Coverage           | none                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                        |

## Locations

- `src/affine_control/se3_contraction_step_jacobian_5186.py` (lines 15, 150-161, 156-160, 229-236)
- `src/affine_control/so3_rotation_vector.py`

## Problem

`_log_so3` loses accuracy for rotations close to π. The coefficients in `_se3_q_left` lose all accuracy just above the point where the code switches from a series to closed forms.

## Evidence

`src/affine_control/se3_contraction_step_jacobian_5186.py:156-160`:

```python
    if math.pi - theta < 1.0e-5:
        idx = int(np.argmax(np.diag(r_mat)))
        col = r_mat[:, idx].copy()
        col[idx] += 1.0
        return theta * (col / float(np.linalg.norm(col)))
```

`../evidence/AD-A/se3_checks.py.txt`:

```text
 pi-theta=9.0e-06: max |exp(log R)-R| = 1.89e-05; max rotation error vs scipy = 2.17e-05 rad
   max rotation error = 5.978940627135025e-16
 theta=1.0001e-04: rel.err c1=7.6e-09  c2=1.0e+00  c3=1.6e+02
 theta=3.0000e-04: max |Q - Q_mp| = 7.44e-10
```

The second line is the sibling `rotmat_to_rotvec` at a distance of 5e-6 from π.

## Why It Is Wrong

The column formula is exact only at π; elsewhere the skew part of the matrix contributes an error proportional to the distance from π. For the coefficients, `(θ² + 2cos θ − 2)/(2θ⁴)` subtracts nearly equal numbers, and the result is of order `θ⁴ ≈ 1e-16` at the switch.

## Impact

Small. The worst rotation error is 2.2e-5 rad in a narrow band. The coefficient errors reach the Jacobian block only at the 1e-10 level, because they multiply small matrices. The docstring calls these Jacobians exact.

## Fix Specification

1. Replace the body of `_log_so3` with a call to `rotmat_to_rotvec` from `src/affine_control/so3_rotation_vector.py`. Convert its exceptions to the module's contract error.
2. In `_se3_q_left`, use the series for `θ < 0.1` and extend each series to `θ⁶`. Keep `_SMALL_RAD` for the other functions.
3. The shipped series terms are correct (checked by expansion). The next terms are `−θ⁶/362880` for `c1`, `−θ⁶/3628800` for `c2` and `−θ⁶/9979200` for `c3`. With them the series agrees with 50-digit values to 1.4e-15 relative at `θ = 0.0999` (`../evidence/AD-A/fix_checks.py.txt`).
4. Do **not** only move the π threshold; the acos branch is itself inaccurate there (1.9e-6 rad at 2e-5 from π).

## Tests to Add

In `tests/test_se3_contraction_step_jacobian_5186.py`:

- `test_log_near_pi_round_trip`: 100 seeded axes at `π − θ` of 2e-5, 9e-6, 1e-6 and 0 → `|exp(log R) − R| < 1e-12`.
- `test_q_left_matches_high_precision`: `θ` of 1.0001e-4, 3e-4, 1e-3 and 1e-2 against 50-digit `mpmath` values → abs 1e-14.

## Acceptance Criteria

- [ ] Both tests pass.
- [ ] The generic finite-difference agreement stays at the 1e-10 level.

## Size and Dependencies

S. None.

## Reproduction Scripts

- [`fix_checks.py.txt`](../evidence/AD-A/fix_checks.py.txt)
- [`se3_checks.py.txt`](../evidence/AD-A/se3_checks.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
