# AD-B-01: Replace the Fabricated Superposition-Error Curve in the Volume I Chapter 3 Notebook

| Field                    | Value                                                                                                       |
| ------------------------ | ----------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-01`                                                                                                   |
| Severity                 | High                                                                                                        |
| Category                 | scientific-accuracy                                                                                         |
| Auditor Confidence       | Confirmed-Reproduced                                                                                        |
| Independent Verification | Confirmed by independent verifier                                                                           |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks         |
| Suggested Issue Template | correction                                                                                                  |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                  |
| Size                     | S                                                                                                           |
| Suggested Assignee       | Low-level agent                                                                                             |
| Wave                     | 1                                                                                                           |
| Depends On               | None                                                                                                        |
| Related                  | `AD-B-05`                                                                                                   |
| Shares Files With        | `AD-B-04`, `AD-B-05`, `AD-D-03`, `AD-E-01`, `AD-M-07`                                                       |
| Owner Decision Needed    | No                                                                                                          |
| Prior Coverage           | Same class as F-AD-001 (2026-10-16). That review states it did not examine notebooks; this instance is new. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                              |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

The notebook cell plots `18.5*dt**3 + 110*dt**4` as the superposition error, integrates nothing, and sets `"finite_horizon_breakdown_certified": True` as a literal. I derived the order symbolically for the double pendulum: with constant torque, the second and third derivatives of `q` at t=0 are linear in torque and the fourth is quadratic. The position residual therefore starts at Δt⁴ (coefficient about 739) and the velocity residual at Δt³ (about 2957). My own high-order integration agrees: position slope 4.0–4.5, velocity slope 3.0–3.6. The true position residual is 4.68e-7 rad at 5 ms and 1.48e-2 rad at 60 ms; the notebook's formula gives 2.38e-6 and 5.42e-3, so it is about 5 times too large at one end and 2.7 times too small at the other. The site's superposition article and tests already state the correct orders. The committed notebook has no stored outputs, so readers see the curve only when they run it.

## Locations

- `books/tangent-space-methods.qmd` (lines 85-86)
- `notebooks/geometry_of_motion/vol1_ch3_superposition_in_control_affine_systems.ipynb` (lines 141-151)

## Problem

Section 3 of the notebook claims to "demonstrate" the finite-horizon breakdown of trajectory superposition. It runs no integration. The printed "Trajectory Superposition Error Norm (rad)" is an invented polynomial in `dt`, and the summary then declares the theorem numerically verified with the wrong order.

## Evidence

```python
for dt in dt_values:
    # Under nonlinear Coriolis coupling, trajectory error grows with dt^3
    # Approximating the Lie bracket [f, g] non-commutativity
    error_norm = float(18.5 * (dt**3) + 110.0 * (dt**4))
    errors.append(error_norm)
```

Summary cell: "All core theorems for Chapter 3 are numerically verified: … 2. Trajectory superposition breakdown error scales cubically ($O(\Delta t^3)$)", and `"finite_horizon_breakdown_certified": True`.

`../evidence/AD-B/nb_exec.py.txt` computes the real residual `‖q(u₁+u₂) − q(u₁) − q(u₂) + q(0)‖` for the notebook's own plant and torques with `planar_double_pendulum_trajectory`:

```
dt=  5.0 ms  true_pos=4.676e-07 rad  notebook_formula=2.381e-06  ratio formula/true_pos=5.1
dt= 10.0 ms  true_pos=7.621e-06 rad  notebook_formula=1.960e-05  ratio=2.6  pos-slope=4.03 vel-slope=3.04
dt= 20.0 ms  true_pos=1.288e-04 rad  notebook_formula=1.656e-04  ratio=1.3  pos-slope=4.08 vel-slope=3.11
dt= 60.0 ms  true_pos=1.477e-02 rad  notebook_formula=5.422e-03  ratio=0.4  pos-slope=4.46 vel-slope=3.57
```

The coefficients (18.5, 110) are near-copies of the line F-AD-001 removed from the figure generator (`traj_superposed + 18.0 * t**3 + 120.0 * t**4`). Refutation attempt: I looked for any integration elsewhere in the notebook that the polynomial might summarise; there is none, and the imported `double_pendulum_mass_matrix` is used only for the instantaneous check in Section 2.

## Why It Is Wrong

The position residual is O(Δt⁴) and the velocity residual O(Δt³): the second and third time derivatives of `q` are affine in the constant torque, and the first term quadratic in `u` appears in the fourth. The corrected article says exactly this (`articles/superposition.qmd:199-203`) and `tests/test_core_theory_simulations.py:47-64` asserts it. The notebook contradicts both, and its numbers are off by a factor of 5 at 5 ms and 0.4 at 60 ms.

## Impact

This is one of only three notebooks with an "Open Notebook in Colab" button. A reader who runs it sees fabricated numbers labelled as a verification of the book's central caveat, with an order that disagrees with the article it accompanies. `tests/test_stub_notebooks.py:73-79` executes the notebook in CI, so the fabricated certification is green on every run.

## Fix Specification

1. In cell index 7, delete the polynomial loop. Import `planar_double_pendulum_trajectory` from `src.affine_control.dynamics` and define `M = lambda q: double_pendulum_mass_matrix(q, m1=m1, m2=m2, l1=l1, l2=l2)` and a zero potential gradient (or the gravity gradient used in the Chapter 7 notebook; state which).
2. Choose and print an initial velocity (for example `qd0 = np.array([2.0, -1.5])`). For each `dt` in `np.array([0.005, 0.01, 0.02, 0.04])`, integrate four runs with torques `u1 + u2`, `u1`, `u2`, `0` (400 steps each) and form the position and velocity residual norms.
3. Compute log-log slopes between successive horizons; print the table with both residuals.
4. Replace the assertion with `assert 3.7 < pos_slope < 4.4` and `assert 2.7 < vel_slope < 3.4` for the two shortest intervals.
5. Edit the Section 3 markdown and Section 5 item 2 to read "position residual O(Δt⁴), velocity residual O(Δt³)"; remove the "grows with dt^3" comment.
6. Rename `finite_horizon_breakdown_certified` to `finite_horizon_breakdown_measured` and set it from the assertion result, not a literal `True`.
7. Update the pinned commit in the two links at `books/tangent-space-methods.qmd:85-86` once merged.

## Tests to Add

- In `tests/test_stub_notebooks.py`: a static test that no code cell in a priority notebook assigns an "error" quantity from an expression containing only numeric literals and the loop variable (AST check: right-hand side has no `Call` node).
- A test that executes the notebook and asserts the printed position slope lies in (3.7, 4.4).

## Acceptance Criteria

- [ ] The notebook contains no `18.5` or `110.0` literal.
- [ ] Executing the notebook prints residuals that match an independent four-run integration to 1e-9.
- [ ] The summary states O(Δt⁴) for position and O(Δt³) for velocity.
- [ ] The new static test fails on the current notebook and passes after the change.

## Size and Dependencies

S. No dependencies; AD-B-05 touches the same first cell.

## Reproduction Scripts

- [`nb_exec.py.txt`](../evidence/AD-B/nb_exec.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
