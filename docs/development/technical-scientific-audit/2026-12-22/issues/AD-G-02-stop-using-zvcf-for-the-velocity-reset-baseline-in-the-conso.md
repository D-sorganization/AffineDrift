# AD-G-02: Stop Using "ZVCF" for the Velocity-Reset Baseline in the Consolidated Edition

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-02`                                                                                                                    |
| Severity                 | Medium                                                                                                                       |
| Category                 | scientific-accuracy                                                                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | correction                                                                                                                   |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                   |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 2                                                                                                                            |
| Depends On               | None                                                                                                                         |
| Related                  | `AD-G-01`, `AD-G-03`                                                                                                         |
| Shares Files With        | `AD-G-07`, `AD-M-06`, `AD-M-17`                                                                                              |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | overlaps TH-04 / SM-01 (fixed elsewhere); this file's `#sec-zvcf` heading was not corrected                                  |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `articles/_generated/trust/ad-zvcf-baseline.qmd`
- `articles/affine-nature-golf-swing.qmd` (lines 558, 703-705)

## Problem

The consolidated edition uses the name ZVCF for two different quantities and says so itself. Its early definition says ZVCF is the control operand and "not a velocity-reset bias diagnostic", but the section headed "Zero Velocity Counterfactual (ZVCF)" then describes exactly the velocity-reset baseline (`zvbl/1`), and the two-hand section admits "`@sec-zvcf` uses the same name for a velocity reset … The two uses are not interchangeable." The governed claim `ad-zvcf-001` lists precisely this as a falsifier.

## Evidence

`articles/affine-nature-golf-swing.qmd:558`: "The **Zero Velocity Counterfactual (ZVCF)** names the pointwise **control** acceleration $M^{-1}\tau$ evaluated at $\dot q=0$ under the ZVCF protocol in NOTATION.md. … the second is an instantaneous control operand, not a velocity-reset bias diagnostic."

`articles/affine-nature-golf-swing.qmd:703-705`:

```text
## Zero Velocity Counterfactual (ZVCF) {#sec-zvcf}

At a specified configuration, reset the declared velocity coordinates while retaining the other declared states. This evaluates configuration-dependent loads; it neither holds the club in equilibrium nor measures perceived heaviness.
```

`:808`: "In this section ZVCF is that declared-input wrench. @sec-zvcf uses the same name for a velocity reset, which evaluates configuration loads after the declared velocities are set to zero. The two uses are not interchangeable."

`:721`: "ZVCF is the golfer's active effort."

`articles/_generated/trust/ad-zvcf-baseline.qmd` (falsifier): "Site prose or generated trust panels describe ZVCF as a zero-input configuration bias (`zvbl/1`) or as a static holding torque rather than the `zvcf/2` control operand."

## Why It Is Wrong

`NOTATION.md:103-109` defines `zvcf/2 = a(q,v,τ) − a(q,v,0) = H B τ` and `zvbl/1 = a(q,0,0)`, and `NOTATION.md:134-137` says "do not abbreviate that diagnostic (or legacy `zvcf/1`) as canonical ZVCF". A velocity reset that "evaluates configuration-dependent loads" is `zvbl/1` (or `zvcp/1` if the input is retained), not `zvcf/2`. Line 558's "evaluated at $\dot q=0$" is also a legacy residue: `zvcf/2` is velocity-independent and is defined at the achieved state. "The golfer's active effort" equates a declared net-torque channel with effort, which the site's own attribution boundary (`_includes/control-affine-attribution-boundary.qmd`) disclaims. Refutation attempt: the include that follows the heading (`_includes/mechanics-zero-velocity.qmd`) is canonical and correct; the defect is confined to the heading sentence, line 558, 721 and 808.

## Impact

Readers of the "consolidated" edition meet a section title and opening sentence that contradict the include printed directly under it and the normative notation page; the site's own trust panel for `ad-zvcf-001` is falsified by site prose. Cross-references to `@sec-zvcf` from the two-hand section inherit the ambiguity.

## Fix Specification

1. `articles/affine-nature-golf-swing.qmd:703-705`: retitle to `## Zero Velocity Counterfactual (ZVCF) and the Zero-Velocity Baseline {#sec-zvcf}` and replace the opening paragraph with: `Canonical ZVCF (`zvcf/2`) is the control component $a(q,v,\tau)-a(q,v,0)=HB\tau$ at the achieved state. The separate **zero-velocity baseline** (`zvbl/1`, $a(q,0,0)$) resets the declared velocity coordinates while retaining the other declared states; it evaluates configuration-dependent loads and neither holds the club in equilibrium nor measures perceived heaviness. The force, acceleration and holding-load signs are made explicit below.`
2. Line 558: replace "names the pointwise **control** acceleration $M^{-1}\tau$ evaluated at $\dot q=0$ under the ZVCF protocol" with "names the pointwise **control** acceleration $a(q,v,\tau)-a(q,v,0)=HB\tau$ (reducing to $M^{-1}\tau$ for an unconstrained rigid plant with $B=I$)".
3. Line 808: replace the two sentences beginning "@sec-zvcf uses the same name…" with: "The velocity-reset evaluation in @sec-zvcf is the separate baseline `zvbl/1`; it is not ZVCF."
4. Line 721: replace "ZVCF is the golfer's active effort." with "ZVCF is the part the equations assign to the declared driving torque at that state. It is not a measure of the golfer's effort."
5. Add to `LEGACY_ZVCF_PATTERNS`: `r"uses the same name for a velocity reset"` and a multi-line check (new helper) that a heading matching `^#+ Zero Velocity Counterfactual \(ZVCF\)` is not followed within three lines by `reset the declared velocity`.
6. Regenerate trust evidence (`python3 -m scripts.regenerate_claim_audit_evidence`).

## Tests to Add

- `tests/test_zvcf_notation_wave12.py::test_consolidated_edition_has_single_zvcf_meaning` — assert none of the strings "uses the same name for a velocity reset", "evaluated at $\dot q=0$ under the ZVCF protocol", "ZVCF is the golfer's active effort" occur in `articles/affine-nature-golf-swing.qmd`; assert the text within 400 characters after `{#sec-zvcf}` contains both `zvcf/2` and `zvbl/1`.

## Acceptance Criteria

- [ ] Every occurrence of "ZVCF" in `affine-nature-golf-swing.qmd` denotes `zvcf/2`; the velocity reset is named `zvbl/1` (or "zero-velocity baseline").
- [ ] The `ad-zvcf-001` falsifier "site prose describes ZVCF as a zero-input configuration bias" no longer applies to this file.
- [ ] Notation-guard tests pass and fail on reintroduction.

## Size and Dependencies

S. Pair with AD-G-01 and AD-G-03.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
