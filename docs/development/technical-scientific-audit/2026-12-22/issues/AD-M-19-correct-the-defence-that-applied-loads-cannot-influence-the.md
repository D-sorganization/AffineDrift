# AD-M-19: Correct the Defence That Applied Loads Cannot Influence the Ball During Impact

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-19`                                                             |
| Severity                 | Medium                                                                |
| Category                 | scientific-accuracy                                                   |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | correction                                                            |
| Suggested Labels         | `content-correction`, `needs-verification`                            |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 2                                                                     |
| Depends On               | None                                                                  |
| Related                  | `AD-L-05`, `AD-M-20`                                                  |
| Shares Files With        | None                                                                  |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | CQ-01 (still present, unchanged)                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `critiques/04_impact_evasion.md` (lines 24)

## Problem

The published defence argues that because no new neural correction is possible during contact, the applied input
has no influence. These are different statements. Loads already being applied act throughout contact.

## Evidence

`critiques/04_impact_evasion.md:24`: "**The Golfer's Job Ends at Impact:** Once contact is made, the golfer has no
further control authority ($u$ cannot influence the ball during $400 \mu s$). The outcome is deterministic based
on the state $x(t_{impact}^-)$." The 400 µs is uncited.

## Why It Is Wrong

A bounded load F applied for Δt contributes impulse F·Δt. For example 100 N over 0.4 ms is 0.04 N·s, about 1 % of a
3.3 N·s driver impulse (AD-M-05's solve). That is small, so neglecting it is a reasonable approximation, but it is
an approximation with a stated size, not an impossibility.

## Impact

The defence is the site's answer to a registered critique; an overstated answer weakens it.

## Fix Specification

1. Replace the item's text with: "**No New Feedback During Contact:** Contact lasts well under a millisecond, shorter than any neural feedback loop, so the golfer cannot sense and correct during it. Loads already applied still act. A bounded grip load $F$ adds impulse $F\,\Delta t$, which is small beside the contact impulse; the instantaneous-impact model neglects it. Within that approximation the outcome is a function of the pre-impact state $x(t_{impact}^-)$ and the contact law."
2. Do not state a specific contact duration without a citation; the site elsewhere calls it equipment- and speed-dependent.
3. Change the item title in any generated summary only by regenerating it.

## Tests to Add

- `tests/test_critique_defense_wording.py::test_impact_defense_does_not_deny_applied_load_influence` (`content_lint`): the file does not contain "cannot influence the ball".

## Acceptance Criteria

- [ ] The defence distinguishes feedback from applied impulse and names the approximation.

## Size and Dependencies

S. Can share one PR with AD-M-20 and AD-M-21.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
