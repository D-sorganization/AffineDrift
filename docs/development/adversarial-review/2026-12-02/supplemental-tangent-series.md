# Supplemental Adversarial Review: Compact Tangent-Space Series

Review date: 2026-12-02. This lane reviewed all seven canonical compact articles under `articles/tangent-hyperplanes-series/`, separately from the longer advanced manuscripts screened in `theory.md`. The seven files total 975 source lines. This report records both the questions challenged and the limits of the resulting checks. No scientific source was modified.

## Result

No new substantive mathematical error was confirmed in the checked derivations. One low-severity dimension-notation clarification is recommended below. This is a source-level equation and argument review, not a certificate that every linked source, figure, rendered equation, or numerical implementation is correct.

## TS-01: State Which Dimension Appears in the Hyperplane Criterion

**Severity:** Low, notation/interpretation clarification. **Confidence:** High that the dimension needs explicit disambiguation; this is not a claim that the intended intrinsic criterion is wrong.

**Source:** `articles/tangent-hyperplanes-series/part-1-geometry.qmd`, “Curves and Regular Constraints” and “Instantaneous Rate Sets,” approximately lines 24–51.

The first section defines an embedded manifold `M` in `R^n` with `p` independent constraints, so its intrinsic dimension is `n-p`. The next section introduces a control-affine model on `mathcal M` and says its rate set is a hyperplane in `T_x mathcal M` exactly when `rank G=n-1`, without defining a new intrinsic `n` there. The correct criterion is always

```text
rank G = dim(T_x mathcal M) - 1.
```

If the earlier embedded setting is retained, this is `n-p-1`, not `n-1`. For example, a two-dimensional sphere embedded in `R³` has a two-dimensional tangent plane. A one-dimensional affine rate set is a hyperplane in that plane. Using the earlier ambient `n=3` would instead require rank two, yielding the whole plane. If the new section intends `n` as an intrinsic local-state-chart dimension, its equation is correct; the fix is to state that change explicitly, or use `dim mathcal M` directly. The ensuing mechanical `2d`-state example uses the correct intrinsic dimension.

**Recommended correction:** Replace `n-1` with `dim mathcal M-1` or introduce a fresh intrinsic dimension symbol. Keep the useful distinction between an affine tangent space through the state and a set of possible rates within the tangent space.

## Equation and Argument Checks

| File | Technical Content Challenged | Review Outcome |
|---|---|---|
| `part-1-geometry.qmd` (119 lines) | Regular level-set tangent kernel; codimension; first- versus second-order finite-distance bounds; circle projection; singular representation counterexample | The rank and smoothness qualifications support the stated local geometry. The radial nearest-point calculation and asymptotic distance are correct. TS-01 concerns dimension notation between sections. |
| `part-2-dynamics.qmd` (114 lines) | Differentiating a common solution family; exact first variation versus finite increment; mixed Hessian bound; moving tangent basis and transport term; state-transition propagation | The distinction between derivatives and finite motion is maintained. `E^+(AE-E_dot)` follows from differentiating `xi=E eta`; the admissibility premise is explicitly stated. A left inverse rather than a nonexistent rectangular inverse is used. |
| `part-3-control.qmd` (131 lines) | Half-quadratic cost factors; Riccati signs and terminal data; feedforward update; DDP Hessian contractions; LQR metric identity | Cost/value/Hessian conventions agree. The trial update contains the feedforward term needed to leave the original deterministic nominal rollout. The DDP/iLQR distinction and conditional contraction requirements are correct. |
| `part-4-residuals-curvature.qmd` (168 lines) | Integral Taylor remainder; mixed input/state terms; actual-deviation tube; Gronwall forcing; propagated finite-horizon remainder; exact scalar example | The remainder is propagated by `Phi`, and the actual deviation rather than the linear prediction enters its bound. The input-forcing term is retained, including non-affine input Lipschitz dependence. The quadratic scaling is a bound under common constants, not an exact measured error law. |
| `part-5-contraction.qmd` (127 lines) | Material metric derivative; factor two in squared-length decay; connecting-curve invariance; Riccati positivity; task-metric rank | The differential inequality and regional qualifications are appropriate. The text correctly avoids claiming that a semidefinite pullback metric controls all joint motion, or that finite-horizon optimality alone proves contraction. |
| `part-6-hybrid.qmd` (109 lines) | Event-time correction; time-dependent reset term; saltation sign; bouncing-ball matrix; grazing and mode-order restrictions; metric jump comparison | Saltation formula and ball specialization agree with differentiating the exact single-bounce flow. Timing is not double-counted. The e=0 resting-mode exception, transversality and fixed-event-sequence qualifications are present. |
| `part-7-residual-aware.qmd` (207 lines) | Propagated error bound; task threshold interpretation; mesh preservation; interval comparison; RPI tube condition; output weighting | The text consistently treats controller/mesh adaptation as a proposed design requiring feasibility and stability checks. `A_K E + W subset E` is a sufficient fixed-set condition for the declared discrete error model, with initial error and tightened constraints required separately. |

