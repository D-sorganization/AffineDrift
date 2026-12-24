# AD-J-04: Bring the Governed Falsification Atlases Into Line With the Corrected Roadmap Thresholds

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-04`                                                                                                             |
| Severity                 | Medium                                                                                                                |
| Category                 | validation-gap                                                                                                        |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | Bug report                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                 |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 2                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | None                                                                                                                  |
| Shares Files With        | `AD-C-07`, `AD-D-01`, `AD-H-01`, `AD-H-02`, `AD-H-07`, `AD-J-12`, `AD-L-02`, `AD-L-11`                                |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | overlaps ST-03 (partly fixed: page corrected, governed data not)                                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `data/trust/claim_audit_inventory.json`
- `data/trust/dcr_falsification_atlas.json` (lines 44)
- `data/trust/proximal_distal_falsification_atlas.json`
- `data/trust/ztcf_falsification_atlas.json` (lines 22, 33)
- `pages/validation-roadmap.qmd` (lines 101, 102, 103, 79, 95-106)
- `schemas/proximal-distal-falsification-atlas-v1.schema.json`
- `scripts/generate_proximal_distal_falsification_atlas.py`
- `src/affine_control/falsification_atlas/models.py`
- `tests/test_tcr_tech_physics_xrefs.py` (lines 69-80)
- `tests/test_ztcf_dcr_falsification_atlases.py` (lines 16-23)

## Problem

The roadmap page says its matrix "summarizes the three falsification atlases". After the prior review the page's
thresholds were corrected, but the atlas JSON files, which are the governed records, were not. The two ZTCF records
that ST-03 concerned still hold the metrics the page now tells readers to avoid. Two proximal-distal thresholds on
the page have no source record at all. No test compares the page with the atlases.

## Evidence

| Record                           | Governed atlas text                                                                                                                                                            | Page text                                                                                                                                    |
| -------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Passive torque leakage           | `ztcf…json:22` "Relative trajectory deviation \|\|q_act(t) - q_total(t)\|\|\_M / \|\|q_total(t)\|\|\_M > 0.05 over a 100 ms counterfactual rollout window."                    | `:101` RMS velocity-difference ratio or energy deviation > 5 % of peak swing kinetic energy; "avoid $\|q\|_M$, which shifts with angle zero" |
| Grip nullspace                   | `ztcf…json:33` "Internal hand force magnitude exceeding 15% of peak resultant wrench while net club wrench remains unchanged within sensor tolerance (+/- 2 N, +/- 0.1 N\*m)." | `:102` 15 % of resultant grip **force** `‖F_res‖₂` in a common handle frame, `F_min` rule, moments normalised by `L₀`                        |
| Horizon sensitivity              | `ztcf…json:44` "… +/- 15 mm **or clubhead speed discrepancy exceeding 10%** for integration horizons Delta t > 25 ms."                                                         | `:103` position criterion only                                                                                                               |
| Impact truncation                | `dcr…json:44` "**Failure of momentum-energy balance audit** or greater than 5% divergence in ball launch speed …"                                                              | `:106` launch-velocity criterion only                                                                                                        |
| Prescribed base; bilateral hands | none (`grep -c falsification_threshold data/trust/proximal_distal_falsification_atlas.json` → `0`)                                                                             | `:99` "> 10%"; `:100` "> 15%"                                                                                                                |

Reproduction of the angle-zero problem (`../evidence/AD-J/angle_zero.py.txt`: point pendulum, passive spring on/off, same
100 ms rollouts, only the angle zero changed):

```text
zero at hanging  atlas ratio at t_end = 0.0053   page velocity ratio = 0.0767
zero at top      atlas ratio at t_end = 0.0076   page velocity ratio = 0.0767
zero at 2.0 rad  atlas ratio at t_end = 0.0675   page velocity ratio = 0.0767
```

The tests cannot see this. `REQUIRED_RECORD_KEYS` lists six keys and omits `falsification_threshold`; the page test
only checks that the literal strings "Falsification Threshold", "Split-Grip", "EMG" and "optical" occur.

## Why It Is Wrong

1. `‖q‖_M` is not a physical magnitude: adding a constant to a joint-angle definition changes it. The same pair of
   rollouts passes the 5 % rule with one zero (0.5 %) and fails it with another (6.8 %).
2. A force in N cannot be 15 % of a wrench whose components are in N and N·m without a declared length scale.
3. A page that claims to summarise governed records must not disagree with them.

Refutation attempt: checked whether the atlas is superseded by a later file or generated from the page. It is not;
`data/trust/claim_audit_inventory.json` binds the ZTCF and DCR atlases and the page as evidence with status "reviewed".

## Impact

Anyone implementing the falsification test from the governed record gets a pass/fail result that depends on the
joint-angle zero, or a ratio with mixed units. The site-facing text looks corrected, so the defect is easy to miss.

## Fix Specification

1. `data/trust/ztcf_falsification_atlas.json:22`: replace the value with
   `"RMS(||qdot_act - qdot_total||_M) / RMS(||qdot_total||_M) > 0.05, or mechanical-energy deviation > 5% of peak swing kinetic energy, over a 100 ms counterfactual rollout window, with M evaluated at q_total(t). Do not use ||q||_M, which depends on the joint-angle zero."`
2. Same file `:33`: replace the value with
   `"Internal grip force pair ||F_int||_2 exceeding 15% of the resultant grip force ||F_res||_2, both in N in a common club-handle frame at the declared midpoint reference point, while net club wrench remains unchanged within sensor tolerance (+/- 2 N, +/- 0.1 N*m). When ||F_res||_2 < F_min, report ||F_int||_2 in N instead of a ratio."`
3. `pages/validation-roadmap.qmd:101`: state that the 5 % limit applies to both the RMS ratio and the energy
   deviation (today the "> 5%" is attached only to the energy term).
4. `pages/validation-roadmap.qmd:103`: append "or clubhead speed discrepancy $> 10\%$". Line `:106`: prepend
   "Failure of the momentum–energy balance audit, or".
5. Proximal-distal rows `:99-100`: add a required string field `falsification_threshold` to the record definition in
   `schemas/proximal-distal-falsification-atlas-v1.schema.json` and to the model in
   `src/affine_control/falsification_atlas/models.py`; fill all six records. For the two page rows copy the page text.
   For the other four use the literal `"Not yet specified"`; do not invent numbers. Regenerate with
   `scripts/generate_proximal_distal_falsification_atlas.py`. If the schema change is judged too large for one pull
   request, instead label the two page cells "(page-level proposal; not in the governed atlas)" and open an issue.
6. Run `python3 -m scripts.regenerate_claim_audit_evidence` (the atlases and page are digest-bound) and commit the result.

## Tests to Add

In `tests/test_ztcf_dcr_falsification_atlases.py`:

- Add `"falsification_threshold"` to `REQUIRED_RECORD_KEYS` and assert each value is a non-empty string.
- `test_ztcf_thresholds_use_invariant_metrics`: for every ZTCF record assert the threshold contains neither
  `||q_total(t)||_M` nor `resultant wrench`. Fails today on two records.
- `test_roadmap_thresholds_match_atlas_numbers`: map each ZTCF/DCR `atlas_id` to its page row; extract the numeric
  limits with units from both texts (`5%`, `100 ms`, `15%`, `15 mm`, `10%`, `25 ms`, `0.10`, `20%`, `50 ms`) and
  assert the page row contains every number in the atlas record. Fails today on the horizon row (`10%`).

## Acceptance Criteria

- [ ] No governed threshold uses `‖q‖_M` or compares a force with a wrench magnitude.
- [ ] Every numeric limit in a ZTCF or DCR atlas record appears in the matching page row.
- [ ] Each proximal-distal threshold on the page has a governed field or is labelled as page-only.
- [ ] The three tests pass and claim-audit evidence is regenerated.

## Size and Dependencies

S without step 5 (about 60 changed lines plus regenerated digests); M with it. Independent of other findings.

## Merged Report AD-M-66: Apply the Corrected Grip and Velocity Thresholds to the Governed ZTCF Atlas

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-66)

ST-03 found a falsification threshold that compares a force with an unscaled wrench magnitude. The page was
corrected. The machine-readable atlas that the page names as its source still has the old threshold, and a second
threshold in it uses a norm the page now tells readers to avoid.

### Evidence (AD-M-66)

`ztcf_falsification_atlas.json:33`: "Internal hand force magnitude exceeding 15% of peak resultant wrench while net
club wrench remains unchanged within sensor tolerance (+/- 2 N, +/- 0.1 N\*m)."
`:22` contains "||q*act(t) - q_total(t)||\_M / ||q_total(t)||\_M > 0.05".
`pages/validation-roadmap.qmd:102`: "> 15\%$ of resultant grip force magnitude $\|F*{\mathrm{res}}\|\_2$";
`:101`: "avoid $\|q\|_M$, which shifts with angle zero".

### Fix Specification (AD-M-66)

1. Line 33: "Internal grip force pair magnitude ||F_int||\_2 exceeding 15% of the resultant grip force magnitude ||F_res||\_2, both in the common club-handle frame at the declared midpoint reference point, while the net club wrench remains unchanged within sensor tolerance (+/- 2 N, +/- 0.1 N\*m). When ||F_res||\_2 is below the declared F_min, report ||F_int||\_2 in newtons."
2. Line 22: replace the position ratio with RMS(||qdot_act − qdot_total||\_M) / RMS(||qdot_total||\_M) > 0.05, as on the page.
3. Choose one value for F_min and state it in both places; the page currently leaves it symbolic.
4. The file's digest is bound in `data/trust/claim_audit_inventory.json`: run `python3 -m scripts.regenerate_claim_audit_evidence`.

### Tests to Add (AD-M-66)

- `tests/test_ztcf_dcr_falsification_atlases.py::test_grip_threshold_compares_forces`: the threshold contains "resultant grip force" and not "resultant wrench while".
- `::test_no_position_mass_norm`: no threshold contains `||q_total(t)||_M`.
- `::test_page_and_atlas_thresholds_agree`: the 15 % and 5 % values and the quantity names match between the page row and the JSON record.

### Acceptance Criteria (AD-M-66)

- [ ] Page and JSON state the same two thresholds in consistent units.
- [ ] A test fails if either changes alone.

## Reproduction Scripts

- [`angle_zero.py.txt`](../evidence/AD-J/angle_zero.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
