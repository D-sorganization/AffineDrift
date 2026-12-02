# Supplemental Proximal–Distal Monograph Review

## Scope and Result

This follow-up now reads **all 38 QMD sources, totaling 10,338 lines**, under
`articles/proximal_distal_energy_transfer/`: 37 chapter/appendix/summary fragments
and the index that includes them. The first eight deepest mechanical checks were
preserved at an incremental checkpoint; their original table is retained below:

| Fragment | Lines | Review Depth |
| --- | ---: | --- |
| `_ch02_mechanics.qmd` | 442 | Full text; mechanical/inference distinctions challenged; cited study details not re-extracted from primary papers. |
| `_ch03_interaction_forces.qmd` | 423 | Full text; free-body, coordinate, force-power and pointwise-versus-forward equations checked. |
| `_ch03b_hand_path_attribution.qmd` | 565 | Full text; estimand, counterfactual definitions, signed shares, cancellation, internal mode and preview-inference limits checked. |
| `_ch03ba_coordinate_force_sources.qmd` | 262 | Full text; Christoffel convention, relative-coordinate velocity terms, rank-deficient force map and work/energy distinction checked. |
| `_ch03c_ground_reaction_drift.qmd` | 258 | Full text; constrained reaction Schur formula and intervention scope checked. |
| `_ch05_two_hand_wrench.qmd` | 611 | Full text, including the first 170 lines partly inspected by the biomechanics reviewer; wrench transport, rank/null modes, power and timing checked. |
| `_ch06_shaft_contributions.qmd` | 337 | Full text; matched rigid/flex reduction, spring/damping power, energy closure, endpoint and stress-test limitations checked. |
| `_ch06b_coupled_base_flex.qmd` | 322 | Full text; coordinates/constraint dimension, KKT signs, two-sided constraint power, interface power and numerical projection budget checked. |

Ranges omitted by truncated outputs were read again. Source-text reading is now
complete for the monograph QMD inventory; this does not mean every proof, numerical
archive, citation or historical PDF was independently verified. It adds full-source
breadth to the selected passages in `biomechanics.md` without pretending to rerun
every pinned UpstreamDrift numerical archive. One new narrow timing contradiction
and several additional locations of the existing ZVCF-definition problem were
confirmed. No additional high-severity mechanics error was established.

## PD-01: The Negative-Couple Interval Starts Before Peak Speed

**Severity:** P2 for a locally substantive timing/interpretation contradiction;
the narrower conclusion that most of the interval is after peak remains supported.
**Confidence:** High. **Location:**
`articles/proximal_distal_energy_transfer/chapters/_ch05_two_hand_wrench.qmd:393–403`.

The source gives peak clubhead speed at **0.1933 s**, but says the negative ZTCF
couple interval, approximately 0.182–0.270 s, lies “entirely **after peak clubhead
speed**” in a “follow-through window.” The chapter's more precise crossing times
at lines370–374 are 0.181894 s and 0.270016 s. Thus the negative interval begins
**11.406 ms before peak speed**, not after it:

```python
start, peak, end = 0.181894, 0.1933, 0.270016
print(1000 * (peak - start))             # 11.406 ms before peak
print((peak - start) / (end - start))    # 0.1294341935
print((end - peak) / (end - start))      # 0.8705658065
```

About 12.94% of its duration precedes the speed maximum and 87.06% follows it.
The discrepancy is vastly larger than the stated 0.1 ms archive sampling and the
reported microsecond crossing interpolation sensitivities. It is not a rounding
or solver-tolerance issue.

The text itself says the archive contains **no registered ball-impact or delivery
crossing event**. Consequently speed-peak timing alone cannot establish that the
whole interval is anatomically or task-wise “follow-through.” A speed maximum is
not an impact detector. This matters when the interval is used to distinguish
speed creation from post-speed-peak redirection or pre-impact delivery.

**Correction:** Say the negative interval straddles peak speed and is predominantly
after it; provide the prepeak/postpeak durations. Describe the event boundary as
unregistered, avoiding a definite follow-through label until contact/phase is
registered. Retain the separate evidence that reconstructed contact-force power
is mostly negative and integrates to about −149 J; the timing correction does not
reverse that work result. A torque-sign interval alone still cannot identify a
positive-power speed-creation mechanism or human strategy.

