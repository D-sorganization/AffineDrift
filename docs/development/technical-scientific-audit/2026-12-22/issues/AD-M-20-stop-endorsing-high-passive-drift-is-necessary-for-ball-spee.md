# AD-M-20: Stop Endorsing "High Passive Drift Is Necessary for Ball Speed"

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-20`                                                             |
| Severity                 | Low                                                                   |
| Category                 | scientific-accuracy                                                   |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | correction                                                            |
| Suggested Labels         | `content-correction`, `needs-verification`                            |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | `AD-M-19`                                                             |
| Shares Files With        | None                                                                  |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | CQ-03 (still present, unchanged)                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `critiques/normative_ambiguity_drift.md` (lines 57)

## Problem

The adjudication text says a critique "correctly identifies that high passive drift is necessary for ball speed".
No result in the corpus shows necessity, and the corrected DCR article declines to make such a claim.

## Evidence

`critiques/normative_ambiguity_drift.md:57`: "The critique correctly identifies that high passive drift is
necessary for ball speed and that motor control exploits passive mechanics (e.g., Bernstein 1967)."
Counterexample: q̈ = u has zero drift and reaches any speed with enough input.

## Why It Is Wrong

Necessity needs a proof over all admissible models and inputs. The available evidence is that passive mechanics
can contribute.

## Impact

The page contradicts line 53 of the same file, which says normative interpretations were removed.

## Fix Specification

1. Replace the clause with: "The critique is right that passive mechanics can contribute to clubhead and ball speed and that motor control can exploit them (e.g., Bernstein 1967); it does not show that high drift is necessary for either."
2. Leave the bullet list that follows unchanged.

## Tests to Add

- Extend the AD-M-19 test file: `test_normative_ambiguity_does_not_claim_necessity` asserts "is necessary for ball speed" is absent.

## Acceptance Criteria

- [ ] No critique response claims drift is necessary for speed.

## Size and Dependencies

S. With AD-M-19.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
