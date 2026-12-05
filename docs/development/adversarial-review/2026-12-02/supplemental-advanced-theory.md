# Supplemental Review: Full Advanced Tangent-Space Reference Sources

Review date: 2026-12-02. This closes the earlier targeted-screening limitation for the nine rendered long-reference and accessible-companion sources listed below. All source text, displayed mathematics, inline executable examples and local scope statements were read, using bounded chunks and rereading output-truncated sections. This is a full source-content review with selected independent derivations and executions; it is not a proof assistant certification, external-paper replication, full render, or exhaustive execution of every referenced test.

## Result

No additional substantive mathematical defect was confirmed in this pass. The intrinsic-dimension notation issue TS-01 in `supplemental-tangent-series.md` remains a narrow clarification, not a new repeated finding here. The distinction between local derivatives, finite perturbations, actual nonlinear interventions and empirical golfer claims is generally handled carefully in these revised references. Earlier unsupported benchmark and universal-convergence assertions are expressly withdrawn in several articles; they are not counted as current claims.

## Exact Source Coverage

Paths below are relative to `articles/tangent-hyperplane-articles/`.

| Source | Lines | Depth and Principal Checks |
|---|---:|---|
| `Tangent_Hyperplanes_Unified_Thesis.qmd` | 2065 | Full source reading: differentiability counterexamples; tangent bundle versus derivative; moving coordinate Jacobian; equilibrium stability; mixed second variations; fixed-reference transport; input kernel units; functional adjoint gradient; impulse/work accounting; Pontryagin signs and endpoint conditions; minimum-input and minimum-time examples; KKT bounds; integration methods and stability; full DDP/iLQR derivatives; MPC qualifications; orbital, arm and quadrotor examples; all appendices |
| `TABLE_OF_CONTENTS.qmd` | 253 | Full source reading: local equation reference, reading-path scope, propagated residual bound, DDP contraction, saltation, glossary and external-resource descriptions |
| `LAYMANS_TERMS_SUMMARY.qmd` | 146 | Full source reading: analogies checked against the actual hypotheses, C1 versus quadratic remainder, phase coupling, local versus finite input effects, optimization and hybrid claims |
| `Advanced/Contraction_Tangent_Unification.qmd` | 459 | Full source reading: closed-loop Jacobian, material metric derivative, regional path argument, Riccati cross-cost identity, finite-horizon degeneracy, discrete-time condition, normalized double-integrator certificate, coordinate/pullback rules, task-rank example, DDP penalty caveats, musculoskeletal derivative, additive-noise covariance, operational-space bias and critical damping, hybrid jump condition, executable example |
| `Advanced/Contraction_Tangent_LAYMAN.qmd` | 303 | Full source reading: error-decay units, conservative pendulum limitations, cost/Hessian normalization, scalar ARE, metric-rate formula, sampled implementation example, optimization convexity limits, stiffness/damping distinctions, task sensitivity, persistent disturbances, interpretation of safety and biological claims |
| `Advanced/Hybrid_Tangent_Spaces.qmd` | 564 | Full source reading: friction inclusion, jump accounting, saltation/time convention, off-guard reset extension, parameter derivatives, impact projection and loss, rotating/spinning contact limits, two-mass collision, contact reaction, full flow–jump composition, singular values versus eigenvalues, Zeno continuation, event-cost adjoint, DDP composition curvature, complementarity, compliant alternatives, executable one-bounce code and exercises |
| `Advanced/Hybrid_Tangent_LAYMAN.qmd` | 155 | Full source reading: contact-resolution distinction, restitution and energy versus sensitivity, finite impact-output interpretation, shaft/intervention/timing relationships, branch uncertainty and Zeno description |
| `Advanced/Residual-Aware_Control.qmd` | 625 | Full source reading: scaled variables and units, bilinear Hessian bound, open-loop versus composed closed-loop comparison, propagated residual, scalar counterexample, innovation interpretation, coordinate dependence, interval inversion and accumulation, mesh/cost consistency, switching feasibility, tube containment, humanoid/contact and golf output sensitivity, executable bound example, both proofs |
| `Advanced/Residual-Aware_Control_LAYMAN.qmd` | 160 | Full source reading: discrepancy taxonomy, step/mesh/control-time distinctions, prediction versus post-event diagnosis, withdrawn robot claims, terminal/task sensitivity, feasibility and uncertainty, analogies and scope |

Total: **4,730 source lines**. Critic manuscripts excluded by `_quarto.yml`, historical original-draft directories, PDF/TeX counterparts and unrelated book chapters are not silently included in this number. The separate compact-series report covers its additional 975 lines.

## Independent Calculations and Executions

### 1. Executed the Published One-Bounce Program and Added a Restitution Check

Extracted and executed the exact Python block from `Advanced/Hybrid_Tangent_Spaces.qmd`, including its own independently relocated-event initial-state finite-difference assertion. It passed. For the published initial height 1 m, initial speed zero, final time .7 s and restitution .8, the returned terminal state was approximately

```text
(height, upward_velocity) = (0.57765312 m, 1.10600445 m/s).
```

An additional centered finite difference in restitution (epsilon=1e-6) agreed with the returned parameter derivative to maximum absolute error `7.17e-11`. The earlier compact-series review independently checked initial-state saltation composition against an exact branch formula at a different initial velocity and observation time; it was not merely execution of this same implementation.

The formula was also checked analytically: flight impact time is independent of restitution, while outgoing speed is `e*sqrt(v0²+2*g*h0)`. Therefore the terminal derivative with respect to e is `speed*(remaining_time,1)`, provided the horizon remains strictly between the first and second impacts as the code requires.

### 2. Executed the Published Riccati/Contraction Certificate

