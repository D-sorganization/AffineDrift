# Supplemental Review: Rendered Critiques and Claim-Audit Markdown

Review date: 2026-12-02. Scope: the 40 Markdown inputs in `additional-render-sources.txt`, comprising 39 critique/status/bibliographic pages and `reports/scientific-claim-audit.md`. This is technical source screening, not external verification of every bibliography entry. The critique hub and reading guide were also consulted to interpret the records correctly.

## How This Review Treats Historical Objections

`critiques/index.qmd` calls these working documents, not peer-reviewed assessments. `pages/how-to-read.qmd:99–111` distinguishes objection, analysis, response, and status; Open means inquiry, not established refutation. `critiques/adjudication-summary.md:12` expressly says Responded does not mean resolved. Consequently, a mistaken objection retained for transparency is **not** evidence that the site's current scientific framework endorses that objection. This report separates current response/defense assertions from counterarguments to preserved objections. It does not propose deleting the historical record or silently changing protected adjudication status.

Several records already perform this separation well: `lie_bracket_formalism_overreach.md`, `dimensional_inconsistency_dcr.md`, `planar_dcr_blindness.md`, `precision_vs_gross_control.md`, `intermediate_axis_fallacy.md`, `misattribution_of_stability_gravity.md`, `hard_constraint_fallacy.md`, `validation_dimensionality_gap.md`, and `strokes_gained_non_ergodic.md` explain corrections to their own earlier arguments. Those withdrawn claims are not counted again as new current scientific defects.

## Current Response and Defense Findings

### CQ-01: The Impact Defense Confuses Lack of New Neural Feedback With Zero Mechanical Input Influence

**Severity:** Medium. **Confidence:** High. **Source:** `critiques/04_impact_evasion.md:20–26`, specifically the **Defense: Theory of Delivery** statement “Once contact is made, the golfer has no further control authority (`u` cannot influence the ball during 400 microseconds). The outcome is deterministic based on the state” immediately before impact.

This is a defense assertion, not merely the original archived objection. A short contact interval can make new sensorimotor corrections unavailable and some applied-load effects small; it does not make all existing applied forces and moments identically zero in the contact balance. In a finite-duration model, a maintained generalized torque, grip wrench or shaft load contributes impulse over the interval. A scalar mass driven by constant force F over duration delta_t has velocity increment `F*delta_t/m`, nonzero for finite duration. In a coupled contact model that changes the head motion/contact force and potentially the ball output. How large that change is requires the actual model.

A rigid instantaneous-reset approximation can neglect bounded actuator impulses and use a pre-impact state and fixed parameters to determine the reset. That is a declared limiting model, not proof that the physical golfer's inputs have no influence over finite contact. Even then, material/contact parameters and ball state must be included; the golfer–club pre-impact state alone is not necessarily sufficient.

**Correction:** Say that contact is too brief for a newly sensed voluntary correction under the chosen latency model, and state whether bounded applied impulses are neglected by an instantaneous impact approximation. Refer finite-duration input sensitivity to the impact-interval model. Do not infer an exact zero effect from a timing comparison. This does not claim that such effects are large in real golf.

### CQ-02: The Static-Fallacy Response Endorses an Unsupported “Noise Floor” Conclusion

**Severity:** Medium. **Confidence:** High. **Source:** `critiques/static_fallacy_zvcf.md:46–49`, **Framework Response & Resolution / Concurrence**, says the critique correctly observed that static gravity/configuration droop in a high-speed downswing is “at the noise floor of the dynamics.”

The original critique's comparison of gravitational acceleration with centripetal acceleration does not prove this. They act in different directions and roles. For an ideal pendulum with a rigid massless rod, no actuator and length L, arbitrarily large angular speed gives large radial acceleration `L*omega²`; tangential angular acceleration remains `-g*sin(theta)/L`. Gravity supplies the entire tangential acceleration in that example, independent of how large the radial acceleration becomes. An axial spring force or gravity projection may likewise be consequential for a selected output even when a different component has much larger magnitude.

Calling a term a noise-floor effect additionally requires a declared measurement or numerical noise budget, output, units and uncertainty. None is supplied in the concurrence paragraph. The later correction of ZVCF terminology does not establish that old static-bias calculations were universally useless or below noise.

