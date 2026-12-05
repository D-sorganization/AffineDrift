# Lay Companion Physics and Mechanics Review: Chapters 01–15

Baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6`; date: 2026-12-02.
The public page `articles/proximal-distal-a-journey-through-the-swing.qmd`
includes these companion sources. Their exclusion from standalone render globs
does not exclude their text from the website. This supplement records full
source reading and bounded mathematical checks; it does not newly reproduce
the linked provider's archived simulation ensembles.

## Complete Source Coverage

All prose, equations, captions, evidence labels, reader labs and closing sections
were read. Truncated portions of combined tool outputs were reread separately.

| Source Under `articles/proximal_distal_companion/chapters/` | Lines |
|---|---:|
| `ch01_follow_the_energy.qmd` | 264 |
| `ch02_choose_the_system.qmd` | 325 |
| `ch03_state_snapshot.qmd` | 348 |
| `ch04_geometry_machine.qmd` | 327 |
| `ch05_speed_energy_power.qmd` | 247 |
| `ch06_constraints_push_back.qmd` | 372 |
| `ch07_one_pendulum_to_two.qmd` | 302 |
| `ch08_summation_of_speed.qmd` | 291 |
| `ch09_force_direction.qmd` | 390 |
| `ch10_force_work_motion.qmd` | 416 |
| `ch11_counterfactual_scissors.qmd` | 370 |
| `ch12_two_hands_one_wrench.qmd` | 441 |
| `ch13_negative_torque.qmd` | 283 |
| `ch14_arms_wrists_preload.qmd` | 382 |
| `ch15_shaft_memory.qmd` | 384 |

Total: 5,142 lines. Chapters 16–30 belong to the parallel biomechanics review.
Full source reading is broader than independently proving every cited result.

## LC-P01: “Gravity-Only” Table Row Omits Retained Static Loads

**Severity:** Low for this table's under-specification; potentially material if
implemented as an intervention. **Confidence:** High regarding the omitted
condition. **Relationship:** Additional locus of the static-passive-load issue
reported as TH-04 in `theory.md`, rather than a new independent physical mechanism.

**Location:** `articles/proximal_distal_companion/chapters/ch11_counterfactual_scissors.qmd:43`.

The taxonomy labels a comparison “Gravity-only static acceleration (not ZVCF)”
and specifies “Pose; velocity and control set to zero.” The preceding row
explicitly retains shaft elastic preload and gravity in drift. In this general
model setting, the listed operation alone does not isolate gravity: zero
velocity removes velocity-dependent loads, and zero declared control removes
that input, but static springs, retained activation, preload, other constant
loads and their reaction effects can remain.

**Counterexample:** In a vertical one-coordinate model with downward positive,
`m qddot = mg - k(q-q0) + u`, select `m=1 kg`, `k=100 N/m`, `q-q0=0.1 m`.
Setting velocity and control to zero gives `qddot=-0.19 m/s²`, whereas gravity
alone gives `+9.81 m/s²`. The pose was held fixed exactly as the table requests.

The table could reasonably intend a separate gravity-only model ablation. If
so, its middle column must name that operation; the surrounding general model
contract and the listed velocity/control changes do not supply it automatically.
This finding does not dispute the chapter's correctly qualified ZVCF control-only
row, copied-state comparisons or broader discussion of retained states.

**Correction:** Either rename the row “zero-velocity, zero-control acceleration”
and describe retained static loads, or explicitly suppress every non-gravitational
force/actuator contribution under a declared compatible reaction/contact solve.
Alternatively restrict the row to the rigid model containing only inertia,
velocity bias and gravity. Record which intervention is intended so independent
agents implement the same calculation.

## Positive Checks and Rejected Overclaims

### Energy and System Boundaries: Chapters 01–02

The worked club ledger balances `50+3-5-8=40 J` without treating shaft storage as
external supply. The supported two-mass actuator example gives `20 J` total
kinetic energy with `10 J` COM translation and `10 J` relative motion, while
stationary support work remains zero. Its COM pseudowork distinction is correct.
The sliding-contact powers `-20+8=-12 W` need a dissipative account and are not
incorrectly canceled merely because forces are opposite.

Wrench reference transport preserves power when both moment and point velocity
are transported; changing observer instead gives `P'=P-R dot U`. The axial
self-equilibrated force pair's `2 W` deformation power correctly shows why a net
rigid wrench cannot encode arbitrary flexible contact power.

### State, Geometry and Constraints: Chapters 03–04 and 06–07

The nonunique `xdot=sqrt(x)` example correctly limits deterministic future claims
to well-posed models. Opposite velocities preserve the quadratic inertial bias
while reversing momentum and fixed-torque power in the declared model class.
The text properly distinguishes a finite-dimensional lag from pure delay history.

