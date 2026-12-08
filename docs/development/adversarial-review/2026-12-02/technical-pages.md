# Technical Pages and Companion-Code Review

## Scope and Method

Review date: 2026-12-02. This report reviews source content, not a live rendered deployment. It makes no claim that the deployed website matches this checkout. Line numbers refer to the reviewed source and should be relocated by quoted text after changes.

The primary surface is the public UpstreamDrift reference material under `pages/`. Companion source was inspected with `git show SHA:path` in `/workspace/UpstreamDrift`, using the **revision actually cited by the page** rather than assuming that current `main` establishes historical behavior. Mathematical counterexamples were derived independently. No application source or published technical article was modified in this review.

Severity: P1 means an important scientific or integration error likely to corrupt a calculation; P2 means a substantive misleading interpretation or missing condition; P3 means a narrower presentation defect. Confidence describes the finding, not empirical model validity.

## Findings

### TP-01 — The Conventions Reference Gives Incompatible Floating-Base Contracts

**Severity:** P1. **Confidence:** high. **Status:** confirmed internal contradiction and confirmed conflict among pinned upstream authorities.

**Locations:**

- `pages/upstreamdrift-conventions.qmd:58–64`: declares canonical-v2 velocity as `[base_linear_world_m/s, base_angular_body_rad/s, joint_rates…]`.
- `pages/upstreamdrift-conventions.qmd:78`: calls JaxSim output canonical `[angular; linear]`.
- `pages/upstreamdrift-conventions.qmd:180`: states “Suite Jacobian and canonical-v2 base `v`: **angular then linear**”.
- `pages/upstreamdrift-conventions.qmd:184–189`: instructs readers to start from canonical-v2 when reading dynamics APIs.

These are not alternative equivalent arrays without conversion. The six entries change physical meaning. A Jacobian's spatial row order does not determine the order of generalized coordinates/speeds.

**Pinned source evidence:** At cited revision `c8814a1b9d120ce382ee1de9a6583bb5ef569a15`:

1. `docs/conventions/canonical-v2.md:38–58` prescribes linear-world followed by angular-body, matching the first declaration on the AffineDrift page.
2. `src/engines/physics_engines/jaxsim/jaxsim_backend.py:100–131` concatenates `[base_angular, base_linear, joint_velocities]`; its setter reads angular from `v[:3]` and linear from `v[3:6]`.
3. `src/shared/python/engine_core/velocity_conventions.py:1–8` says six-dimensional floating-base vectors are angular-first. Its `CANONICAL_VELOCITY_REPRESENTATION` is `VelocityRepresentation.INERTIAL`, meaning both components are world expressed, rather than the body's angular frame prescribed by the document.
4. The JaxSim backend's `_jaxsim_vel_repr` selects `VelRepr.Inertial` for that canonical setting. The row's reference to the backend default being mixed must not be read as the convention selected by this wrapper.

Thus simply choosing either prose declaration and calling it the single upstream truth would hide an actual inconsistency in the cited upstream revision. This is a contract reconciliation problem, not only an AffineDrift typo.

**Minimal failure example:** A reader following the page's main contract passes `v=[1,0,0,0,0,0]` to the cited JaxSim setter expecting 1 m/s world-X translation with no rotation. The implementation instead requests 1 rad/s angular-X velocity with no translation. At nonidentity orientation, angular-body versus angular-world adds a second independent discrepancy even after permuting the blocks.

**Impact:** Engine swaps, state replay and cross-engine comparisons can silently compare different physical states while shapes and dimensions pass. Unit confusion affects power and dynamics calculations as well as visualization.

**Recommended correction:**

- Distinguish canonical-v2 document contract, `PhysicsEngine`/backend output, spatial Jacobian row order, and native engine state as separate named interfaces.
- Explicitly flag the contradiction at this pin; do not promise that one canonical array is accepted by all wrappers.
- Document an actual boundary conversion for each supported route, including angular frame and reference point.
- Add a pinned executable conformance example using distinct linear and angular components and a nonidentity orientation. A shape-only or zero-state example cannot detect this error.
- Coordinate a separate UpstreamDrift contract repair before restoring a universal statement.

