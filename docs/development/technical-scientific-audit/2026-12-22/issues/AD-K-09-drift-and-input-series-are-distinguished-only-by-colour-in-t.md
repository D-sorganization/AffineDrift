# AD-K-09: Drift and Input Series Are Distinguished Only by Colour in the Sandbox and DCR Charts

| Field                    | Value                                                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-09`                                                                                                                        |
| Severity                 | Low                                                                                                                              |
| Category                 | accessibility                                                                                                                    |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                             |
| Independent Verification | Not independently re-verified                                                                                                    |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates |
| Suggested Issue Template | Bug report                                                                                                                       |
| Suggested Labels         | `bug`                                                                                                                            |
| Size                     | S                                                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                                                  |
| Wave                     | 3                                                                                                                                |
| Depends On               | None                                                                                                                             |
| Related                  | None                                                                                                                             |
| Shares Files With        | `AD-G-05`, `AD-K-01`, `AD-K-03`, `AD-K-07`                                                                                       |
| Owner Decision Needed    | No                                                                                                                               |
| Prior Coverage           | None.                                                                                                                            |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                   |

## Locations

- `articles/drift-control-ratio.qmd` (lines 352-353)
- `articles/theory-part1.qmd` (lines 624-625)
- `css/dcr-visualizer.css` (lines 64-70)
- `css/drift-control-sandbox.css` (lines 94-100)
- `css/ztcf-explorer.css` (lines 86-89)

## Problem

The two polylines in each sandbox chart ("drift" and "input") and the two curves in the DCR chart
("additive" and "state-dependent") differ only in `stroke` colour, and their legends are coloured text with
identical glyphs (`→`/`■`). The ZTCF explorer already solves this with a dash pattern
(`css/ztcf-explorer.css:86-89`).

## Evidence

`css/drift-control-sandbox.css:94-100`:

```css
.dcsb-line-drift {
  stroke: var(--dcsb-drift);
}

.dcsb-line-input {
  stroke: var(--dcsb-input);
}
```

`css/ztcf-explorer.css:86-89` (the pattern used elsewhere): `.ztx-chart .ztx-line-branch { stroke: var(--ztx-branch); stroke-dasharray: 6 4; }`

A data-table alternative exists for both widgets, so this is a Low: the charts are not the only route to the
numbers, but the charts themselves fail 1.4.1 for monochrome display, print and colour-vision deficiency.
axe does not test SVG series encoding, so the per-route axe gate cannot see it.

## Why It Is Wrong

WCAG 2.1 SC 1.4.1 requires that colour is not the only visual means of distinguishing information; the
charts are the primary presentation of the drift/input split.

## Impact

Readers who print the page, use a monochrome display, or cannot separate the two hues cannot tell which
curve is drift and which is input.

## Fix Specification

1. `css/drift-control-sandbox.css`: add `stroke-dasharray: 6 4;` to `.dcsb-line-input`.
2. `css/dcr-visualizer.css`: add `stroke-dasharray: 6 4;` to `.dcrviz-line-state-dependent`.
3. Update the legends in `articles/theory-part1.qmd:624-625` and `articles/drift-control-ratio.qmd:352-353`
   so the glyph shows the pattern (for example `—` for solid and `- -` for dashed).
4. Edit only `css/`; run `make check` for the mirror and `python3 -m scripts.regenerate_claim_audit_evidence`
   for the two articles.

## Tests to Add

`tests/e2e/drift-control-sandbox.spec.js::"drift and input series differ by more than colour"`:
`getComputedStyle` of `.dcsb-line-input` has a non-`none` `stroke-dasharray` and `.dcsb-line-drift` has
`none`. Same for the DCR chart in its spec.

## Acceptance Criteria

- [ ] Both charts remain distinguishable in a greyscale screenshot.
- [ ] Legends name the line style.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
