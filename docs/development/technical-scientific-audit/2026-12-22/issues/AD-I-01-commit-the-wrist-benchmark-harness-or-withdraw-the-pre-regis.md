# AD-I-01: Commit the Wrist Benchmark Harness or Withdraw the "Pre-Registered … (Passed)" Claim

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-I-01`                                                                                                                |
| Severity                 | Medium                                                                                                                   |
| Category                 | validation-gap                                                                                                           |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                     |
| Independent Verification | Partially confirmed by independent verifier (see Verification Notes)                                                     |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning |
| Suggested Issue Template | Bug report                                                                                                               |
| Suggested Labels         | `bug`                                                                                                                    |
| Size                     | L                                                                                                                        |
| Suggested Assignee       | Senior agent or interactive session                                                                                      |
| Wave                     | 2                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | `AD-I-06`, `AD-I-07`                                                                                                     |
| Shares Files With        | `AD-B-03`, `AD-I-06`, `AD-I-07`                                                                                          |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | None. The article's `date-modified` is 2026-12-13, after the 2026-12-02 review.                                          |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

True: the scripts named as the harness, their data and any dated registration record are absent from this repository, its available history (50 commits) and three sibling checkouts, so "Pre-Registered … (Passed)" has no supporting record. Older history was not available to check. The MuJoCo rows cannot be reproduced from the repository. Not true: that the initial conditions are unrecoverable or the numbers uncheckable. The article's figure and the audit ledger's 55° margin imply φ=45°, ψ=35°, at rest. Integrating both pendulum models from there, I got a maximum separation of 1.421217 m (published 1.421217) and 3.935e-8 m for the zero-axial-inertia control (published 3.933e-8). I did not attempt the aligned, spinning, off-axis or MuJoCo rows. The fix should state the initial conditions and commit a harness; declaring the oblique-rest values superseded is unnecessary.

## Locations

- `articles/wrist-universal-joint.qmd` (lines 687, 687-690, 687-716, 704-712)
- `content/wrist-as-universal-joint/fig_dynamics_and_ledger.png`
- `evidence/projections/figure_exemptions.json` (lines 49-52, 50-51)
- `tests/test_wrist_article_companion_6084.py` (lines 45-93)

## Problem

The wrist article presents a numerical companion as a pre-registered falsification test that passed, with seven-significant-figure results and a MuJoCo 3.3.4 comparison table. No code, data, initial conditions, or registration record for any of it exists in AffineDrift, UpstreamDrift, or Tools. The repository's own figure-exemption ledger says so.

## Evidence

`articles/wrist-universal-joint.qmd:687-690`:

> `#### Pre-Registered Benchmark and Kill Condition (Passed)`
>
> `Before running the parameter sweeps, we pre-registered a falsification test` > `against a singularity-free control …`

`articles/wrist-universal-joint.qmd:704-712`:

> `**Result: PASS.** … the $I_3 = 0$ control converged to `3.150e-09 m` (`aligned_rest`), `3.933e-08 m` (`oblique_rest`) and `7.189e-09 m` (`oblique_spin`) max 3D tip separation … At $I_3/I_1 = 0.1$ (`oblique_rest`), max tip separation converged to `1.421176 m` (`L1`), `1.421217 m` (`L2`) and `1.421217 m` (`L3`)`

`evidence/projections/figure_exemptions.json:50-51`:

> `"reason": "Numerical-companion figures for articles/wrist-universal-joint.qmd (#6084): generated by the panel's external ujoint-pendulum sweep harness (run_sweep.py, make_triad_fig.py, run_ztcf_golf_comparison.py under OpenBot Shared), not from a pinned UpstreamDrift run; the harness is not mirrored in this repository, so no projection record can be verified. The exact numerics are transcribed in the article body.",` > `"provenance": "origin_unrecorded"`

Searches: `grep -rln "oblique_rest"` over AffineDrift returns only `articles/wrist-universal-joint.qmd`; `grep -rln "oblique_rest\|run_sweep.py\|make_triad_fig"` over `<checkouts>/UpstreamDrift` and `<checkouts>/Tools` returns nothing. The article never states the initial conditions of `aligned_rest`, `oblique_rest`, or `oblique_spin`. `tests/test_wrist_article_companion_6084.py` asserts only that figures exist and exceed 10 kB, that strings such as `"projected grip moment"` and `"model sensitivity"` appear, and (`:75`) that `"ujoint_pendulum_sweep/" not in text`. No test computes a number.

My independent re-implementation (`../evidence/AD-I/ujoint_pendulum.py.txt`) confirms the mechanism: at I₃ = 0 the U-joint pendulum and a free rigid body agree to about 1e-8 m, and at I₃/I₁ = 0.1 they separate by 0.37–1.03 m over 60 s for the initial conditions I guessed. It cannot reproduce `1.421217 m` because the case definitions are not published.