**Reproduction:**

```bash
# In the UpstreamDrift checkout; read-only historical inspection.
git show c8814a1b9d120ce382ee1de9a6583bb5ef569a15:docs/conventions/canonical-v2.md
git show c8814a1b9d120ce382ee1de9a6583bb5ef569a15:src/shared/python/engine_core/velocity_conventions.py
git show c8814a1b9d120ce382ee1de9a6583bb5ef569a15:src/engines/physics_engines/jaxsim/jaxsim_backend.py
```

### TP-02 — Reserve RMS Is an Optimization Residual, Not Proof of Muscle Infeasibility

**Severity:** P2. **Confidence:** high. **Status:** confirmed by the page's own optimization problem and pinned implementation.

**Location:** `pages/upstreamdrift-capture-to-model-pipeline.qmd:388–403`, especially “Reserve actuators cover every spec coordinate; their RMS measures what muscles cannot reproduce.”

The displayed solver minimizes squared activations plus a finite penalty on squared reserve effort. That is a tradeoff objective. It can prefer some reserve even when the muscles could reproduce the complete torque with zero reserve. The physiological interpretation therefore exceeds what the mathematics establishes.

**Counterexample:** Use one muscle and one coordinate, zero passive force, unit active torque gain, requested torque `tau=0.5`, and activation bounds `0 <= a <= 1`. The exact constraint is `a+r=0.5`. The objective is

```text
J(a) = a² + w(0.5-a)²
```

For every finite `w>0`, its unconstrained optimum is within the activation bounds:

```text
a* = 0.5w/(1+w)
r* = 0.5/(1+w) > 0
```

Yet `a=0.5, r=0` is feasible. A nonzero reserve cannot establish inability to supply torque.

At the pinned implementation's default `reserve_weight=100`, the optimum has `a*=0.49504950495049505`, `r*=0.004950495049504955` and objective `0.24752475247524752`; the zero-reserve feasible candidate costs `0.25`. The solver has a reason to choose reserves unrelated to actuator infeasibility. At `w=1` the same issue is much larger (`a*=r*=0.25`). These normalized examples establish the logical counterexample, not an estimate of human muscle error.

**Pinned source:** `src/shared/python/myofullbody/redundancy.py` at `ca9d8887f2ed46de484b64615dd4a50148e07bd0`: `solve_frame` around lines 187–219 gives the finite default weight and the same objective; `_objective` around lines 172–184 eliminates reserve as `offset-gain@activation`; lines 263–285 calculate RMS and peak. The source docstring repeats the same overinterpretation, so faithfully quoting upstream does not resolve it.

**Additional qualification:** Even a true minimum residual under those activation bounds establishes mismatch under the declared muscle strengths, moment arms, kinematics and model parameters. It would not independently identify a biological weakness or validate a model of a participant.

**Recommended correction:** Describe RMS as residual reserve effort in the chosen penalized optimum. State the reserve weight, effort units and sensitivity to that weight. If inability to reproduce requested torque is the question, separately solve a bounded feasibility problem or minimize reserve norm before minimizing activation effort (lexicographic optimization). Report solver convergence/tolerance and uncertainty in muscle-model parameters.

**Reproduction:** This dependency-free Python evaluates the analytical optimum:

```python
for w in (1, 100):
    tau = 0.5
    a = w * tau / (1 + w)
    reserve = tau - a
    print(w, a, reserve, a*a + w*reserve*reserve, tau*tau)
```

Executed during review; output agrees with the values above. This independently verifies the objective's implication; a full MuJoCo muscle simulation was not executed.

### TP-03 — The Force-Fibre Article Reuses an Orthonormal Basis as a Scaled Basis

