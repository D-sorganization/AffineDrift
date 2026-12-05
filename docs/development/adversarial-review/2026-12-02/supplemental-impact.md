# Supplemental Impact, Scoring, and Superposition Review

Baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6`. Review date: 2026-12-02.
This supplement records additional source reading beyond `golf-physics.md`.
No new confirmed technical defect was established in the material below.
That conclusion is bounded by the stated checks and retrieval limits; it is not
an endorsement of every cited paper or of live deployed behavior.

## Exact Coverage

| File | Depth |
|---|---|
| `articles/strokes-gained-limitations.qmd` (382 lines) | Full source reading, including equations, numerical counterexamples, category accounting, causal-inference qualifications and source-reading boundaries. |
| `articles/superposition.qmd` (1,219 lines) | Full source reading across sequential sections; fixed-state affine identity, force mapping, constrained solve, body-frame dynamics, spatial inertia, 2R model and finite-time caveats checked. |
| `articles/impact-optimality-and-model-limits.qmd` (533 lines) | Full source reading; instantaneous energy optimum and distributed-inertia bracket independently algebraically checked; historical optimization tables treated as reported, not re-executed. |
| `articles/_includes/impact-acoustics.qmd` (300 lines) | Full source reading; impedance, moving-support condensation, force-jump spectrum, modal response, acoustic boundary condition and perception distinctions inspected. |
| `articles/_includes/impact-research-program.qmd` (118 lines) | Full source reading; tiered model status, candidate-hypothesis qualification, verification and measurement requirements inspected. |
| `articles/reference-point-problem.qmd` (222 lines) | Full source reading; rigid velocity transport, direction/speed projections, closure derivative and instantaneous screw-radius calculation checked. |
| `articles/launch-monitor-vendor-reference.qmd` (478 lines) | Additional source survey: opening kinematics, frame mapping, vendor-definition boundaries, agreement/ICC discussion, spin-loft identity and import-contract limitations. Some intermediate vendor catalogue text was truncated in the tool output; no full-line-coverage claim for this file. |

This adds 2,774 lines of full-source reading across the six principal source files,
plus the bounded vendor-reference survey. Line counts describe the inspected
baseline and are not a count of independently proved claims.

## Positive Mathematical Checks

### Strokes-Gained Accounting and Inference

At `articles/strokes-gained-limitations.qmd:62`, the per-transition definition
`g_t = B(s_t) - c_t - B(s_{t+1})` telescopes to `B(s_0) - C` for a complete hole
with zero terminal benchmark. The worked penalty example is consistent:
`(0.4, -0.7, 0.5)` sums to `0.2 = 4.2 - 4`.

The category-boundary derivation correctly cancels the benchmark at the first
putt: approach credit plus putting credit equals initial benchmark minus the
approach cost minus the player's expected continuation cost. Consequently the
stated category changes `b_B`, `b_i - b_B`, and total `b_i` are consistent.
The article explicitly requires the putting sequence to remain on the green,
and provides the appropriate warning for other category sequences.

The two exponential make curves give marginal remaining-score slopes
`0.3 exp(-0.3 x)` and `1.2 exp(-1.2 x)`. Equality gives
`x = log(4)/0.9`, matching the printed `1.5403 m`. Thus the counterexample to a
universal greater proximity benefit for weaker putters is mathematically sound
within its explicitly simplified two-putt model.

The intervention decomposition correctly separates immediate cost, altered
next-state distribution and changed continuation value. Its numerical example
satisfies `-0.10 + 0.125 + 0.175 = 0.20`. The mixture derivative includes the
changing-composition term; the displayed example yields `0.15 + 0.13 = 0.28`.
The Jensen argument states a sufficient conditional mean-preserving-spread
condition rather than inferring convex order from variance alone.

These are accounting/model identities. The article consistently separates them
from identification of a training effect, calibrated golfer predictions and
experimental evidence. No empirical golfer dataset was newly analyzed here.

### Superposition With Constraints and Spatial Mechanics

The article's central relation is correctly affine:
`F_x(u1+u2) = F_x(u1) + F_x(u2) - F_x(0)`. It counts the baseline once and
requires one complete fixed state and one contact mode.

For `M a + h = B u + J^T lambda` and `J a = -gamma`, elimination gives

```text
A = J M^-1 J^T
W = M^-1 - M^-1 J^T A^-1 J M^-1
a0 = -W h - M^-1 J^T A^-1 gamma
a = a0 + W B u.
```

The printed formulas and regularity conditions agree with that elimination.
The bead example correctly retains centripetal acceleration in the total
acceleration while input differences lie in the constraint tangent.

The body-frame free-body translation equation includes the required transport
term `omega × v_B`. Its spatial-inertia block signs are consistent with the
physical energy identity `v_COM = v_O + omega × c`. The stated force cross-product
operator and fixed-state wrench increments are compatible with that convention.
The 2R arm includes both COM translation and COM rotational inertia; for two
unit uniform rods at alignment it correctly gives `M11 = 8/3`, `M12 = 5/6`,
`M22 = 1/3`.

The article already limits physiological interpretation, distinguishes torque
from excitation, treats feasibility separately from algebraic linearity, and
rejects unqualified finite-trajectory addition. Those existing limitations are
not counted as unresolved findings.

### Energy-Optimality Bound and Model Reduction

For positive-definite `M`, fixed energy `qdot^T M qdot = 2E` and signed output
`c^T qdot`, the displayed Cauchy–Schwarz bound and maximizing rate are correct.
At collinearity the proximal component of `M^-1 c` is

```text
L1 [I2 - m2 r2 (L2-r2)] / det(M),
det(M) = A (I2 + m2 r2²) + m2 L1² I2.
```

The point-head limit makes the bracket zero, supporting the special zero-hand-rate
result. Distributed mass can make it negative. For mass entirely within the
specified axial segment, the bracket equals `-integral s(L2-s) dm <= 0`.
These derivations support the restricted statements in the article, not a claim
that reachable human swing trajectories achieve that instantaneous bound.

Matching `delta/L2²` as an equivalent tip mass preserves the distal diagonal
inertia but generally fails to preserve the coupling `mu`. The article explicitly
retains this distinction and warns that solver failure is not an infeasibility
certificate. Historical solver outputs and the reported newer Tools model remain
external reproducibility items; this review did not rerun them.

### Contact, Impedance, and Acoustic Claims

For the `exp(i omega t)` convention, spring–damper–mass impedance
`Z = c + i omega m + k/(i omega)` and the added structural dynamic-stiffness term
`i omega L_g^T Z L_g` have consistent force/reaction signs. Condensing the
illustrated intervening hand mass gives the stated `D_cc` and `D_cb`; they are
not generally negatives of one another when the hand mass is nonzero. The
article appropriately does not reuse a fixed-support one-port law as a complete
moving-support model.

The force-jump Fourier relation follows from a distributional derivative and
has the correct `i omega` factor under the declared transform. The text does
not confuse a finite force jump with an impulse, and qualifies spectral zeros,
window effects and the regularity requirements for the faster decay case.

The linear acoustic Neumann condition `partial_n p_hat = -i omega rho v_hat_n`
agrees with frequency-domain linear momentum for the stated outward normal and
harmonic convention. A contact-force spectrum is explicitly distinguished from
radiated pressure and from perceived sound quality. The research-program include
identifies candidate future hypotheses and physical/perceptual qualification;
it does not claim those measurements have occurred.

### Reference-Point Transport

The rigid transport identity, horizontal path derivative and closure-angle
rate are consistent with the declared Y-up frame. The 35 mm, 2,000 degrees/s,
120 mph example gives approximately `-1.305 degrees` of path change and a much
smaller second-order speed increase. The screw-radius expression removes axial
translation before dividing by angular speed, rather than using `speed/omega`
unconditionally. These checks support the page's bounded kinematic claims.

## Executed Verification

The following targeted suite completed successfully: 125 tests, all passed.

```bash
/workspace/review-venv/bin/python -m pytest \
  tests/test_superposition_chapter_rigor.py \
  tests/test_superposition_article_rigor.py \
  tests/test_strokes_gained_article_rigor.py \
  tests/test_impact_optimality_review.py \
  tests/test_impact_contact_rigor.py \
  tests/test_impact_chapter_review.py -q --no-cov
```

The suite includes independent Cartesian-energy, trajectory-reintegration,
constraint/energy, numerical-artifact and published-example checks. Passing
existing tests is corroboration within their coverage, not a substitute for the
source reading or experimental validation. Coverage was deliberately disabled
for this bounded selection; no full-project coverage or pre-push-gate claim is
made by this supplement.

## Uncompleted Validation

Primary literature, vendor documents, patent claims, historical solver artifacts,
external provider revisions and the live hosted website were not independently
revalidated in full. The supplement does not establish current commercial
implementations, legal freedom to operate, physical golf-ball contact parameters,
absolute radiated pressure, human auditory discrimination, causal training
benefits, or correctness of every possible input to linked software. The earlier
`golf-physics.md` findings remain separate and are not negated by these positive
checks.
