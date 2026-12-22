# AD-D-01: Correct the Chapter 7 Code Callout That Calls the Zero-Velocity Baseline ZVCF

| Field                    | Value                                                                                  |
| ------------------------ | -------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-D-01`                                                                              |
| Severity                 | Medium                                                                                 |
| Category                 | docs-vs-code                                                                           |
| Auditor Confidence       | Confirmed-Reproduced                                                                   |
| Independent Verification | Not independently re-verified                                                          |
| Domain                   | [AD-D](../domains/AD-D.md) — "The Geometry of Motion", Volumes I to V                  |
| Suggested Issue Template | Bug report                                                                             |
| Suggested Labels         | `bug`                                                                                  |
| Size                     | S                                                                                      |
| Suggested Assignee       | Low-level agent                                                                        |
| Wave                     | 2                                                                                      |
| Depends On               | None                                                                                   |
| Related                  | None                                                                                   |
| Shares Files With        | `AD-C-07`, `AD-D-02`, `AD-F-06`, `AD-H-01`, `AD-H-02`, `AD-H-07`, `AD-J-04`, `AD-L-02` |
| Owner Decision Needed    | No                                                                                     |
| Prior Coverage           | New. Same concept as GOM-02, but this callout was not in that finding.                 |
| Baseline Commit          | `d3e1c0dd8822`                                                                         |

## Locations

- `articles/The_Geometry_of_Motion/quarto/ch07_counterfactuals.qmd` (lines 172-188, 181-185, 726)
- `articles/_includes/upstream-implementation/gom-ch07-counterfactuals.qmd` (lines 6, 6-10)
- `articles/_includes/upstream-implementation/pog-ch06.qmd` (lines 8)
- `data/companion/upstream_implementation_links.json` (lines 424-434)
- `data/trust/claim_audit_inventory.json`
- `tests/test_gom_ch07_counterfactuals_bridge_5601.py` (lines 24-31)

## Problem

The callout at the end of Volume I, Chapter 7 (web) tells readers that UpstreamDrift's `zvcf_acceleration` and `CounterfactualAnalyzer.zvcf` implement "the zero-velocity counterfactual". It then describes ZVCF as the intervention that "removes velocity". Chapter 7 itself says that this quantity is **not** ZVCF. The chapter calls it ZVBL and reserves ZVCF for the control acceleration.

## Evidence

Callout, line 6: "`zvcf_acceleration` the zero-velocity counterfactual". Line 7: "`.zvcf` zeroes velocity". Line 10:

> pointwise ZTCF removes applied torque while preserving state, ZVCF removes velocity, and the control-preserved ZVCF keeps the input.

Chapter 7, `ch07_counterfactuals.qmd:181-185`: "Neither velocity reset is canonical **Zero-Velocity Counterfactual** (`zvcf/2`), which names the pointwise control acceleration", followed by

```latex
a_{\mathrm{ZVCF}}(q,v,u)=a(q,v,u)-a(q,v,0)=HBu=M^{-1}P_cBu
```

The code at the pinned commit `27b6eead` was fetched read-only (W/pinned/):

- `zvcf_acceleration(provider, q)` (`../evidence/AD-D/ztcf_zvcf.py.txt:338-366`) "sets both velocity and the declared applied generalized-control channel to zero" and returns `solve(M(q), -bias(q, 0))`. That is `zvbl/1`.
- `drift_and_control_split(...)` (`../evidence/AD-D/ztcf_zvcf.py.txt:444`) returns `solve(M(q), tau)` as its second element. That is `zvcf/2` for an unconstrained model with `B = I`.
- `CounterfactualAnalyzer.zvcf` (`../evidence/AD-D/counterfactuals.py.txt:199-256`) sets `ctrl[:] = 0` in both branches. Its "observed" acceleration is therefore also computed without control. It is not the actual acceleration.

The sibling callout for The Physics of Golf, `articles/_includes/upstream-implementation/pog-ch06.qmd:8`, already describes the same two functions correctly:

> **Not `zvcf/2`:** `zvcf_acceleration` and `CounterfactualAnalyzer.zvcf` evaluate $M^{-1}(-\mathrm{bias}(q,0))$ or a rest-state branch, which zeroes both velocity and the applied control.

The names have since changed meaning upstream. At the local UpstreamDrift HEAD `06eb3654`, `zvcf_acceleration(provider, q, tau)` returns the control component, and `.zvcf` takes `ctrl` and does the same.

## Why It Is Wrong

For a unit-inertia pendulum `q̈ = −9.81 sin q + τ` at `q = π/2`, `v = 0`, `τ = 2`, the pinned function returns −9.81 rad/s². Chapter 7's ZVCF is +2 rad/s². A reader who uses the function named in the callout as the ZVCF operand gets gravity, not control. Adding it to ZTCF gives −19.62, while the true acceleration is −7.81.

The phrase "control-preserved ZVCF" also revives a name that the chapter replaced by ZVCP (`zvcp/1`).

## Impact

The error is on the page that defines the terms. It is the link a reader follows from the definition to the code. It also breaks the additive check `a_ZTCF + a_ZVCF = a_full` that the chapter invites readers to run.

## Fix Specification

This callout exists only on the web page. There is no `.tex` twin to change.

1. In `gom-ch07-counterfactuals.qmd:6`, keep the link and replace the text after the dash with:
   "`ztcf_acceleration` evaluates the drift acceleration $a(q,v,0)$ (`ztcf/1`). `drift_and_control_split` returns the drift and the control term $M^{-1}\tau$; the control term is canonical ZVCF (`zvcf/2`) for an unconstrained model with $B=I$. `zvcf_acceleration` at this commit is **not** `zvcf/2`: it returns $-M^{-1}\,\mathrm{bias}(q,0)$, the zero-velocity baseline `zvbl/1` (legacy name `zvcf/1`). `zero_velocity_control_preserved_acceleration` returns `zvcp/1`."
2. In line 7, replace "`.zvcf` zeroes velocity, and each returns a `CounterfactualResult` with the observed, counterfactual and delta accelerations" with:
   "`.zvcf` at this commit compares the unforced acceleration at the measured velocity with the unforced acceleration at zero velocity (`zvbl/1`). Both branches set the control to zero, so its "observed" value is not the actual acceleration."
3. In line 10, replace the sentence that starts "The three interventions also differ" with:
   "The pointwise quantities also differ: ZTCF removes the applied torque and keeps the state; ZVCF (`zvcf/2`) is the control contribution $a(q,v,u)-a(q,v,0)$; ZVBL (`zvbl/1`) sets velocity and control to zero; ZVCP (`zvcp/1`) sets velocity to zero and keeps the control."
4. Add one sentence: "Later UpstreamDrift revisions changed `zvcf_acceleration` and `CounterfactualAnalyzer.zvcf` to return the control component, so check the commit before you compare numbers."
5. Run `python3 -m scripts.regenerate_claim_audit_evidence`, because the include is bound in `data/trust/claim_audit_inventory.json`.
6. Add a change fragment.

## Tests to Add

- In `tests/test_gom_ch07_counterfactuals_bridge_5601.py`, `test_bridge_does_not_call_the_baseline_zvcf`: the include contains `zvbl/1`, `zvcf/2`, `zvcp/1` and "not\*\* `zvcf/2`". It does not contain "ZVCF removes velocity", "control-preserved ZVCF" or "the zero-velocity counterfactual".
- A numeric guard in the same file for the pendulum above: ZTCF −9.81, ZVCF 2, ZVBL −9.81, ZVCP −7.81, and ZTCF + ZVCF = −7.81.

## Acceptance Criteria

- [ ] The callout never uses "ZVCF" for a quantity that removes velocity, except in the statement that the old function name is a legacy label.
- [ ] The callout, Chapter 7 and `NOTATION.md:100-137` give the same meaning for each of the four identifiers.
- [ ] The new tests pass, and the trust ledger is regenerated.

## Size and Dependencies

S (one include, one test file, one regenerated ledger). No dependency. Moving the pin to a newer commit is a separate decision (see Open Questions).

## Reproduction Scripts

- [`counterfactuals.py.txt`](../evidence/AD-D/counterfactuals.py.txt)
- [`ztcf_zvcf.py.txt`](../evidence/AD-D/ztcf_zvcf.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