**Correction:** Retain the distinction between control-only ZVCF and static bias, but withdraw the blanket concurrence about negligible gravity. Assess relative importance in matched generalized/output components with a documented uncertainty budget. This finding does not assert that gravity dominates a particular measured downswing.

### CQ-03: The Normative-Ambiguity Adjudication Still Calls High Passive Drift Necessary for Ball Speed

**Severity:** Medium. **Confidence:** High. **Source:** `critiques/normative_ambiguity_drift.md:56–61`, **Editorial Adjudication and Evidence Boundaries**, says the critique “correctly identifies that high passive drift is necessary for ball speed.”

With the corrected site definition, DCR compares acceleration terms, not speed. No general necessity follows. A double-integrator coordinate with `qdd=u`, zero drift acceleration, and positive torque-driven acceleration can acquire arbitrarily large velocity within its declared bounds and available duration. A pre-accelerated coordinate can also move fast at an instant with zero drift acceleration. This is a mathematical counterexample to the universal mechanical statement, not a realistic golfer model or a claim that passive effects are absent from golf.

If “drift” instead means the full state vector field, its kinematic velocity block is nonzero whenever the body moves. That would be a different, largely tautological statement and must not be conflated with the acceleration-space ratio the same paragraph discusses.

**Correction:** Say passive mechanics can contribute to specified tasks and may be exploited under a declared model; do not call high drift necessary for ball speed without an explicit model, bounds and theorem or data. Preserve the adjudication's valid rejection of “free energy,” psychological flow inference and undeclared metrics.

### CQ-04: Present-Tense Status Text Still Describes Derivation Omissions That the Current Source Has Repaired

**Severity:** Medium, evidence/version communication. **Confidence:** High. **Sources:** `critiques/tip_mass_omission.md`, especially **Adjudication Scope and Next Validation Gate**; `critiques/flaccid_drift_contradiction.md:10–13`; corresponding rows in `critiques/adjudication-summary.md`.

The tip-mass record's status section says Part 1 and Appendix B “currently omit” head mass/inertia and calls integration of those terms the next gate. The generated Responded row likewise says the complete integrals and boundary conditions remain open. However:

- `articles/theory-part1.qmd:316–333` explicitly adds head COM translation, rotary inertia, offset kinematics and their mass-matrix terms.
- `articles/theory-part4.qmd:144–174` explicitly includes tip mass and rotary-inertia kinetic energy and derives dynamic tip-force/moment conditions.
- `articles/theory-part1.qmd:408–412` explicitly retains passive joint load `tau_pas`, contradicting the flaccid record's unqualified present-tense statement that it is excluded.

This establishes a mismatch between current source and the status/prose, not that the underlying physical or verification questions are fully resolved. In particular, the modal benchmark has independent remaining defects in `theory.md` TH-01/TH-02. Nor is Open status itself false: the protected process can legitimately remain incomplete after a source repair.

**Correction:** Pin the original objections to the source revision they concern; describe which algebraic changes are now present and which validation/adjudication gates remain. Update canonical status inputs through the governed workflow and regenerate, rather than hand-editing generated tables. Do not convert “source has changed” into “empirically validated.”

## Counterarguments to Preserved Objections: Do Not Count These as Current Framework Endorsements

The following technical premises are false or overgeneralized as written. They merit a response or historical annotation if the records are retained; their appearance in an Open critique is not proof the main articles endorse them.

### O-01: Omitting Drag Is Not a Second-Law Violation

`critiques/02_aerodynamics.md:19` says ignoring drag violates the Second Law. A declared conservative idealization can conserve mechanical energy and have zero entropy production; the Second Law does not require every reduced mechanical model to include positive drag. The real question is approximation error for the output and conditions, and whether omitted drag biases inverse-dynamics attribution. The critique's own later statement that state-dependent drag preserves control-affinity is correct.

The 7.5 N calculation with rho=1.2, v=50 and CDA=.005 is arithmetically correct. Its 22.5 J work estimate requires maintaining the assumed speed/drag along the full 3 m path; it is a conditional constant-force example, not a measured downswing loss.

