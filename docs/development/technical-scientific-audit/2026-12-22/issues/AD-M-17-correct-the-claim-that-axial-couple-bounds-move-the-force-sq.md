# AD-M-17: Correct the Claim That Axial-Couple Bounds Move the Force-Square Minimiser

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-17`                                                             |
| Severity                 | Low                                                                   |
| Category                 | scientific-accuracy                                                   |
| Auditor Confidence       | Confirmed-Reproduced                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | correction                                                            |
| Suggested Labels         | `content-correction`, `needs-verification`                            |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | `AD-G-02`, `AD-G-07`, `AD-M-06`                                       |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | FP-01 (still present, unchanged)                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `articles/affine-nature-golf-swing.qmd` (lines 814)

## Problem

The two-hand section says that when the axial couples are bounded, "the squared-force minimizer then need not sit
at α = 0". Bounds on axial couples cannot move α; they can only make the problem infeasible.

## Evidence

`affine-nature-golf-swing.qmd:814`: "The bounded variant keeps the same axial components inside a declared bound.
An active bound is an extra constraint. The squared-force minimizer then need not sit at $\alpha=0$, and a bound
can make the unconstrained axial choice infeasible."
Line 812 states the policy: each hand's couple varies only along u, and the perpendicular part of m′ stays with
the force pair (u×m′)/d.

## Why It Is Wrong

The hand forces are F/2 ± (u×m′)/d ± αu. The pair ±αu acts along the line joining the hands, so it has no moment
and does not interact with the axial couples. The objective is ‖F‖²/2 + 2‖(u×m′)/d‖² + 2α² plus a cross term with
F that cancels between the hands. It separates in α and is minimised at α = 0 for every feasible couple choice.
A non-zero α needs a constraint on the hand forces themselves (friction, unilateral contact, force limits).

## Impact

Readers attribute a non-zero internal squeeze force to couple bounds, which is mechanically impossible in the
stated model.

## Fix Specification

1. Replace the last sentence of the paragraph with: "Bounds on the axial couples do not act on $\alpha$, because the pair $\pm\alpha u$ has no moment: either the bounded problem is feasible and its squared-force minimiser is still $\alpha=0$, or it is infeasible. A nonzero $\alpha$ requires a constraint on the hand forces, such as friction, unilateral contact, or a combined force–couple limit."
2. No other file repeats the text (`grep` over `articles/` finds this locus only). Leave the α = 0 statement at line 812 unchanged.

## Tests to Add

- `tests/test_two_hand_force_minimum.py::test_axial_bounds_do_not_shift_alpha`: random F, unit u, m′ ⟂ u; minimise ‖f_L‖² + ‖f_R‖² over α on a grid for three couple bounds; argmin is 0 in every feasible case.

## Acceptance Criteria

- [ ] The paragraph says α stays 0 or the problem is infeasible, and names what would change it.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
