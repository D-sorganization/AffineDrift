# Supplemental Geometry Review: Volume II

Review date: 2 December 2026. Source:
`articles/The_Geometry_of_Motion/quarto/volume2_content.qmd`, 3,466 lines at the
review baseline. This follow-up supersedes the earlier `geometry-books.md`
statement that most of this file had not received independent inspection.

## Scope and Outcome

Read the entire source sequentially, including all eleven chapter sections,
exercises, scientific-status qualifications and reference lists. Ranges omitted by
truncated tool output were read again in smaller portions. Independently derived
or numerically challenged selected calculations rather than treating the text's
own assertions as verification. No new P1 or P2 mathematical defect was established.
One narrow P3 explanation defect is reported below. Fifteen independent check
families passed; these do not prove every theorem or establish empirical golf validity.

Although `_quarto.yml:30` excludes this file as an independent render target,
`articles/The_Geometry_of_Motion/quarto/volume2.qmd:29` includes it. It is therefore
reader-visible through the Volume II page. A file-level render exclusion is not
a content exclusion.

## SG-01: The Resonance Explanation Invokes a Bounded Particular Solution That Does Not Exist

**Severity:** P3, local mathematical explanation defect. **Confidence:** High.
**Location:** `articles/The_Geometry_of_Motion/quarto/volume2_content.qmd:2232`.

The section considers `qddot + c*q = sin(t)` and correctly warns that the
resonant case `c=1` has no particular solution of the form `A*sin(t)`. It then
says that “subtracting any bounded particular solution leaves the secularly
growing mode `t*cos(t)`.” There is no bounded particular solution at resonance
to subtract. Every solution is a particular solution plus the bounded homogeneous
terms, and the particular solution necessarily carries the secular term.

An explicit solution is

```text
q_p(t) = -(1/2) t cos(t)
q_p'' + q_p = sin(t)
q(t) = A cos(t) + B sin(t) - (1/2) t cos(t)
```

At `t=2*pi*n`, `q(t)=A-pi*n`, proving that no choice of homogeneous constants
makes the solution bounded for all positive time. The secular coefficient is
fixed by the forcing. The conclusion that resonance can give unbounded forced
motion is correct; this finding does not overturn that conclusion or any numerical
simulation. Calling `t*cos(t)` a “mode” can also blur the distinction between a
forced secular term and the homogeneous eigenmodes `cos(t), sin(t)`.

**Correction:** Say that a particular solution is `-t*cos(t)/2`; subtracting it
leaves the bounded homogeneous motion, while every full forced solution retains
the secular term. Keep the distinction between stability of homogeneous differences
and boundedness of a forced reference. The following exercise already asks for that
distinction and would benefit from the corrected explicit solution.

## Chapter-by-Chapter Challenge Ledger

| Chapter and Source Start | Independent Challenge and Result |
| --- | --- |
| Motion, Targets, and Timing, line 1 | Retiming equations preserve configuration path while changing velocity, effort and work; weighted-coordinate transport is consistent. Checked orbital Lyapunov sign and scalar robust-radius equation. Independently computed both rank-four spring determinants as -1. No new defect established. |
| Curves in State Space, line 454 | Checked parameter factors in curvature and physical acceleration; ellipse extrema, signed helix torsion, oriented versus Gram–Schmidt binormal, normal-frame skew transport and exact phase denominator. The circle counterexample has the same geometry with arbitrary transverse growth rate. Force-limited timing retains tangential force budget. No universal curvature-to-stability or curvature-to-muscle-effort inference remains in these passages. |
| Configuration Manifolds, line 984 | Checked configuration versus output topology, velocity/force dual transformations, kinetic-metric units, polar-coordinate free-particle residual and the distinction between Christoffel symbols and intrinsic curvature. Verified the full attitude dissipation calculation for twelve generic independent actual/desired rotations and rates; the transport term is necessary and the printed sign is correct. Half-turn nonconvergence is disclosed. |
| Orbital Stability and Transverse Linearization, line 1506 | Derived nominal-time transverse equations, including moving-frame derivative and phase denominator. Checked oscillator sine input factor, nonlinear marginal examples, saltation and event-time formula. Nonnormal transient amplification and scalar Riccati expansion examples pass independent checks. Local linear results are not presented as nonlinear global certificates. |
| Underactuation and Passive Dynamics, line 1988 | Independently derived both double-pendulum Euler–Lagrange rows from the stated kinetic and potential energies. Virtual-work mapping between absolute and relative wrist coordinates is consistent. Checked annihilator/range equivalence, Schur-complement feedback and accessibility counterexample. SG-01 is confined to the final resonance explanation. |
| Trajectory Optimization, line 2254 | Re-derived free-time integrator and rest-to-rest cubic objectives. Minimum versus maximum Hamiltonian conventions and free-time endpoint condition are consistent. Checked Hermite–Simpson midpoint and zero defect, speed coupling and multiplicative covariance enumeration. Event output sensitivity and chance-versus-robust distinction have the required caveats. |
| Funnel Synthesis, line 2707 | Checked the moving-boundary sign, exact disturbed scalar radius, saturation counterexample, forward outer versus backward inner interpretation and policy-cost inequality. Symbolically expanded the SOS equality-multiplier identity. Ellipsoid radius/volume, convexity caveat, reset inclusion and polynomial approximation warnings are internally consistent. |
| Phase-Variable Control, line 2878 | Differentiated path timing and configuration outputs; decoupling matrix/Hessian and zero-manifold dimension are consistent. Checked unstable internal motion despite zero output, nonzero active power on a parabolic virtual constraint and plastic impact projection. No unjustified transfer of walking stability to a transient golf strike was found. |
| Stochastic Trajectories and Motor Variability, line 3023 | Checked Ito versus discrete coefficient units and square-root time scaling, geometric-Brownian first/second moments and zero-mean multiplicative covariance equation. Symbolically integrated the minimum-jerk cost as 720 for unit displacement/duration. Mean-variance optimum, risk-sensitive expansion and Ito phase correction are consistent with their stated assumptions. |
| Learning to Move, line 3192 | Derived lifted ILC recursions with and without filtering, rank-deficiency obstruction, transient example and stationary command variance. Finite-penalty violation is a valid counterexample. Independently checked the unstable convex average of two stable matrices; the common-Lyapunov exception is stated. |
| Case Study: The Complete Golf Swing, line 3343 | Checked energy accounting, event-output derivative, finite-speed perturbation example and ellipsoid output support function. The case study explicitly identifies itself as a proposed investigation rather than a completed optimization or measured result. Its artifact and held-out-validation requirements are appropriate to that scope. |

