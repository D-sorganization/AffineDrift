# Golf Physics, Impact, Flight, and Putting Review

Review date: 2026-12-02. Baseline inspected: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6`.
This is a source-level adversarial review, supplemented by numerical execution. It does
not certify the deployed website or constitute experimental validation of golf equipment.
Line references below refer to the inspected source, not this report.

## Findings Summary

| ID | Severity | Confidence | Finding |
|---|---|---|---|
| GP01 | Medium | High | The impact chapter incorrectly makes face curvature or tilted normal a prerequisite for gear-effect sidespin. |
| GP02 | Medium | High | Triple-pendulum symbols change between scalar COM distance, position vector, and inertial bias without a consistent conversion. |
| GP03 | Low | High | The worked impact example equates COM velocity change with a rotational contact-point contribution. |

No high-severity finding is established in this review slice. The modest finding count
reflects extensive existing qualification on the inspected pages; it does not establish
absence of other defects. The scope and uncompleted validation are explicit below.

## GP01: Flat Faces Can Produce Gear-Effect Sidespin

**Location:** `articles/The_Physics_of_Golf/quarto/ch28_impact_collision.qmd:129`,
with reinforcing wording at lines 159–160. The LaTeX companion has the same false
prerequisite at `articles/The_Physics_of_Golf/chapters/ch28_impact_collision.tex:131`.

**Claim:** “Gear-effect sidespin ... needs face bulge, roll, or friction coupled to a
 tilted normal.” The subsequent paragraph says bulge, roll, or tilted normal supply
the geometric bias.

**Why it is wrong:** The specially chosen example has zero COM-to-face depth, so
its normal impulse indeed creates no tangential contact motion. That special-case
conclusion is sound. It does not establish the stated list of necessary mechanisms.
A flat face with a normal parallel to incident COM velocity develops tangential
contact motion when an eccentric normal impulse produces head yaw and the contact
has nonzero COM-to-face depth. Neither face curvature nor initial oblique incidence
is necessary. Lines 148–152 themselves introduce precisely this missing depth.
The standalone `articles/impact-mechanics-and-ball-flight.qmd` Part III already
explains the correct normal–tangential coupling.

**Independent counterexample:** Use a right-handed frame with normal `n = x`,
lateral direction `y`, and vertical direction `z`. Let the head contact lever be
`r_c = d x + b y`, with a flat face and no initial head rotation. Its COM initially
moves at `V x`; the spherical ball is stationary and unspun. For ball inertia
`I_b = kappa m R²`, and principal head yaw inertia `I`, the planar contact
inverse-mass matrix has entries

```text
W_nn = 1/m + 1/M + b²/I
W_tt = (1 + 1/kappa)/m + 1/M + d²/I
W_nt = W_tn = -d b/I.
```

Normal restitution `w_n+ = -e w_n-` and tangential sticking `w_t+ = 0` imply

```text
J_n = (1+e) V / (W_nn - W_nt²/W_tt)
J_t = -W_nt J_n / W_tt
omega_ball,z = -J_t/(kappa m R).
```

For `m = 0.04593 kg`, `M = 0.2 kg`, `R = 0.021335 m`, `kappa = 0.4`,
`I = 0.00045 kg m²`, `d = 0.04 m`, `b = 0.02 m`, `V = 50 m/s`, and `e = 0.83`,
execution with Python's standard library gives

```text
W_nn = 27.661151026925033 kg^-1
W_tt = 84.75847303868206 kg^-1
W_nt = -1.777777777777778 kg^-1
J_n = 3.3123535505479094 N s
J_t = 0.06947539665585933 N s
J_t/J_n = 0.02097463196353757
omega_ball,z = -177.24824796524595 rad/s = -1692.5960890828126 rpm.
```

The nonzero lateral impulse and vertical spin are gear effect on a flat face with
untilted normal. The ratio is comfortably inside an assumed `mu = 0.2` friction
cone. This is a manufactured rigid-contact counterexample, not a prediction of a
real club's spin. With zero initial tangential slip, the same proportional reaction
can maintain ideal sticking as normal impulse accumulates. A time-resolved real
ball requires its own compliance law.

**Impact:** A reader implementing the chapter literally could suppress flat-face
gear effect or introduce unnecessary face curvature to obtain sidespin, contradicting
the site's more complete impact reference.

**Correction:** State that the zero-depth normal-only toy example has no tangential
coupling. Explain that COM-to-face depth plus eccentric contact can supply coupling
even for a flat face. Describe bulge/roll as modifying local normals and launch
compensation rather than being necessary for the existence of gear effect. Update
both QMD and LaTeX sources, then verify the published artifacts when regenerated.

**Suggested verification:** Compare a coupled contact solver at `d = 0` and
`d = 0.04 m`, holding normal, lateral strike offset, mass properties and incident
COM velocity fixed; check impulse, spin, energy and friction feasibility.

## GP02: Triple-Pendulum Notation Is Internally Contradictory

**Locations:** `articles/The_Physics_of_Golf/quarto/ch08_triple_pendulum.qmd:44`,
lines 81–89, 103–115, 120 and 212. The source mirror repeats the problem in
`articles/The_Physics_of_Golf/chapters/ch08_triple_pendulum.tex:25`, lines 51–54,
70–73 and 128.

**Evidence:**

- The setup defines scalar COM distances as `c_i` and uses them in the parallel-axis theorem.
- The COM-position derivation defines `r_i` as a two-dimensional position vector and
  differentiates it to obtain `J_i`.
- Potential energy uses `(r_i)_y`, requiring that vector meaning.
- Line 115 then declares that “COM distances are r_i throughout this chapter; c_i
  always means a bias component,” directly contradicting the setup and position derivation.
- Gravity and the expanded mass matrix use `r_i` as scalar COM distance.
- The numerical example returns to `c_i = L_i/2`, while the Christoffel formula
  subsequently uses `c_i` as an inertial-bias component.

**Why this is technical:** This is not merely a preferred naming style. A literal
substitution of the earlier vector `r_i` into `m_1 r_1 + (m_2+m_3)L_1` at line 120
adds a vector to a scalar. Reading the claim that `c_i` “always” denotes bias also
makes the numerical assignment of half-link lengths dimensionally incompatible:
bias has generalized-torque units whereas COM distances have length units.

The intended mechanics can be recovered by an experienced reader, and the printed
numerical matrices need not be wrong. This review does not claim they are. The
problem is that the chapter's advertised reproducible derivation does not maintain
one declared meaning for its inputs.

**Correction:** Use distinct notation throughout, for example scalar COM distance
`rho_i`, position vector `p_i(q)`, and bias component `c_i(q,v)`. Update setup,
Jacobian derivation, gravity and mass-matrix expansion, worked examples, and exercises
in both authoring formats. Alternatively retain the chapter's scalar `r_i`, rename
the position vector and change every COM-distance `c_i` accordingly.

**Suggested verification:** Re-derive the expanded matrix from the corrected
COM-Jacobian construction using the same numerical parameter object. Check dimensions
and compare its entries and gravity gradient at several configurations.

## GP03: COM and Rotational Contact Velocity Changes Are Equated

**Location:** `articles/The_Physics_of_Golf/quarto/ch28_impact_collision.qmd:129`.

**Claim:** `Delta v_c = Delta omega × r`. The chapter previously defines `v_c`
as head COM velocity and correctly gives `Delta v_c = -J n / M` at line 84.

**Independent check:** At frozen geometry the correct relation is

```text
Delta v_P = Delta v_c + Delta omega × r.
```

For the chapter's `r = 0.02 y`, `I_zz = 0.00045 kg m²`, and `M = 0.2 kg`,
normal impulse `J x` on the ball gives

```text
Delta v_c = -5 J x
Delta omega × r = -(0.02²/0.00045) J x = -0.8888889 J x.
```

The two terms point in the same direction but differ by a factor 5.625. Their sum
produces the chapter's correct inverse effective mass of approximately 5.8889 kg^-1.
Thus the effective-mass arithmetic is sound, but the intermediate velocity equality
is false under the chapter's own definitions.

**Correction:** Replace the left side with a named rotational contribution such as
`Delta v_P,rot`, or write the full contact-point change. Keep COM translation separate.
The LaTeX worked example already omits the incorrect equality, so this particular
notation defect is in the QMD text rather than necessarily both formats.

## Reproductions That Passed

The following checks were executed on the actual machine, not inferred from tests:

1. Executed the first Python fence in `articles/impact-mechanics-and-ball-flight.qmd`
   using NumPy. It reproduced impulse `(3.15422316, 0, 0.05995624) N s`, ball velocity
   `(68.67457351, 0, 1.30538291) m/s`, ball spin `(0, 152.96260968, 0) rad/s`, and
   energy change `-15.293550821082135 J`, consistent with the printed example.
2. Executed the complete Naruo flight fence in the same article using SciPy. It
   reproduced flight time `2.720636161208243 s`, carry `85.43193196615502 m`, final
   spin `184.2220334532005 rad/s`, Reynolds range `78135.73457770645–113866.66666666667`,
   and spin-ratio range `0.1117883385902368–0.14349715482678518`. The sampled domain
   assertion passed. This reproduces the computation, not its empirical applicability.
3. Independently computed GP01 using the planar inverse-mass equations above.
4. Checked impact effective-mass and spin geometry, putting slip-to-roll balances,
   the rolling-inertia factor, fixed-plane swing geometry, and the quadratic-drag
   pendulum energy reduction against their displayed derivations. No additional
   confirmed mathematical failure was identified in those inspected expressions.

The system interpreter supplied NumPy 2.3.5 and SciPy 1.17.0. Its initial pytest
invocation failed before collection because pytest was absent. After the parent
prepared `/workspace/review-venv`, this targeted command succeeded (96 collected
tests, all passed; coverage disabled for this deliberately bounded selection):

```bash
/workspace/review-venv/bin/python -m pytest \
  tests/test_impact_aerodynamics_rigor.py tests/test_putting_roll_rigor.py \
  tests/test_impact_vector_rigor.py tests/test_double_pendulum_chapter_rigor.py \
  tests/test_triple_pendulum_rigor.py tests/test_drag_physics_rigor.py \
  tests/test_swing_plane_launch_rigor.py -q --no-cov