## PD-02: Additional Incompatible ZVCF Definitions Within the Monograph

**Severity:** P2, same terminology/operand root cause as TH-03, GOM-01/02 and SM-01;
not an independent count of another physical failure. **Confidence:** High.

At `_ch03b_hand_path_attribution.qmd:78–84`, ZVCF is defined as a velocity reset
**retaining** configuration, commands, gravity and stiffness, and is explicitly
said not to be the control increment. At lines255–260, the same article correctly
calls that quantity **ZVCP**, says it is not additive, and says “ZVCP is not
canonical ZVCF.” Later references at lines313 and544 revert to the old name.
These passages conflict within one chapter rather than merely using a different
historical convention in a separately labeled old edition.

At `_ch03c_ground_reaction_drift.qmd:126–139`, ZVCF instead means setting both
velocity and control to zero, yielding `lambda_0+lambda_e`. Thus the two chapters'
ZVCF protocols disagree about whether commands remain. Both differ from the
site-wide control operand in `NOTATION.md:90`, which excludes gravity/bias and
computes the incremental action of declared generalized control. Reaction-level
counterfactuals additionally require the constrained solve; an unconstrained
`M^-1 tau` cannot simply be substituted for a contact multiplier.

**Correction:** Use ZVCP for the full control-preserved zero-velocity evaluation,
a separate explicit label for the zero-control zero-velocity baseline reaction,
and reserve the canonical ZVCF label for the control operand under the declared
model/constraint conversion. Update the chapter captions, stored field-label
explanations and cross-references together. Preserve the actual equations and
reported intervention conditions: the issue is the conflicting identification
of distinct quantities, not proof that each separate calculation is wrong.

## Independent Checks That Passed

The following independent calculations used NumPy 2.3.5 with a fixed random seed
20261202, without importing the archived source implementation:

- For 100 generic three-dimensional contact configurations/forces, checked
  `M_midpoint = -d cross ((F_L-F_T)/2)` directly against both point moments.
- For the same 100 cases with rigid-contact velocities, checked two-contact force
  power against resultant force power plus midpoint moment power.
- For 100 random positive-definite five-coordinate mass matrices and full-row-rank
  two-row contact maps, compared the block KKT solve with the printed Schur
  reaction formula, including known external loads and nonzero constraint bias.
- For 100 generic planar states, projected all five printed interaction-force
  components onto wrist velocity and independently recovered the proximal
  tangential, zero proximal-centripetal, distal cosine/sine and gravity power
  expressions.

Every check passed `numpy.allclose`. These checks attack frame/sign/coupling
identities and do not reproduce the headline numerical archives. In particular,
130.7 J force work, the various sensor RMSEs, all 135 optimization programs, all 120
shaft sensitivity cases and the coupled trajectory's projection/energy totals
were **not independently regenerated** in this follow-up.

The source appropriately discloses many limits that survive review: the local
closed-loop kinematic sweep is not a forward golf trajectory; sample grid maxima
are not global optima; matching a synthetic sensor is not physical calibration;
coordinate-bias work is not an external energy source; and a zero-command reaction
along achieved states does not show the state was created without earlier work.
Those disclosures should remain when correcting the confirmed issues.

## Completed Full-Source Expansion

After the initial eight-file checkpoint, read all thirty remaining sources.
The expansion includes the 900-line spatial common-state/articulated-contact
chapter, 785-line model ladder and 531-line proximal-velocity chapter rather than
relying on their summaries. The following ledger enumerates those additional
sources. “Full read” does not mean every linked result was independently rerun.

