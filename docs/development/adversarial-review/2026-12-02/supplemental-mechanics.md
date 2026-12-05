# Supplemental Mechanics Review

## Scope and Result

Reviewed on 2026-12-02, source rather than live deployment. This supplements `technical-pages.md` and the other domain reports. The five assigned articles were read completely:

| Article | Source Lines | Depth |
|---|---:|---|
| `articles/calculation-framework-comparison/multibody-drift-control-v3.qmd` | 616 | Complete reading, mechanical derivations checked, published code executed, randomized independent checks |
| `articles/lagrangian-reference.qmd` | 420 | Complete reading, energy, coupling and constrained-motion examples independently recalculated |
| `articles/sources-of-nonlinearity.qmd` | 714 | Complete reading, published code executed, independent COM-energy/mass checks |
| `articles/nonlinear-control-insights.qmd` | 702 | Complete reading, two-rod braking values independently re-derived, controllability/bracket counterexamples checked |
| `articles/reference-point-problem.qmd` | 222 | Complete reading, rigid-point velocity and direction/speed numbers independently recalculated |

One additional P3 terminology inconsistency was confirmed. No new substantive mathematical error was established in the inspected derivations. That result is bounded by the checks below; it does not certify the articles, all citations, or their application to human movement.

## SM-01 — The Lagrangian Reference Reintroduces ZVCF for the Baseline It Just Distinguished

**Severity:** P3. **Confidence:** high. **Status:** confirmed notation inconsistency, related to the cross-site counterfactual terminology findings in the main reports.

**Location:** `articles/lagrangian-reference.qmd:360–388`.

At lines 360–365 the article explicitly defines the zero-velocity **baseline** acceleration, says it is “not abbreviated ZVCF,” and assigns it the symbol `a_ZVBL=-M^-1 h(z,0)` at zero input. Nevertheless:

- Line 375 calls this “that ZVCF reset”.
- Lines 384–387 describe its signed zero-input load and baseline acceleration while saying “the ZVCF itself is an acceleration”.

These sentences bring the legacy acronym back into the very section that warns against it. Under the site's canonical definition, ZVCF is the pointwise control increment `M^-1 tau` (or its declared input-map extension). It is not the baseline `-M^-1 h(z,0)`.

**Concrete distinction in the page's own example:** At zero applied input, canonical ZVCF is zero. The zero-velocity baseline reported in this section is `(-17/36,31/36)` rad/s², which is nonzero because elastic loads remain. Calling both ZVCF makes it unclear whether a reader should add the result as a control contribution or evaluate it as a changed-state baseline. The numbers and signed holding-load calculation themselves are consistent.

**Recommendation:** Replace these two residual acronym uses with “zero-velocity baseline reset” and “baseline acceleration”. Keep the existing explicit distinction and numeric example. Check associated glossary/links for the same legacy term. This is a wording repair, not a reason to alter the equations or repeat a complete model-validation campaign.

## Independent Checks Performed

All numerical checks used Python 3 and NumPy 2.3.5. A temporary review script extracted ordinary `python` fences from the two assigned pages containing complete programs and executed them. It then used seed `20261202` for the randomized checks described below. No tracked source, tests or data were modified; the temporary script was `/tmp/affine_supplemental_review.py` during review.

### Multibody Comparison

The full published Python example ran successfully, including its assertion that Cartesian inertial loads projected by body-point Jacobians recover the prescribed joint effort.

For 100 independent samples:

- Angles were sampled uniformly in `[-2,2]` rad; rates and joint efforts were standard normal.
- Link lengths were sampled in `[0.2,1.5]` m and masses in `[0.1,3]` kg.
- The declared mass matrix was checked against the sum `sum(m_i J_i^T J_i)`.
- Forward acceleration was converted to Cartesian acceleration including curvature, then Cartesian inertial loads were projected back to generalized effort.
- Mass agreement passed with absolute tolerance `1e-12`; effort recovery passed with absolute tolerance `1e-10` (NumPy default relative tolerance).

The determinant, constrained Schur complement, reaction changes, moving-boundary power distinction, task singularity and twist-origin corrections were also read and checked algebraically. The two frozen matrices in the stability warning can indeed produce a growing two-step transition despite each having negative eigenvalues. These are conditional mathematical examples; no time-integrated golfer trajectory was validated.

### Sources of Nonlinearity

The full published Python definitions executed successfully. For 100 samples with angles in `[-2,2]` rad and normally distributed rates/efforts:

