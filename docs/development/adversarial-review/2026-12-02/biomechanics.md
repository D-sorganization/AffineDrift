# Biomechanics, Wrist, and Forward-Matching Review

Review date: 2026-12-02. This report records findings, not source corrections.
Locations refer to the source checkout reviewed during this review. Severity is
based on likely technical consequences: high changes an inference or governing
formula, medium corrupts an example or omits a material validity condition, and
low is a bounded clarification. Confidence measures the diagnosis, not empirical
validation of the underlying research.

## Findings at a Glance

| ID | Severity | Confidence | Topic | Publication Status |
|---|---|---|---|---|
| BIO-01 | Medium | High | Hermite–Simpson example aliases exactly as the rejected trapezoid | Forward-matching manuscript, labeled local draft |
| BIO-02 | Medium | High | Posterior-information formula needs restrictions on nuisance priors | Forward-matching manuscript, labeled local draft |
| BIO-03 | Medium | High | Adding joint coordinates does not automatically enlarge muscle-force nullity | Explicitly unpublished article draft |
| BIO-04 | High | High | Muscle length-rate sign conflicts with the torque moment-arm convention | Explicitly unpublished article draft |
| BIO-05 | Medium | High | Conditional independence does not imply an unchanged marginal posterior | Forward-matching manuscript, labeled local draft |
| BIO-06 | Medium | High | ZMP validity flag does not establish feasible unilateral ground support | Available reference article |

The draft status of several sources materially limits their current public impact.
These should be treated as publication-gate findings rather than allegations that
all claims are currently presented as validated results.

## BIO-01: Whole-Period Hermite–Simpson Also Misses the Excursion

**Location:** `articles/forward_dynamics_matching/07_collocation.qmd:81`.

The example uses `xdot = sin(omega*t)` on `[0, 2*pi/omega]`. It correctly warns
that endpoint trapezoidal defects miss the interior excursion, but then says:
“Hermite–Simpson collocation at the period midpoint samples ±1 between nodes
and tracks the increment more closely.”

For a single whole-period interval, Hermite–Simpson samples the two endpoints
and the midpoint. Their derivative values are `sin(0) = sin(pi) = sin(2*pi) = 0`.
The compressed midpoint relation in lines 25–33 consequently permits endpoint
and midpoint states all equal to zero, with zero algebraic defects. The exact
midpoint state is `2/omega`. Changing to this rule alone does not fix the alias.

**Reproduction:** With `omega=1`, Python evaluation of
`2*pi/6*(sin(0)+4*sin(pi)+sin(2*pi))` gives `2.56e-16`, numerically zero;
the exact midpoint state is `2`. This check was executed during this review.

**Correction:** Specify two half-period intervals before claiming that their
midpoints sample `+1` and `-1`. In fact, each half-period Simpson increment has
magnitude `2*pi/(3*omega)`, versus exact `2/omega`; the error is about 4.72%.
Then explicitly retain the warning that a whole-period Hermite–Simpson interval
also misses the excursion. Add the whole-period case to the existing worked-example
reproducer when the source correction is implemented.

## BIO-02: Posterior Information Needs Explicit Nuisance-Prior Assumptions

**Locations:** `articles/forward_dynamics_matching/18_adaptive_design.qmd:96`
through line 121, especially the displayed posterior-information equation at
lines 117–118.

The chapter projects dimension sensitivities out of the *unregularized* nuisance
column space and defines data information as `Jtheta_tilde.T Jtheta_tilde`.
It then states `I_posterior = I_data + Lambda_prior`. The displayed outer penalty
`P_k(theta_s)` at lines 17–31 acts only on shared dimensions, so this formula is
valid for a restricted local linear-Gaussian calculation with unpenalized nuisance
variables. This is a missing-scope/generalization finding, not a demonstrated
algebraic error under that restricted formulation. It is correct only under
additional restrictions, such as unpenalized nuisance variables and an independent
prior only on the dimensions of interest. Earlier the fitting system includes
nuisance controls, camera parameters, and initial states; line 55 explicitly
discusses adding translation priors. Those variables commonly have
informative penalties or priors. A prior on nuisance variables changes how much
they can compensate for a geometry change.

**Counterexample:** Take one whitened residual `r = theta + zeta - y`, with
independent unit Gaussian priors on both scalar parameters. The data-only
projection removes the entire theta column, so the displayed recipe gives
posterior precision `0 + 1 = 1`. The joint posterior precision is

