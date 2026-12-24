# AD-H-01: Correct the Body-to-Spatial Rule for One-Step Jacobians on SO(3)

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-H-01`                                                                                                                |
| Severity                 | Medium                                                                                                                   |
| Category                 | scientific-accuracy                                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-H](../domains/AD-H.md) — Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages |
| Suggested Issue Template | correction                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                               |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 2                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | `AD-H-06`                                                                                                                |
| Shares Files With        | `AD-C-07`, `AD-D-01`, `AD-H-02`, `AD-H-06`, `AD-H-07`, `AD-J-04`, `AD-L-02`                                              |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | none (the section was added after the 2026-12-02 review, which read a 119-line Part 1)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/tangent-hyperplanes-series/part-1-geometry.qmd` (lines 125)
- `data/trust/claim_audit_inventory.json`
- `src/tools/so3_tangent_transform.py` (lines 157-160)
- `tests/test_lie_group_tangent_transform.py` (lines 61-66)

## Problem

Part 1 says that a linearised one-step map in the body chart and the same physical flow linearised in
the spatial chart are related by the similarity `A_s = R_k A_b R_kᵀ`, and that a test confirms this
"on random trajectories". That relation is false as soon as the attitude changes during the step. The
correct relation uses the attitude at both ends of the step: `A_s = R_{k+1} A_b R_kᵀ`.

The cited test does not check the stated claim. It differentiates a map whose output does not depend
on the attitude at all, at single sampled states. Two lines later the page attaches the
continuous-time chart rule to a "quaternion-step Jacobian", which is the same mix-up.

## Evidence

`articles/tangent-hyperplanes-series/part-1-geometry.qmd:125`:

> At a fixed attitude $R_k$, the charts are related by $\omega_s=R_k\omega_b$. A numerically linearised one-step map in the body chart yields a Jacobian $A_b$; the spatial Jacobian $A_s$ for the same physical flow satisfies the **adjoint** similarity $A_s=R_k A_b R_k^\top$ to numerical tolerance on random trajectories (checked in `tests/test_lie_group_tangent_transform.py`).

`:133`:

> For a quaternion chart $q$ and a $ZYX$ Euler chart $\phi(q)$, the Euler linearisation matches this rule with $T=D\phi$ and $A_x$ the quaternion-step Jacobian.

`:135`:

> Their discrete $A(t)$ matrices are comparable only after applying the trivialisation and chart transforms above—not by comparing raw Jacobians entrywise.

What the cited test differentiates, `src/tools/so3_tangent_transform.py:157-160`:

```python
    def step(omega: Vec3) -> Vec3:
        """One body-frame integration step mapped back to body angular rate."""
        rotation_next = propagate_rotation_body(rotation, omega, dt)
        return so3_vee(rotation.T @ rotation_next) / dt
```

`rotation.T @ rotation_next` equals `exp(ω̂ dt)`, so `rotation` cancels. The test's own docstring
limits its scope (`tests/test_lie_group_tangent_transform.py:61-66`):

> Rate-map Jacobians satisfy A_s = (R A_b) R^{-1} (T = R, Tdot = 0). This is the adjoint property of the one-step rate map only; the trajectory variational `A` with `Tdot != 0` is checked against the group flow in `test_left_right_variational_a_from_group_flow_needs_tdot`.

That second test asserts the opposite of the article's sentence for the real flow (`:124-130`): the
plain similarity with `Tdot` dropped must miss by more than `0.3`.

Reproduction, `../evidence/AD-H/so3_adjoint_claim.py.txt` (body perturbation `R exp(δ̂)`, spatial perturbation `exp(δ̂) R`,
one step `R_{k+1} = R_k exp(ω̂_b h)`, 48 random `(R_k, ω_b)` per step size, central differences):

```python
def one_step_jacobians(Rk, wb, h, eps=1e-6):
    Rk1 = Rk @ so3.so3_expm(wb, h)
    Ab = np.zeros((3, 3)); As = np.zeros((3, 3))
    for i in range(3):
        e = np.eye(3)[i]
        outs_b, outs_s = [], []
        for s in (1.0, -1.0):
            pb = Rk @ so3.so3_expm(e, s * eps) @ so3.so3_expm(wb, h)   # body perturbation at k
            outs_b.append(so3.so3_log(Rk1.T @ pb))                      # body perturbation at k+1
            ps = so3.so3_expm(e, s * eps) @ Rk @ so3.so3_expm(wb, h)   # spatial perturbation at k
            outs_s.append(so3.so3_log(ps @ Rk1.T))                      # spatial perturbation at k+1
        Ab[:, i] = (outs_b[0] - outs_b[1]) / (2 * eps); As[:, i] = (outs_s[0] - outs_s[1]) / (2 * eps)
    return Rk1, Ab, As
```

Output:

