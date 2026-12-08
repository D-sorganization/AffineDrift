# Linked Volume IV: Full Manuscript Source Review

Review date: 2026-12-02. Reviewed the full readable LaTeX source of *Volume IV: Human Motor Control—The Neural Architecture of Movement*: twelve chapter files (3,669 lines) and `main.tex` (252 lines), 3,921 lines total. This is a full source read with independent mathematical checks and execution of every literal Python listing. It is not verification of every cited biomedical experiment, every external notebook, or a clinical/neural certification.

## Edition and Publication Boundary

`books/human-motor-control.qmd:15` calls the volume a provisional research-development manuscript and expressly denies validation as a neural mechanism, clinical account, human-performance model or deployable robot-control specification. The source and PDF links pin commit `fbee4da94fd699e9710f4c29b42a73a5113f08d4`; the notebook links separately pin historical scaffolds. These distinct artifacts must not be treated as one executed release.

The linked commit initially was not present locally. A read-only fetch acquired it. Comparing the entire `articles/The_Geometry_of_Motion/Volume_IV/` directory between that commit and the reviewed branch produced **no differences**. The PDF Git blob is `c00f1d35fc3a91ac48f9c682836d9306396b19e3` at both revisions. Consequently the current local manuscript/PDF reviewed here are byte-identical to those in the website's pinned edition; this lane is not silently substituting a corrected later manuscript for the linked source.

`pdfinfo` reports 84 pages and creation/modification date 5 October 2026. `pdftotext -layout` successfully extracted the PDF. Inspected its contents and representative revised passages, including parameter-count examples, Kalman/innovation distinctions, MOSAIC command-mixture counterexample, force–velocity example, adaptation and controller sections. These passages match the corresponding source topics. Byte identity to the pinned PDF and selected text agreement do **not** constitute a complete independently rendered PDF/source equivalence proof. The PDF uses ordinary sequential chapter numbering: the file named `ch07b_biology_nonlinear.tex` becomes printed Chapter 8, shifting later printed ordinals relative to filename/website Chapter 7B labels. Use chapter titles and source filenames to identify review locations.

## Findings Outcome

**No additional confirmed technical defect was established in this full manuscript pass.** The text has substantial scoped corrections and carefully distinguishes hypotheses, engineering constructions, mathematical conditions and human evidence. The independent examples below support those bounded conclusions. This outcome does not override defects in other books, website summaries, notebooks or implementations recorded elsewhere in this review package.

The manuscript itself does not claim that every chapter is scientifically certified. Its preface names previously corrected scopes and explicitly says those reviews do not certify every chapter or a human model. Maintaining that notice is material to interpreting the clean checks below.

## Chapter-by-Chapter Coverage

All paths below are relative to `articles/The_Geometry_of_Motion/Volume_IV/`. “Full read” includes prose, equations, examples, figures' source/labels, code listings and exercises; figure visual appearance and all cited-paper entailment were not separately tested.