| Additional Source | Lines | Depth |
| --- | ---: | --- |
| `_appendices.qmd` | 250 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch01_introduction.qmd` | 130 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch03_evidence.qmd` | 153 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch03d_shoulder_velocity_transfer.qmd` | 531 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch04_counterfactual_ensemble.qmd` | 219 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch04_counterfactuals.qmd` | 229 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch05_platform.qmd` | 40 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch05a_interactive_workbench.qmd` | 32 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch05b_forward_two_hand.qmd` | 361 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06_methods.qmd` | 198 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06bb_shaft_beam_reference.qmd` | 110 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06bbb_forward_modal_shaft.qmd` | 223 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06bc_torque_allocation_preload.qmd` | 224 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06c_spatial_cross_formulation.qmd` | 900 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06ca_articulated_ground.qmd` | 136 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06cb_spatial_cross_tail.qmd` | 107 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06cc_spatial_forward_contact.qmd` | 304 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06cd_articulated_attribution.qmd` | 88 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06d_uncertainty_control.qmd` | 235 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06e_experimental_protocol.qmd` | 138 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch06f_open_release.qmd` | 71 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch07_model_ladder.qmd` | 785 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch07_results.qmd` | 250 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch07b_frames_biology_engines.qmd` | 280 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch07c_transmission_robustness.qmd` | 210 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch08_discussion.qmd` | 119 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch08b_momentum_transfer_questions.qmd` | 271 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_ch09_conclusions.qmd` | 227 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `_claim_adjudication_summary.qmd` | 123 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |
| `index.qmd` | 174 | Full source read; narrative, definitions, equation scope and reported evidence boundaries inspected. |

The expansion challenged the following substantive connections:

- **State-matching and causal interpretation:** the proximal-velocity chapter
  distinguishes relative-rate, absolute-rate and exact kinetic-energy matching;
  rank/energy closure is not promoted to a human intervention. Its trajectory
  pairs disclose work/load mismatches, greedy matching, valid-impact selection
  and mixed signs. The narrower conclusions survive those qualifications.
- **Pointwise versus forward experiments:** the ensemble declares post-delivery
  horizons and no ball contact; the forward two-hand, moving-base and spatial
  branches retain exact inherited states and separately describe what is removed.
- **Spatial and articulated solver independence:** the 900-line chapter
  distinguishes native inertia/bias transport from shared project contact and
  update laws, manufactured identities from independent verification, and the
  separate nonzero native-constraint discrepancy control. Its short horizons and
  uncalibrated anatomy/tissue boundaries remain explicit.
- **Contact, passive shaft and finite ground:** unilateral loading-only damping
  is nonpositive under the declared power convention; distributed station count
  preserves total stiffness/damping; the mass-metric perfect-stick projection is
  not represented as friction-feasible subsequent motion. Empty primary ground-
  pathway matches are reported adversely rather than silently replaced by
  favorable unmatched speed differences.
- **Control authority and event geometry:** the model ladder separately treats
  finite-time transition gains, event-time sensitivity, scaled input Gramians,
  bounded nonlinear feasibility, failed multistart optimality, global event
  topology and an unexecuted prospective controller comparison. No general
  controller superiority follows from those distinct tiers.
- **Beam and preload models:** mass-normalized modal equations retain their
  excitation/domain assumptions; the failed 5% beam-use screen remains visible.
  Dead-zone torque transmission is explicitly a synthetic constitutive law;
  activation-history differences are not promoted to converged physiological
  benefits when timestep sensitivity remains material.
- **Statistical claims:** PRCC is a small deterministic screen, not a causal
  sensitivity or population variance attribution. Small held-out tail estimates
  are explicitly interpolated sample summaries. Task-null variance uses its own
  stated normalization and is not equated to a published dimension-normalized
  UCM index. Synthetic readiness and project claim adjudication do not become
  governed human evidence.

One narrow editorial issue also remains at
`_ch06d_uncertainty_control.qmd:160–169`: the discussion refers to
`max(m,n)=6` “on the 3x2 map” while discussing a separated three-dimensional
point-force map with rank five. That stacked force-to-wrench map is 6x6 (two
three-component forces to a six-component wrench), not 3x2. The stated factor6
is appropriate to the stacked map; this is a dimension label repair and does
not independently falsify the printed numerical rank result. It is recorded
without promoting it to another substantive model failure.

## Remaining Verification Work

No monograph QMD source remains unread in this lane. The linked pinned
MATLAB/Simscape and UpstreamDrift implementations, complete numerical studies,
source hashes, all primary literature, PDF-to-QMD parity, plotting data and real
human/device validation remain separate verification tasks. Code/data inventory
and a claim's project-adjudicated status were treated as provenance, not as
independent truth. This review does not claim to have reproduced all 328
project material-claim records or all registered engine trajectories.

The earlier 31% checkpoint is superseded only for source-text coverage. Its
limits on independently executing every archived study remain. Source reading
can locate contradictions and challenge model/inference logic; it cannot certify
unexecuted engine results or empirical validity.
