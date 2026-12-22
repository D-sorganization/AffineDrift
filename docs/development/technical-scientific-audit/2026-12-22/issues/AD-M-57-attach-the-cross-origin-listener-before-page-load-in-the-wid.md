# AD-M-57: Attach the Cross-Origin Listener Before Page Load in the Widget Specs

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-57`                                                             |
| Severity                 | Low                                                                   |
| Category                 | validation-gap                                                        |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | None                                                                  |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-025 (still present; the second file has the same order)          |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `tests/e2e/drift-control-sandbox.spec.js` (lines 27)
- `tests/e2e/ztcf-explorer.spec.js` (lines 28)

## Problem

The tests that assert "no cross-origin requests" start listening after the page has loaded, so requests made during
load are never seen.

## Evidence

`ztcf-explorer.spec.js:28` `await page.goto(route, { waitUntil: "load" });`, `:41` `page.on("request", …)`, `:49`
`expect(crossOrigin).toEqual([]);`. The sandbox spec has `goto` at line 27 and the listener at line 44.

## Why It Is Wrong

A widget that fetched its data from another origin at start-up would pass.

## Impact

The self-hosting guarantee is only checked for later interactions.

## Fix Specification

1. Register the listener before `page.goto` and derive the origin from the configured `baseURL`.
2. Exempt only the page's MathJax prefix, `https://cdn.jsdelivr.net/npm/mathjax@`, in both specs, as the sandbox spec already does.
3. If other site-wide requests appear, restrict the assertion to requests whose URL or frame belongs to the widget's scripts. Do not add a general cross-origin allow-list.

## Tests to Add

- The two specs are the tests. Confirm that they can fail by temporarily adding a cross-origin `fetch` to the widget start-up; do not commit that change.

## Acceptance Criteria

- [ ] Both listeners are registered before navigation and the specs pass in the E2E lane.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
