# AD-F-08: Replace the Slip-Speed Symbol With the Slope Acceleration in Putting-Roll-Models

| Field                    | Value                                                                                                             |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-F-08`                                                                                                         |
| Severity                 | Low                                                                                                               |
| Category                 | scientific-accuracy                                                                                               |
| Auditor Confidence       | Confirmed-By-Reading                                                                                              |
| Independent Verification | Not independently re-verified                                                                                     |
| Domain                   | [AD-F](../domains/AD-F.md) — "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles |
| Suggested Issue Template | correction                                                                                                        |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                        |
| Size                     | S                                                                                                                 |
| Suggested Assignee       | Low-level agent                                                                                                   |
| Wave                     | 3                                                                                                                 |
| Depends On               | None                                                                                                              |
| Related                  | None                                                                                                              |
| Shares Files With        | None                                                                                                              |
| Owner Decision Needed    | No                                                                                                                |
| Prior Coverage           | None.                                                                                                             |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                    |

## Locations

- `articles/putting-roll-models.qmd` (lines 245, 251, 360, 63)

## Problem

Two sentences compare the rolling-resistance deceleration $a$ with $s$, which the article defines as slip speed.

## Evidence

`putting-roll-models.qmd:63`: `s=v-R\omega,\qquad s_0=v_0-R\omega_0,` (slip speed, m/s).

`putting-roll-models.qmd:245`: "Define $a=a_0\cos\beta$ and $a_{\mathrm{sl}}=g\sin\beta/(1+\alpha)$".

`putting-roll-models.qmd:251`: "A downhill ball slows only when $a>s$."

`putting-roll-models.qmd:360`: "… to balance the rolling gravity term when $s\le a$."

## Why It Is Wrong

The inequality compares an acceleration with a speed. From the equation on line 248, $v_i^2=v_f^2+2(a\pm a_{\mathrm{sl}})D$, downhill deceleration is $a-a_{\mathrm{sl}}$, so the condition is $a>a_{\mathrm{sl}}$.

## Impact

Dimensionally inconsistent statement at the point where the article defines the downhill stopping threshold; a reader implementing the rest rule from line 360 would compare the wrong quantities.

## Fix Specification

- `:251` → "A downhill ball slows only when $a>a_{\mathrm{sl}}$."
- `:360` → "… to balance the rolling gravity term when $a_{\mathrm{sl}}\le a$."

## Tests to Add

- A content test asserting neither `$a>s$` nor `$s\le a$` occurs in `articles/putting-roll-models.qmd`.

## Acceptance Criteria

- [ ] Both sentences use $a_{\mathrm{sl}}$.
- [ ] No other use of $s$ in §5 refers to an acceleration.

## Size and Dependencies

S. No dependencies.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
