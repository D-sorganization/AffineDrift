# AD-G-04: Make the Public `zvcf()` Function Return Canonical `zvcf/2`

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-04`                                                                                                                    |
| Severity                 | Medium                                                                                                                       |
| Category                 | docs-vs-code                                                                                                                 |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | Bug report                                                                                                                   |
| Suggested Labels         | `bug`                                                                                                                        |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 2                                                                                                                            |
| Depends On               | None                                                                                                                         |
| Related                  | None                                                                                                                         |
| Shares Files With        | `AD-A-02`                                                                                                                    |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | overlaps F-AD-003 (an implementation now exists, but under the canonical name it computes a different quantity)              |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `scripts/figures/plot_ztcf_zvcf_nullspace_5122.py`
- `src/affine_control/ztcf_zvcf_nullspace.py` (lines 154-165)
- `tests/test_affine_control/test_ztcf_zvcf_nullspace_5122.py` (lines 76-86)

## Problem

`zvcf(q, u, inputs)` returns `M⁻¹P_Nᵀ(Bu − g − k)`: a zero-velocity evaluation with gravity and elastic load kept and preload dropped. That is not `zvcf/2` (`H B u`), not `zvbl/1`, and — because it omits preload — not `zvcp/1` either. The decomposition only closes through the difference `zvcf(u) − zvcf(0)`. `NOTATION.md` forbids calling any zero-velocity diagnostic "ZVCF".

## Evidence

`src/affine_control/ztcf_zvcf_nullspace.py:154-165`:

```python
def zvcf(q: np.ndarray, u: np.ndarray, inputs: DynamicsStateInputs) -> np.ndarray:
    """Zero-velocity control leverage zvcf(q, u)_v; excludes preload p.
    ...
    """
    _require_consistent("q", _vec("q", q, inputs.q.shape), inputs.q)
    u_arr = _vec("u", u, inputs.u.shape)
    if not np.array_equal(u_arr, inputs.u) and np.any(u_arr != 0.0):
        raise ValueError("state mismatch: u must equal inputs.u or the zero control")
    return inputs.solve_M(inputs.projector.T @ (inputs.B @ u_arr - inputs.g - inputs.k))
```

Reproduction (`../evidence/AD-G/zvcf_code_check.py.txt`; 1-DOF, `M = B = 1`, no constraint):

```text
zvcf(q,u)      = [-7.]    canonical zvcf/2 = H B u = [3.]
zvcf(q,0)      = [-10.]    zvbl(q) = [-10.]
ztcf(x)        = [-10.]
a_total = [-7.]  a_ztcf = [-10.]  a_ctrl (difference) = [3.]
with g=2,k=10,p=4,u=3:  zvcf(q,u) = [-9.] | zvcf/2 = [3.] | zvbl/1 = [-8.] | zvcp/1 = [-5.]
```

## Why It Is Wrong

`NOTATION.md:103-109` fixes five identifiers; `zvcf/2 = a(q,v,τ) − a(q,v,0) = H B τ`. `NOTATION.md:124-128`: "All autonomous drift sub-components belong strictly to ZTCF … and never to ZVCF: gravity …, elastic and shaft recoil $H(-k(q))$ …". The function's return value contains `H(−g − k)`. With preload present it matches no identifier at all (−9 vs 3, −8, −5 above). Refutation attempt: `verify_additive_decomposition` is correct, and `ztcf_zvcf_order_parity_5122.zvcf_ctrl` is canonical — the defect is the meaning of the public name `zvcf` and its docstring, not the decomposition check.

## Impact

Any caller that plots or stores `zvcf(q,u,inputs)` as "ZVCF" (the plot script titles its panel "ZTCF + Control-Only ZVCF = Total") reports gravity and shaft recoil as control. In the 1-DOF example the sign is wrong (−7 vs +3). The asymmetric preload handling also makes `zvbl − zvcf(0) = M⁻¹P_Nᵀp`, an identity the test suite currently pins as intended behaviour.

## Fix Specification

1. In `src/affine_control/ztcf_zvcf_nullspace.py`:
   - Change `zvcf` to return `inputs.solve_M(inputs.projector.T @ (inputs.B @ u_arr))` and its docstring to "Canonical control component `zvcf/2` = H B u at the achieved state (velocity-independent)". Keep the `q`/`u` consistency checks.
   - Add `zvcp(q, u, inputs)` returning `inputs.solve_M(inputs.projector.T @ (inputs.B @ u_arr - inputs.g - inputs.k + inputs.p))` with docstring "`zvcp/1` = a(q,0,u) = zvbl + zvcf" (preload included, consistent with `zvbl`).
   - In `verify_additive_decomposition`, set `a_ctrl = zvcf(inputs.q, inputs.u, inputs)` (no subtraction) and keep the residual check.
   - Fix the module docstring to `v_dot = ztcf + zvcf(u)`.
2. Update `scripts/figures/plot_ztcf_zvcf_nullspace_5122.py` to the new call.
3. Update `tests/test_affine_control/test_ztcf_zvcf_nullspace_5122.py`: replace the `a_zvbl - a_zvcf_0 == expected_preload_shift` assertion (line 81) by `zvcf(q, 0) == 0`, `zvcp(q, 0) == zvbl(q)` and `zvcp(q, u) − zvbl(q) == zvcf(q, u)` (atol 1e-12).
4. Do NOT loosen `atol`; do not keep the old behaviour behind the old name. If a deprecation path is wanted, expose the old quantity as `zero_velocity_control_preserved_without_preload` with a `DeprecationWarning`.

## Tests to Add

- `tests/test_affine_control/test_ztcf_zvcf_nullspace_5122.py::test_zvcf_is_canonical_control_operand` — 1-DOF inputs above (`g=2, k=10, p=4, u=3`): expect `zvcf = [3.0]`, `zvbl = [-8.0]`, `zvcp = [-5.0]`, `ztcf = [-8.0]` at `v = 0`, exact (closed form).
- `…::test_zvcf_independent_of_velocity_gravity_and_stiffness` — perturb `v`, `C_v`, `g`, `k`, `D_v`, `p`; `zvcf` unchanged to 1e-14.
- `…::test_zvcf_respects_constraint` — with a full-row-rank `J`, `J @ zvcf == 0` to 1e-12.

## Acceptance Criteria

- [ ] `zvcf(q,u,inputs)` equals `solve(M, P_Nᵀ B u)` for all fixtures.
- [ ] No function named `zvcf*` returns a quantity containing `g`, `k`, `p`, `C v` or `D v`.
- [ ] The three identities `ztcf + zvcf = total`, `zvcp = zvbl + zvcf`, `J zvcf = 0` are tested.

## Size and Dependencies

S. Independent of the article fixes; mention in the PR that the module is consumed only by its own test and plot script (`grep -rn ztcf_zvcf_nullspace` confirms).

## Reproduction Scripts

- [`zvcf_code_check.py.txt`](../evidence/AD-G/zvcf_code_check.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