```text
(1) |A_b(R1)-A_b(R2)| = 2.486942942869117e-09  |A_b - I| = 1.1055642344757405e-05
(2) h=0.004  max|A_s - R_k A_b R_k^T| = 2.162e-02   max|A_s - R_k+1 A_b R_k^T| = 1.275e-10
(2) h=0.050  max|A_s - R_k A_b R_k^T| = 2.778e-01   max|A_s - R_k+1 A_b R_k^T| = 1.246e-10
(2) h=0.500  max|A_s - R_k A_b R_k^T| = 1.801e+00   max|A_s - R_k+1 A_b R_k^T| = 1.303e-10
(2) analytic check h=0.5: |A_b - exp(-hat(w)h)| = 3.08523867271792e-11  |A_s - I| = 2.0947959676777403e-11
```

Line (1) is the map the cited test uses: its Jacobian is the same for two unrelated attitudes and
equals the identity to `1e-5`, so conjugating it by any rotation passes.

Reproduction for line 133, `../evidence/AD-H/so3_chart_step.py.txt` (quaternion vector-part chart and ZYX Euler chart, one
step of the same flow, `T_k = Dφ` at step `k`):

```text
h=0.004  |A_e - T_k+1 A_q T_k^-1| = 2.91e-10   |A_e - (Tdot + T A_q) T^-1| = 1.17e+00   |A_e - T_k A_q T_k^-1| = 4.70e-03
h=0.050  |A_e - T_k+1 A_q T_k^-1| = 2.55e-10   |A_e - (Tdot + T A_q) T^-1| = 1.12e+00   |A_e - T_k A_q T_k^-1| = 5.82e-02
h=0.500  |A_e - T_k+1 A_q T_k^-1| = 1.54e-10   |A_e - (Tdot + T A_q) T^-1| = 7.25e-01   |A_e - T_k A_q T_k^-1| = 4.86e-01
```

## Why It Is Wrong

A body perturbation `δθ_b` and a spatial perturbation `δθ_s` of the same attitude satisfy
`R exp(δθ̂_b) = exp((Rδθ_b)^) R`, so `δθ_s = R δθ_b` with the chart matrix `T = R` taken at the
attitude being perturbed. A one-step Jacobian maps a perturbation at `R_k` to a perturbation at
`R_{k+1}`. By the chain rule:

```text
δθ_{s,k+1} = R_{k+1} δθ_{b,k+1} = R_{k+1} A_b δθ_{b,k} = R_{k+1} A_b R_kᵀ δθ_{s,k}
A_s = R_{k+1} A_b R_kᵀ          (general Lie group: A_s = Ad_{g_{k+1}} A_b Ad_{g_k}⁻¹)
```

Counterexample: constant body rate. `A_b = exp(−ω̂h)` and `A_s = I`, so
`‖A_s − R_k A_b R_kᵀ‖_F = ‖I − exp(−ω̂h)‖_F = 2√2 |sin(‖ω‖h/2)|`, which is first order in `‖ω‖h`.

The repository already states the correct principle in three places:

- `articles/tangent-hyperplane-articles/Tangent_Hyperplanes_Unified_Thesis.qmd:173`: "The additional
  $\dot T$ term is essential away from an equilibrium … At an equilibrium of an autonomous system,
  $\dot T=0$ and the Jacobians are similar".
- `tests/test_lie_group_tangent_transform.py:80-130`, quoted above.
- `src/affine_control/se3_contraction_step_jacobian_5186.py:249-252`, where the body-chart state
  Jacobian of one retraction step is `Ad_{exp(−ψ)}`, not the identity.

For line 133, `A_y = (Ṫ + T A_x) T⁻¹` relates continuous-time variational matrices (units 1/time). A
step Jacobian is dimensionless, so adding `Ṫ` to `T A_step` is dimensionally inconsistent; the discrete
rule is `A_{y,k} = T_{k+1} A_{x,k} T_k⁻¹`. The test behind line 133 does use time derivatives of the
variational flow matrix, so the test is right and the prose mislabels it.

## Impact

A reader who follows the page to compare discrete attitude Jacobians from two engines (line 135 names
Pinocchio and MuJoCo) will see a mismatch of size `2√2 sin(‖ω‖Δt/2)` in the rotation block and
attribute it to the engines. At golf-swing segment rates of 10–30 rad/s and steps of 1–4 ms that is
roughly 1–17 % of the block, far above any parity tolerance. No code in `src/` implements the wrong
rule, so no computed result is affected; the defect is in the published explanation and in the claim
that a test supports it.

Refutation attempts: I searched the repository for other statements of the rule (only this line); read
the cited test and the function it calls; checked whether "one-step map" could mean the rate map, in
which case the similarity is true but trivial (Jacobian ≈ identity, attitude cancels) and "the same
physical flow … on random trajectories" still does not describe it.

## Fix Specification

