# AD-M-24: Finish Separating the Pointwise ZTCF From the Forward Trajectory

| Field                    | Value                                                                                               |
| ------------------------ | --------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-M-24`                                                                                           |
| Severity                 | Medium                                                                                              |
| Category                 | docs-vs-code                                                                                        |
| Auditor Confidence       | Confirmed-By-Reading                                                                                |
| Independent Verification | Not independently re-verified                                                                       |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews                               |
| Suggested Issue Template | Bug report                                                                                          |
| Suggested Labels         | `bug`                                                                                               |
| Size                     | M                                                                                                   |
| Suggested Assignee       | Low-level agent                                                                                     |
| Wave                     | 2                                                                                                   |
| Depends On               | None                                                                                                |
| Related                  | None                                                                                                |
| Shares Files With        | `AD-G-05`, `AD-G-08`, `AD-M-48`, `AD-M-49`, `AD-M-51`                                               |
| Owner Decision Needed    | No                                                                                                  |
| Prior Coverage           | F-AD-002 (partly fixed: `NOTATION.md` and the article body now define the family). Related: AD-G-05 |
| Baseline Commit          | `d3e1c0dd8822`                                                                                      |

## Locations

- `NOTATION.md` (lines 47-62)
- `articles/zero-torque-counterfactual.qmd` (lines 15-18)
- `src/affine_control/ztcf_contract.py` (lines 170-190, 176)

## Problem

The notation now defines four ZTCF constructions with `ztcf/1` pointwise, but the article's rendered front matter
still defines ZTCF as a forward trajectory only, and the only executable ZTCF contract cannot record a pointwise
sample.

## Evidence

`zero-torque-counterfactual.qmd:18` (key takeaway): "ZTCF computes the forward-dynamics trajectory that results
when muscular torques are set to zero." `:15`: "The method shows what the club does when muscle push stops".
`NOTATION.md:47-62`: "The family has four distinct constructions: 1. A **pointwise ZTCF sample** … 3. A **forward
ZTCF trajectory** … The construction must be qualified on first use."
`ztcf_contract.py:176`: `construction: Literal["forward"]`.

## Why It Is Wrong

The takeaway is the first definition a reader sees and it violates the notation rule quoted above. The proximal–
distal monograph's ZTCF results are pointwise, so no contract in the repository can describe them.

## Impact

The two uses give different numbers: a pointwise drift sample is an acceleration at an achieved state, a forward
run is a new trajectory. Readers comparing article and monograph compare different quantities.

## Fix Specification

1. `zero-torque-counterfactual.qmd:18`: "A forward ZTCF trajectory integrates the model with declared torques set to zero; a pointwise ZTCF sample evaluates the drift acceleration at one achieved state."
2. `:15`: "The method shows what the model does when its declared torques are set to zero, at one instant or along a new trajectory."
3. In `ztcf_contract.py` add a separate `PointwiseZTCFSample(ContractModel)` with `schema_version: Literal["affinedrift.ztcf-pointwise/v1"]`, `construction: Literal["pointwise"]`, `model: ModelAuthority`, `state: InitialState`, `applied_torque: tuple[float, float, float]`, `drift_acceleration`, `control_acceleration`, `total_acceleration` (3-tuples, rad/s²) and `closure_tolerance: float`.
4. Add `evaluate_pointwise_ztcf(sample)` that rebuilds the registered `GolfModel`, computes `drift = model.drift_acceleration(q, qd)`, `control = solve(model.rigid_mass_matrix(q), tau)`, and raises when any stored value or `total − drift − control` exceeds the tolerance.
5. Do not widen `ZTCFIntervention.construction`; its integration fields have no meaning for a pointwise sample.

## Tests to Add

- `tests/test_ztcf_pointwise_contract.py::test_rest_state_sample`: q = q̇ = 0, τ = 0 → drift (−31.40452157, 29.97923538, 1.56914225) rad/s² within 1e-8 (re-run of `GolfModel().drift_acceleration` today).
- `::test_wrong_total_is_rejected`: perturb `total_acceleration` by 1e-3 → raises.
- `tests/test_ztcf_front_matter.py::test_key_takeaways_name_both_constructions` (new, `content_lint`): the article's key takeaways contain both "forward" and "pointwise".

## Acceptance Criteria

- [ ] The front matter names both constructions.
- [ ] A pointwise record validates and a corrupted one fails.
- [ ] Existing `tests/test_ztcf_intervention_contract.py` is unchanged and passes.

## Size and Dependencies

M (about 200 lines). Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
