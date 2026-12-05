# Supplemental Physics of Golf Foundations and Synthesis Review

Baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6`; date: 2026-12-02.
This supplement closes specific source-reading gaps identified by the coverage
ledger. It does not establish full primary-literature verification, artifact
parity, live publication behavior or human experimental validation.

## Coverage Completed

The following files were read in full, including worked examples, exercises and
answers. Long outputs were reread in smaller ranges where truncation occurred.
This is a substantive source/math review, not merely a keyword scan.

| Source Under `articles/The_Physics_of_Golf/quarto/` | Lines | Main Checks |
|---|---:|---|
| `ch01_why_physics.qmd` | 289 | Tether tension, free fall, retained/released constraints, energy, input-baseline shift. |
| `ch02_language_of_motion.qmd` | 375 | State/configuration/velocity dimensions, Jacobian, relative angles, endpoint acceleration and manufactured trajectory. |
| `ch04_forces_and_torques.qmd` | 524 | Two-link inertia/bias/gravity, Newton–Euler loads, task acceleration and wrench power. |
| `ch12_fascia.qmd` | 436 | Virtual work, scalar elastic/viscous models, standard linear solid, units, anisotropy and clinical evidence limits. |
| `ch13_interdisciplinary.qmd` | 491 | Control Gramian, impedance energy, orthotropic ply rotation, collision fractions, identification and clinical boundaries. |
| `ch14_complete_swing.qmd` | 537 | Constraint elimination/reactions, DCR directionality, event sensitivity, modal power, work balance and error bound. |
| `ch10_energy_transfer.qmd` | 776 | Completed previously unread sections; now full source read covering constraint work, rod ledger, energy, release and exercises. |
| `glossary.qmd` | 951 | Full term-by-term reading, including mechanical formulas, frame/input conventions and anatomical/clinical qualifications. |

Total: 4,379 source lines. Other POG chapters remain assigned to the parallel
biomechanics/theory reviewers or have their depths recorded in earlier reports.
Full reading is not equivalent to independently rederiving every formula.

## POG-P01: The Ordering Warning Names the Same Ordering Twice

**Severity:** Low. **Confidence:** High.

**Location:** `articles/The_Physics_of_Golf/quarto/ch04_forces_and_torques.qmd:437`.

The paragraph declares angular-first twist `V_H = (omega, v_H)` and matching
wrench `w_H = (n_H, f)` at lines 423–424. The subsequent warning says:

> “Other texts use moment-first ordering; the matching twist must change too.”

But `(n_H, f)` is already moment-first ordering. Angular-first for a twist and
moment-first for a wrench are the paired labels for exactly the convention the
chapter has just used. The glossary's **Wrench** entry correctly calls
`[tau; F]` moment-first, confirming the inconsistency inside this book.

**Consequence:** The displayed power/transport equations are correct; this is
not evidence that their numerical calculations fail. The warning can nevertheless
mislead a reader implementing an inter-library ordering conversion into swapping
an already matching pair, thereby pairing moments with linear velocity.

**Correction:** Say that other texts use **force-first wrench ordering**, paired
with linear-first twist ordering, or explicitly display the alternate pair
`w = (f, n)` and `V = (v, omega)`. Preserve the existing equations and require
both vectors to be permuted together.

**Suggested check:** Use a pure couple and pure angular velocity; the power must
remain `n dot omega` before and after an ordering conversion, while a pure force
pairs with the colocated linear velocity.

No other new confirmed defect was established by this supplement. The main
physics report's gear-effect and triple-pendulum notation findings remain open.

## Independent Mathematical Assessments

### Foundations and Forces

The tether example's `T = m v²/L + mg = 257.962 N` is consistent with its bottom
configuration, while instantaneous tension and gravity power are zero. The
retained pendulum and detached ballistic trajectory correctly preserve the
same initial velocity while changing the constraint force. The input-baseline
example correctly changes the attribution ratio without changing acceleration.

Chapter 02's endpoint Jacobian and curvature terms follow by differentiating
its declared relative-angle positions. At the manufactured trajectory endpoint,
`qdot = (-2 pi, pi/2)` and `qddot = (-4 pi, 0)` give velocity `(-2.2 pi, 0)` and
acceleration `(-5.4 pi, 3.65 pi²)` with the stated link lengths. Its task
singularity is distinct from generalized inertia singularity. Its sphere-rolling
exercise uses the conventional horizontal `x,y` plane with normal `z`; that
three-dimensional exercise should be interpreted in its local plane coordinates,
rather than substituting the earlier two-dimensional drawing's upward `y` axis.

Chapter 04 uses the full inverse inertia rather than `1/M11` for a freely
responding distal coordinate. Its endpoint decomposition includes curvature,
and COM force recovery subtracts gravity before multiplying by whole-segment
mass. Wrench-origin transport has consistent signs and preserves power. Its
net-grip-wrench versus internal squeeze distinction is appropriate.

### Fascia Constitutive Models

For tissue lengths `ell(q)` resisting extension, the stated generalized force
`-J_ell^T F` has mechanical power `-F^T ell_dot`. Its stiffness-coupling example
has eigenvalues `0` and `2k`, as claimed.

The standard-linear-solid storage derivative gives dissipation
`E1 (epsilon-z)²/tau_r >= 0`; its step response and harmonic storage/loss moduli
are consistent with the internal-state equation. The energy-density calculation
for area `10 cm²`, length `10 cm`, modulus `1 MPa` and strain `0.05` is `0.125 J`,
which is `0.05%` of `250 J`. The separate exercise's larger volume correctly
gives `0.625 J` and `0.25%`.

The text explicitly distinguishes these manufactured examples from anatomical
budgets, donor-specimen moduli, golf tissue loading and clinical outcomes. No
universal fascial energy contribution or injury-prevention effect is established
by those examples, and the chapter does not claim otherwise.

### Interdisciplinary and Complete-Swing Mathematics

The double-integrator Gramian inverse gives costs `0.28` and `0.12` for the
two printed scaled endpoint corrections. The derived minimum-cost controller
recovers the endpoint integral constraint. The moving-reference/variable-stiffness
energy identity retains reference and parameter power.

The orthotropic ply's plane-stress stiffnesses and the stated 45-degree rotated
coefficients are consistent with engineering shear-strain conventions. Its
stiffness entries are explicitly distinguished from freely contracting moduli.
The collision energy fractions sum to one and are not confused with restitution.

The complete-swing reaction-elimination signs follow from differentiating `Jv=0`.
For its sample matrix and `J=(1,1)`, opposite accelerations require effective
inertia `2.2`; equal generalized inputs are absorbed by reaction. The late/early
pulse response ratio in `xdot=-10x+u` is correctly `exp(9)`. The impact-event
sensitivity includes both the event-time denominator and the output's explicit
time derivative. The Gronwall counterfactual bound requires an absolute removed
input bound and a shared smooth validity region, which the prose states.

The completed energy chapter retains interface force power at the common hinge
point and moment power at each body's absolute angular velocity. Its rod-energy
ledger agrees with the generalized total balance while allowing the distal body
to lose total energy despite increasing angular speed.

### Glossary

The major formulas for COR, directional effective mass, generalized force and
momentum, kinetic energy, modal stiffness, constraint reaction, and wrench power
are consistent with their stated model boundaries. The glossary qualifies
biomedical terms and avoids inferring injury or neural mechanism from a net
mechanical quantity. This source reading did not independently verify every
anatomical statement against a medical primary reference.

## Validation Status

A targeted ten-file suite was launched with `/workspace/review-venv/bin/python`:
`test_why_physics_rigor`, `test_language_motion_rigor`,
`test_forces_torques_chapter_rigor`, `test_fascia_mechanics_rigor`,
`test_interdisciplinary_synthesis_rigor`, `test_complete_swing_rigor`,
`test_energy_transfer_rigor`, `test_textbook_energy_ledger_rigor`,
`test_physics_of_golf_glossary` and `test_physics_glossary_integrity`, using
`-q --no-cov`. All 142 tests passed. This scoped run
is not the whole-repository push gate or experimental validation.
