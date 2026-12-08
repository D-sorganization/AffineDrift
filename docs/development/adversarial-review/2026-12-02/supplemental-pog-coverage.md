# Physics of Golf: Biomechanics Coverage Completion

Review date: 2026-12-02. This supplements the initially sampled muscle/neural
chapter review with full source reads of fifteen chapters. “Full read” is source
coverage, not certification of every biomedical citation, figure or equation.
The companion physics reviewer owns the other previously unread foundations,
physics chapters and glossary.

## PBC-01: The Reaction Reset Zeros Control in Prose but Retains It in Algebra

**Severity:** Medium. **Confidence:** High.
**Location:** `articles/The_Physics_of_Golf/quarto/ch15_ground_reaction_forces.qmd:357`
through line 368; related legacy naming at lines 396, 426, 535 and 560.

The section explicitly distinguishes its zero-velocity reaction evaluation from
site ZVCF. That distinction is appropriate. However, it says this evaluation
“zeros velocity and declared control” and then gives
`lambda_ZV0 = lambda_0 + lambda_u + lambda_e`.
Its earlier definition is `lambda_u = -A^-1 J M^-1 B u`. If the declared
control has been zeroed, that term vanishes. The formula instead corresponds
to resetting velocity while *retaining* input.

**Counterexample using the chapter's own coupled model:** Set
`M=[[2,1],[1,2]]`, `J=[1,0]`, `B=[0,1]^T`, no bias or external load,
and achieved `u=4 N`. The original reaction is `lambda=u/2=2 N`.
A reset that zeros both velocity and control gives zero reaction. A reset
that retains control gives 2 N. These are distinct interventions even before
contact complications. This follows directly from the chapter's displayed
two-equation balance, not a disputed muscle interpretation.

**Correction:** Choose the intended protocol and make the text and formula
agree. If retaining the displayed formula, say velocity is reset and control
is retained. If zeroing both, remove `lambda_u`, and update the corresponding
recomposition exercise. Then replace remaining legacy references to the
“overlapping ZTCF and ZVCF” reaction diagnostics with the explicitly introduced
`ZV0` name. The canonical site ZVCF control operand does not contain the static
reaction baseline, so a nearby warning that ZV0 is *not* site ZVCF should not
be undone by later shorthand.

The exercise solution at lines 615–625 uses the retained-input formula,
so the most economical correction appears to be the prose operation plus
legacy naming. This report does not assume an uninspected upstream historical
script performed one particular reset. Preserve the valid warning that
instantaneous reaction ledgers are model-conditioned and are not causal
histories or forward trajectories.

## Full Source Coverage

All filenames below are under `articles/The_Physics_of_Golf/quarto/`. Together
they contain 7,992 source lines. The earlier report's partial labels for these
sources can now be superseded by full-read status, while its empirical limits
remain unchanged.

| Chapter | Lines | Principal Adversarial Checks |
|---|---:|---|
| `ch15_ground_reaction_forces.qmd` | 669 | COP transport, free moment, contact power versus COM power, Schur reaction split, reset definitions, unilateral feasibility and causal inference. Produces PBC-01. |
| `ch16_muscle_to_joint_torques.qmd` | 477 | Moment-arm signs/integrability, power, bounded force family, coupled torque polytope, geometric stiffness and static-versus-dynamic allocation. |
| `ch17_muscle_force_generation.qmd` | 566 | Hill teaching curves, activation timing, pennation projection and work, tendon storage, augmented excitation-input map and finite-horizon response. |
| `ch18_inverse_dynamics_parallel.qmd` | 754 | Complete RNEA, closure rank, identifiable quantities, grasp rank, wrench transport, sensors, allocation and branch-versus-same-state inference. |
| `ch20_soft_tissue_pliable.qmd` | 483 | Two-mass relative mode, dynamic inertia, harmonic loss, pressure projected area, internal angular momentum and explicit mass-variation terms. |
| `ch21_spine_modeling.qmd` | 540 | Relative pose versus regional joint motion, Euler rate/power transport, stress signs, series springs, ligament potential, controlled-stiffness energy and injury-evidence boundaries. |
| `ch22_anatomy_joint_modeling.qmd` | 456 | Joint constraint ranks, universal-joint map, coupled shoulder power, grip motion, model mobility and inference about tissue injury. |
| `ch23_dof_urdf_models.qmd` | 804 | Tree/loop counts, elbow circle, force-versus-velocity nullity, mass-metric projector, URDF inertia, imported dynamics and parameter/event sensitivity. |
| `ch24_motor_control_brain.qmd` | 510 | Bounded inverse, estimator/actuator delay, error types, free-energy identity, covariance and terminal-event sensitivity. |
| `ch25_motor_learning.qmd` | 559 | Task covariance, Gaussian weighting, scalar learning stability/fixed point, distinct error signals, retention/transfer and intervention generalization. |
| `ch26_remarkable_brain.qmd` | 557 | Schedule cardinality versus dimension, delayed rotor response, reference-work balance, torque-feasible synergy, bandwidth and neural inference limits. |
| `ch27_passive_distributed_control.qmd` | 528 | Mechanical passivity, moving-reference and gain work, reflex power, equilibrium/tracking stability, identification and perturbation recovery. |
| `ch29_joint_damping_friction.qmd` | 408 | PSD damping, coupled acceleration, indefinite-energy instability, LuGre storage caveat, finite-cycle Q and mobility. |
| `ch30_kinetic_chain.qmd` | 368 | Rotor mode and energy, moving-grip release, wrench power, momentum, energy denominators and finite-horizon attribution. |
| `ch30b_induced_acceleration.qmd` | 313 | Constraint curvature counted once, physical point output curvature, normalized coupling, coordinate transport, history nonuniqueness and worked IAA ledger. |