```text
H = [[2, 1],
     [1, 2]].
```

Eliminating zeta gives marginal precision `2 - 1*(1/2)*1 = 1.5`, and variance
`2/3`, whereas the displayed recipe gives variance `1`. These numbers were
checked with a standalone Python calculation during review.

**General correction:** Partition the full local joint precision/Hessian, including
all prior blocks, and use the Schur complement
`Htheta_theta - Htheta_zeta Hzetazeta^{-1} Hzeta_theta`. State the regularity,
rank and active-constraint assumptions. An equivalent regularized least-squares
calculation can augment the residual Jacobian with the prior rows *before*
eliminating nuisance directions. Preserve the useful distinction between data-only
identifiability and prior-supported posterior precision; do not identify the two.
A non-Gauss–Newton Hessian also includes residual-curvature terms, so label the
information approximation explicitly.

## BIO-03: More Coordinates Do Not Establish a Wider Muscle Null Space

**Location:**
`articles/same-motion-different-muscles/same-motion-different-muscles.qmd:128`.

The second enumerated result is headed “Adding degrees of freedom widened the
null space,” comparing 90-muscle models with 10 and 21 coordinates. The worse
EMG result is evidence of worse agreement in that comparison, not evidence of
an increased null-space dimension.

For a muscle moment-arm map `R` with `m=90` columns,
`dim ker R = 90 - rank R`. Under full row rank, the nullities are 80 and 69,
respectively: the opposite direction to the heading. If the 3D map were obtained
by adding independent torque rows to the planar map, its kernel would be a subset
of the planar kernel and could not widen. If the models are sufficiently different
that neither map contains the other's rows, coordinate counts alone cannot decide
the ranks; the asserted direction still does not follow.

**Correction:** Say that adding coordinates did not improve muscle agreement in
this benchmark. Remove the causal nullity claim unless moment-arm ranks or
singular spectra at comparable states are actually measured. Distinguish force
nullity from the dimension of the state/control search and from constrained,
nonnegative physiologically feasible force sets. This article is explicitly
`draft: true` at line 11 and calls itself unpublished at line 66.

## BIO-04: Muscle Moment-Arm and Length-Velocity Maps Have Opposite Signs

**Locations:**
`articles/same-motion-different-muscles/same-motion-different-muscles.qmd:90`
through line 96 defines `tau = R(q) f_m + tau_pass`; line 188 writes
`ldot_mt = R(q).T qdot`.

With positive tensile muscle force and the torque convention already chosen,
virtual work gives `tau.T qdot = -f_m.T ldot_mt`. Consequently
`R = -(partial l_mt / partial q).T` and
`ldot_mt = -R.T qdot`. The positive sign in line 188 is incompatible with that
same convention. A sign reversal changes the interpretation of lengthening
versus shortening, and hence absorbed versus generated fiber work.

**Counterexample:** For a scalar flexion coordinate, let a flexor shorten by
`l(q)=l0-r*q`, with positive `r`. A tensile force `f` produces positive flexion
torque `r*f`, so `R=r`. During positive flexion speed, actual length rate is
`-r*qdot`, while the printed equation predicts lengthening `+r*qdot`.

**Correction:** Define the moment-arm sign once and change the length-rate map
to the negative transpose under the existing torque definition. Also qualify the
claim that rigid tendon forces the contractile element to undergo the “full”
musculotendon velocity: pennation and pennation-angle evolution affect the relation
between fiber velocity and projected muscle length. A rigid tendon removes tendon
extension; it does not by itself set fiber velocity equal to whole-unit velocity.
Keep this finding separate from whether the cited benchmark used pennation.
The algebraic sign finding does not require checking the external preprint.
The site itself gives the consistent negative-transpose convention in
`articles/The_Physics_of_Golf/quarto/ch17_muscle_force_generation.qmd:353`
through line 364 and derives it in Chapter 16 at lines 87–117. This is also
a concrete cross-page inconsistency, not merely an unstated alternative convention.

## BIO-05: An Unobserved Correlated Parameter Can Learn Marginally

**Location:** `articles/forward_dynamics_matching/14_bayesian.qmd:77` through
line 83, especially “Its posterior remains its prior conditional on shared
parameters, so the data say nothing about it.”