| Source | Lines | Depth and Challenged Content |
|---|---:|---|
| `main.tex` | 252 | Full source read, including preface, edition boundary, chapter inclusion order, notation macros and bibliography setup. Formatting/package compatibility not rebuilt. |
| `chapters/ch01_dof_problem.tex` | 359 | Full read; level-set regularity versus tangent kernels, muscle-allocation feasibility, scaled UCM covariance, stochastic mechanism nonidentifiability, reaching code, nonlinear endpoint residual. |
| `chapters/ch02_curse_of_dimensionality.tex` | 162 | Full read; grid storage arithmetic, Monte Carlo assumptions, dense backward-pass proxy and retained state cost, command versus state dimension, hidden unstable mode, exercise bound. |
| `chapters/ch03_neural_architecture.tex` | 202 | Full read; anatomical and decoding scope, uniform/nonuniform population-vector calculations, covariance/gain equations and units, source-specific neural evidence boundaries. |
| `chapters/ch04_shallow_wide.tex` | 404 | Full read; serial depth and critical-path assumptions, latency/throughput distinction, equal-parameter comparison, factorization nonuniqueness and uncentered score, both executable listings. |
| `chapters/ch05_ideomotor.tex` | 181 | Full read; TEC scope, innovation versus goal error, precision versus gain, plant/predictor distinction, fixed-observation free-energy identity, MPC and one-step counterexample. |
| `chapters/ch06_internal_models.tex` | 264 | Full read; inverse range/residual conditions, Gaussian responsibility normalizers and units, mixture-of-inverses counterexample, expected-loss optimum, delayed predictor versus Smith loop. |
| `chapters/ch07_passive_control.tex` | 256 | Full read; Cartesian stance geometry, inertia/Coriolis/gravity signs and energy, contact/impact prerequisites, return-map stability, zero-command convention and nonadditive speed attribution. |
| `chapters/ch07b_biology_nonlinear.tex` | 835 | Full read; Hill/tendon/activation conventions, augmented state, force/power signs, HKB transition, UCM/controllability distinctions, impedance and stiffness, composite Lyapunov theorem and experimental falsifiers. |
| `chapters/ch08_cpg.tex` | 225 | Full read; rate-model equilibrium and antisymmetric instability, homogeneity/time scaling, entire oscillator listing, phase locking and Laplacian assumptions, finite-swing versus biological-CPG boundary. |
| `chapters/ch09_motor_learning.tex` | 239 | Full read; single/dual-rate recurrences, exact solution, washout/clamp state indexing, savings and hidden-state interpretation, restriction bias, full executable listing. |
| `chapters/ch10_computational_models.tex` | 298 | Full read; diffusion/HJB assumptions, deterministic LQR preconditions and solver, additive versus command-dependent noise, minimum jerk, information free energy versus mechanical energy. |
| `chapters/ch11_neural_to_robot.tex` | 244 | Full read; adaptive-law sign/units and excitation limits, torque-policy dimensions, full-space feedback versus synergy restriction, temporal-rank bounds and missing physical controller components. |

A combined read of the last three chapters returned a small truncated middle region; the complete Chapter 10 solver and surrounding argument were then read separately. No truncated source region is counted as read merely because its filename appeared in output.

## Executable Listings

Extracted and executed all **eleven** literal `lstlisting` Python blocks using `/workspace/review-venv/bin/python`, with each chapter in its own module namespace and successive blocks in that chapter sharing context. All eleven completed successfully:

- One listing each in Chapters 1, 2, 3, 6, 7, 8, 9, 10 and 11.
- Two listings in Chapter 4 (network counts and synthetic nonnegative factorization).
- Chapters 5 and 7B contain no literal Python listing.

Execution alone does not establish every function's contract or independent algorithm correctness. The code defines some functions/classes without running all examples, so the checks below also explicitly exercised selected operations and challenged their equations. No trained controller, whole walking model, biological dataset or notebook was substituted for these teaching listings.

Reproduction pattern from repository root:

```python
from pathlib import Path
import re, sys, types

for page in sorted(Path("articles/The_Geometry_of_Motion/Volume_IV/chapters").glob("*.tex")):
    module = types.ModuleType("review_" + page.stem)
    sys.modules[module.__name__] = module
    blocks = re.findall(
        r"\\begin\{lstlisting\}[^\n]*\n(.*?)\\end\{lstlisting\}",
        page.read_text(), re.S,
    )
    for block in blocks:
        exec(compile(block, str(page), "exec"), module.__dict__)
```

The listings were read before execution. Each is a local teaching calculation; this pattern should not be applied blindly to arbitrary downloaded code.

## Independent Mathematical and Numerical Checks

### Task Geometry, Counts and Decoding

