# AD-I-08: Remove the Residual "ZTCF and ZVCF Overlap" Statement From the Main Article

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-I-08`                                                                                                                |
| Severity                 | Low                                                                                                                      |
| Category                 | docs-vs-code                                                                                                             |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning |
| Suggested Issue Template | Bug report                                                                                                               |
| Suggested Labels         | `bug`                                                                                                                    |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 3                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | None                                                                                                                     |
| Shares Files With        | `AD-I-02`, `AD-I-03`, `AD-I-05`, `AD-M-06`                                                                               |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | Residual of PD-02 (Partly fixed). The monograph chapters were corrected; this paragraph was not.                         |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `NOTATION.md` (lines 111-116, 111-125)
- `articles/proximal-distal-energy-transfer.qmd` (lines 1312-1317)
- `articles/proximal_distal_energy_transfer/chapters/_ch03c_ground_reaction_drift.qmd` (lines 134-136)

## Problem

The main article describes canonical ZVCF with the legacy "velocities reset" operand and says ZTCF and ZVCF overlap. Canonical ZVCF (`zvcf/2`) is the control-induced term at the achieved state and is exactly complementary to ZTCF.

## Evidence

`articles/proximal-distal-energy-transfer.qmd:1312-1317`:

> `A pointwise ground-reaction **ZVCF** evaluation reports the **control-induced**` > `reaction contribution under the same canonical operand as body acceleration` > `(applied torques on, joint velocities reset for evaluation; gravity counted in` > `drift per NOTATION). …` > `ZTCF- and ZVCF-labeled pieces share configuration-dependent structure; **ZTCF and ZVCF overlap** in that shared structure and must not be tallied as complementary causes without the affine decomposition at one state.`

`NOTATION.md:111-116`:

> `**Canonical ZVCF is `zvcf/2`.** At a fixed achieved state, the exact pointwise` > `affine identity holds to machine precision with zero double-counting:` > `$$ a_{\mathrm{ZTCF}} + a_{\mathrm{ZVCF}} = a_{\mathrm{full}}, $$`

`_ch03c_ground_reaction_drift.qmd:134-136`:

> `so $\lambda=\lambda_{\mathrm{ZTCF}}+\lambda_{\mathrm{ZVCF}}$ closes` > `identically at the achieved state, with all autonomous and passive terms` > `($\lambda_0$, $\lambda_v$, $\lambda_e$) belonging strictly to ZTCF.`

## Why It Is Wrong

"Applied torques on, joint velocities reset" describes `a(q, 0, τ)`, which the notation file names ZVCP, and which does overlap ZTCF through gravity and configuration terms. Canonical ZVCF is `λ(q, q̇, u) − λ(q, q̇, 0)`; it shares no term with ZTCF. The paragraph mixes the two and contradicts the chapter it summarizes.

## Impact

A reader of the site article is told not to add ZTCF and ZVCF, while the monograph and NOTATION.md say they add exactly. This is the terminology hazard the prior review flagged.

## Fix Specification

1. Replace `:1312-1317` with: "A pointwise ground-reaction **ZVCF** evaluation reports the **control-induced** reaction contribution at the same achieved state, $\lambda_{\mathrm{ZVCF}}=\lambda(q,\dot q,u)-\lambda(q,\dot q,0)$, so that $\lambda=\lambda_{\mathrm{ZTCF}}+\lambda_{\mathrm{ZVCF}}$ closes identically; gravity, velocity-dependent and passive terms belong to ZTCF per NOTATION. The **zero-velocity / zero-torque** support reaction in the benchmark below is the static baseline (ZVBL), and an evaluation with torques on and velocities reset is ZVCP; both overlap ZTCF in configuration-dependent terms and must not be tallied as complementary to it. The pointwise identity does not extend to integrated trajectories."
2. Search the article for other "ZVCF" uses that imply a velocity reset and align them (`grep -n "ZVCF" articles/proximal-distal-energy-transfer.qmd`).
3. Upstream follow-up (out of this slice, noted for the UpstreamDrift auditor): the snapshot key `"zvcf"` and the `zvcf = configuration.copy()` variable in `double_pendulum_attribution.py` keep the legacy meaning.
4. Do not rename ZVBL/ZVCP or change NOTATION.md.

## Tests to Add

- Extend `tests/test_issue_5613_notation.py` (which already guards notation) with a rule that no article sentence contains both "ZVCF" and "velocities reset" or "ZTCF and ZVCF overlap".

## Acceptance Criteria

- [ ] The paragraph states `λ = λ_ZTCF + λ_ZVCF` at the achieved state.
- [ ] "ZTCF and ZVCF overlap" no longer appears in `articles/`.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