The evidence-factorization argument is valid under the stated matched shared
priors. The final inference is too broad: conditional equality
`p(b2 | b1,eta,y) = p(b2 | b1,eta)` does not imply
`p(b2 | y) = p(b2)`. The displayed prior expressly permits dependence of b2 on
b1 and eta. Learning b1 changes the mixture over those conditional priors.

**Counterexample:** Let `(b1,b2)` have unit marginal variances and correlation
`rho=0.9`, and observe `y=b1+epsilon` with independent noise variance 1.
The likelihood contains no b2. Nevertheless,
`E[b2 | y] = rho*y/2` and
`Var(b2 | y) = 1-rho^2/2 = 0.595`, versus prior variance 1.
For positive damping, use correlated log-damping variables to obtain the same
counterexample while preserving positive physical parameters.

**Correction:** Say there is no *direct likelihood dependence* on b2 and its
*conditional* posterior is unchanged. If claiming its marginal remains its prior,
add prior independence of b2 from every likelihood-informed shared parameter.
Retain the valid no-automatic-Occam-penalty conclusion under the stated normalized
conditional prior and matched shared marginal prior.

## BIO-06: An In-Polygon ZMP Is Not a Contact-Feasibility Certificate

**Locations:** `articles/upstreamdrift-humanoid-balance.qmd:29` through line 59;
`is_valid` description at line 40 and denominator/normal-force discussion at
lines 44–56. Supplementary implementation inspected:
`/workspace/UpstreamDrift/src/robotics/locomotion/zmp_computer.py:188` through
line 222 in the currently available checkout.

The page accurately describes an implementation flag based on polygon membership
and supplied acceleration, but does not explain that this can be true with an
impossible unilateral ground reaction. The free-fall guard rejects only a small
*absolute* denominator; it does not reject negative total normal force. Flatness
alone also does not justify identifying a kinematically reconstructed ZMP with
measured foot CoP when additional external forces or moments are present.

**Algebraic counterexample:** Supply CoM `(0,0,1)`, acceleration `(0,0,-2*g)`,
zero angular-momentum rate, positive mass, and a support polygon containing the
origin. Then `d=-g`, computed horizontal ZMP is `(0,0)`, and the reported normal
force is `-m*g`. The point is in the support polygon and acceleration was supplied,
so the documented two flag conditions hold. A ground contact without adhesion
cannot supply the implied downward force. Tangential friction feasibility and
per-contact wrench constraints are also not implied by polygon membership.

**Correction:** Label the flag as an implementation check, explicitly require
positive normal support for physical interpretation, and list the external-load,
coplanar-support, and contact-model assumptions behind CoP/ZMP equivalence.
Explain that supplied acceleration can itself be erroneous. Keep the page's
existing warning that it does not certify hardware performance. No robot runtime
or hardware experiment was executed; this is an equation-level counterexample.
The supplementary checkout comparison does not establish exact parity to the
page's older pinned commit, so any code fix should first reproduce against that pin.

## Checks That Did Not Produce Findings

- The main wrist article explicitly distinguishes the ideal two-axis wrist from a
  supported Cardan driveshaft. Its reciprocal-axis calculation, input-dependent
  constrained reaction, moving-pivot inertia balance, face-yaw derivative, and
  frozen versus white torque-noise integration are internally consistent under
  the declared assumptions. The text expressly denies a demonstrated universal
  finger-versus-palm performance ranking; alleging one would be a false positive.
- The inverse-dynamics articles correctly distinguish net generalized inputs,
  bilateral force allocation, muscle recruitment, and physiological intent.
- The ideomotor article distinguishes prediction error from task error, drift
  from total input, and inference identities from neural implementation. Its
  Gaussian scalar posterior examples and pendulum torque units are consistent.
- The passive-distributed-control article states the difference between orbital
  attraction and equal-time contraction and explicitly accounts for energy ports.
- The proximal–distal main article's relative-angle mass matrix, Coriolis vector,
  vector speed composition, and gravity gradient are consistent with the declared
  fixed-hub planar model. The examined shoulder-rate chapter explicitly reports
  nonmonotonicity, matching-rule dependence, and lack of human validation.
- The whole-body-control reference already discloses a pending torque and hierarchy
  defect. Its displayed all-coordinate contact equality implies recovered torque
  zero when solved exactly. That is an important consequence of the disclosed
  formulation, but is not counted as a newly discovered defect in this report.

## Coverage and Remaining Work

This was a source-level technical review with selected independent algebraic and
numerical checks, not a complete empirical revalidation of every simulation.