These are source-level findings. Photographic figures, plot pixels, rendered MathJax,
PDF equivalence, notebook snapshots, full external literature and a nonlinear golf
simulation were not independently verified in this follow-up. Generic mathematical
checks do not identify a human controller or validate a chosen musculoskeletal model.

## Independent Executable Checks

Executed with Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0 and SymPy 1.14.0.
The following standalone program uses formulas derived from the stated models,
without importing the repository's example implementations. It completed all
fifteen checks, including twelve random generic-frame attitude cases with a fixed
seed. The exact symbolic checks complement the floating-point examples.

```python
import numpy as np
import sympy as sp
from scipy.spatial.transform import Rotation
from scipy.linalg import expm

checks=[]
def check(name, result):
    assert bool(result),name
    checks.append(name)

K=np.array([[2.,-1.],[-1.,1.]])
A=np.block([[np.zeros((2,2)),np.eye(2)],[-K,np.zeros((2,2))]])
G=np.array([0.,0.,1.,0.]); x=np.array([1.,0.,0.,0.])
check('spring controllability determinant',np.isclose(np.linalg.det(np.column_stack([np.linalg.matrix_power(A,k)@G for k in range(4)])),-1))
check('spring derivative-span determinant',np.isclose(np.linalg.det(np.column_stack([np.linalg.matrix_power(A,k)@x for k in range(1,5)])),-1))
check('transient gain at t=1',np.linalg.norm(expm(np.array([[-1.,10.],[0.,-1.]])),2)>3.7)
check('terminal gain at t=10',np.linalg.norm(expm(10*np.array([[-1.,10.],[0.,-1.]])),2)<.005)

# Independently derive the two-link Euler-Lagrange bias from kinetic energy.
a,b,da,db,dda,ddb,m1,m2,l1,l2,g=sp.symbols('a b da db dda ddb m1 m2 l1 l2 g',real=True)
q=sp.Matrix([a,b]); v=sp.Matrix([da,db]); acc=sp.Matrix([dda,ddb])
M=sp.Matrix([[(m1+m2)*l1*l1,m2*l1*l2*sp.cos(a-b)],[m2*l1*l2*sp.cos(a-b),m2*l2*l2]])
T=(v.T*M*v)[0]/2; V=-(m1+m2)*g*l1*sp.cos(a)-m2*g*l2*sp.cos(b); L=T-V
EL=sp.Matrix([sp.diff(L,w) for w in v]).jacobian(q)*v+sp.Matrix([sp.diff(L,w) for w in v]).jacobian(v)*acc-sp.Matrix([sp.diff(L,w) for w in q])
h=sp.Matrix([m2*l1*l2*sp.sin(a-b)*db**2+(m1+m2)*g*l1*sp.sin(a),-m2*l1*l2*sp.sin(a-b)*da**2+m2*g*l2*sp.sin(b)])
check('double pendulum mass and bias',all(sp.simplify(z)==0 for z in EL-M*acc-h))

# Attitude energy identity with independently differentiated rotation matrices.
rng=np.random.default_rng(20261202)
def hat(v): return np.array([[0.,-v[2],v[1]],[v[2],0.,-v[0]],[-v[1],v[0],0.]])
def vee(S): return np.array([S[2,1],S[0,2],S[1,0]])
for j in range(12):
 R=Rotation.random(random_state=rng).as_matrix(); Rd=Rotation.random(random_state=rng).as_matrix()
 w=rng.normal(size=3); wd=rng.normal(size=3); dd=rng.normal(size=3)
 inertia=np.diag([1.,2.,3.]); Ar=R.T@Rd; ew=w-Ar@wd; er=vee(Rd.T@R-R.T@Rd)/2
 bt=-np.cross(w,Ar@wd)+Ar@dd; torque=-2*er-3*ew+np.cross(w,inertia@w)+inertia@bt
 wdot=np.linalg.solve(inertia,torque-np.cross(w,inertia@w))
 ewdot=wdot-bt
 psidot=-np.trace((Rd@hat(wd)).T@R+Rd.T@(R@hat(w)))/2
 residual=ew@inertia@ewdot+2*psidot+3*(ew@ew)
 assert abs(residual)<1e-12
check('attitude dissipation for 12 generic frame cases',True)

# Exact symbolic polynomial, optimal-control, and resonance checks.
t,r=sp.symbols('t r',real=True); e=sp.symbols('e',real=True)
qSOS=-2*e**2+2*e**4; multiplier=2*(1-r**2-e**2)
check('SOS boundary identity',sp.expand(-qSOS-multiplier*(e**2-r**2)-2*r**2*(1-r**2))==0)
S=sp.tanh(1-t+sp.atanh(sp.Rational(1,4)))
check('scalar backward Riccati',sp.simplify(sp.diff(S,t)-(S*S-1))==0)
part=-t*sp.cos(t)/2
check('resonant particular solution',sp.simplify(sp.diff(part,t,2)+part-sp.sin(t))==0)
jerk=sp.diff(10*t**3-15*t**4+6*t**5,t,3)
check('minimum jerk integral',sp.integrate(jerk**2,(t,0,1))==720)
q0=np.array([0.,0.]); q1=np.array([1.,0.]); f0=np.array([0.,1.5]); f1=np.array([0.,-1.5]); hstep=2
xc=(q0+q1)/2+hstep*(f0-f1)/8
check('Hermite-Simpson cubic midpoint',np.allclose(xc,[.5,.75]))
fc=np.array([xc[1],0.])
check('Hermite-Simpson cubic defect',np.allclose(q1-q0-hstep*(f0+4*fc+f1)/6,0))
values=np.array([.5*x+.2*x*w+.1*w for x in [-1,1] for w in [-1,1]])
check('multiplicative covariance enumeration',np.isclose(np.var(values),.30))
check('stable-controller blend becomes unstable',np.allclose(np.sort(np.linalg.eigvals(np.array([[-1,2.],[2.,-1]]))),[-3,1]))
check('event-time exact displacement',np.isclose(.1/2.02-.1/2,-.0004950495049504955))
for name in checks:print('PASS:',name)
print('TOTAL',len(checks))
```