## Independent Numerical Checks Executed

The following dependency-light Python/NumPy calculations were executed during this review, separately from any repository test suite:

1. **Circle distance:** At epsilon=.1, the norm between `(1,epsilon)` and its radial projection onto the unit circle is `0.004987562112088898`, agreeing with Part 1.
2. **One-step control optimum:** For `x1=u`, objective `0.5*(x1-1)^2+0.5*u²`, the stated u=.5 gives cost .25, down from .5 at u=0. Completing the square gives `J=(u-.5)^2+.25`, proving the global optimum for this example.
3. **Finite nonlinear scaling:** For `xdot=x²`, epsilon=.01 and t=1, the ratio of the exact residual at twice the perturbation to the original residual is `4.040816326530613`; Part 4's expression `4*(1-epsilon*t)/(1-2*epsilon*t)` gives `4.040816326530612`. Thus the article correctly distinguishes asymptotic quadratic scaling from an exact factor four.
4. **Hybrid derivative:** For a ball initialized at height 1 m and velocity -1 m/s, g=9.81 m/s², restitution .8 and observation time .6 s (after the first bounce and before the second), central differences of the exact free-flight/reset solution agree with the composed preflow/saltation/postflow derivative to maximum absolute error `5.85e-10`.

The last check used the following independent exact branch formula rather than invoking a repository saltation implementation:

```python
import math
import numpy as np

g, restitution, T = 9.81, 0.8, 0.6
x0 = np.array([1.0, -1.0])

def terminal(z):
    height, velocity = z
    tc = (velocity + math.sqrt(velocity**2 + 2*g*height))/g
    incoming = velocity-g*tc
    dt = T-tc
    return np.array([-restitution*incoming*dt-.5*g*dt**2,
                     -restitution*incoming-g*dt])

tc = (x0[1]+math.sqrt(x0[1]**2+2*g*x0[0]))/g
incoming = x0[1]-g*tc
saltation = np.array([[-restitution, 0.0],
                     [-(1+restitution)*g/incoming, -restitution]])
def transition(t):
    return np.array([[1.0, t], [0.0, 1.0]])
expected = transition(T-tc) @ saltation @ transition(tc)
eps = 1e-6
actual = np.column_stack([
    (terminal(x0+eps*direction)-terminal(x0-eps*direction))/(2*eps)
    for direction in np.eye(2)
])
print(np.max(np.abs(expected-actual)))
```

## Limits and Follow-Up

The mathematical checks above do not validate golfer physiology, a particular optimizer, real-time performance, or cross-engine contact equivalence. The pages generally state these limits themselves. No full Quarto render, browser inspection, external-paper audit, or scientific-code execution beyond the listed independent calculations was performed by this lane. Historical drafts and the longer advanced family are different surfaces; their screening coverage is separately stated in `theory.md`.

Useful future regression checks would compare exact scalar flows and hybrid analytic derivatives against any eventual production implementation, enforce consistent intrinsic-dimension notation, and verify region/constraint hypotheses for a specified application. They are follow-up recommendations rather than evidence of additional current defects.