1. In `articles/tangent-hyperplanes-series/part-1-geometry.qmd`, replace the paragraph at line 125 with:

   ```markdown
   At a fixed attitude $R_k$, the rate coordinates are related by $\omega_s=R_k\omega_b$ and attitude
   perturbations by $\delta\theta_s=R_k\,\delta\theta_b$. Linearising one step of the **same physical
   flow** in each chart gives Jacobians $A_{b,k}$ and $A_{s,k}$ that map a perturbation at $R_k$ to a
   perturbation at $R_{k+1}$, so the chart matrix enters at **both** ends of the step:

   $$
   A_{s,k}=R_{k+1}\,A_{b,k}\,R_k^\top .
   $$

   This reduces to the similarity $R_kA_{b,k}R_k^\top$ only when the attitude does not change over the
   step. For a constant body rate, $A_{b,k}=\exp(-\widehat{\omega_b}\,\Delta t)$ while $A_{s,k}=I$;
   ignoring the change of attitude leaves an error of order $\|\omega\|\Delta t$. The frozen-attitude
   similarity does hold for the map from the rate applied in a step to the rate recovered from that
   step, because $\exp(\widehat{R\omega})=R\exp(\widehat\omega)R^\top$.
   `tests/test_lie_group_tangent_transform.py` checks that equivariance at sampled attitudes, the
   two-endpoint rule for one-step attitude Jacobians, and the moving-chart rule below against the
   group flow.
   ```

2. In the sentence at line 133, replace `and $A_x$ the quaternion-step Jacobian.` with:

   ```markdown
   and $A_x$ the quaternion-chart variational matrix (the time derivative of the variational flow
   matrix, not a finite-step Jacobian). Finite-step Jacobians transform with the chart matrix at both
   endpoints, $A_{y,k}=T_{k+1}A_{x,k}T_k^{-1}$ with $T_k=D\phi(\bar x_k)$.
   ```

3. At line 135, change `after applying the trivialisation and chart transforms above` to
   `after applying the trivialisation and chart transforms above, evaluated at both step endpoints`.
4. Add the tests below. Do not change `omega_evolution_jacobian_body`/`_spatial` or the existing
   tests; they are correct for what their docstrings say.
5. `part-1-geometry.qmd` is bound by `data/trust/claim_audit_inventory.json`. Run
   `python3 -m scripts.regenerate_claim_audit_evidence` and commit the result. Run
   `python3 scripts/check_title_case.py` (no heading changes are expected). Ship a change fragment.
6. Do not weaken the statement to "approximately similar for small steps": the error is first order in
   the step and the exact rule is just as short.

## Tests to Add

In `tests/test_lie_group_tangent_transform.py`:

- `test_one_step_attitude_jacobians_use_both_endpoint_rotations`. For `h` in `(0.004, 0.05, 0.5)` and
  48 seeded random `(R_k, ω_b)`, build `A_b` and `A_s` by central differences (`eps = 1e-6`) exactly as
  in the reproduction above, using `so3_expm` and `so3_log`. Assert:
  - `A_s ≈ R_{k+1} @ A_b @ R_k.T`, `atol=1e-8` (chain rule; observed `1.3e-10`);
  - `A_b ≈ so3_expm(ω_b, h).T` and `A_s ≈ I`, `atol=1e-8` (closed form);
  - non-vacuity: `‖A_s − R_k A_b R_kᵀ‖_F ≈ 2√2·|sin(‖ω_b‖h/2)|`, `atol=1e-7` (closed form above).
- `test_quaternion_to_euler_step_jacobian_uses_both_endpoint_transforms`. With `ω = (0.8, −0.5, 0.6)`,
  `R_0 = euler_zyx_to_rotation(0.7, 0.4, −0.5)` and `h = 0.05`, assert
  `A_euler ≈ T_1 @ A_quat @ inv(T_0)`, `atol=1e-7` (observed `2.6e-10`), and that
  `chart_pushforward_matrix(A_quat, T_0, Tdot)` misses by more than `0.1` (observed `1.12`).

In `tests/test_issue_5612_tangent_corpus.py`:

- `test_part_1_so3_step_rule_uses_both_endpoints`: assert `"A_{s,k}=R_{k+1}"` is in the Part 1 text and
  `"A_s=R_k A_b R_k^\\top"` is not.

## Acceptance Criteria

- [ ] `part-1-geometry.qmd` no longer contains `A_s=R_k A_b R_k^\top` and contains `A_{s,k}=R_{k+1}\,A_{b,k}\,R_k^\top`.
- [ ] The phrase "quaternion-step Jacobian" is gone from the sentence that states `A_y=(\dot T+TA_x)T^{-1}`.
- [ ] The three new tests pass; the existing tests in `tests/test_lie_group_tangent_transform.py` are unchanged and pass.
- [ ] `python3 -m scripts.regenerate_claim_audit_evidence` leaves a clean tree after commit.

## Size and Dependencies

S (about 15 changed prose lines, about 70 test lines). Independent of the other findings; touches the
same file as AD-H-06, so land them in one PR or in sequence.

---

## Reproduction Scripts

- [`so3_adjoint_claim.py.txt`](../evidence/AD-H/so3_adjoint_claim.py.txt)
- [`so3_chart_step.py.txt`](../evidence/AD-H/so3_chart_step.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
