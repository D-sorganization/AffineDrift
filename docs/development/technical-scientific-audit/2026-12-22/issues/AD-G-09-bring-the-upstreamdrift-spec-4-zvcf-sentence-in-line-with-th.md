# AD-G-09: Bring the UpstreamDrift SPEC §4 ZVCF Sentence in Line With the TH-04 Rule

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-09`                                                                                                                    |
| Severity                 | Low                                                                                                                          |
| Category                 | docs-vs-code                                                                                                                 |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | Bug report                                                                                                                   |
| Suggested Labels         | `bug`                                                                                                                        |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 3                                                                                                                            |
| Depends On               | `AD-G-01`                                                                                                                    |
| Related                  | None                                                                                                                         |
| Shares Files With        | None                                                                                                                         |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | overlaps TH-04 (AffineDrift side fixed; the cross-repository contract was not)                                               |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

`<checkouts>/UpstreamDrift/SPEC.md:73-74`; same sentence in `UpstreamDrift/src/shared/python/simulation_backends/README.md`, `docs/simulation_backends/README.md`, `docs/engines/engine_capabilities.md`, `docs/help/{opensim_golf,drake_golf,pinocchio_golf}.md`

## Problem

AffineDrift's `NOTATION.md` says it governs "conforming UpstreamDrift research outputs" and forbids defining ZVCF by zeroing velocity and gravity. UpstreamDrift's normative SPEC still defines it that way.

## Evidence

`<checkouts>/UpstreamDrift/SPEC.md:73-74`: "**ZVCF is the control component**: evaluate `M(q)^{-1} τ` with velocity and gravity terms zeroed."

`<checkouts>/AffineDrift/NOTATION.md:130-133`: "**Evaluation rule (TH-04):** Zeroing velocity and turning off gravity does **not** isolate `zvcf/2` when elastic recoil $k(q)$, preload $p$, or active constraints are present; evaluate canonical ZVCF via the direct operator $H B \tau$ or the same-branch difference $a(q,v,\tau) - a(q,v,0)$."

`grep -rl "velocity and gravity terms zeroed"` in UpstreamDrift returns the seven files listed above.

## Why It Is Wrong

Same derivation as AD-G-01: the two definitions agree only for an unconstrained rigid plant with `B = I` and no elastic, damping or preload load. UpstreamDrift ships flexible-shaft and closed-loop (two-hand) models, where they differ (`work/AD-G/zvcf_recipe.py`: 212 vs 3.2 rad/s² on a one-mode shaft).

## Impact

Two "normative" documents give different operational definitions of the same named quantity. Whether any UpstreamDrift engine path actually evaluates ZVCF by the recipe on an elastic model was outside this slice (see Open Questions).

## Fix Specification

1. In `UpstreamDrift/SPEC.md:73-74` replace the sentence with: "**ZVCF is the control component**: `a(q,v,τ) − a(q,v,0) = H(q) B(q) τ`, which reduces to `M(q)^{-1} τ` for an unconstrained rigid plant with `B = I`. A zero-velocity, zero-gravity evaluation reproduces it only when no elastic, damping, preload or constraint-stabilisation load remains."
2. Apply the same wording to the six documentation files.
3. Ship a change fragment (`python3 shared_scripts/changes_fragment.py new --issue N --summary "..."`); do not edit the SPEC change log or `Spec Version`.
4. Do NOT change the naming direction (ZTCF = drift, ZVCF = control); only the evaluation recipe changes.

## Tests to Add

- In UpstreamDrift, a text contract test (next to the existing SPEC §4 naming tests) asserting none of the seven files contains "velocity and gravity terms zeroed" and that `SPEC.md` contains `a(q,v,τ) − a(q,v,0)`.

## Acceptance Criteria

- [ ] `grep -rn "velocity and gravity terms zeroed" <checkouts>/UpstreamDrift --include=*.md` returns nothing.
- [ ] UpstreamDrift SPEC §4 and AffineDrift `NOTATION.md` give the same closed form for ZVCF.

## Size and Dependencies

S. Cross-repository; land after AD-G-01 so both sides cite the same wording. Should be cross-checked against the UpstreamDrift auditors' findings on `simulation_backends/ztcf_zvcf.py` / `zvcf_v2.py`.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
