# AD-K-07: DCR Visualizer Treats Any URL Fragment as Widget State and Its Fallback Phase Differs From the Page Default

| Field                    | Value                                                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-07`                                                                                                                        |
| Severity                 | Low                                                                                                                              |
| Category                 | implementation-bug                                                                                                               |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                             |
| Independent Verification | Not independently re-verified                                                                                                    |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates |
| Suggested Issue Template | Bug report                                                                                                                       |
| Suggested Labels         | `bug`                                                                                                                            |
| Size                     | S                                                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                                                  |
| Wave                     | 3                                                                                                                                |
| Depends On               | None                                                                                                                             |
| Related                  | None                                                                                                                             |
| Shares Files With        | `AD-G-05`, `AD-K-09`                                                                                                             |
| Owner Decision Needed    | No                                                                                                                               |
| Prior Coverage           | Spec `docs/audits/widget-url-hash-state-spec-5255.md` (defines the envelope; this is a                                           |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                   |

## Locations

- `articles/drift-control-ratio.qmd` (lines 342)
- `js/dcr-visualizer-ui.js` (lines 61-69)
- `js/dcr-visualizer.js` (lines 72)

## Problem

`applyHashStateIfPresent` runs whenever `location.hash` is non-empty, decodes it, and writes
`decoded.state` into the four inputs without checking `decoded.valid`. For an ordinary section anchor the
decoder returns its defaults, whose `phase` is 0.5, while the markup default is `value="0"`. The same page
therefore opens with phase time 0 when loaded bare and 0.5 when reached through any in-page anchor or a
cross-reference link.

## Evidence

`js/dcr-visualizer-ui.js:61-69`:

```js
function applyHashStateIfPresent() {
  if (
    typeof window === "undefined" ||
    !window.location ||
    !window.location.hash
  )
    return;
  if (typeof DV.decodeWidgetStateHash !== "function") return;
  const decoded = DV.decodeWidgetStateHash(
    window.location.hash,
    DV.DCR_STATE_DEFAULTS,
  );
  byId("dcrviz-x0").value = String(decoded.state.x0);
  byId("dcrviz-ubar").value = String(decoded.state.ubar);
  byId("dcrviz-horizon").value = String(decoded.state.horizon);
  byId("dcrviz-phase").value = String(decoded.state.phase);
}
```

`articles/drift-control-ratio.qmd:342`: `<input id="dcrviz-phase" type="range" min="0" max="1" step="0.01" value="0">`

Reproduction (`../evidence/AD-K/sw_slow_and_dcr.js.txt`):

```text
[dcr] DCR_STATE_DEFAULTS = {"x0":1,"ubar":1,"horizon":1,"phase":0.5}
[dcr] hash "#sec-interactive" -> valid: false state written to inputs: {"x0":1,"ubar":1,"horizon":1,"phase":0.5}
[dcr] hash "#state=garbage" -> valid: false state written to inputs: {"x0":1,"ubar":1,"horizon":1,"phase":0.5}
```

## Why It Is Wrong

The hash-state specification says an invalid or absent envelope falls back to the widget's defaults; the
defaults a reader sees are the markup values. Two different "defaults" make the displayed DCR depend on how
the reader arrived.

## Impact

Readers following a link to a section of the DCR article see the marker at mid-horizon with different
readouts from the documented initial view; screenshots and prose describing the initial state disagree.

## Fix Specification

1. In `applyHashStateIfPresent`, return early unless `decoded.valid === true`.
2. Make the two defaults one: set `DCR_STATE_DEFAULTS.phase` to `0` (matching the markup), or change the
   markup to `0.5` — choose the markup value the article prose describes and update the other.
3. Add a Jest assertion that `DCR_STATE_DEFAULTS` equals the `value` attributes parsed from
   `articles/drift-control-ratio.qmd` so they cannot drift again.

## Tests to Add

`tests/dcr-visualizer-ui.test.js`:

- `"a section anchor does not change the inputs"`: set `location.hash = '#sec-anything'`, boot, expect the
  four inputs to keep their markup values.
- `"a valid #state= envelope is applied"`.
- `"hash defaults equal markup defaults"`.

## Acceptance Criteria

- [ ] Loading the page with `#any-anchor` yields the same initial readouts as loading it bare.
- [ ] Valid shared-state links still restore state.

## Size and Dependencies

S. Independent.

## Reproduction Scripts

- [`sw_slow_and_dcr.js.txt`](../evidence/AD-K/sw_slow_and_dcr.js.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
