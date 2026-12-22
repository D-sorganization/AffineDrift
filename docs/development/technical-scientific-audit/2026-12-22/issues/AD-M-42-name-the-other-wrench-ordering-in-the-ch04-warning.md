# AD-M-42: Name the Other Wrench Ordering in the Ch04 Warning

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-42`                                                             |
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
| Related                  | None                                                                  |
| Shares Files With        | `AD-E-04`                                                             |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | POG-P01 (still present in both editions)                              |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `articles/The_Physics_of_Golf/chapters/ch04_forces_and_torques.tex` (lines 301)
- `articles/The_Physics_of_Golf/quarto/ch04_forces_and_torques.qmd` (lines 437)

## Problem

The chapter's wrench is already moment-first. The warning says that other texts use "moment-first ordering", so
it names the same convention twice.

## Evidence

Both files: "Other texts use moment-first ordering; the matching twist must change too." The chapter defines its
wrench as (n_H, f), moment then force.

## Why It Is Wrong

The warning exists to flag the opposite ordering, (f, n) paired with the twist (v, ω).

## Impact

A reader who meets a force-first text is not warned, and may pair vectors so that power is wrong.

## Fix Specification

1. In both files replace the sentence with: "Other texts use force-first (linear-first) ordering, $w=(f,n)$ paired with the twist $V=(v,\omega)$; the wrench and twist must be reordered together so that $w^{\mathsf T}V$ is still power." Use `\top` where the LaTeX file does.
2. Do not change the chapter's own ordering.

## Tests to Add

- `tests/test_pog_ch04_wrench_ordering.py` (`content_lint`): neither edition contains "Other texts use moment-first ordering".

## Acceptance Criteria

- [ ] Both editions name force-first as the alternative.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