```

Those tests include independent COM-assembly, RK4-refinement and energy checks;
they do not negate the prose/notation defects above. Full project gates are the
responsibility of the integrating review lane and are not claimed here.

## Additional Rotation-Tool Checks

The rotation converter's mathematical reference and `js/rotation-converter.js`
were read, together with the Python adapter and the paired reference's rotation
matrices, Euler extraction/rates, exponential Jacobian, quaternion and covariance
formulas. No additional confirmed defect was found in these inspected equations.
The scoped Python suite passed all 23 tests:

```bash
/workspace/review-venv/bin/python -m pytest \
  tests/test_rotation_representations_reference.py \
  tests/test_rotation_converter_widget.py \
  tests/test_rotation_reference_kinematics.py -q --no-cov
```

An additional Node execution generated 10,000 deterministic Euler-angle triples
`(0.013 i, 0.007 i, -0.009 i)` radians. For each, it converted the matrix through
quaternion, axis-angle, rotation vector and Euler representations and back. The
maximum absolute matrix-entry round-trip error was `1.3322676295501878e-15`.
This is a numerical consistency test, not a live-browser UI or WebGL test and
not an exhaustive floating-point-domain proof.

`resources/research-review-shaft-flexibility.qmd` and
`resources/research-review-interaction-forces.qmd` were read in full. They
explicitly identify incomplete review status and evidence limits; no unsupported
universal fitting claim was established there. The interaction-forces page's
76-player study and reported correlation were not independently re-extracted
from its primary paper in this pass.

The launch-monitor manuscript's `sections/09-accuracy.tex` was read in full and
`sections/03-impact-physics.tex` through its spin-axis section was inspected.
Its distinctions between median bias, centered research bands, ICC, detection
availability, agreement and reference accuracy are explicit. No new confirmed
formula error was identified in those inspected passages; the quoted primary
study statistics remain a literature-verification item.

## Coverage and Limits

The corpus is large. “Examined” below means source reading at the stated depth;
it does not mean every citation was opened or every equation independently derived.

| Source Group | Examination |
|---|---|
| `articles/impact-mechanics-and-ball-flight.qmd` | Detailed contact and geometry review; aerodynamic equations and complete flight example inspected/executed; closure-rate sections surveyed. |
| `articles/rotation-induced-spin.qmd` | Full source reading; finite-head and prescribed-surface derivations checked. |
| `articles/green-simulation.qmd` | Full source reading; rolling, event, stochastic and pinned-code limitation statements inspected. |
| `articles/putting-roll-models.qmd` | Detailed first-half slip/roll/calibration reading; capture model surveyed via companion and POG ch32. |
| `articles/shot-pattern-analysis.qmd` | Full source reading; generated scoring/exclusion tables inspected; PDF report extracted and abstract/methods surveyed. No 10.44-million-row regeneration. |
| `articles/technology-heavy-hit-impact-coupling.qmd` | Main text read; mobility, impulse, wave propagation and scaling arguments checked; included acoustics fragments not independently fully audited here. |
| `articles/technology-launch-monitors.qmd` | Structural/equation survey, radial-speed, phase, inference and identifiability claims inspected. Primary patent and vendor sources not independently revalidated in full. |
| `articles/Launch_Monitor_Technology_Review/sections/08-ball-flight-models.tex` | Full source reading; force, spin ratio, landing sensitivity and uncertainty formulas checked. |
| `articles/Launch_Monitor_Technology_Review/sections/04-radar-systems.tex` | Detailed first 160 lines: Doppler, phase ambiguity, spin harmonics and trajectory inversion. Remaining manuscript sections not fully audited here. |
| POG `ch03_double_pendulum.qmd` | Detailed derivation and worked-state review, with later chaos/projection sections surveyed. |
| POG `ch08_triple_pendulum.qmd` | Detailed setup, inertia, bias, release, energy and worked examples; notation issue confirmed against LaTeX. |
| POG `ch10_energy_transfer.qmd` | Whole-system balance, passive two-rod examples, impact energy and lag/release sections inspected (lines 1–190 and 300–510); no new confirmed defect. |
| POG `ch11_flexible_shaft.qmd` | Detailed base-motion, energy, stiffness and counterfactual reading. |
| POG `ch19_aerodynamic_drag.qmd` | Detailed drag, generalized power, pendulum and flight/environment reading. |
| POG `ch28_impact_collision.qmd` | Full source reading and numerical/dimensional checks; LaTeX compared for GP01/GP03. |
| POG `ch31_swing_plane_launch.qmd` | Detailed geometry, covariance, event and sensitivity reading; manufactured-surface section surveyed. |
| POG `ch32_putting.qmd` | Full source reading and analytical consistency checks. |

The theory reviewer separately examined POG chapters 05, 06, 07, 09 and 09b and
reported no new confirmed defects in their principal equations. The biomechanics
reviewer separately covers selected muscle/neural chapters. Those are parallel
review evidence, not a claim that this reviewer independently checked every page.

Outstanding scope includes remaining POG chapters not covered by those reviewers,
full LaTeX-to-QMD equivalence, figures' detailed data provenance, complete primary
literature and patent validation, live deployed HTML, all standalone vendor
reference pages and the rotation converter UI/visualization implementation, every shot-study dataset row and numerical convergence experiment.
The tracked POG PDF was text-extracted for inspection, but no current website link
to that PDF was established; its differences from source are therefore not asserted
as a deployed-website error.
