# Supplemental Linked-Book Review: Geometry of Motion Volume III

Review date: 2 December 2026. Reviewed source family:
`articles/The_Geometry_of_Motion/Volume_III/chapters/*.tex`.

## Scope and Outcome

Read all ten chapter sources in full, **3,222 lines**, including exercises,
provisional-status notices, printed Python implementations and worked numerical
examples. Read the main manuscript's scientific preface and chapter assembly.
Ranges hidden by truncated output were reread in smaller chunks. This closes the
previous source-reading gap for this linked biomechanical volume. No new
confirmed technical defect was established in this pass; that outcome is not a
proof of every claim or an empirical validation.

The website's `books/biomechanics-biology-to-systems.qmd` links the reviewed edition
at commit `fbee4da94fd699e9710f4c29b42a73a5113f08d4`. Downloaded `main.tex` and
all ten chapter `.tex` files from that exact raw GitHub revision and compared their
bytes with the checkout: **all eleven were identical**. Thus these source checks
apply to the chapter text of the actual linked source edition, not merely a newer
unpublished source. This comparison does not establish PDF typesetting equivalence
or execution of the separately pinned, explicitly scaffolded notebooks.

Executed all **nine printed Python listings** in fresh chapter namespaces, then
challenged their outputs against independent identities, analytic solutions and
manufactured cases. All checks in the program below passed with Python 3.12.14,
NumPy 2.3.5 and SciPy 1.17.0. Checked forty distinct chapter citation keys against
`articles/The_Geometry_of_Motion/geometry_of_motion.bib`; none was missing. Citation
presence is a mechanical check and does not establish source entailment.

## Complete Chapter Reading and Adversarial Checks

All paths below are relative to
`articles/The_Geometry_of_Motion/Volume_III/chapters/`.

| Source and Lines | Challenged Technical Content and Result |
| --- | --- |
| `ch01_biology_vs_engineering.tex:1–491` | Checked flexible-mode transfer function and resonance against `m=1,k=100,d=1`; inverse force allocation versus task redundancy; nonnegative force feasibility; deliberately incorrect unilateral/bilateral mass inventory versus the corrected synthetic inventory; angular-first spatial-inertia signs and kinetic energy; nonlinear versus input-affine activation. At `a=.5`, activation/deactivation constants `.01,.04`, rates `[-15.625,0,40]` do violate affine midpoint interpolation, as claimed. Constant-time activation remains input-affine. The text explicitly separates nonlinearity in state from nonlinearity in the selected input. No new defect established. |
| `ch02_musculoskeletal_conventions.tex:1–391` | Checked local X-forward/Y-up/Z-right handedness, active/intrinsic `Rz Rx Ry` convention and extraction signs, branch and singularity limits, parallel-axis transport and spatial-inertia blocks. One hundred random proximal frames and nonsingular relative ZXY angle triples roundtrip to better than `1e-10` degree. The local convention is declared rather than presented as a universal ISB convention; clinical sign mapping is explicitly separate. No new defect established. |
| `ch03_muscle_models.tex:1–596` | Checked active/passive force normalization, shortening endpoint and asymptotic eccentric branch; non-smooth slope at zero velocity is disclosed. Executed prescribed-fiber evaluator and recovered `312.15 N` at half activation/isometric optimal length. Derived activation timing formulas and the stated `68.50 ms` activation / `174.92 ms` deactivation milestones. Checked constant-thickness pennation derivative, series force equilibrium, inverse force–velocity branches and tendon storage power. The code explicitly does not solve tendon equilibrium or claim complete OpenSim equivalence. Joint stiffness retains the potentially negative geometric term. No new defect established. |
| `ch04_joint_kinematics.tex:1–280` | Checked spatial-twist axis point, pitch and point-velocity transport; one hundred random admissible twists recover their nearest axis point and pitch to `1e-12`. The migrating-axis example follows from the declared motion, rather than from frame-origin motion alone. Checked point-on-surface versus aligned scapular constraint counts, quadratic-to-linear ligament force continuity and stiffness, and changing-moment-arm geometric stiffness. Biological applicability is explicitly provisional. No new defect established. |
| `ch05_multibody_bio.tex:1–234` | Checked `qdot=Nv`, force duality `Rv=NᵀRq`, internal-muscle versus external-base loading and multiarticular power. Printed four-tendon map returns `[12,7.6] N m`. Re-derived `K=Rq KMT Rqᵀ - sum Fi dri/dq`; antagonist constant-arm example gives `1.8 N m/rad`, and the specified geometric correction gives `1.3`. No unjustified claim that co-contraction always increases stiffness remains. No new defect established. |
| `ch06_inverse_problems.tex:1–303` | Checked inverse-dynamics external-wrench sign and avoidance of passive-force double subtraction; unactuated-base residual interpretation; bounded-force image and static-allocation optima for costs of power two and three. Executed single-frame IK on an independently specified translation model and recovered `[1,2,3] m`. Local convergence is explicitly distinguished from anatomical correctness, global optimality and identification. Computed-muscle-control reserves are not mislabeled as measured muscle forces. No new defect established. |
| `ch07_experimental_methods.tex:1–275` | Checked filtering/differentiation contracts, single-pass versus two-pass cutoff and temporal alignment; measured two-pass amplitude at the stated single-pass cutoff is `0.5000000013`, as expected for -6 dB. Endpoint derivatives are NaN. Independently reconstructed the CoP example on a plane `z=.05 m`: `[.1,-.04] m` and free moment `2 N m`. Checked specific-force stationary/free-fall limits. Soft-tissue artifact and EMG-to-force inference boundaries are explicit. No new defect established. |
| `ch08_inference.tex:1–223` | Checked free-oscillation mass/damping/stiffness scale nonidentifiability, multichannel likelihood dimensions and Cholesky whitening. The scalar Gaussian posterior mode `4/3` and constrained mode `1` are reproduced. The objective omits only covariance-dependent constants because covariance is fixed; it is not used to estimate changing noise scales. Hessian versus Gauss–Newton and local mode versus posterior uncertainty distinctions are retained. No new defect established. |
| `ch09_deformable_bodies.tex:1–201` | Re-derived Euler–Bernoulli weak/strong form, free-tip and point-mass dynamic boundary signs and Hermite stiffness/mass matrices. Executed 4/8/16/32-element refinement: maximum relative error among first three frequencies falls `.0077423 → .00060824 → .000039754 → .0000025119`. Verified `Phiᵀ M Phi=I`, exact linear tip compliance `1/3`, and ordered frequency decrease with tip masses `0,.1,.2`. Constant-property element integration versus midpoint taper approximation is explicitly distinguished. Beam convergence is not presented as a validation of a moving club. No new defect established. |
| `ch10_control_theory_applications.tex:1–228` | Re-derived exact constant-excitation activation, angle and velocity for the antagonist rotor, including nonzero initial activation. Numerical results agree within the program tolerances below. With damping and gravity, integrated mechanical-power residual is `-2.95e-8 J` on the stated grid. Activation filtering is correctly absent from mechanical energy; equal antagonist input produces no stiffness in this particular model. Pontryagin conditions are necessary with declared assumptions and do not imply existence/global optimality. Passive release is framed as a possible conditional mechanism, not an exclusive identified human cause. No new defect established. |