### O-02: Coulomb Friction Does Not Necessarily Destroy Control-Affinity

`critiques/coulomb_friction_violation.md:12–24` asserts that input-dependent normal load and dry friction necessarily make the dynamics nonaffine. In a fixed sliding mode let `N=N0+alpha*u` with positive N throughout the declared input interval, and fixed slip sign s. Then

```text
m*v_dot = u - mu*(N0+alpha*u)*s
        = -mu*N0*s + (1-mu*alpha*s)*u.
```

This is exactly control-affine even though friction depends on input. Fixed state-only Coulomb load is an even simpler example. Sticking, slip reversal, nonlinear normal-load dependence and mode changes need separate nonsmooth/contact analysis. The valid critique is that an assumed bias inventory and contact solve must be stated, not that only viscous damping permits affine dynamics. Current `theory-part3.qmd` already makes this distinction.

### O-03: Variable Stiffness and Scheduled Parameters Do Not Automatically Destroy Affinity

`critiques/input_dependent_boundary_conditions.md:10–24` says a variable-impedance grip necessarily destroys affinity; `critiques/stiffness_pulse_paradox.md:12` treats a time-varying stiffness schedule correlated with strategy as proof of nonzero instantaneous input derivative.

For `m*qdd=-k0*q-c*v+u_force-u_stiffness*q`, fixed-state acceleration is affine in both declared inputs. A prescribed schedule k(t) gives a time-dependent drift; augmenting a clock makes the description autonomous if desired. Prior selection of that schedule is not the same derivative operation as changing the present declared torque at fixed state/time. Scheduled stiffness has an energy-changing port `0.5*k_dot*q²`, and retaining versus removing it defines different interventions; those are real concerns.

Changing an assumed modal basis does not force every physical implementation to use an input-dependent mass matrix: a fixed spatial/basis discretization can retain compliance in force laws. If a genuine input-dependent mass matrix exists, inversion must be examined; affinity is generally at risk but not logically impossible in every case. Model compatibility, actuation physiology and energy accounting should be investigated separately from this incorrect universal claim.

### O-04: Zero Net Torque Does Not Imply Flaccidity or Prohibit High Stiffness

`critiques/01_muscle_physiology.md:27–29,44–45`, `03_neuromuscular_control.md`'s **Zero Torque Impossibility**, `the_effective_plant_fallacy.md` and its bibliography concept map at line 24 conflate net driving torque with all muscle force/activation. Balanced antagonists can have nonzero tensile forces and local restoring stiffness while their net torque is zero. An elementary local pair has torques `tau1=r*(F0-k*r*q)` and `tau2=-r*(F0+k*r*q)`. At q=0 their sum is zero, while `-d(tau1+tau2)/dq=2*k*r²>0` and both tensions are positive nearby.

This does not prove that a real golfer can maintain an arbitrarily chosen constant impedance throughout any zero-net-torque branch, nor make co-contraction metabolically free. It refutes the blanket impossibility. A torque-level intervention and zero excitation are distinct; canonical theory now says so. Henneman's recruitment principle does not imply that opposing joint moments cannot cancel.

### O-05: Proposed Remedy Overstates What Internal Forces Cannot Do

`critiques/intentional_constraint_collapse.md`'s final proposed inline addition says internal forces do no work on the club COM “(orthogonality).” Opposite internal forces have zero total system force and, for ideal coincident attachments, cancel in whole-system interface power. A force on the club can nevertheless do work on its COM or segment; its counterpart does opposite work on the other body. For a 100 N force parallel to club COM velocity 4 m/s, its translational power is 400 W. A pure self-equilibrated load on one rigid club is a narrower case with zero resultant wrench. State which case is meant. This is a questionable proposed edit in a retained critique, not a repair implemented by this review.

## Existing-Response Checks and Overlap