**Severity:** P2. **Confidence:** high for the stated mathematical incompatibility. **Status:** confirmed prose/notation error; no claim of a runtime solver defect.

**Locations:** `articles/after-one-solution-null-space-exploration.qmd:244–256`, especially the P4 orthonormality hypothesis, radius-bound proof, normalized residual equation, and final sentence that “The basis N already carries variable_scale”.

P4 assumes Euclidean-orthonormal columns of N. Its radius bound uses `||z-z0|| = ||x-x0||`, which requires precisely that assumption. Immediately afterward the numerical classifier changes the denominator to `||s_x * c||`, asserts the residual is in `[0,1]`, and explains that N already contains the variable scaling. A general positive diagonal scaling does not preserve Euclidean orthonormality. The same N cannot serve both contracts without a conversion.

**Counterexample if N retains P4's meaning:** take `A=[1,0]`, `N=(0,1)^T`, `c=(0,1)^T`, and `s_x=(1,0.1)`. The displayed normalized residual is `1/0.1=10`, contradicting `[0,1]`. Every hypothesis about the basis is satisfied.

**Counterexample if N instead means the scaled basis:** take `N_s=(0,0.1)^T`, `Omega={(0,t): 0<=t<=1}`, `x0=(0,0)`, and enclosing physical Euclidean radius `R=1`. Reusing that N in P4(iv) gives a variation bound `||N_s^T c|| R=0.1`, while the actual change in `c^T x` reaches 1. This demonstrates why the scaled classifier basis must not be substituted into the theorem.

**Correct formulation:** Let D=diag(s_x), choose Euclidean-orthonormal Z spanning `ker(A D)` in normalized coordinates, and define the physical basis `N_s=D Z`. The numerical residual `||Z^T D^T c||/||D^T c||` is at most one. Keep P4's physical orthonormal basis distinct, or restate its enclosing radius in the normalized-coordinate metric and use N_s consistently. Define zero-functional behavior separately.

**Impact:** The article concerns identifiability and certified allocation envelopes. Mixing these basis contracts can misclassify near-invariance under unit changes and understate a physical variation bound. The exact row-space theorem itself remains correct; the problem is the numerical bridge and symbol reuse.

**Recommended correction:** Use separate symbols for the physical orthonormal basis, normalized orthonormal basis, and scaled physical basis; state which coordinate norm defines every radius. Add an anisotropic-scale example that checks both the classifier and bound. The all-unit-scale example currently shown cannot expose this inconsistency.

## Items Examined Without a New Confirmed Finding

A clean result here means no additional defect was established in this pass, not mathematical certification.

- `pages/big-idea.qmd`: explicitly distinguishes drift capacity from effort and explains that later drift includes earlier input history. Its counterfactual introduction is appropriately model-qualified.
- `pages/tangent-hyperplanes.qmd`: fixed-state finite-input exactness is conditioned on control-affine dynamics and fixed mode; finite-time linearity is explicitly denied.
- `pages/Golf_Control_Theory.qmd`: bounds coaching interpretation and uses the capacity DCR. Universal-joint anatomical adequacy remains a topic for the biomechanics reviewer.
- `pages/notation-quick-reference.qmd`: includes same-state versus integrated-trajectory caveat; a condensed reference should not be used to replace full constraint/manifold assumptions.
- `pages/upstreamdrift-engine-protocol.qmd`: reviewed interface table, decomposition caveats, counterfactual name conversion, timestep table and cross-engine tolerance table. Pinned `cross_engine_validator.py` constants agree with the displayed values and severity thresholds. They are code policy, not empirical engine equivalence.
- `pages/upstreamdrift-backend-traces.qmd`: reviewed sample/control alignment, time-origin explanation, persistence declarations and examples. No complete execution of these examples was performed in this pass.
- `pages/upstreamdrift-getting-started.qmd` and `pages/upstreamdrift-headless-and-agents.qmd`: inspected install and CLI/API instructions. The cited README at `4a1c5f43433c8bbfbe48e269fb0fcfeb61266829` does contain the displayed historical MATLAB prerequisite and mandatory submodule declaration. Current upstream policy may differ; that alone is not a falsification of the pinned historical description.
- `pages/upstreamdrift-capture-to-model-pipeline.qmd`: additionally checked bundle residual structure, default weights, robust reweighting and anthropometric sensitivity arithmetic against the cited source. The upper-arm inertia length-only ratio is approximately 1.321, consistent with the text. The page already disclaims population accuracy and synthetic-to-field transfer.

