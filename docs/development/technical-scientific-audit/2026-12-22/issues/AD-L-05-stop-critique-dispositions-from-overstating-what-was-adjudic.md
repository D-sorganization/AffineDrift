# AD-L-05: Stop Critique Dispositions From Overstating What Was Adjudicated

| Field                    | Value                                                                                            |
| ------------------------ | ------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-L-05`                                                                                        |
| Severity                 | Medium                                                                                           |
| Category                 | validation-gap                                                                                   |
| Auditor Confidence       | Confirmed-By-Reading                                                                             |
| Independent Verification | Not independently re-verified                                                                    |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity    |
| Suggested Issue Template | Bug report                                                                                       |
| Suggested Labels         | `bug`                                                                                            |
| Size                     | M                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                  |
| Wave                     | 2                                                                                                |
| Depends On               | `AD-L-02`, `AD-M-25`                                                                             |
| Related                  | `AD-L-03`                                                                                        |
| Shares Files With        | `AD-L-02`, `AD-L-03`, `AD-L-11`, `AD-M-25`                                                       |
| Owner Decision Needed    | No                                                                                               |
| Prior Coverage           | overlaps CQ-04 (2026-12-02, open) for the stale critique text; the disposition semantics are new |
| Baseline Commit          | `d3e1c0dd8822`                                                                                   |

## Locations

- `articles/theory-part1.qmd` (lines 316-324)
- `articles/theory-part4.qmd` (lines 144-200)
- `critiques/adjudication-summary.md`
- `critiques/flaccid_drift_contradiction.md` (lines 11)
- `critiques/tip_mass_omission.md` (lines 10, 54)
- `data/trust/claim_critique_ledger.json` (lines 145, 533)
- `docs/development/adversarial-review/2026-12-02/supplemental-critiques.md` (lines 98)
- `scripts/generate_claim_critique_ledger.py` (lines 223, 26)

## Problem

Three rules in the ledger generator let a critique leave the "open" count without its substance being settled:

1. `resolved` is accepted when listed `contradiction_markers` are absent as substrings from the affected pages and the `evidence_paths` exist. The evidence files are not hashed, not executed, and their content is not inspected.
2. `responded` needs only an `adjudication` block; nothing ties the evidence to the critique's stated target.
3. `resolved` is terminal, so a later finding against the same fix cannot reopen it.

## Evidence

The only critical critique: its text targets the flexible-shaft derivation (`critiques/tip_mass_omission.md:10`:
"integrates the kinetic energy over the shaft density $\rho(s)$ but explicitly omits the discrete kinetic
energy of the clubhead mass"). Its ledger adjudication (`data/trust/claim_critique_ledger.json:533` ff.):

```json
"disposition": "responded",
"rationale": "The WEB-06.3 drift-versus-control sandbox now defaults to a driver-scale club payload ... Appendix B flexible-shaft free-tip boundary conditions and the full Lagrangian tip-mass integrals remain open.",
"evidence_paths": ["tests/test_issue_5627_sandbox_club_defaults.py", "tests/test_drift_control_sandbox_widget.py", "src/affine_control/double_pendulum_affine.py"],
"reviewer": "cursor-cloud-adud-20261110-a2",
```

The response concerns a rigid double-pendulum sandbox; by its own words the critique's subject "remain[s]
open". The ledger now counts zero open critical critiques.

The only resolved critique (`:145` ff.): rationale "…reversing centrifugal softening to geometric stiffening
with quadrature-backed tests", markers `"+A\\eta\\dot\\theta^2"`, `"J_0+A\\eta^2"`. The later review states
(`supplemental-critiques.md:98`): "the claimed complete placement/bias verification is defective", pointing
to its High findings TH-01 and TH-02 on the same benchmark. `resolved` cannot transition back.

Generator (`scripts/generate_claim_critique_ledger.py:223`):
`active = [str(marker) for marker in markers if str(marker) in page_text]`.

## Why It Is Wrong

Absence of a LaTeX fragment shows a string was edited, not that the replacement derivation is right. A
response about one artifact is recorded against a critique of another. The summary counts
(open/responded/resolved) are what readers see.

## Impact

The public critique index understates open scientific risk: the one critical objection appears handled and
one resolution stands against two open High findings.

## Fix Specification

1. Add a required `scope` field to `adjudication` with enum `full | partial`. `responded` with `scope: "partial"` must keep the critique in the open counts and render as "Partially addressed". Set `crit-tip-mass-omission` to `partial`.
2. Require `resolved` to list at least one `tests/…::name` evidence path and store `evidence_sha256` for all evidence paths (reuse `scripts.claim_audit_evidence.evidence_digests`); run those node ids in the executor proposed in AD-L-02.
3. Add the transition `resolved → open` (with a mandatory `reopened_by` reference) to `ALLOWED_TRANSITIONS`. Reopen `crit-geometric-stiffness-omission` citing TH-01/TH-02 until those are closed.
4. Keep the marker check as a secondary guard; do not treat it as sufficient.
5. Update `critiques/tip_mass_omission.md` status text to state what was and was not changed (CQ-04).
6. Do not delete the historical critique text and do not mark the critical item resolved on the sandbox evidence.

## Tests to Add

- Ledger contract tests: `resolved` without a test node id fails; `responded/partial` is counted as open in the generated summary; `resolved → open` with `reopened_by` passes, without it fails.

## Acceptance Criteria

- [ ] Generated summary shows the critical item as partially addressed and still open
- [ ] `crit-geometric-stiffness-omission` is open or its evidence tests run in CI and TH-01/TH-02 are closed
- [ ] No disposition leaves the open count on string absence alone

## Size and Dependencies

M. Same generator and schema as AD-L-03; do together. Depends on the AD-L-02 executor for step 2.

## Merged Report AD-M-21: Update Critique Status Text That Describes Derivation Gaps Already Repaired

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-21)

Two critique pages say, in the present tense, that the theory article omits the clubhead tip mass and excludes
passive joint stiffness and damping. The current article includes both.

### Evidence (AD-M-21)

`tip_mass_omission.md:54`: "Part 1 flexible-shaft derivation and Appendix B boundary conditions currently omit the
discrete clubhead tip mass". `flaccid_drift_contradiction.md:11`: "`theory-part1.qmd` explicitly excludes passive
joint stiffness and damping from the Equations of Motion".
Current source: `articles/theory-part1.qmd:316-324` adds the head's translational and rotational kinetic energy;
`:408-412` retains passive loads; `articles/theory-part4.qmd:144-200` states the tip-body energies and boundary
conditions. The generated summary still prints "Appendix B flexible-shaft free-tip boundary conditions and the
full Lagrangian tip-mass integrals remain open."

### Fix Specification (AD-M-21)

1. Keep the original objections as the historical record; prefix the "Summary of Concern" of both files with the source revision they were written against.
2. In `tip_mass_omission.md` replace the "Scope & Boundary Condition" bullet with a dated status: the derivation now includes m_H, I_H and the loaded boundary conditions (cite the lines above); the executable `GolfModel` appendage still uses clamped-free modes without a tip mass; no bench validation exists.
3. In `flaccid_drift_contradiction.md` add the equivalent dated status for passive loads.
4. Update the two records in `data/trust/claim_critique_ledger.json` and regenerate `critiques/adjudication-summary.md`; do not hand-edit it.
5. Do not mark either critique resolved or validated in this change.

### Tests to Add (AD-M-21)

- `tests/test_critique_status_matches_source.py::test_tip_mass_status_not_present_tense_omission`: if `articles/theory-part1.qmd` contains the head kinetic-energy term, the critique must not contain "currently omit".

### Acceptance Criteria (AD-M-21)

- [ ] Both pages separate "objection at revision X" from "status at revision Y".
- [ ] The generated summary agrees with the pages.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