Also read the three shared implementation-note includes `pog-ch23.qmd`,
`pog-ch27.qmd` and `pog-ch30b.qmd` under
`articles/_includes/upstream-implementation/`. Their provider links are versioned
claims, not proof that the described provider paths execute in this machine.
The common induced-acceleration attribution include was read in the earlier
resources supplement.

## Executed Verification

The integrating reviewer prepared `/workspace/review-venv`; its Python with
MuJoCo 3.4.0, NumPy and SciPy was used for these checks:

1. Executed the literal Python listing in Chapter 23. It returned dimensions
   `nq=2, nv=2, nu=0`; mass
   `[[0.22849650,0.04961492],[0.04961492,0.02093333]]`; bias
   `[6.28565628,0.66254570]`; initial acceleration
   `[-33.5009532,47.75165229]`; and after 0.1 s pose
   `[0.13524559,0.91581018]`. These agree with the printed results.
   MuJoCo 3.4.0's `mj_fullM(model,dst,M)` signature was independently checked
   by the integrating reviewer; a suspicion that this listing used an old
   signature was rejected, not counted as a finding.
2. Executed Chapter 30's literal Python functions. On 101 times spanning
   `[0,1]` s, the maximum rotor energy-minus-input-work residual was
   `1.1368683772161603e-13 J`. Moving-grip cases reproduced angular
   accelerations `9.26363636`, `0`, and `-8.91818182 rad/s²` for downward
   grip accelerations 20, 9.81, and 0 m/s². Grip power and direct mechanical
   energy rate agreed to floating-point precision.
3. Ran the nine existing test files below in that virtual environment. All
   **110 tests passed**, without skips in the returned progress output:

```text
tests/test_anatomy_joint_rigor.py
tests/test_muscle_torque_rigor.py
tests/test_passive_distributed_control_rigor.py
tests/test_soft_tissue_mechanics_rigor.py
tests/test_motor_learning_rigor.py
tests/test_muscle_force_rigor.py
tests/test_model_urdf_listing.py
tests/test_kinetic_chain_rigor.py
tests/test_spine_mechanics_derivations.py
```

Invocation: `/workspace/review-venv/bin/python -m pytest -q` followed by the
nine paths. These are repository tests, not independent empirical validation.
Their success coexists with PBC-01 because a numerical mechanics test need
not check whether the prose describes the same reset as its formula.

## Checks That Survived and Interpretive Limits

The full reads reinforce several earlier nonfindings. Net joint torque is
consistently separated from muscle force and metabolic effort. Pressure times
projected area is not credited directly as spinal unloading. Local stiffness
is not treated as a universal stability or injury certificate. Surface EMG,
force-plate wrench, COP and subjective feel are distinguished as observations
with different semantics. Citation summaries explicitly limit task/cohort
transfer, so generic accusations of universal wrist advice or no-feedback
neuroscience would be false positives in these chapters.

The source editions have many preexisting corrections and synthetic checks.
A full read and 110 passing tests do not prove that every anatomical count,
software statement, external statistic or original paper summary is accurate.
No primary biomedical full texts were newly reviewed here, and no golfer,
pressure, tissue, clinical, force-plate, grip or sound measurement was made.
SVG/PNG rendering, LaTeX/PDF parity, all pinned upstream modules and the live
website remain separate evidence surfaces. A measured clinical benefit cannot
be inferred from a consistent spring model or a successfully imported URDF.
