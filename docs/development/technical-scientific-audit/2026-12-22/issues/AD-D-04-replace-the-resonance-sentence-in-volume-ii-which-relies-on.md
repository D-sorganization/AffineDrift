# AD-D-04: Replace the Resonance Sentence in Volume II, Which Relies on a Solution That Does Not Exist

| Field                    | Value                                                                           |
| ------------------------ | ------------------------------------------------------------------------------- |
| Audit ID                 | `AD-D-04`                                                                       |
| Severity                 | Low                                                                             |
| Category                 | scientific-accuracy                                                             |
| Auditor Confidence       | Confirmed-Reproduced                                                            |
| Independent Verification | Not independently re-verified                                                   |
| Domain                   | [AD-D](../domains/AD-D.md) — "The Geometry of Motion", Volumes I to V           |
| Suggested Issue Template | correction                                                                      |
| Suggested Labels         | `content-correction`, `needs-verification`                                      |
| Size                     | S                                                                               |
| Suggested Assignee       | Low-level agent                                                                 |
| Wave                     | 3                                                                               |
| Depends On               | None                                                                            |
| Related                  | None                                                                            |
| Shares Files With        | `AD-D-05`, `AD-H-07`                                                            |
| Owner Decision Needed    | No                                                                              |
| Prior Coverage           | SG-01, still not fixed. The `c = 0` part and the missing print section are new. |
| Baseline Commit          | `d3e1c0dd8822`                                                                  |

## Locations

- `articles/The_Geometry_of_Motion/Volume_II/chapters/ch05_underactuation_and_passive_dyn.tex` (lines 251-253)
- `articles/The_Geometry_of_Motion/quarto/volume2_content.qmd` (lines 2230-2232, 2232, 2247-2249)

## Problem

For `q̈_u + c q_u = sin t`, the text explains resonance at `c = 1` by "subtracting any bounded particular solution". No bounded particular solution exists at `c = 1`. The same sentence calls the homogeneous part at `c = 0` "undamped", but it is a linear drift.

## Evidence

`volume2_content.qmd:2232`:

> the homogeneous part is oscillatory when $c>0$, undamped when $c=0$, and hyperbolic when $c<0$. At resonance ($c=1$), no solution of the form $A\sin t$ exists; subtracting any bounded particular solution leaves the secularly growing mode $t\cos t$, so bounded perturbations do not guarantee bounded forced motion on that manifold.

W/check_vol2.py solves the equation symbolically. At `c = 1` the general solution is `C₂ sin t + (C₁ − t/2) cos t`. At `c = 0` the homogeneous solution is `C₁ + C₂t`.

The print twin has only the exercise about this equation (`ch05…tex:251-253`), not the section that explains it.

## Why It Is Wrong

If a bounded particular solution existed at `c = 1`, every solution would be bounded, because the homogeneous solutions are. The growing term is the particular solution itself, not something left after a bounded one is subtracted. At `c = 0` the motion grows linearly for almost all initial conditions, and that is what matters for the zero dynamics.

## Impact

The conclusion (bounded perturbations do not guarantee bounded forced motion) is right, but the argument given for it is contradictory. A student who tries the step in the exercise cannot find the bounded solution the text refers to.

## Fix Specification

1. Replace the paragraph at `volume2_content.qmd:2232` with:

   ```latex
   Consider the scalar zero dynamics $\ddot q_u+cq_u=\sin t$. For $c\neq1$, a bounded particular solution is $q_u^{\mathrm{part}}=\sin t/(c-1)$. The homogeneous part is bounded and oscillatory when $c>0$, a linear drift $C_1+C_2t$ when $c=0$, and hyperbolic when $c<0$. At resonance ($c=1$), no bounded particular solution exists. One particular solution is $q_u^{\mathrm{part}}=-\tfrac12t\cos t$, and every solution is $C_1\cos t+C_2\sin t-\tfrac12t\cos t$. All homogeneous perturbations are bounded there, yet the forced motion grows without bound. Bounded perturbations therefore do not guarantee bounded forced motion on that manifold.
   ```

2. Add the same section to the print twin as `\subsection{Zero-Dynamics With a Harmonic Forcing Term}`, directly before the exercises of `ch05_underactuation_and_passive_dyn.tex`, with the same text.
3. The exercise text can stay in both twins.
4. Run `python3 -m scripts.regenerate_claim_audit_evidence`, because `volume2_content.qmd` is bound. Add a change fragment that names SG-01.

## Tests to Add

- `tests/test_gom_vol2_resonance.py`: with sympy, `−t cos t / 2` satisfies the equation at `c = 1`, and `sin t/(c − 1)` satisfies it for symbolic `c ≠ 1`. Both twins contain `-\tfrac12t\cos t`. Neither contains "any bounded particular solution" or "undamped when".

## Acceptance Criteria

- [ ] The text states that no bounded particular solution exists at `c = 1` and gives one unbounded solution.
- [ ] The case `c = 0` is described as linear drift.
- [ ] The section exists in both twins, and SG-01 can be closed.

## Size and Dependencies

S. No dependency.

## Merged Report AD-M-43: Remove the Bounded Particular Solution From the Resonance Remark

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-43)

For q̈ + cq = sin t at c = 1, the text says that "subtracting any bounded particular solution leaves the secularly
growing mode". No bounded particular solution exists at resonance.

### Evidence (AD-M-43)

`volume2_content.qmd:2232`: "At resonance ($c=1$), no solution of the form $A\sin t$ exists; subtracting any bounded
particular solution leaves the secularly growing mode $t\cos t$, so bounded perturbations do not guarantee bounded
forced motion on that manifold."
Every solution is A cos t + B sin t − (t/2) cos t; `../evidence/AD-M/repro_1202_batch.py.txt` finds |q_p| = 48.7 at t = 200.

### Fix Specification (AD-M-43)

1. Replace from "subtracting" to the end of the sentence with: "every solution is $A\cos t+B\sin t-\tfrac12 t\cos t$, whose last term grows without bound, so bounded forcing does not guarantee bounded motion on that manifold."

### Tests to Add (AD-M-43)

- `tests/test_gom_resonance_remark.py::test_particular_solution_residual`: q = −(t/2) cos t gives q̈ + q − sin t = 0 to 1e-12 on a grid (analytic derivatives), and the page does not contain "bounded particular solution leaves".

### Acceptance Criteria (AD-M-43)

- [ ] The remark states the explicit solution.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