Fully or substantially read: `articles/wrist-universal-joint.qmd`;
`articles/inverse-dynamics.qmd`; `articles/inverse-dynamics-inference.qmd`;
`articles/ideomotor-theory-and-predictive-brain.qmd`;
`articles/upstreamdrift-humanoid-balance.qmd`;
`articles/upstreamdrift-whole-body-control.qmd`;
`articles/same-motion-different-muscles/same-motion-different-muscles.qmd`;
`articles/forward_dynamics_matching/07_collocation.qmd`,
`14_bayesian.qmd`, `15_identifiability.qmd`, `18_adaptive_design.qmd`.

Selected sections read: `articles/passive-distributed-control.qmd:1` through 240;
`articles/proximal-distal-energy-transfer.qmd:100` through 260;
`articles/proximal_distal_energy_transfer/chapters/_ch05_two_hand_wrench.qmd:1`
through 170; shoulder-velocity chapter mechanisms, numerical results and matching
contracts via targeted searches;
`articles/forward_dynamics_matching/10_gradients.qmd:7` through 93 and
`20_latent_dynamics.qmd:20` through 58. Other forward-matching and proximal–distal
chapters were inventoried and searched selectively, not exhaustively adjudicated.

Not verified here: linked PDF/LaTeX companions, the entire 30-chapter lay companion,
all remaining monograph chapters, external biomedical papers/preprints, every
bibliography entry, native Simscape replay, empirical grip or EMG measurements,
all archived CSV/hash receipts, and the website's live deployed revision. Existing
caveats and reproducibility receipts are evidence of declared scope; they are not
independent confirmation that their underlying numerical results are correct.
Books and the Geometry of Motion/Physics of Golf chapter collections were assigned
to other reviewers and are outside this report's ownership.

## Suggested Follow-Up Order

1. Correct and add regression examples for BIO-01, BIO-02, and BIO-05 in the
   forward-matching manuscript and its existing example scripts.
2. Resolve BIO-03 and BIO-04 before publishing the same-motion draft; check all
   copied moment-arm conventions and energy-flow examples for the same sign issue.
3. Qualify the available ZMP reference and propose a separate UpstreamDrift
   feasibility-test change. Keep mathematical point construction separate from
   support validity and hardware safety claims.
4. Independently rerun all source receipts and compare manuscript/PDF companions
   before closing a claim that a monograph has been comprehensively validated.

## Additional Physics of Golf Sampling

At the physics reviewer's request, selected muscle and motor-control textbook
sections were inspected after the first checkpoint. These do not constitute a
complete read of the seven chapters. Sampled locations:

- Chapter 16, `ch16_muscle_to_joint_torques.qmd:77` through 155 and 250–340:
  moment-arm signs, virtual work, biarticular power, and constrained inverse force
  allocation are consistent; no new finding in those sections.
- Chapter 17, `ch17_muscle_force_generation.qmd:140` through 210, 302–367,
  and 405–461: Hill-curve slope matching and maximum-power calculation, fixed-height
  pennation power, moment-arm signs, and augmented activation-input affinity were
  checked algebraically. They support the correction in BIO-04.
- Chapter 24, `ch24_motor_control_brain.qmd:190` through 280 and 350–410:
  bounded input allocation, remaining-time impulse, event sensitivity and covariance
  equations were sampled. The qualification that delay alone does not determine
  stability is correctly retained.
- Chapter 25, `ch25_motor_learning.qmd:130` through 300 and equation-centered
  search of later sections: covariance examples, Gaussian reliability weighting,
  projectile scaling and scalar learning fixed-point/stability examples are
  internally consistent under their stated manufactured assumptions.
- Chapter 26, `ch26_remarkable_brain.qmd:130` through 250: the delayed first-order
  actuator's integrated angular response and moving-reference energy treatment
  were checked algebraically; their scope is appropriately distinguished from
  measured golf performance.
- Chapter 27, `ch27_passive_distributed_control.qmd:90` through 233 and 307–383
  via equation-centered search: mechanical passivity, moving-reference power, and
  equilibrium-versus-tracking stability assumptions were sampled. No new finding
  in the inspected equations.
- Chapter 18 was searched for inverse-dynamics/constraint formulas but not deeply
  adjudicated; no claim of full chapter coverage is made.

These checks did not rerun the textbook's figure generators, render its HTML, or
validate its physiological citations against full primary papers. A clean selected
example is evidence only about that example.