- **UCM construction:** Executed Chapter 1's synthetic six-observation example. It gives null variance 0.0009, orthogonal per-dimension variance 0.00010000000000000015 and ratio 8.999999999999986. The isotropic control gives 0.9999999999999957. A 0.03-rad tangent step has actual endpoint residual `4.6752668028472406e-05` m despite a near-zero linearized error. This confirms the text's distinction between an exact level set and a tangent approximation.
- **Covariance does not identify the mechanism:** Independently evaluated `A C + C A.T + Q` for both proposed pairs with `C=diag(1,9)`; each residual is exactly zero in the calculation. Different restoring/noise models can therefore share the printed covariance and UCM ratio without demonstrating a particular neural controller.
- **Dimensionality proxy:** For `(n,m,H)=(4,2,10)`, the listing gives dense proxy 1200 and 160 stored Hessian entries. Restricting to one command gives 850 while Hessian storage stays 160, matching the claim that input reduction does not erase state curvature. The `8*10**n <= 8e9` exercise yields largest integer `n=9`.
- **Hidden unstable mode:** Directly applying `u=-2x` to `diag(-1,1)` makes both eigenvalues negative; restricting input to its first coordinate leaves the second mode at +1, as stated. This is a chosen counterexample, not a universal consequence of reducing input rank.
- **Population decoder:** Uniform eight-direction outer products sum to `4I`. For the nonuniform `(0,0,pi/2)` population, the listed function returns decoded direction `16.102113751986014` degrees for the nominal 30-degree construction, agreeing with the analytic bias. A zero gain produces a zero population vector with undefined direction; the chapter does not assign a physical velocity from its rate magnitude.
- **Network counts and NMF:** The executed Chapter 4 assertions confirm 21,960 versus 21,958 parameters and stipulated delays 50 versus 10 ms. The text correctly calls that a stage-cost assumption, not a measured speedup. The synthetic factorization loop executed at ranks 1–6; reconstruction score and one fixed seed are not treated as a unique neural mechanism or held-out model selection.

### Prediction, Inversion and Conservative Mechanics

- **Kalman calculations:** Prior variance 4, observation variance 1 and unit observation map yield gain/posterior variance 0.8; reducing prior variance to 0.25 yields gain 0.2. Measurement precision alone is not the gain. An exactly predicted miss can have zero innovation while retaining nonzero target error.
- **One-step goal versus prediction objective:** With a perfect predictor, squared prediction error plus positive command cost chooses zero command; adding the desired target yields `u=1/(1+lambda)`. This supports the printed distinction between inference and action/goal specification.
- **Gaussian responsibilities:** The executable fixed-bank likelihood returns `(2/3,1/3)` for identical zero residuals, variances 1 and 4, and equal priors. Including determinant normalizers is essential for this result. The command mixture 5.5 for gains 1/10 does not invert either actual plant; expected squared-error minimization gives `110/101=1.0891089108910892` under the declared fixed-probability loss.
- **Compass stance:** Re-derived the kinetic cross term from Cartesian hip/swing-foot velocities. It yields negative `m*l²*cos(q1-q2)` in the mass matrix and the printed velocity/gravity signs. With aligned angles 0.3 rad and zero speed, the listing gives `(2.8990532273, approximately 0)` rad/s², matching `(g/l*sin(.3),0)`.
- **Independent energy derivative:** At state `(.3,-.4,.7,-1.2)`, finite-differencing total energy along the supplied stance RHS gives `-7.105427357601002e-09` W at step `1e-6`, consistent with numerical roundoff/truncation about zero. This checks a conservative continuous stance phase, not contact admissibility, a reset map or an attracting gait.

### Biological-State, Oscillator and Stability Calculations