## Why It Is Wrong

A pre-registration claim requires a dated record that precedes the result; none is cited or present. A "kill condition" whose harness and inputs live outside the repository cannot fail in CI and cannot be re-run by a reader. The repository's own exemption record (`origin_unrecorded`, "no projection record can be verified") conflicts with the heading "(Passed)". The section callout at `:628-633` does label the evidence `manufactured-fixture` and disclaims anatomy, so the physical claims are bounded; the provenance claim is not.

## Impact

The article's central quantitative support (slender-rod agreement, the scaling table at `:718-741`, the audit ledger at `:750-775`, and the MuJoCo regime table at `:803-816`) is unverifiable. Any error in the external harness (initial conditions, inertia tensor, tolerance) would be invisible. Readers are told a falsification test was registered in advance when the repository records no such registration.

## Fix Specification

1. Add a module `src/tools/wrist_universal_joint/ujoint_pendulum_benchmark.py` implementing (a) the ideal two-axis universal-joint pendulum in `(φ, ψ)` with principal inertias `(I₁, I₁, I₃)` and optional off-axis COM, (b) the control: reduced S² spherical pendulum at I₃ = 0 and a unit-quaternion SO(3) rigid body about a fixed point otherwise, (c) `max_tip_separation(case, i3_ratio, rtol, atol, t_end)` using `scipy.integrate.solve_ivp(method="DOP853")`. Use logging, no `print()`; Black at 100 columns.
2. Define the three named cases explicitly in the module and in the article: initial `(φ, ψ, φ̇, ψ̇)` and the matching quaternion state and body angular velocity for `aligned_rest`, `oblique_rest`, `oblique_spin`, with `L = 1.0 m`, `m = 0.35 kg`, `g₀ = 9.81 m/s²`, `I₁ = mL²/3`.
3. Add `scripts/run_wrist_ujoint_benchmark.py` that writes `data/wrist_universal_joint/ujoint_benchmark_v1.json` (cases, tolerances, separations, thresholds `1.0e-06 m` and `1.0e-05 m`, library versions) and regenerates `fig_dynamics_and_ledger.png` and the scaling-table values.
4. If the regenerated values differ from the transcribed ones beyond the article's own convergence threshold, replace the article's numbers with the regenerated ones and say so in a dated revision note.
5. Retitle `articles/wrist-universal-joint.qmd:687` to `#### Benchmark and Kill Condition` and replace "Before running the parameter sweeps, we pre-registered a falsification test" with "The following kill condition was fixed in the benchmark script before the sweeps were run; it was not deposited on an external registry." Keep "(Passed)" only once step 3 is committed and tested.
6. For the MuJoCo section (`:777-834`): either commit the MJCF models and `run_ztcf_golf_comparison.py` equivalent under `src/tools/wrist_universal_joint/` with a pinned `mujoco` version and a JSON snapshot, or add a callout stating that these rows are transcribed from an external, unarchived run and are not reproducible from this repository.
7. Update `evidence/projections/figure_exemptions.json` to remove the `fig_*.png` exemption once a projection record exists; run `python3 -m scripts.regenerate_claim_audit_evidence` if a `data/trust/*.json` binding covers the article.
8. Do **not** fabricate a registration date or reconstruct initial conditions by fitting to the published `1.421217 m`. If the original harness cannot be recovered, state that the published values are superseded.

## Tests to Add

- `tests/unit/test_wrist_ujoint_benchmark.py`: (a) at I₃ = 0, max tip separation over 10 s is below `1e-6 m` for all three cases; (b) at I₃/I₁ = 0.1, `|sep(L3) − sep(L2)| < 1e-5 m`; (c) the L_Z ledger `ΔL_Z − ∫λ cos φ dt` is below `1e-8` in SI units; (d) forced-spin identity `ω_body,z = φ̇ sin ψ` holds along the trajectory. Mark the 60 s runs `slow`.
- Extend `tests/test_wrist_article_companion_6084.py` to parse the benchmark values from the article and compare them with `data/wrist_universal_joint/ujoint_benchmark_v1.json`.

## Acceptance Criteria

- [ ] The three named cases have published initial conditions in the article and the module.
- [ ] A committed script regenerates every number in `:704-712` and the scaling table from a clean checkout.
- [ ] A pytest fails if the I₃ = 0 separation exceeds the kill threshold.
- [ ] The words "pre-registered" appear only with a link to a dated, committed record, or are removed.
- [ ] The MuJoCo table is either reproducible from committed files or explicitly labeled as transcribed and unarchived.

## Size and Dependencies

L. Independent of the other findings. AD-I-06 and AD-I-07 touch the same article and should land in the same change.

## Reproduction Scripts

- [`ujoint_pendulum.py.txt`](../evidence/AD-I/ujoint_pendulum.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