## Follow-Up Questions That Are Not Confirmed Findings

1. **Triangulation covariance:** `pages/upstreamdrift-capture-to-model-pipeline.qmd:140–146` reproduces `sigma² pinv(JᵀJ)`. This is a useful full-rank local approximation with stacked view Jacobians and the assumed noise model. At deficient rank, a pseudoinverse has zero eigenvalues along unidentified directions, which are not evidence of zero uncertainty. The pinned triangulator includes explicit degeneracy rejection, so a generic singular-camera counterexample alone does **not** prove that its public path reports a false finite covariance. A targeted follow-up should test near-degenerate retained geometries and the numerical pseudoinverse cutoff, then document rank/conditioning and the relationship to the confidence-weighted DLT estimator. Do not turn this open question into a confirmed runtime bug without that check.
2. **Historical navigation pins:** object checks could not inspect `8cc236c6879e7535bb6bd15aecbe3396fb6dbb36` and `98165272f404e6752ec573e05e30a0def7562e0d` in the available UpstreamDrift object database. This is a local evidence limitation, not proof that GitHub links are broken or the commits never existed. It limits direct verification of `pages/overview.qmd` and `repositories/repositories-3d-model.qmd`.

## Coverage Ledger and Remaining Work

**Deep source review:** the ten named technical pages above, with the companion-source checks specifically described. The shared primary task's source inventory is the authoritative full-site ledger; this subreport does not claim all website content was checked.

**Additional reading/screening:** `pages/overview.qmd`, selected glossary technical entries (generalized coordinates, null space, underactuation), technical assertions located across `pages/*.qmd` using searches for exactness, validation, guarantees, observability, rank and reproducibility, and initial portions of the repository catalog. Nontechnical page HTML and contact/privacy/accessibility behavior were not audited.

**Additional mathematical articles:** inspected `articles/degrees-of-freedom-and-dimensionality.qmd` (dimension/cardinality distinction, reduced-grid example, passive flow, contraction conditions, algorithmic complexity, PCA); `articles/force-mobility-matrices.qmd` (budget metrics, reciprocal construction, rank handling, dynamics and compliance); `articles/drift-control-ratio.qmd` (main definition, norm transport, nonlinear coordinate counterexample, constant drift, short-time convexification, Gramian and event derivative); and later sections of `articles/null-space-constraint-jacobian.qmd` (moving constraint reduction, Lie-bracket caveats, projector proof). No new confirmed flaw was found in those inspected sections. These are partial source audits; not every example or linked test was independently executed.

**Not completed in this lane:** a line-by-line audit of all 34 page sources; full glossary; all seven repository pages; every interactive tool and associated JS branch; full early null-space derivation; separate stability/reachability articles; authentication/security behavior of the live API; all external literature citations; live website rendering, interactive browser checks, or installed-engine parity. Other review lanes may cover parts of this list. These remain explicit coverage gaps unless the integrated ledger records otherwise.

Additional coverage after the first checkpoint: read the complete `articles/secondary-axis-stability.qmd` free-body, forced-support, impulse and hypothetical-spectrum analysis; no new confirmed defect found. Read the first 180 lines of `articles/nonlinear-control-insights.qmd` and the first 340 lines of `articles/after-one-solution-null-space-exploration.qmd`; the latter produced TP-03. Remaining portions and runtime implementations were not comprehensively audited.
