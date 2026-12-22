# AD-M-11: Separate Face-Normal Depth From Heel–Toe Offset in the Canonical CG Parameter

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-11`                                                             |
| Severity                 | Medium                                                                |
| Category                 | scientific-accuracy                                                   |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | correction                                                            |
| Suggested Labels         | `content-correction`, `needs-verification`                            |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 2                                                                     |
| Depends On               | None                                                                  |
| Related                  | `AD-F-02`                                                             |
| Shares Files With        | `AD-F-04`                                                             |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | ST-05 (still present, unchanged)                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `PARAMETERS.md` (lines 25)
- `data/canonical_parameters.json` (lines 514)
- `pages/parameters.qmd`

## Problem

The registry defines one scalar "along the face normal" and gives its negative direction as "toward the
hosel/heel". Depth along the face normal and heel–toe displacement are orthogonal directions, so the definition
cannot be evaluated as written.

## Evidence

`data/canonical_parameters.json:514`: `"definition": "Position of the clubhead center of mass relative to the
face-centre contact point along the face normal (negative toward the hosel/heel unless a chapter states otherwise).",`
Counterexample (run): with n = e_x and heel = −e_y, CGs (−0.03, 0, 0) and (−0.03, −0.02, 0) m have the same depth
n·r = −0.03 m and heel components 0 and 0.02 m.

## Why It Is Wrong

Gear-effect and effective-mass calculations need both components separately (AD-M-05 uses exactly d and the
heel–toe offset). A single signed scalar described with two directions invites using depth where a lever arm
about the vertical axis is required.

## Impact

The registry is the canonical parameter source rendered at `pages/parameters.qmd`; downstream chapters cite it
for CG location.

## Fix Specification

1. In `data/canonical_parameters.json` change the definition to: "Signed projection $d_{CG}=\hat n\cdot(r_{CG}-r_{\text{face}})$ of the clubhead centre of mass onto the outward face normal; negative means behind the face (inside the head)." Keep symbol, units and range only if the range (0.01–0.05) is restated as a magnitude with the sign convention; otherwise make it −0.05 to −0.01 m.
2. Add a second entry `clubhead_cg_heel_toe_offset` (symbol `$b_{CG}$`, m, positive toward the toe, typical range with the same provenance note) or state explicitly that the registry carries depth only.
3. Regenerate `PARAMETERS.md` with the repository generator; do not edit the generated table by hand.
4. Run `python3 -m scripts.regenerate_claim_audit_evidence` if the JSON is ledger-bound.

## Tests to Add

- `tests/test_canonical_parameters_registry.py::test_cg_offset_definition_does_not_mix_directions`: the depth definition must not contain "heel" or "hosel".
- `::test_generated_parameters_md_matches_registry` (existing generator `--check`, if present) passes.

## Acceptance Criteria

- [ ] The depth parameter is defined as a projection on the face normal with an unambiguous sign.
- [ ] Heel–toe offset is either a separate parameter or explicitly out of scope.
- [ ] `PARAMETERS.md` is regenerated, not hand-edited.

## Size and Dependencies

S. Useful before AD-M-05.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
