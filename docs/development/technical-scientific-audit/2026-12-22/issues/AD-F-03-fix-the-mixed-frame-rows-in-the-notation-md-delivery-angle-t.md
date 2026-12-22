# AD-F-03: Fix the Mixed-Frame Rows in the NOTATION.md Delivery-Angle Table

| Field                    | Value                                                                                                             |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-F-03`                                                                                                         |
| Severity                 | Medium                                                                                                            |
| Category                 | scientific-accuracy                                                                                               |
| Auditor Confidence       | Confirmed-By-Reading                                                                                              |
| Independent Verification | Not independently re-verified                                                                                     |
| Domain                   | [AD-F](../domains/AD-F.md) — "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles |
| Suggested Issue Template | correction                                                                                                        |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                        |
| Size                     | S                                                                                                                 |
| Suggested Assignee       | Low-level agent                                                                                                   |
| Wave                     | 2                                                                                                                 |
| Depends On               | None                                                                                                              |
| Related                  | `AD-F-07`                                                                                                         |
| Shares Files With        | `AD-F-02`, `AD-F-07`                                                                                              |
| Owner Decision Needed    | No                                                                                                                |
| Prior Coverage           | None.                                                                                                             |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                    |

## Locations

- `NOTATION.md` (lines 445-447, 464-469, 482-490, 488, 488-489)
- `articles/The_Physics_of_Golf/quarto/ch28_impact_collision.qmd` (lines 218)
- `pages/notation.qmd`

## Problem

The table headed "Golf delivery angles (site default Z-up target frame)" uses `+Z` for golfer's right in one row and for up in the next. In the Z-up frame defined 40 lines earlier, golfer's right is −Y.

## Evidence

`NOTATION.md:445–447`:

```
**Site default target frame (Z-up):** Right-handed inertial frame with **+X** along the
target line downrange, **+Y** to the golfer's **left** when looking downrange, and **+Z**
up.
```

`NOTATION.md:482–490`:

```
**Golf delivery angles (site default Z-up target frame).** Declare the frame before
comparing chapters or vendor exports.
…
| Club path (horizontal)           | Toward **+Y** (golfer's left downrange)                     | Path, $\gamma$    |
| Launch azimuth / face horizontal | Toward **+Z** (golfer's right) when stated “right positive” | Varies by chapter |
| Attack / dynamic loft tilt       | **+Z** up (above horizontal in $x$–$y$ plane)               | Attack, $\alpha$  |
```

The variants table at `NOTATION.md:464–469` is correct and shows the source of the slip: "+Z = Right (downrange view)" belongs to the "Y-up impact / green" row, not to the site default.

Attempt to refute: read as a Y-up statement, row 2 would be right, but the table header fixes the frame as Z-up, row 1 uses Z-up (+Y left), and row 3 uses +Z as up. No reading makes rows 2 and 3 both true.

## Why It Is Wrong

A right-handed frame with +X downrange and +Z up has +Y to the left, so golfer's right is −Y. Row 3's parenthesis is also ambiguous: in Z-up the $x$–$y$ plane is the horizontal plane, so an elevation is measured above it, not in it.

## Impact

`ch28_impact_collision.qmd:214–220` tells readers to "apply the permutation in Coordinate Frame Conventions before comparing these angles with launch-monitor tables or UpstreamDrift exports". A reader who uses this table to sign a right-positive face or launch azimuth in the site frame gets the wrong axis. ch31 itself (Z-up, positive-left) is internally consistent and unaffected.

## Fix Specification

Replace `NOTATION.md:488–489` with:

```
| Launch azimuth / face horizontal | Toward **+Y** (golfer's left) by default; a source that states “right positive” measures toward **−Y** (golfer's right) | Varies by chapter |
| Attack / dynamic loft tilt       | Toward **+Z** (elevation above the horizontal $x$–$y$ plane)                                                          | Attack, $\alpha$  |
```

Add one sentence after the table: "In the Y-up impact/green frame the same quantities read: lateral right = **+Z**, up = **+Y**; the map from Y-up to site default is $(x,y,z)_{\text{Z-up}}=(x,\,-z,\,y)_{\text{Y-up}}$." (Check: Y-up $z$ = right → Z-up $y=-z$ = left-positive; Y-up $y$ = up → Z-up $z$.)

If `NOTATION.md` is bound by a `data/trust/*.json` evidence path, run `python3 -m scripts.regenerate_claim_audit_evidence` and commit the result (AGENTS.md trust-ledger rule).

## Tests to Add

- A small test that parses the delivery-angle table and asserts that no row in the Z-up table pairs "right" with `+Z`, and that the stated permutation maps the Y-up triad (target, up, right) to (target, left, up) with determinant +1.

## Acceptance Criteria

- [ ] The Z-up delivery-angle table never assigns golfer's right to +Z.
- [ ] The explicit Y-up → Z-up permutation is stated once and is a proper rotation.
- [ ] `pages/notation.html#coordinate-frame-conventions` renders the corrected rows.

## Size and Dependencies

S. No dependencies. AD-F-07 references the same permutation.

---

## Merged Report AD-M-10: Point the Right-Positive Azimuth of the Z-Up Delivery Table at −Y

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-10)

The normative delivery-angle table is headed for the site-default Z-up target frame (+X downrange, +Y left, +Z
up) but says launch azimuth / face horizontal is positive "Toward **+Z** (golfer's right)". In that frame +Z is
vertical and the golfer's right is −Y.

### Evidence (AD-M-10)

`NOTATION.md:488`: "| Launch azimuth / face horizontal | Toward **+Z** (golfer's right) when stated “right positive” | Varies by chapter |".
`../evidence/AD-M/repro_1202_batch.py.txt`: with v = (50, 0, 0) m/s, adding (0, 0, 1) gives azimuth 0.0000°, elevation
1.1458°; adding (0, −1, 0) gives azimuth 1.1458°, elevation 0.0000°.

### Fix Specification (AD-M-10)

1. Change the cell to "Toward **−Y** (golfer's right) when stated “right positive”; azimuth $=\operatorname{atan2}(-v_Y, v_X)$".
2. Add one sentence under the table: "In Y-up chapters (x forward, y up, z right) the same angle is $\operatorname{atan2}(v_z, v_x)$; the map is $(X,Y,Z)_{\text{Z-up}}=(x,-z,y)_{\text{Y-up}}$."
3. `NOTATION.md` is bound by trust ledgers: run `python3 -m scripts.regenerate_claim_audit_evidence` and commit the result.

### Tests to Add (AD-M-10)

- `tests/test_notation_delivery_angles.py::test_right_positive_azimuth_axis_in_z_up_table`: the table row contains `−Y` (or `-Y`) and not `+Z`.
- `::test_frame_map_is_consistent`: apply the stated Y-up → Z-up map to v = (50, 0, 1) (Y-up, 1 m/s to the right) and assert `atan2(-v_Y, v_X) == atan2(1, 50)`.

### Acceptance Criteria (AD-M-10)

- [ ] The Z-up table names −Y for right-positive azimuth and gives the formula.
- [ ] The Y-up mapping sentence is present and the unit test passes.
- [ ] Trust-ledger digests regenerated.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
