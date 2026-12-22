# AD-G-03: Regenerate the Core-Theses Registry Anchors That Contradict Their Governed Claims

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-03`                                                                                                                    |
| Severity                 | Medium                                                                                                                       |
| Category                 | docs-vs-code                                                                                                                 |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | Bug report                                                                                                                   |
| Suggested Labels         | `bug`                                                                                                                        |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 2                                                                                                                            |
| Depends On               | None                                                                                                                         |
| Related                  | None                                                                                                                         |
| Shares Files With        | `AD-A-10`, `AD-G-06`, `AD-G-11`, `AD-L-02`, `AD-L-06`, `AD-M-18`, `AD-M-51`                                                  |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | none                                                                                                                         |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `_includes/generated/claims-ledger/core-theses-registry.qmd` (lines 19)
- `articles/core-theses-registry.qmd` (lines 32)
- `articles/superposition.qmd` (lines 18)
- `data/trust/claim_registry.json`
- `scripts/generate_trust_panels.py`

## Problem

`core-theses-registry.qmd` interleaves generated trust panels with hand-written anchor lines. Three anchors still carry retired claim titles. The ZVCF anchor asserts the legacy meaning ("static gravitational and postural baseline") directly under a generated panel whose title, technical claim and falsifier say the opposite.

## Evidence

`articles/core-theses-registry.qmd:32,35,38`:

```text
- <a data-trust-claim="ad-ztcf-001" href="#claim-ad-ztcf-001">The Zero-Torque Counterfactual Isolates Passive-Release Dynamics Within a Declared Model</a>
- <a data-trust-claim="ad-zvcf-001" href="#claim-ad-zvcf-001">The Zero-Velocity Counterfactual Isolates a Static Gravitational and Postural Baseline Within a Declared Model</a>
- <a data-trust-claim="ad-dcr-002" href="#claim-ad-dcr-002">Drift-Control Ratio Trends and Their Dependence on the Chosen Kinetic-Energy Metric</a>
```

Generated titles (line 7 of each panel under `articles/_generated/trust/`):

```text
ad-ztcf-attribution.qmd:   ### The ZTCF Family Evaluates Declared Zero-Input Drift Within a Declared Model
ad-zvcf-baseline.qmd:      ### Pointwise ZVCF (`zvcf/2`) Names the Control Operand $H B\tau$
ad-dcr-late-downswing.qmd: ### Drift-Control Ratio Orderings Depend on the Choice of Inertia-Weighted or Scaling Metric
```

and `_includes/generated/claims-ledger/core-theses-registry.qmd:19` already reads "Pointwise ZVCF (`zvcf/2`) Names the Control Operand $H B\tau$". The other nine anchors match their panels.

## Why It Is Wrong

The registry page is the governed index of core theses. Its ZVCF anchor states the `zvcf/1`/`zvbl/1` meaning that `NOTATION.md:109` marks "Read-only legacy alias … Never written by new code", and matches the falsifier text of `ad-zvcf-001` verbatim in substance. "Isolates Passive-Release Dynamics" is the causal wording that F-AD-002 retired. `src/tools/zvcf_notation_guard.py` has no pattern for this phrasing, so CI cannot catch it.

## Impact

The one page that is supposed to be the authoritative list of claims shows two different statements for the same claim ID, one of them the retired definition. Anyone citing the registry line gets the wrong ZVCF.

## Fix Specification

1. Replace the three anchor texts with the generated titles above (exact strings; keep `data-trust-claim` and `href`).
2. Better: stop hand-writing anchors. In `scripts/generate_trust_panels.py` (the generator named in the panel header), emit the anchor list item as the last line of each generated panel, and delete the twelve hand-written `- <a data-trust-claim=…>` lines from `core-theses-registry.qmd`.
3. Add to `LEGACY_ZVCF_PATTERNS`: `r"Static Gravitational and Postural Baseline"`.
4. Optional, same PR: retitle `ad-superpos-001` in `data/trust/claim_registry.json` from "Linear Superposition Does Not Hold for Coupled Multibody Swing Dynamics" to "Finite-Horizon Trajectory Superposition Does Not Hold for Coupled Multibody Swing Dynamics; Same-State Input Increments Still Add", because `superposition.qmd:18` states "Input superposition holds strictly for instantaneous generalized forces and accelerations" and the bare title reads as its negation. Regenerate panels afterwards.

## Tests to Add

- `tests/test_core_theses_registry_anchor_parity.py::test_anchor_text_equals_generated_panel_title` — for every `data-trust-claim="<id>"` anchor in `articles/core-theses-registry.qmd`, locate the generated panel containing ``**Claim ID:** `<id>` `` and assert the anchor text equals that panel's `###` title. Expected today: 3 failures (`ad-ztcf-001`, `ad-zvcf-001`, `ad-dcr-002`), 0 after the fix.

## Acceptance Criteria

- [ ] All twelve anchors equal their generated panel titles.
- [ ] `grep -n "Static Gravitational and Postural" articles/core-theses-registry.qmd` returns nothing.
- [ ] Parity test is in CI.

## Size and Dependencies

S. Independent; touching `data/trust/*` requires `python3 -m scripts.regenerate_claim_audit_evidence`.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
