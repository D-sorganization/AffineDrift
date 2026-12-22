# AD-I-10: Qualify the Null-Space Inference in the Same-Motion Draft

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-I-10`                                                                                                                |
| Severity                 | Low                                                                                                                      |
| Category                 | scientific-accuracy                                                                                                      |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning |
| Suggested Issue Template | correction                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                               |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 3                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | None                                                                                                                     |
| Shares Files With        | `AD-I-06`                                                                                                                |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | BIO-03 and BIO-04 (both fixed) concern the same file; this point is new. The file is an unlinked draft.                  |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/same-motion-different-muscles/same-motion-different-muscles.qmd` (lines 23)

## Problem

The draft says two pipelines tracked "the same" clip with "comparable" joint-angle correlation and that the optimizer "exploited ker R(q)" to produce the required joint moments with other muscles. Neither follows from the reported numbers.

## Evidence

`:23`:

> `two 2D motion-imitation pipelines tracked the same human walking clip with comparable joint-angle correlation (r = 0.89 vs. r = 0.76), yet one aligned better with surface EMG (r = 0.40) while the other left three major walking muscles completely silent.`

`:129`:

> `With $240$ muscle actuators spanning $10$ planar degrees of freedom, the optimizer exploited $\ker R(q)$ to generate the required joint moments using other actuators.`

## Why It Is Wrong

Correlations of 0.89 and 0.76 (and hip 0.76, knee 0.70 at `:129`) describe different realized motions, so the two pipelines did not solve the same inverse problem. Different muscle patterns can then arise from different net joint moments, not only from redundancy at fixed moments. A null-space claim requires showing that the two solutions produce the same `R(q) f` (net joint moments) or the same accelerations; the draft cites no such comparison. The article's thesis (kinematic parity does not imply muscle parity) is correct and does not need this step.

## Impact

The illustration overstates what the benchmark demonstrates and weakens an otherwise sound argument.

## Fix Specification

1. `:23`: replace "with comparable joint-angle correlation (r = 0.89 vs. r = 0.76)" with "with joint-angle correlations of r = 0.89 and r = 0.76".
2. `:129`: replace the last sentence with "With $240$ muscle actuators spanning $10$ planar degrees of freedom, such a solution is admissible: other actuators can supply joint moments. Because the tracked motion differs from the reference ($r<1$), the benchmark does not show whether the silent muscles reflect redundancy at equal net moments ($\ker R(q)$) or different net moments; that requires comparing $R(q)f$ between solutions."
3. If the preprint reports net joint moments, add the comparison; otherwise leave the qualification.

## Tests to Add

- None.

## Acceptance Criteria

- [ ] No sentence asserts null-space exploitation without a net-moment comparison.
- [ ] "Comparable" is removed or justified.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
