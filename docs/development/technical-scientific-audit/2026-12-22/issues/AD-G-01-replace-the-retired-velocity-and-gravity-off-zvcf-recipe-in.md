# AD-G-01: Replace the Retired "Velocity and Gravity Off" ZVCF Recipe in the Drifter Manifesto

| Field                    | Value                                                                                                                                         |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-01`                                                                                                                                     |
| Severity                 | Medium                                                                                                                                        |
| Category                 | scientific-accuracy                                                                                                                           |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                          |
| Independent Verification | Not independently re-verified                                                                                                                 |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space                  |
| Suggested Issue Template | correction                                                                                                                                    |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                    |
| Size                     | S                                                                                                                                             |
| Suggested Assignee       | Low-level agent                                                                                                                               |
| Wave                     | 2                                                                                                                                             |
| Depends On               | None                                                                                                                                          |
| Related                  | `AD-G-02`, `AD-G-09`                                                                                                                          |
| Shares Files With        | `AD-G-05`, `AD-G-07`, `AD-M-06`                                                                                                               |
| Owner Decision Needed    | No                                                                                                                                            |
| Prior Coverage           | overlaps TH-04 (fixed in `NOTATION.md`, `theory-part2.qmd`, shared include; the manifesto was not in TH-04's source list and was not updated) |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                |

## Locations

- `articles/drifter-manifesto.qmd` (lines 582, 725-729, 725-741, 737)
- `articles/theory-part2.qmd` (lines 219-236, 225)
- `src/tools/modal_pendulum_foreshortening.py`
- `src/tools/zvcf_notation_guard.py`

## Problem

The single-file edition of the manifesto (`articles/drifter-manifesto.qmd`, titled "The Drifter Manifesto — Single-File Edition") still defines ZVCF operationally as "torques on, velocity and gravity off" and equates it with `M(q)⁻¹τ`. That recipe is exactly what TH-04 retired: it is only correct for an unconstrained rigid plant with `B = I` and no elastic, damping or preload load. The same monograph retains a flexible shaft with stiffness `kη` and a scalar hub input, for which the recipe gives a wildly different vector and `M⁻¹τ` is not even dimensionally defined.

## Evidence

`articles/drifter-manifesto.qmd:725-729`:

```text
At a specified configuration, the **Zero Velocity Counterfactual (ZVCF)** isolates the control component (torques on, velocity and gravity off, matching the original MATLAB `SCRIPT_ZVCF_GENERATOR.m`):

$$a_{\mathrm{ZVCF}}(q, \tau) = M(q)^{-1}\tau.$$