- **Hill/activation/tendon:** The declared shortening and eccentric curves give `1/6` and `1.25`, and their slopes agree at zero for the stated parameters. The negative path-length-gradient generalized-force convention is consistent with tendon tension doing positive work when it shortens a path. The tendon example gives 400 N, 4 J, 200 W average recoil, and activation after one time constant is `0.8/e=0.2943035529`. None is labeled measured human performance.
- **HKB transition:** Differentiating the first-order phase field gives in-phase/anti-phase rates `(-3,-1)` at `a=1,b=.5` and `(-1.8,.2)` at `b=.2`, agreeing with loss of anti-phase stability as `b/a` falls below one quarter. The manuscript correctly retains exact anti-phase as an unstable equilibrium unless perturbed.
- **Stiffness/impedance:** The material-plus-geometric stiffness formula follows by differentiating `-F(l(q))*grad(l)`. The antagonist example gives 18 N m/rad despite zero net torque. The fourth-root optimum evaluates to 100 N/m for the given surrogate; the stated upper bound clips a 200 N/m unconstrained solution to 150 N/m. The scalar compliance norm's resonance/nonresonance branches agree with minimizing `(K-M*omega²)²+D²*omega²`; dynamic stiffness is correctly distinguished from impedance and compliance.
- **Composite decay:** The unstable two-component coupling matrix has eigenvalues +1 and -3. The three-level sufficient decay matrix has smallest eigenvalue `0.717157287525381`, matching `1-.2*sqrt(2)`. The theorem's sum-of-weighted-bounds proof is consistent; it explicitly requires a positive-definite coupling matrix and reset analysis rather than inferring whole-system stability from stable parts.
- **CPG model:** Re-derived symmetric/antisymmetric linearizations and the stated instability interval. Numerically doubling both drive and initial state doubles the returned trajectory with maximum discrepancy `1.25e-8`; doubling both time constants and the sample-time grid preserves the state path within `7.71e-9`. This supports the exact homogeneity/time-scaling argument at numerical integration tolerance. It does not prove a unique cycle or biological frequency control. The two-phase locking range and neutral common phase are appropriately local and conditional.

### Learning and Robot-Control Calculations

- **Adaptation indexing:** Independently looped the scalar update over baseline/adaptation/washout inputs and compared the listing's filter implementation: maximum pretrial-state discrepancy `1.07e-14` and final-state discrepancy `7.11e-15`. The constant-perturbation asymptote is `21.4285714286` degrees, as printed. Washout uses `(a-b)^j`, whereas a zero-error clamp uses `a^j`; resetting only net output is not resetting the full hidden state.
- **LQR:** Explicitly solved the printed double-integrator case. The gain is `(1,sqrt(2))` and value matrix is `[[sqrt(2),1],[1,sqrt(2)]]`; CARE residual is `1.78e-15`. A stable decoupled unpenalized mode can have zero gain. The chapter conditions its solver on stabilizability/detectability and does not call deterministic CARE an arbitrary stochastic controller.
- **Command-dependent diffusion:** Substituting `V=p*x²` into scalar HJB gives command coefficient `r+sigma²*p`, gain `b*p/(r+sigma²*p)` and the stated backward-terminal Riccati equation. Additive diffusion contributes a state-independent trace term under the specified full-state linear/quadratic assumptions; persistent-noise infinite total cost and average cost are correctly distinguished.
- **Minimum jerk:** Differentiating the quintic verifies all six endpoint conditions, sixth derivative zero and maximum speed factor `15/8` at midpoint. The text does not equate this kinematic objective with metabolic or minimum-variance control.
- **Adaptive sign and units:** With `tilde(theta)=theta*-theta_hat`, the specified positive update cancels the tracking cross term and gives `Vdot=-k*e²`. The text distinguishes tracking convergence, continued existence, bounded-feature assumptions, excitation and parameter convergence. The `phi=0` counterexample is valid.
- **Rhythmic policy:** Explicitly evaluated the listed example to `(-1.5,-2)` joint torques. Eight phase-shifted same-frequency coefficient channels sampled at 137 times have uncentered rank 3 and centered rank 2, agreeing with the sine/cosine-span argument. The listing supplies neither plant stability nor contact-aware walking, and the manuscript says so.

## Scope of the Clean Outcome

This pass closes the former **local full-source reading gap** for this linked volume. It does not verify the original methods/data behind cortical tracing, patient adaptation, frog EMG, lamprey bursting, tendon stiffness, or other citations. The manuscript's explicit species/task/source distinctions are scientifically important, but accurate qualification does not replace primary-paper authentication.

Also not completed: a fresh LaTeX rebuild, visual inspection of every PDF figure/equation, accessibility tagging, all notebook scaffold execution, all possible numerical boundary inputs, a trained-policy comparison, human/animal/device experiments, or live website revision parity. The PDF's untagged metadata and absence of a rebuild are not treated as newly discovered mathematical defects. No result here authorizes biological, clinical, coaching or population claims.