- COM position functions were reconstructed from the declared geometry.
- Central differences with step `1e-6` produced COM Jacobians.
- Translational COM-energy mass matrices plus the independent polar-inertia contributions agreed with the published mass matrix (`rtol=1e-8`, `atol=1e-9`).
- Central differences of total energy along the calculated state derivative matched actuator power (`rtol=1e-5`, `atol=1e-6`).

The finite-difference checks support bookkeeping consistency at sampled ordinary states. They are not an integration convergence study or empirical validation. The article correctly distinguishes command saturation from a bound on realized torque, static-friction selection from a globally affine map, and retained activation from zero excitation. Its Hill shortening normalization and the illustrative `100,37.5,0` N values are algebraically consistent. It explicitly limits the shortening branch rather than extending it into eccentric contraction.

### Lagrangian Reference

The 2-coordinate manufactured system was independently evaluated:

```text
M = [[2,0.4],[0.4,0.8]]
K = diag(3,5); D = diag(0.2,0.1)
z = (0.2,-0.1); v = (1,2); input = (4,0)
M^-1(input-Kz-Dv) = (61/36,-17/36)
energy rate = 3.4 W
```

The moving-support example independently gives force `2(9.81+0.4)=20.42` N and power `20.42*0.3=6.126` W. The stationary constraint example's `2,2` rad/s² and multiplier `-6` are consistent with its declared block-system signs. The moving-constraint second derivative retains both mixed-time contributions through total `dot J` and partial `J_t`, so its extra term is not accidental double counting. Except for SM-01, no additional defect was established.

### Nonlinear Control Insights

The braking example was re-derived using the declared uniform rod masses, lengths, COM distances and polar inertias, with the horizontal angle convention. Results:

```text
zero-input acceleration = (11.69948358,-119.25363140) rad/s²
increment from (-2,0) N m = (-14.72112305,24.79096428) rad/s²
applied power = -16 W
```

These agree with the article to its displayed precision (`atol=1e-6`). The text correctly distinguishes positive distal acceleration increment from negative total relative acceleration and from the absolute distal-angle increment. It does not infer an eventual impact-speed benefit from the instantaneous example.

The scalar accessibility/STLC counterexample and four-flow bracket sequence were checked algebraically. The sequence returns the first coordinate and adds `epsilon²` in the second for the stated bracket convention. The finite-horizon variation formula includes the controlled-reference Jacobian and does not substitute instantaneous input rank for reachability. No new defect was confirmed.

### Reference-Point Problem

Independent cross-product and trigonometric evaluation of the 120 mph example gives:

```text
reference speed = 53.6448 m/s
omega cross r = (0,0,-1.22173048) m/s
path change = -1.3046539709650407 degrees
speed change = 0.013910312464226138 m/s
```

These agree with the displayed rounding. The projected face-angle derivative yields `-omega_y` near a face normal along positive X in the declared Y-up frame. The screw-axis radius formula correctly removes axial speed before dividing by angular speed; the article does not equate scalar face closure with full angular speed. The statistical paragraph explicitly identifies a nonsignificant association and separates seasonal accuracy from captured-swing dispersion. The cited dissertation's raw data and reported cohort statistics were not independently re-extracted from the external PDF in this pass.

## Portable Reproduction for Selected Numerical Results

The following dependency-free code reproduces the reference-point numbers and the simple power identities without importing repository helpers:

```python
from math import atan2, degrees, hypot, pi

vx = 120 * 0.44704
vz_delta = -(2000 * pi / 180) * 0.035
print(vx, vz_delta, degrees(atan2(vz_delta, vx)))
print(hypot(vx, vz_delta) - vx)
print(2 * (9.81 + 0.4) * 0.3)
print(8 * (-2))
```

For the complete published programs, extract fenced `python` blocks from the two source pages using `re.findall(r"```python\n(.*?)```", text, re.S)` and execute each article in its own namespace. Source inspection should precede executing any extracted code; this reviewer inspected the complete assigned examples before doing so. The random checks above add independently reconstructed COM geometry and energy derivatives rather than merely comparing two copied mass formulas.

## Limits and Follow-Up

- The five assigned source articles are covered at the depths recorded here. Linked books, scripts, trust artifacts and critique pages require their own coverage entries in the main report.
- This pass did not retrieve and independently verify every external reference, claimed source-reading history, cohort statistic or citation pinpoint.
- No human experiment, clinical/coaching effect, equipment benefit, physiological parameter calibration or collision validation follows from the clean manufactured examples.
- No full Quarto rendering, browser interaction, live-domain comparison, time integration, stiff-contact solver, or cross-engine parity run was performed for this supplement.
- Random sampling cannot prove identities globally; the accompanying algebra and explicit assumptions remain essential. Extreme conditioning, singularities and unsupported input domains were not exhaustively swept.