Evaluating with velocity and gravity turned off separates the instantaneous effect of applied joint torques from autonomous drift ($a_{\mathrm{ZTCF}}$).
```

`articles/drifter-manifesto.qmd:737` (item 1): `… because inverse inertia linearly distributes generalized forces: $M(q)^{-1}(\tau_{\mathrm{drift}} + \tau) = M(q)^{-1}\tau_{\mathrm{drift}} + M(q)^{-1}\tau$.` Item 4 (`:740`) calls the `u = 0, q̇ = 0` slice "the static or zero-velocity zero-torque acceleration" and never names `zvbl/1`.

The corrected canonical text, `articles/theory-part2.qmd:225`: "Setting velocity and gravity to zero alone does not isolate control when elastic/shaft recoil $k(q)$, viscous damping $D v$, preload $p$, Baumgarte stabilization … are present—the zero-velocity, no-gravity run in the original MATLAB `SCRIPT_ZVCF_GENERATOR.m` recovers $M(q)^{-1}\tau$ only for an unconstrained rigid model with $B = I$ and no elastic or preload loads."

Reproduction (`../evidence/AD-G/zvcf_recipe.py.txt`, using the manifesto's own flexible pendulum via `src/tools/modal_pendulum_foreshortening.py`, θ = 0.4 rad, η = 0.03 m, u = 1.3 N·m):

```python
canonical = p.acceleration(state, u) - p.acceleration(state, 0.0)
recipe = np.linalg.solve(M, B*u - np.array([0.0, p.STIFFNESS*eta]))   # velocity = 0, gravity = 0, torque on
```

```text
1-DOF: recipe (v=0, g=0, torque on) = -7.0 | canonical zvcf/2 = u/m = 3.0
flex pendulum: canonical a(q,v,u)-a(q,v,0) = [ 3.215442 -3.621686] | M^-1 B u = [ 3.215442 -3.621686]
flex pendulum: recipe (v=0, g=0, torque on)  = [ 212.158867 -576.367651] | k*eta = 75.0 N
```

## Why It Is Wrong

For `M a + C v + g + k(q) + D v − p = Bτ + Jᵀλ`, `a(q,0,τ)|_{g=0} = H(Bτ − k(q) + p) − M⁻¹JᵀW⁺β`, which equals the control component `H B τ` only if `k`, `p` and `β` vanish. `NOTATION.md:130-137` states this as the normative "Evaluation rule (TH-04)". The upstream MATLAB script itself lists shaft flex as a passive contributor ("gravity is included as one of the passive contributors (along with shaft flex and momentum)", `SCRIPT_ZVCF_GENERATOR.m:13-15`), so a deflected shaft at the imported pose stays inside the "ZVCF" run. Refutation attempt: for the rigid, unconstrained three-link GolfModel with `B = I` the recipe and `M⁻¹τ` do coincide — the statement is right in that special case only, and the manifesto does not restrict itself to it.

## Impact

A reader (or an implementing agent) following the manifesto on any model with a flexible shaft, joint stiffness/preload, or `B ≠ I` attributes elastic recoil to "control". In the monograph's own flexible pendulum the error is a factor of ≈ 66 in θ̈ and ≈ 160 in η̈ at 3 cm tip deflection. It also leaves two published editions of the same theory with different ZVCF definitions.

## Fix Specification

1. In `articles/drifter-manifesto.qmd`, replace lines 723–741 (the "### Zero Velocity Counterfactual (ZVCF)" subsection through the end of the callout) with the corrected block from `articles/theory-part2.qmd:219-236`, changing only the heading level (`###`) and keeping `\dot q` vs `v` consistent with the surrounding manifesto notation. Preferably do not copy: move that block into a new shared fragment `_includes/mechanics-zvcf-canonical.qmd` and include it from both files (AGENTS.md forbids copying prose between chapters).
2. Replace line 582's second sentence with: `The **Zero Velocity Counterfactual (ZVCF, `zvcf/2`)** is the control component $a(q,v,\tau)-a(q,v,0)=H B\tau$ (reducing to $M(q)^{-1}\tau$ for an unconstrained rigid plant with $B=I$).`
3. In the historical-naming item, name the static slice `zvbl/1` exactly as `theory-part2.qmd:236` does.
4. Extend `src/tools/zvcf_notation_guard.py::LEGACY_ZVCF_PATTERNS` with `r"torques on, velocity and gravity off"` and `r"with velocity and gravity turned off separates"` (label: "ZVCF defined by the zero-velocity/zero-gravity recipe (TH-04)").
5. Run `python3 -m scripts.regenerate_claim_audit_evidence` if the manifesto is bound by a `data/trust/*.json` evidence path, and `python3 scripts/check_title_case.py`.
6. Do NOT delete the reference to `SCRIPT_ZVCF_GENERATOR.m`; keep it with the special-case qualifier.

## Tests to Add

- `tests/test_zvcf_notation_wave12.py::test_manifesto_does_not_define_zvcf_by_velocity_gravity_recipe` — assert `scan_legacy_zvcf_definitions(ROOT)` returns no finding for `articles/drifter-manifesto.qmd`; assert the file contains `H B \tau` (or the new include path).
- `tests/test_zvcf_recipe_counterexample.py::test_zero_velocity_zero_gravity_run_is_not_zvcf2_with_stiffness` — using `modal_pendulum_foreshortening`, state (0.4, 0.03, 3.0, −0.7), u = 1.3: `acceleration(s,u) − acceleration(s,0)` equals `solve(mass(η), [u,0])` to 1e-12 and differs from the recipe vector by more than 100 rad/s² in the first component (closed form).

## Acceptance Criteria

- [ ] `grep -n "velocity and gravity off" articles/drifter-manifesto.qmd` returns nothing.
- [ ] The manifesto's ZVCF definition is `a(q,v,τ) − a(q,v,0) = H B τ` with the special-case reduction stated.
- [ ] The notation guard fails if either retired sentence is reintroduced.
- [ ] `quarto render articles/drifter-manifesto.qmd` succeeds.

## Size and Dependencies

S. Do together with AD-G-02 (same shared fragment) and before AD-G-09 (so the UpstreamDrift wording can cite the AffineDrift text).

## Reproduction Scripts

- [`zvcf_recipe.py.txt`](../evidence/AD-G/zvcf_recipe.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
