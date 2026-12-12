# Weaknesses — GRF Observability and Zero-Gravity Counterfactual (2026-12-11)

## Weakness: One Plate Under One Foot Is Reported as Closing the Lower Loop With No Check

### Summary of Concern

`@tbl-grf-headline` gives "One plate under one foot (6D)" the same "Lower-Loop
Unknowns Left: 0" as two plates, and the text says "All six channels were spent
on unknowns, so no check remains." Both statements are true only in the
equality-constraint sense. The unmeasured foot's wrench is not observed; it is
*computed* as whole-body Newton–Euler minus the measured foot, so it inherits
the entire whole-body residual. And the repository's own verification artifact
shows that inequality checks on the inferred foot do remain — and that whether
they fire depends on which foot is instrumented.

### Location

- **File/Document:** `articles/grf-observability-and-loop-decoupling.qmd`
- **Section:** Channel Accounting (`@sec-channel-accounting`), lines 152–163; Question 2, line 236
- **Claim or Equation:** "One plate under one foot … removes all 6 … All six channels were spent on unknowns, so no check remains."
- **Contradicting artifact:** `docs/development/grf-observability/nullspace-counts.json` → `detectors` (from `scripts/grf_observability/leak.py`, #5972)

### Nature of the Issue

- [x] Overgeneralization
- [x] Empirical insufficiency

### Why This Is a Problem

A reader designing a capture will take the table at face value: one plate is as
good as two for the lower loop, minus six checks. In golf the whole-body
residual is not small. The arms and club carry the largest segment
accelerations of the swing, and errors in segment inertia, marker-derived
accelerations and plate-to-lab registration are routinely several percent of
body weight in whole-body inverse dynamics. With one plate, all of that lands
on the inferred foot's wrench, and from there on every leg torque on that side.
"0 unknowns left" and "0 unknowns left plus 6 checks" are very different error
budgets, and the table presents them as the same count.

The "no check remains" sentence is also contradicted by `nullspace-counts.json`.
Its six one-foot detector cases show that the inferred foot's feasibility
conditions (`fz_nonnegative`, `cop_inside`, `friction_cone`) catch the injected
residual in **3 of 3** cases with the plate under the lead foot and **0 of 3**
with the plate under the trail foot. So one-sided checks survive, they are
useful, and their power depends on placement. The article mentions neither.

### Evidence / References

- `nullspace-counts.json` `detectors`: lead-plate rows trip at least one of Fz < 0, COP outside, or friction cone; all trail-plate rows pass every check.
- Riemer, R., Hsiao-Wecksler, E. T., & Zhang, X. (2008). Uncertainties in inverse dynamics solutions: A comprehensive analysis and an application to gait. *Gait & Posture*, 27(4), 578–588.
- Hicks, J. L., Uchida, T. K., Seth, A., Rajagopal, A., & Delp, S. L. (2015). Is my model good enough? Best practices for verification and validation of musculoskeletal models and simulations of movement. *J. Biomech. Eng.*, 137(2), 020905. (Residual-force magnitudes in whole-body ID.)
- Kuo, A. D. (1998). A least-squares estimation approach to improving the precision of inverse dynamics computations. *J. Biomech. Eng.*, 120(1), 148–159. (Why redundant equations matter.)

### Severity

- [x] Medium (argument tightening required)

### Suggested Remedies

- Split the table cell or add a footnote: "0 (inferred, carries the whole-body residual)" against "0 (measured)" for dual plates.
- Replace "no check remains" with "no equality check remains; the inferred foot's unilateral, center-of-pressure and friction limits remain as one-sided checks", and cite the #5972 detector result, including the lead/trail asymmetry.
- State a recommendation in the text: dual plates are the only layout that both closes the lower loop and checks it.

---

## Weakness: Address-Pose Contact Counts Applied to a Dynamic Swing

### Summary of Concern

The headline values 6 (3D) and 3 (planar) assume both feet in bilateral,
full-wrench contact at a regular configuration. The article states these
assumptions (lines 320–321) and treats "one foot unloaded" as a boundary case
(line 303). In a golf downswing that boundary is the normal state near impact:
the trail heel lifts and the trail foot drops to toe contact with little
vertical load, and the lead knee approaches full extension. The first changes
the foot contact model mid-swing (the `@tbl-grf-foot-models` row changes over
time). The second drives the lead-leg Jacobian toward a singular configuration,
where the "regular configuration" premise of `@eq-grf_loop_dimension` fails.

### Location

- **File/Document:** `articles/grf-observability-and-loop-decoupling.qmd`
- **Section:** Inequalities Bound the Family (lines 293–305); Assumptions and Verification Status (lines 318–327)
- **Claim or Equation:** key takeaway "up to 6 components in 3D and 3 in the plane"; "A sufficient condition for all six to appear as torques is six or more joints per leg" (line 210)

### Nature of the Issue

- [x] Unstated assumption (time-invariance of the contact model across the swing)
- [x] Overgeneralization

### Why This Is a Problem

A biomechanist will ask *when* in the swing the counts apply. The structural
counts are pointwise in time, and near impact, where most of the series'
interpretive claims sit, the trail foot is near the unilateral boundary and the
lead leg is near a kinematic singularity. Near the boundary, the bounded
"feasible range of a leg torque" that the article recommends reporting
(line 302) collapses quickly. Near the singularity the family keeps its
dimension in exact arithmetic but becomes badly conditioned, so an
inverse-dynamics solve there is noise-dominated. "Six joints per leg" is
sufficient only away from the knee-extension singularity, and the article does
not say so.

### Evidence / References

- Ball, K. A., & Best, R. J. (2007). Different centre of pressure patterns within the golf stroke I: Cluster analysis. *J. Sports Sci.*, 25(7), 757–770. (Trail-to-lead weight transfer; trail-foot unloading near impact.)
- Article line 303 already names the collapse; it is presented as an edge case, not the impact-phase norm.

### Severity

- [x] Medium (argument tightening required)

### Suggested Remedies

- Add a short "Through the Swing" paragraph: counts at address and top; the trail-foot transition to toe or line contact (the `@tbl-grf-foot-models` rows); the boundary collapse near impact.
- Qualify the six-joint sufficiency claim with "away from leg singularities (lead knee near full extension)", and recommend reporting the smallest singular value of $J_{LL}$ alongside any leg-torque range.

---

## Weakness: Zero-Gravity and Shaft-Preload "Invariants" Are Largely Definitional

### Summary of Concern

PR #6035 (for #5911) adds a `gravity` argument to `ztcf_trajectory`,
`modal_potential_energy`, and six "numerical invariant" tests that are said to
"pin the counterfactual decomposition used by the v2 bundle work". Three
problems:

1. **The shaft preload never enters a counterfactual.** `ztcf_trajectory`
   integrates `drift_acceleration`, which the docstring itself calls "the rigid
   three-link model" (`golf_model.py:219–227`). The modal coordinates are not in
   the state. `modal_potential_energy` is computed but nothing in `src/` or `js/`
   calls it. A "shaft preload invariant" for a counterfactual that has no shaft
   is not a statement about the decomposition.
2. **Two tests restate their subject.** `test_shaft_flex_preload_energy_matches_the_modal_stiffness`
   checks that $\tfrac12\eta^\mathsf T K\eta$ equals
   $\tfrac12\eta^\mathsf T K\eta$ and that a quadratic form's gradient is
   $K\eta$. `test_gravity_only_acceleration_is_a_pure_configuration_load`
   checks `drift_acceleration` against its own defining expression
   $-M^{-1}(C\dot q+g)$. `test_zero_gravity_counterfactual_from_rest_stays_at_rest`
   is satisfied by any integrator for an ODE whose right-hand side is
   identically zero at that state. These pass for any mass matrix or stiffness.
3. **The headline sentence is pointwise only.** The module docstring says
   "removing gravity may only remove the gravitational load". That is true of
   $\ddot q$ at a single state. Along a rollout the gravity and zero-gravity
   branches separate, so Coriolis and inertia terms evaluated on the two paths
   differ, and the zero-gravity ZTCF from a mid-downswing state is *not* the
   gravity ZTCF minus a gravity contribution. The superposition caveat that
   `critiques/drift_superposition.md` raises for drift and control applies
   equally to gravity and inertia here.

The two energy-conservation tests are real accuracy checks on the RK4 rollout
and should be kept.

### Location

- **File/Document:** `tests/test_counterfactual_numerical_invariants.py` lines 1–6, 31, 60, 76
- **File/Document:** `src/affine_control/golf_model.py` lines 219–227 (`drift_acceleration`), 258–275 (`ztcf_trajectory`), 303–321 (`modal_stiffness`, `modal_potential_energy`)
- **Claim or Equation:** "removing gravity may only remove the gravitational load, and the flexible-shaft preload energy must agree with the assembled modal stiffness"

### Nature of the Issue

- [x] Logical gap
- [x] Empirical insufficiency (tests cannot fail for a wrong model)
- [x] Terminological ambiguity ("preload", "invariant")

### Why This Is a Problem

When the v2 bundle (#5911) reports a gravity-attribution or shaft-preload
contribution, a reviewer will ask what verified it. The answer at present is
tests that cannot fail. "Elastic preload stored in the flexible shaft" is also a
physical claim for a stiffness built from prescribed, unit-unstated
`modal_frequencies = (40.0, 120.0)` with quadrature off-diagonals discarded
(`modal_stiffness` docstring: "not derived from one uniform-beam EI"). It is a
modal spring energy for an illustrative model, not shaft strain energy.

### Evidence / References

- `src/affine_control/golf_model.py:219–227`, docstring: "The separate shaft mass assembly cannot replace its mass matrix without also replacing the bias and augmenting the state…"
- `critiques/drift_superposition.md` (the existing in-repo critique of trajectory-level superposition).

### Severity

- [x] Medium (argument tightening required): no published number depends on it yet, but #5911 is building on it.

### Suggested Remedies

- Rename or re-scope: "zero-gravity branch (rigid model)" and "modal spring energy (illustrative)", and drop "preload" until the modal coordinates enter a rollout.
- Replace the definitional tests with falsifiable ones. Check `gravity_torque` (finite-difference) against a closed-form $\partial V/\partial q$. Check that the gravity and zero-gravity rollouts from the same mid-downswing state **differ** in their velocity-dependent loads after a few milliseconds, which pins the non-superposition explicitly. For the shaft, add an energy test on a coupled rigid-plus-modal rollout once one exists.
- State units for `modal_frequencies`. $K=m\omega^2$ implies rad/s; 40 rad/s ≈ 6.4 Hz is above a typical driver first mode (~4–5 Hz). Acceptable if illustrative, but say so.

---

## Weakness: Stale Evidence Paragraph and an Internal Panel as Authority

### Summary of Concern

Line 330 says the articulated-leg entries "were confirmed for this draft by a
generic-rank numerical check; the governed golden test … has not yet been run."
Two days later #5972 merged `scripts/grf_observability/` and
`nullspace-counts.json`, which the article never cites. That package is a
self-contained sympy re-derivation on **λ-only** selectors (`unknowns: 12,
ne_rank: 6`). It contains no leg joints and does not import UpstreamDrift. So
it verifies channel accounting (`@tbl-grf-headline`) but not the articulated-leg
claims (six-joint sufficiency, `@tbl-grf-foot-models`) that the paragraph says
are unverified. A reader cannot tell which table rows rest on which check.

Separately, lines 60–61 present agreement by "the fleet expert panel
`th_a48f2b9c13c0`" as support for the counts, and
`tests/test_grf_observability_article.py:22` pins that ID into the text.

### Location

- **File/Document:** `articles/grf-observability-and-loop-decoupling.qmd` lines 60–61, 329–331
- **File/Document:** `tests/test_grf_observability_article.py` line 22

### Nature of the Issue

- [x] Empirical insufficiency (verification provenance unclear per table)
- [x] Terminological ambiguity

### Why This Is a Problem

An internal AI panel thread ID is not a citable or inspectable source for an
outside reader. A hostile reviewer will read it as argument from authority, and
the sentence weakens a proof that does not need it. The stale "not yet run"
undersells verification that exists while leaving the genuinely unverified rows
unmarked.

### Severity

- [x] Low (clarification needed)

### Suggested Remedies

- Rewrite the evidence paragraph as a per-table ledger: `@tbl-grf-headline` → `scripts/grf_observability` (#5972); `@tbl-grf-fixture` → UpstreamDrift at the pinned commit; `@tbl-grf-foot-models` articulated rows → generic-rank only, golden test pending.
- Move the panel provenance to a development note or the change log; keep the correction ("one cell of the panel's table is corrected here") only if the panel table is published somewhere a reader can see.

---

## Weakness: "Compliance … Still No Ground-Reaction Signature"

### Summary of Concern

Line 326 says grip or tissue compliance "can create a kinematic signature of
grip squeeze, but still no ground-reaction signature." In a forward sense this
is false. If squeeze changes deformation, it changes segment positions and hence
the centre-of-mass trajectory, and the total ground wrench is
$\dot{\mathbf p}-m\mathbf g$ of that trajectory. The correct statement is
conditional: *given* the measured kinematics, ground reactions carry no
additional information about squeeze. The same conditioning is implicit in
line 291 ("tells us, through these equations, nothing about the hip torques").

### Location

- **File/Document:** `articles/grf-observability-and-loop-decoupling.qmd` lines 289–291, 326

### Nature of the Issue

- [x] Overgeneralization
- [x] Terminological ambiguity ("signature" without conditioning)

### Why This Is a Problem

A control theorist reading "no signature" will take it as an observability
statement about the forward system, which is the opposite of what holds under
compliance. The rigid-model claim is correct. Only the compliance bullet
extends it past where the argument reaches.

### Severity

- [x] Low (clarification needed)

### Suggested Remedies

- Reword: "… a kinematic signature of grip squeeze. Conditional on the measured kinematics, it adds no further ground-reaction information; any ground-reaction effect passes through the motion that is already measured."