The Jacobian example `diag(1,epsilon)` has opposite direct-velocity and direct-force
scalings; the page does not invert the force relation in the wrong direction.
Its mass-coupling example gives `(2/3,-1/3)`. Common/differential hand forces have
consistent trail-minus-lead separation signs and include the offset resultant
moment where needed.

The constraint saddle system and circle-feasibility example are correct. At the
top of its circle, `lambda=mg-mv²/r` gives `+17.62 N` at `1 m/s` and `-12.38 N`
at `4 m/s`; the former requires a bilateral guide rather than a tensile cord.
The moving-guide example's applied and reaction powers sum to the kinetic-energy
rate. Redundant multiplier nonuniqueness is appropriately distinguished from
unique acceleration and from incomplete inverse observations.

The two-link coordinate transformation preserves actuator power: its example
is `18 W`, whereas multiplying actuator labels by the two absolute rates gives
the incorrect `26 W`. The moving-hand moment equation retains `m r_G/H cross a_H`.
The example with `m=2`, `I_G=0.5`, one-metre COM offset and upward hand acceleration
correctly gives angular acceleration `-0.8 rad/s²`, hand force `0.4 N`, and
`1.2 W` at the specified hand velocity. The inelastic lock example's equal rates
`2/3` and energy reduction from `1` to `2/3` are consistent with its inertia.

### Motion, Speed and Work: Chapters 05 and 08–10

Chapter 05's rod endpoint speeds up while total kinetic energy decreases in its
manufactured example: center deceleration and rotational acceleration give
`Kdot=-1 W`, while the selected endpoint's speed derivative is `+1 m/s²`.
The flexible-club/head-only ledgers preserve `13 J` total gain and correctly
separate `16 J` head gain from `-3 J` shaft change.

Chapter 08 uses absolute club angular velocity in rigid transport, correctly
recovering `(-5,2) m/s`. Its opposing velocity contributions have signed speed
projections summing to `sqrt(13)` rather than a sum of magnitudes; the energy
cross term is `-10 J`. Its angular-speed-peak example correctly permits a nonzero
angular-acceleration vector orthogonal to angular velocity.

Chapter 09's moment signs, differential-force decomposition, bounded-force
zero-separation control and sensor-axis leakage example are consistent. A one-degree
misalignment can reverse the inferred small transverse component without a real
force reversal. Chapter 10 distinguishes its scalar projected impulse objective
from vector momentum impulse and retains residual generalized power in its
rank-deficient hand-force mapping. Neither chapter presents coordinate inertial
terms as independent energy supplies.

### Counterfactuals and Bilateral Wrenches: Chapters 11–13

Except for LC-P01's gravity-only taxonomy condition, the intervention distinctions
are explicit. The nonlinear torque law `tau=3(u1+u2)²` with inertia `2` gives
the printed overlapping single-removal effects and finite-versus-derivative
contrast. The geometry controls reverse only the specified differential term;
they do not automatically reverse the complete wrench.

Two distinct spatial point-force contacts have rank five and an axial null mode;
two arbitrary six-component contact wrenches leave a six-dimensional null family.
The text correctly limits these unconstrained linear dimensions when friction
and admissibility are imposed. It distinguishes native engine transport checks
from independent native contact/integration validation.

The negative-moment example separates club, arm and joint power as `-6`, `+10`
and `+4 W`. Its changed-reference wrench example yields `14 W` at both points
despite a moment-sign reversal. Negative projected moment, negative power,
persistence and performance are kept as separate claims.

### Preload and Shaft Memory: Chapters 14–15

The dead-zone/lag model explicitly states both channel time constants, finite
preparation, tracking-score units and numerical settings. The zero-dead-zone
sum reduction depends on equal channel time constants; unequal constants give
the correctly stated nonzero difference of exponentials. Net zero moment is
not confused with zero antagonistic stiffness.

The shaft port decomposition counts deformation power once. Its whole-club
storage is distinguished from head-only boundary work and rigid-modal kinetic
cross terms. Its reported shaft-atlas speed interval is explicitly a grip-origin
translation-rate observable, rather than incorrectly being called impact
clubhead speed. It openly reports both signs, post-selection rules and a distinct
forward-modal baseline failing its small-deflection screen. Those already disclosed
limitations are not new unresolved findings.

## Tests and Remaining Evidence Limits

The bounded four-file companion/wrench/preload pytest suite passed all 46 tests
using `/workspace/review-venv/bin/python` with `-q --no-cov`: companion contract,
companion5609, two-hand wrench review and preload review. It tests selected math and content contracts, not all 15 chapters'
external numerical histories.

The linked archived outcomes, provider source hashes, sensor-qualification arrays,
preload trajectory quadrature, modal atlases and cited human papers were not
all independently regenerated or retrieved by this supplement. Archived-output
arithmetic and freshly integrated dynamics remain different evidence levels.
The source generally states that distinction carefully. The full deployment,
figure bytes, complete PDF equivalence and actual human interventions remain
outside this supplement's executed checks.
