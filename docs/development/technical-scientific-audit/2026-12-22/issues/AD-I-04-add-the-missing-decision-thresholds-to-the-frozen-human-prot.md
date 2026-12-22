# AD-I-04: Add the Missing Decision Thresholds to the Frozen Human Protocol and Reconcile EXP-H5/H6

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-I-04`                                                                                                                |
| Severity                 | Medium                                                                                                                   |
| Category                 | validation-gap                                                                                                           |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning |
| Suggested Issue Template | Bug report                                                                                                               |
| Suggested Labels         | `bug`                                                                                                                    |
| Size                     | M                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 2                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | None                                                                                                                     |
| Shares Files With        | None                                                                                                                     |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | None.                                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/proximal_distal_energy_transfer/chapters/_ch06e_experimental_protocol.qmd` (lines 132-133, 137-138, 7-17)
- `data/research_protocols/library.json`

## Problem

The monograph describes protocol `proximal-distal-human-falsification-v1` as a frozen machine-readable contract that "removes analytical discretion", and tabulates six predictions with falsifiers. The frozen JSON contains four predictions, and the primary falsifier refers to a "predeclared negligible region" that is declared nowhere.

## Evidence

`_ch06e_experimental_protocol.qmd:137-138`:

> `The protocol` > `removes analytical discretion; it does not remove the need for measurements.`

`_ch06e_experimental_protocol.qmd:132-133`:

> `Accordingly, EXP-H1 through EXP-H6` > `remain `untested_no_governed_human_data`.`

`experimental_protocol_v1.json:65-66`:

> `"expected_sign_or_interval": "Participant-level median drift work is positive in the registered late window.",` > `"falsifier": "The hierarchical interval includes the predeclared negligible region or reconstruction/residual gates fail.",`

`grep -n "EXP-H"` on the JSON returns only EXP-H1 to EXP-H4. `grep -rln "EXP-H5"` over UpstreamDrift returns the chapter source, the rendered `.tex`, and `claim_candidate_inventory.json`, not the protocol or its readiness file. A search of the JSON for `negligible`, `sesoi`, `credible`, `confidence`, `alpha`, and `minimum_participants` finds only the falsifier string above. The numeric fields that do exist are sampling rates, `held_out_fraction: 0.25`, and three residual thresholds (`:135-139`). `data/research_protocols/library.json` records that no sample size can yet be justified.

## Why It Is Wrong

A falsifier of the form "interval includes the negligible region" is decidable only if the region, the interval type and level, the hierarchical model, and a minimum number of participants are fixed in advance. Without them, the analyst chooses after seeing data whether H1 failed, which is the discretion the chapter says has been removed. EXP-H2 to EXP-H4 similarly rely on "registered sensitivity" and "declared covariates" that are not enumerated. EXP-H5 and EXP-H6 are presented in the same table as registered predictions but are absent from the frozen contract and its validator.

The chapter is honest that everything is untested and self-registered; the defect is the claim of decidability.

## Impact

When governed human data arrive, the first analysis will have to invent the thresholds, and the result will be exposed to the charge of post hoc tuning. The 25 % hold-out and eight-swing minimum do not protect against that.

## Fix Specification

1. Publish `experimental_protocol_v2.json` in UpstreamDrift (do not edit v1; it is frozen). Add per prediction: `negligible_region` with units and numeric bounds (for EXP-H1, late drift work in joules or as a fraction of late club ΔK), `interval` (`type`, `level`), `model` (formula for the hierarchical model, priors or estimator), `minimum_participants`, `minimum_valid_swings_per_participant` (already 8), `multiplicity` rule, and for EXP-H4 the enumerated covariates and onset-detection algorithm with parameters.
2. Add EXP-H5 and EXP-H6 to v2 with `required_for` stream lists, estimands and falsifiers matching `_ch06e:50-51`, or remove them from the table and move them to a paragraph headed "Unregistered Candidate Predictions".
3. Record `supersedes: proximal-distal-human-falsification-v1`, `frozen_at_utc`, and a statement that no governed human outcome was accessed between v1 and v2.
4. Extend the protocol validator (`scripts/research/proximal_distal_energy/experimental_protocol.py`) to reject a prediction whose falsifier mentions a region, interval or sensitivity that has no numeric field.
5. In `_ch06e_experimental_protocol.qmd:137-138`, replace "The protocol removes analytical discretion" with "Protocol v2 fixes the decision thresholds listed above; choices not listed there remain analytical discretion and must be reported as such." Until v2 exists, use "The protocol fixes acquisition, residual and split gates; its inferential thresholds are not yet numeric."
6. Do **not** choose thresholds by looking at the synthetic dry-run outputs, and do not back-date v2.

## Tests to Add

- UpstreamDrift: validator test with a fixture protocol whose falsifier references "negligible region" and no `negligible_region` field; expect failure.
- UpstreamDrift: test that every prediction ID in the chapter table exists in the active protocol JSON (parse the `.qmd` table).

## Acceptance Criteria

- [ ] Every falsifier in the active protocol can be evaluated by a script from numeric fields alone.
- [ ] The set of prediction IDs in `_ch06e` equals the set in the active protocol, or the extras are labeled unregistered.
- [ ] The chapter no longer says analytical discretion is removed unless the validator enforces it.

## Size and Dependencies

M. Requires a scientific decision on the negligible regions (owner input); see Open Questions.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