The recorded output ended with `TOTAL 15`; every preceding line began `PASS:`.
The random attitude cases are regression evidence, not an exhaustive proof. The
symbolic mass/bias comparison is an identity check for the declared point-mass
model, not for an anatomical model with moving shoulder or flexible shaft.

## Reference Verification Limits

Attempted read-only retrieval of the cited arXiv identifiers `1707.00284`,
`1010.3013`, `1010.2241`, `1003.2005` and `2306.06862`. All were rejected by
the current egress proxy with `Tunnel connection failed: 403 Forbidden`.
This is a network-access limitation, not evidence that a reference is broken or
incorrect. No publication-title, date or entailment validation is claimed for those
remote pages. The prose's qualifications about engineering versus human-golf
evidence were assessed from the source itself.

## Independent Review of TP-03

Separately cross-checked `technical-pages.md` TP-03 against
`articles/after-one-solution-null-space-exploration.qmd:245`, its radius proof,
and lines 254–256. Its two counterexamples are arithmetically correct. With the
physical orthonormal basis, the stated residual can be 10 rather than lie in
[0,1]; with the scaled physical basis, the unmodified physical-radius theorem
can understate variation. This is a material notation/coordinate-contract defect.

A charitable interpretation is that the numerical paragraph intends a local
basis redefinition. It still fails to identify the required different norm/basis
when referring back to P4(iv). P4 itself is correct under its explicitly stated
orthonormal-basis hypotheses. This check does not establish a runtime defect.
The current local companion `src/tools/null_space_exploration_examples.py:258`
requires orthonormal columns and uses `||Z.T c||/||c||`, consistent with P4;
the article's scaled upstream bridge is a separate contract. TP-03 already makes
the appropriate distinction between theorem correctness and symbol reuse.