Executed the Python block in `Advanced/Contraction_Tangent_Unification.qmd`, including its positive-metric and Lyapunov-residual assertions. It returned

```text
K = [4, 3]
metric length-decay rate = 1.276393 s^-1.
```

Independent algebra agrees: with A the double-integrator matrix, B=(0,1)^T, Q=diag(16,1), R=1, the stated S=[[12,4],[4,3]] gives `A^T*S+S*A-S*B*B^T*S+Q=0`. The closed-loop eigenvalues have real part -1.5; this does not replace the worst-direction normalized metric rate. The source correctly distinguishes them.

### 3. Executed the Published Sampled Orbital Calculation

Executed `sampled_cw_example` from `Tangent_Hyperplanes_Unified_Thesis.qmd`. Its exact sampled transition/Riccati example reproduced the stated values:

```text
terminal position (m):
[1.666171027578378e-06, 3.0485864103979576e-07, 1.486598278574447e-07]
terminal velocity (m/s):
[-0.050712679795915525, 0.011739798543581197, -0.008396099173575467]
objective: 1.227967753446626
peak force norm (N): 0.0936039374290483
integrated force norm (N s): 39.39750873806047
```

This verifies the printed example against its published program. It does **not** independently establish the article's separate claim about agreement with a condensed quadratic solver or continuous integration; those comparisons were not rerun by this lane. The text appropriately calls the endpoint a soft-penalty tradeoff rather than successful docking, since substantial final velocity remains.

### 4. Independently Verified the Nonlinear Adjoint Gradient

Reimplemented the manuscript's scalar example using independent SciPy integrations with dense output:

```text
xdot = x² + u, x(0)=.2, T=.3, nominal u=.4
terminal cost = x(T)²/2
running cost = (x²+.1*u²)/2
direction v(t)=1+t
adjoint: lambda_dot=-2*x*lambda-x, lambda(T)=x(T).
```

Quadrature of `(lambda+.04)*(1+t)` gave `0.15779476126213868`. Centered differences of the **full nonlinear integrated objective**, perturbation epsilon=1e-5, gave `0.15779476126298597`. Absolute discrepancy was `8.48e-13` under integration tolerances rtol=1e-11, atol=1e-13. This supports both the Hamiltonian/adjoint sign and the integral functional-gradient pairing for the declared example.

### 5. Independently Verified a Non-Diagonal Impact Metric

For M=[[2,.4],[.4,1]], contact row J=(1,-1), incoming velocity (-2,1), and e=.6, formed

```text
W=J*M^-1*J^T
P=M^-1*J^T*W^-1*J
v_plus=(I-(1+e)*P)*v_minus.
```

Direct kinetic-energy subtraction gave `1.3945263157894736`; the article's loss formula `.5*(1-e²)*(J*v_minus)^T*W^-1*(J*v_minus)` gave `1.3945263157894738`. Difference was `2.23e-16`. This tests the mass-metric rather than Euclidean projection with genuinely coupled inertia.

### 6. Independently Checked Mixed-Interaction Transport

For `xdot=a*x+u²`, zero initial state, a=2, T=.7, epsilon=.02 and constant input directions v1=.3, v2=-.4, four exact scalar rollouts gave interaction `-0.00014664959840854434`. The manuscript's transported mixed formula `2*epsilon²*v1*v2*expm1(a*T)/a` gave `-0.00014664959840854437`. The lack of a factor 1/2 in the mixed four-run interaction is correct; self-variation error has a different factor convention.

## Analytic Challenges That Did Not Establish New Defects

- The full manuscript explicitly states that full vector fields have derivatives into the tangent bundle, and that coordinate variational dynamics require the moving-basis term. It does not equate flow transport with parallel transport.
- Its scalar C1 example and nonadditive directional derivative expose the right regularity distinction. The finite time-step expansion requires a bounded third time derivative rather than only arbitrary C1/input histories.
- The worked pendulum's imaginary eigenvalues are correctly called inconclusive; conserved energy provides a separate local stability proof. The manuscript does not infer a nonlinear stability theorem from those eigenvalues alone.
- Input kernel values are correctly treated as densities integrated against a function and time, rather than as finite endpoint effects of changing a bounded input at one isolated instant.
- The Hamiltonian uses a consistent positive-running-cost minimization convention. Abnormal extremals, singular arcs, endpoint multipliers, free-time conditions, active path constraints and the distinction from mechanical energy are explicitly qualified.
- Coupled quadratic bounds correctly require weighted projection; componentwise clipping is not presented as generally optimal. Full DDP retains the value-gradient-weighted dynamics Hessians; iLQR omits them. Regularization, acceptance, constraints and convergence are separate.
- Riccati positivity and regional metric containment are required for contraction. The articles distinguish a stiffness matrix, inertia matrix, full-state contraction metric and rank-deficient task pullback. Persistent stochastic noise is not asserted to disappear merely because mean errors contract.
- The hybrid source includes the event-time term, reset extension invariance, event-cost accumulation and all smooth flow segments. It distinguishes reset energy loss, saltation singular-value gain and periodic return-map stability.
- The residual source bounds the actual joined state/input deviation and transports its Taylor forcing. Its logarithmic interval rule is dimensionally consistent; simply subdividing an unchanged comparison does not erase accumulated error. A Taylor-valid radius is not passed off as a robust invariant tube.

## Remaining Limits

Full source reading is not independent reconstruction of every citation or every referenced test. The inline examples above ran in the actual cloud Python/NumPy/SciPy environment and passed their stated assertions; external paper claims, all APIs linked from the prose, all scientific source code modules and graphics were not exhaustively rerun. This lane made no browser/deployment comparison, Quarto/PDF parity check, physical measurement or golfer experiment. The source's explicit withdrawals and proposal labels remain part of the review conclusion, rather than being counted as current performance evidence.