- `geometric_stiffness_omission.md`'s response claims independent quadrature verification of the now-resolved benchmark. That overlaps directly with TH-01/TH-02: the main angular stiffening sign is not refuted, but the claimed complete placement/bias verification is defective. This is one shared issue, not a separate new count.
- `lie_bracket_formalism_overreach.md`'s adjudication correctly distinguishes acceleration input rank n from full-state dimension 2n and uses the double integrator to reject its earlier “Lie brackets are irrelevant” overclaim. Constant drift translates a reachable set without universally shrinking volume.
- `dimensional_inconsistency_dcr.md`'s response correctly distinguishes force and acceleration metrics. For M=diag(1,10), forces (1,1) and (1,0) have unweighted ratio sqrt(2), while their acceleration ratio is sqrt(1.01).
- `precision_vs_gross_control.md` correctly withdraws the inference of speed percentage from an acceleration ratio. Its earlier constant-acceleration angle arithmetic is valid for the stipulated scalar experiment, but does not alone model a coupled face-at-contact output.
- `intermediate_axis_fallacy.md`, `misattribution_of_stability_gravity.md`, `hard_constraint_fallacy.md` and `validation_dimensionality_gap.md` explicitly withdraw earlier overgeneralizations and retain bounded mechanical/evidence questions. No additional confirmed equation defect was established in this screening.
- `strokes_gained_non_ergodic.md`'s corrected telescoping identity is algebraically correct and requires neither stationarity nor Markov dynamics. Its distinction between accounting, prediction and intervention is preserved.
- `ztcf_identifiability.md`'s original worked narrative mixes inverse-dynamics applied torque with resultant load. The canonical articles now explicitly distinguish `Ma+h` from `Ma`; preserve the historical concern about model mismatch but use the corrected balance when responding.

## Inventory and Coverage

The following 40 Markdown files were screened for technical claims, equations, status language and bibliographic concept maps. Original-objection and response sections were distinguished. Bibliographic metadata and reading-path assertions were screened locally; the actual papers and all author/year/DOI fields were **not** independently authenticated in this lane.

```text
critiques/01_muscle_physiology.md
critiques/02_aerodynamics.md
critiques/03_neuromuscular_control.md
critiques/04_impact_evasion.md
critiques/adjudication-summary.md
critiques/control_causality_vs_mechanical.md
critiques/coulomb_friction_violation.md
critiques/dimensional_inconsistency_dcr.md
critiques/double_pendulum_energy_blindness.md
critiques/drift_superposition.md
critiques/flaccid_drift_contradiction.md
critiques/geometric_stiffness_omission.md
critiques/hard_constraint_fallacy.md
critiques/input_dependent_boundary_conditions.md
critiques/intentional_constraint_collapse.md
critiques/intermediate_axis_fallacy.md
critiques/lie_bracket_formalism_overreach.md
critiques/misattribution_of_stability_gravity.md
critiques/normative_ambiguity_drift-bibliography.md
critiques/normative_ambiguity_drift.md
critiques/nullspace_interpretation.md
critiques/parameter_causality_leakage.md
critiques/passive_active_boundary_ambiguity.md
critiques/passive_overshoot_artifact.md
critiques/planar_dcr_blindness.md
critiques/precision_vs_gross_control-bibliography.md
critiques/precision_vs_gross_control.md
critiques/sequencing_lie_bracket_fallacy.md
critiques/simulation_tautology.md
critiques/static_fallacy_zvcf.md
critiques/stiffness_pulse_paradox.md
critiques/stretch_shortening_blindspot.md
critiques/strokes_gained_non_ergodic.md
critiques/teleological_blindness.md
critiques/the_effective_plant_fallacy-bibliography.md
critiques/the_effective_plant_fallacy.md
critiques/tip_mass_omission.md
critiques/validation_dimensionality_gap.md
critiques/ztcf_identifiability.md
reports/scientific-claim-audit.md
```

`reports/scientific-claim-audit.md` contains generated route/evidence inventory tables, not an additional physical derivation. Its Reviewed count is a registry state and cannot establish correctness of every equation; the opening text appropriately delegates claim/adjudication authority to the registries. No new independent mathematical defect was established there. Exact render membership and registry completeness are separately audited by the parent inventory/evidence lanes.

No live deployed-version comparison, full render, physical experiment, or bibliography-network validation was performed here. Counterexamples above are analytic and conditional; none is claimed as a measured magnitude in golfers. All source scientific content and generated status tables remain unchanged.
