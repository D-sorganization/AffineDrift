# AD-I-07: Scope the Wrist Regime-Bound Ranges to the Rows They Summarize

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-I-07`                                                                                                                |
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
| Related                  | `AD-I-01`, `AD-I-06`                                                                                                     |
| Shares Files With        | `AD-I-01`, `AD-I-06`                                                                                                     |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | None.                                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/wrist-universal-joint.qmd` (lines 826-828, 826-830)

## Problem

The summary sentence under the MuJoCo table gives clubface ranges "for 0–22.5° pin alignment" that are narrower than the table's own rows for those alignments.

## Evidence

`articles/wrist-universal-joint.qmd:826-828`:

> `**Regime bounds, not human behavior.** Removing the third wrist DOF shifts the` > `clubface by `11.8–47.2 deg` peak (`0.01–6.24 deg` at the final horizon) for` > `$0$–$22.5^\circ$ pin alignment, and shifts the projected grip moment by`

Table rows at 0° and 22.5° alignment (`:805-814`): max face delta spans 11.836 to **51.723** deg (the 22.5°, I₃/I₁ = 0.010, d⊥ = 0 row); final face delta spans +0.010 to **−34.535** deg (the 0°, I₃/I₁ = 0.100 row), with −9.545 and +16.732 also outside the quoted range.

## Why It Is Wrong

The quoted ranges equal the table's values only for the four rows with I₃/I₁ ≤ 0.01 and d⊥ = 20 mm (13.807, 11.836, 47.237, 44.403 peak; 0.806, 0.010, 3.774, 6.242 final). The sentence attaches the "at I₃/I₁ ≤ 0.01" qualifier to the grip-moment clause only, so the clubface bound reads as covering all listed 0–22.5° rows and understates the final-horizon shift by a factor of about five.

## Impact

A reader quoting the "regime bound" takes 6.24° as the worst final-horizon face shift for aligned pins, when the same table shows 34.5°.

## Fix Specification

1. Replace `:826-830` with: "**Regime bounds, not human behavior.** For $0$–$22.5^\circ$ pin alignment at $I_3/I_1 \le 0.01$ and $d_\perp = 20\text{ mm}$, removing the third wrist DOF shifts the clubface by `11.8–47.2 deg` peak (`0.01–6.24 deg` at the final horizon) and the projected grip moment by `0.30–1.38 N·m`. Across all tabulated $0$–$22.5^\circ$ rows the peak shift reaches `51.7 deg` ($d_\perp = 0$) and the final-horizon shift reaches `34.5 deg` ($0^\circ$, $I_3/I_1 = 0.1$), where the grip-moment shift rises to `13.6–36.9 N·m`; at $45^\circ$ it is `13.4–20.9 N·m`."
2. Keep the following sentence ("Because both branches share zeroed …") unchanged.
3. Do not alter table values; they are transcribed and cannot be regenerated (AD-I-01).

## Tests to Add

- In `tests/test_wrist_article_companion_6084.py`, parse the table and assert that every range quoted in the summary paragraph equals the min/max of the rows matching the stated filter.

## Acceptance Criteria

- [ ] Each quoted range states the I₃/I₁ and d⊥ filter it covers.
- [ ] The full-table extremes (51.7° peak, 34.5° final) appear in the paragraph.

## Size and Dependencies

S. Same file as AD-I-01 and AD-I-06.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
