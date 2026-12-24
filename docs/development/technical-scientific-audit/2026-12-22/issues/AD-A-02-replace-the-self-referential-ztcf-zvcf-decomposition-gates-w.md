# AD-A-02: Replace the Self-Referential ZTCF/ZVCF Decomposition Gates With an Independent Check

| Field                    | Value                                                                                                                       |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-A-02`                                                                                                                   |
| Severity                 | High                                                                                                                        |
| Category                 | validation-gap                                                                                                              |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                        |
| Independent Verification | Confirmed by independent verifier                                                                                           |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel                                                                       |
| Suggested Issue Template | Bug report                                                                                                                  |
| Suggested Labels         | `bug`                                                                                                                       |
| Size                     | S                                                                                                                           |
| Suggested Assignee       | Low-level agent                                                                                                             |
| Wave                     | 1                                                                                                                           |
| Depends On               | None                                                                                                                        |
| Related                  | `AD-G-04`                                                                                                                   |
| Shares Files With        | `AD-G-04`                                                                                                                   |
| Owner Decision Needed    | No                                                                                                                          |
| Prior Coverage           | overlaps F-AD-003 (partly fixed) and AD-G-04, which covers the meaning of the public `zvcf()`; the gates themselves are new |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                              |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

Re-run by the audit lead on a new random three-coordinate system with one constraint. With the drift sign flipped, `verify_additive_decomposition` returned `ok=True` with residual 4.2e-16 while the acceleration was wrong by 9.3 rad/s². With the drift scaled by ten it still returned `ok=True`, with an error of 41.8. The shipped drift itself is correct: it matches a direct solve of the block system to 2.2e-16. So the published figure is not known to be wrong; the check that vouches for it is empty. The commutative comparison in `verify_two_order_resultant_parity` was confirmed by reading. The spurious failures at large loads were not re-run.

## Locations

- `scripts/figures/plot_ztcf_zvcf_nullspace_5122.py` (lines 48)
- `src/affine_control/ztcf_zvcf_nullspace.py` (lines 151, 188-211, 201)
- `src/affine_control/ztcf_zvcf_order_parity_5122.py` (lines 160-162, 160-163, 244-254, 25)
- `tests/test_affine_control/test_ztcf_zvcf_nullspace_5122.py` (lines 69-88)

## Problem

Three functions are named and documented as verification of the additive decomposition. Two of their checks cannot fail for the reason they claim, and one fails for valid input.

- `verify_additive_decomposition` builds the "direct" total from the same `drift_rhs()` that `ztcf` uses. A wrong drift cancels.
- `verify_two_order_resultant_parity` compares `a + b` with `b + a`. IEEE addition is commutative, so the result is always exactly zero.
- `verify_nullspace_ztcf_invariance` compares quantities that are equal by linearity, against an absolute 1e-14 that the caller cannot change. Rounding at normal joint loads exceeds it.

## Evidence

`src/affine_control/ztcf_zvcf_nullspace.py:201`:

```python
    a_total = inputs.solve_M(inputs.drift_rhs() + inputs.projector.T @ (inputs.B @ inputs.u))
```

`src/affine_control/ztcf_zvcf_order_parity_5122.py:160-162`:

```python
    ztcf_first = ztcf_arr + zvcf_arr
    zvcf_first = zvcf_arr + ztcf_arr
    parity = _inf(ztcf_first - zvcf_first)
```

`../evidence/AD-A/parity_checks.py.txt`:

```text
(1) wrong drift (x -3): verify_additive_decomposition ok=True residual=1.11e-16; error vs KKT truth=2.90e+00
(2) max |(a+b) - (b+a)| over 3000 random pairs: 0.0
(3) |h|~50 N m, |u|~50 N m : 0/200 valid systems raise; e.g. ok   drift=4.4e-15
(3) |h|~500 N m, |u|~200 N m : 173/200 valid systems raise; e.g. RAISED ztcf drift 2.842e-14, closure 1.438e-14
```

## Why It Is Wrong

A verification must compare two routes that can disagree. The independent route here is the constrained equation of motion solved directly:

```text
[ M   Jᵀ ] [ a ]   [ B u − h ]
[ J   0  ] [ λ ] = [ −J̇ v   ]
```

Double-precision rounding scales with the size of the terms. A fixed 1e-14 is below one unit in the last place for any acceleration above about 100 rad/s².

## Impact

A sign or scale error in the drift, the quantity the flagship article is about, would pass a gate reported as proof. The figure script calls this gate before drawing. In the other direction, the invariance check would reject real swing data.

## Fix Specification

1. In `ztcf_zvcf_nullspace.py`, add `_kkt_total_acceleration(inputs)`. It assembles the block system above from the raw inputs (`M`, `J`, `B`, `u` and the bias terms) with `np.linalg.solve`. It must not call `drift_rhs`, `projector` or `solve_M`. Take the constraint right-hand side from the module's documented convention; if the module assumes `J̇ v = 0`, say so in the docstring.
2. In `verify_additive_decomposition`, compare `ztcf + a_ctrl` with that result. Use the tolerance `atol · max(1, ‖a_total‖_inf)`. Apply only when `eps == 0`; for `eps > 0`, report the residual and do not claim verification.
3. Also check drift alone: solve the same system with `u = 0` and compare with `ztcf`.
4. In `ztcf_zvcf_order_parity_5122.py`, delete the `parity` computation. Keep the closure check, and rename the function or its docstring so that it claims closure only. If `order_parity_inf` must stay in the report type, document that it is zero by construction and is not evidence.
5. Replace `ZTCF_INVARIANCE_ATOL` with a relative rule, `1e-12 · max(1, ‖total‖_inf, ‖zvcf_ctrl‖_inf)`. Change "Prove ZTCF invariance" to "Check".
6. Do **not** simply raise 1e-14 to a larger absolute number. Do not change the definition of `zvcf()` here; that is AD-G-04.

## Tests to Add

In `tests/test_affine_control/test_ztcf_zvcf_nullspace_5122.py`:

- `test_gate_rejects_a_scaled_drift`: use the existing two-link fixture and monkeypatch `DynamicsStateInputs.drift_rhs` to return −3 times its value → the gate raises. The shipped gate returns `ok=True`.
- `test_drift_matches_kkt_solution`: fixture inputs → `ztcf` equals the `u = 0` KKT solution (abs 1e-12). Measured now: 2.2e-16.

In `tests/test_affine_control/test_ztcf_zvcf_order_parity_5122.py`:

- `test_invariance_accepts_realistic_loads`: `M = [[2.8, 0.95], [0.95, 0.95]]`, `J = [[0.7, 0.3]]`, `B = I`, `h = [170, −90]`, `u = [61, −37]`, `delta_u_null = [0.7, 0.3]`, `delta_u_act = [3.3, −1.1]` → no exception. The shipped code raises `ztcf drift 5.684e-14` (`concrete_cases.py`).

## Acceptance Criteria

- [ ] The scaled-drift test fails on the old code and passes on the new code.
- [ ] The realistic-load test passes.
- [ ] No function claims to verify an identity that holds by construction.

## Size and Dependencies

S. Coordinate with AD-G-04, which edits the same file.

## Reproduction Scripts

- [`parity_checks.py.txt`](../evidence/AD-A/parity_checks.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