## Narrow Editorial Observation

`ch03_muscle_models.tex:292` contains “active fiber force,, positive”. This is a
punctuation correction only, with no scientific consequence; it is not counted as
a technical finding. The volume's repeated provisional status and restrictions on
clinical/tissue-load inference are material qualifications, not defects to be
reported as if absent.

## Reproducible Numerical Challenge Program

Run from the repository root. It extracts the printed listings without modifying
source files. Random cases use a fixed seed; no anatomical data are synthesized
and presented as observations. Matrix convergence thresholds below are verification
criteria for these manufactured examples, not site claims about human accuracy.

```python
from pathlib import Path
import re, types, sys
import numpy as np
from scipy.spatial.transform import Rotation
root=Path('articles/The_Geometry_of_Motion/Volume_III')
spaces={}
for path in sorted((root/'chapters').glob('*.tex')):
    ns={'__name__':path.stem}; mod=types.ModuleType(path.stem); sys.modules[path.stem]=mod
    for code in re.findall(r'\\begin\{lstlisting\}\[language=Python[^\n]*\]\n(.*?)\\end\{lstlisting\}',path.read_text(),re.S):
        exec(compile(code,str(path),'exec'),mod.__dict__)
    spaces[path.stem[:4]]=mod.__dict__
print('All 9 Python listings loaded/executed')
rng=np.random.default_rng(13)
angles=np.column_stack([rng.uniform(-170,170,100),rng.uniform(-80,80,100),rng.uniform(-170,170,100)])
for a in angles:
    p=Rotation.random(random_state=rng).as_matrix(); relative=Rotation.from_euler('ZXY',a,degrees=True).as_matrix()
    got=spaces['ch02']['segment_zxy_angles'](p,p@relative)
    np.testing.assert_allclose(got,a,atol=1e-10)
print('100 nontrivial frame ZXY roundtrips passed')
n=spaces['ch03']; assert abs(n['force_length_passive'](1.6)-1)<1e-12
assert n['force_velocity'](0,.5)==1; assert n['force_velocity'](-.625,.5)==0
assert abs(n['muscle_force'](.5,.1157,0,n['biceps'])[0]-312.15)<1e-10
for _ in range(100):
    w=rng.normal(size=3); q=rng.normal(size=3); q-=w*(w@q)/(w@w); h=rng.normal(); vs=-np.cross(w,q)+h*w
    qgot,d,hgot=spaces['ch04']['compute_isa'](w,vs)
    np.testing.assert_allclose(qgot,q,atol=1e-12); np.testing.assert_allclose(hgot,h,atol=1e-12)
print('100 screw-axis inversions passed; muscle anchors passed')

n=spaces['ch05']; np.testing.assert_allclose(n['torque'],[12,7.6])
n=spaces['ch06']; got=n['inverse_kinematics_frame'](np.array([[1.,2.,3.],[2.,3.,4.]]),lambda q: np.array([[0.,0.,0.],[1.,1.,1.]])+q[:3],np.zeros(3))
np.testing.assert_allclose(got,[1,2,3],atol=2e-6)
print('Generalized load and translation inverse-kinematics checks passed')

n=spaces['ch07']; time=np.arange(10000)/100; data=np.sin(2*np.pi*5*time)[:,None,None]*np.ones((1,1,3))
p,v,a=n['process_mocap_data'](data,100,5)
ratio=np.sqrt(np.mean(p[100:-100]**2)/np.mean(data[100:-100]**2)); assert abs(ratio-.5)<1e-5
assert np.isnan(v[[0,-1]]).all() and np.isnan(a[[0,-1]]).all()
print('Two-pass cutoff gain',ratio)
n=spaces['ch08']; problem=n['GaussianProblem'](np.array([[1.],[3.]]),lambda t:np.full((2,1),t[0]),np.zeros(1),np.ones((1,1)),np.ones((1,1)))
np.testing.assert_allclose(n['map_estimate'](problem,[0]),[4/3],atol=1e-6)
problem.bounds=[(0,1)]; np.testing.assert_allclose(n['map_estimate'](problem,[0]),[1],atol=1e-7)
print('Unbounded and bounded Gaussian MAP passed')
n=spaces['ch09']; params=n['BeamParameters'](1,1,1,1)
beta=np.array([1.875104068711961,4.694091132974174,7.854757438237612]); exact=beta**2/(2*np.pi)
errors=[]
for ne in [4,8,16,32]:
    f,phi=n['shaft_modal_analysis'](params,ne); K,M=n['beam_matrices'](params,ne)
    np.testing.assert_allclose(phi.T@M@phi,np.eye(6),atol=1e-12)
    load=np.zeros(K.shape[0]);load[-2]=1
    x=np.linalg.solve(K[2:,2:],load[2:]);assert abs(x[-2]-1/3)<1e-9
    errors.append(np.max(abs(f[:3]/exact-1)))
print('Measured beam errors before criteria',errors); assert all(errors[i+1]<errors[i] for i in range(3));assert errors[-1]<1e-5
previous=None
for tm in [0,.1,.2]:
    p=n['BeamParameters'](1,1,1,1,tm);f,_=n['shaft_modal_analysis'](p)
    if previous is not None:assert np.all(f<=previous)
    previous=f
print('Beam first 3 modal errors',errors,'; mass-normalization, compliance, added-mass monotonicity passed')
n=spaces['ch10']; p=n['RotorParameters'](2,.1,20,.05);t=np.linspace(0,.5,1001);initial=[.3,-.1,.2,.1];u=np.array([.7,.3]);z=n['simulate_rotor'](lambda t:u,t,initial,p)
d=.4;c=-.3;A=1;ta=.05
v=-.1+A*(d*t+c*ta*(1-np.exp(-t/ta)))
q=.3-.1*t+A*(d*t*t/2+c*ta*(t-ta*(1-np.exp(-t/ta))))
np.testing.assert_allclose(z['q'],q,atol=3e-11);np.testing.assert_allclose(z['qdot'],v,atol=3e-11)
np.testing.assert_allclose(z['a'],u+(np.array(initial[2:])-u)*np.exp(-t[:,None]/ta),atol=3e-10)
p.damping=.2;p.gravity_scale=1
z=n['simulate_rotor'](lambda t:u,t,initial,p);E=.5*p.inertia*z['qdot']**2+p.gravity_scale*(1-np.cos(z['q']));power=z['tau']*z['qdot']-p.damping*z['qdot']**2
residual=E[-1]-E[0]-np.trapezoid(power,t);assert abs(residual)<1e-7
print('Rotor exact trajectory/activation and power residual',residual)
```

## Remaining Verification Boundaries

The review did not independently obtain every primary paper or confirm all
OpenSim parameter values against the exact historical model release. Published
anatomical ranges and population applicability remain literature checks, even
where their mathematical use is consistent. No subject-specific musculoskeletal
model, contact study, clinical controller or full golf swing was validated.

The shared `nomenclature.tex` and bibliography are dependencies beyond these ten
chapter sources; key resolution and already reviewed shared convention issues
are not an independent exhaustive audit of either file. Diagrams were read as
source descriptions; rendered figure geometry, PDF text and equations, metadata,
external video/notebook behavior and browser publication parity were not verified.
Source equality with the pinned edition closes an edition-selection ambiguity;
it does not make scaffold notebooks executable evidence or establish that a PDF
was actually built from the compared bytes.
