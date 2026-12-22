# AD-B-10: Stop Describing the TGM Receipt Checker as a Physics Audit

| Field                    | Value                                                                                                     |
| ------------------------ | --------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-B-10`                                                                                                 |
| Severity                 | Low                                                                                                       |
| Category                 | validation-gap                                                                                            |
| Auditor Confidence       | Confirmed-By-Reading                                                                                      |
| Independent Verification | Not independently re-verified                                                                             |
| Domain                   | [AD-B](../domains/AD-B.md) — Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks       |
| Suggested Issue Template | Bug report                                                                                                |
| Suggested Labels         | `bug`                                                                                                     |
| Size                     | S                                                                                                         |
| Suggested Assignee       | Low-level agent                                                                                           |
| Wave                     | 3                                                                                                         |
| Depends On               | None                                                                                                      |
| Related                  | None                                                                                                      |
| Shares Files With        | None                                                                                                      |
| Owner Decision Needed    | No                                                                                                        |
| Prior Coverage           | Partially covered by F-AD-008 (protocol declarations with no physics); this module is a further instance. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                            |

## Locations

- `src/tools/tgm_counterfactual_physics_5923.py` (lines 1)
- `tests/test_tgm_counterfactual_physics_5923.py`

## Problem

The module is titled a "counterfactual physics audit gate". It computes no dynamics. Callers supply the baseline and counterfactual outcomes, the angular-impulse vectors and the momentum change as numbers, and assert by boolean flag that the reference point is inertial; the module checks tolerance arithmetic, allowed source labels and a SHA-256 over the supplied fields. Its only caller is its own test file.

## Evidence

`_validate_cg03_flags` (`:577-603`) requires `type(is_inertial_reference) is bool and is_inertial_reference is True` and raises "CG-03 requires is_inertial_reference=True" otherwise; nothing derives the flag from a frame or a model. A repository-wide search for `tgm_counterfactual_physics_5923` finds the module, its guards file and `tests/test_tgm_counterfactual_physics_5923.py`. Refutation attempt: I searched `.qmd` sources and `scripts/` for any pipeline that feeds simulation output into the gate; there is none.

## Why It Is Wrong

A gate whose physical premises are caller-typed booleans and numbers certifies that a record is internally consistent, not that angular impulse was conserved in any simulated or measured motion.

## Impact

A "passed" receipt can be read as evidence for the underlying physical claim. Low because nothing on the site consumes it today.

## Fix Specification

1. Change the module docstring and the names in `audit_counterfactual_physics_gate`'s result to "receipt consistency check"; state in the docstring that inputs are caller-declared.
2. Add a field `evidence_kind: Literal["declared", "computed"]` to the receipt, defaulting to `"declared"`; `"computed"` is allowed only when the caller passes a callable or array source that the module evaluates itself.
3. Do not open a broader cleanup; this follows the fleet rule against backfill issues for grandfathered code and is limited to the label.

## Tests to Add

- A test that a receipt built from caller-typed numbers carries `evidence_kind == "declared"`.

## Acceptance Criteria

- [ ] No public name or docstring in the module calls a declared-input check a physics audit.
- [ ] Receipts distinguish declared from computed evidence.

## Size and Dependencies

S. Decide together with the disposition of F-AD-008.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
