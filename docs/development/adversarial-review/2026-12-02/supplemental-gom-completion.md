# Geometry of Motion Volume I and Overview Completion

Review date: 2026-12-02. This supplement closes the prose-reading gaps left by the selective derivation and executable-example review in `geometry-books.md`. It records a complete source read of the ten Volume I chapters and four overview/index sources below, including displayed mathematics, code, exercises, qualifications, and explanatory prose. It does not claim formal verification of every proof.

## Coverage

All paths in this table are relative to `articles/The_Geometry_of_Motion/quarto/`. Every listed source was read completely, in bounded chunks; truncated tool outputs were reread in smaller chunks before recording coverage.

| File | Lines | Additional review depth |
| --- | ---: | --- |
| `ch01_foundations.qmd` | 1,144 | Tangent spaces, directional versus Fréchet derivatives, moving bases, Lie groups, actuator coordinate conventions, exact first variations, finite perturbation limits, accessibility, friction and saltation |
| `ch02_variational.qmd` | 550 | Integral remainder, time-ordered STM, initial-state adjoints, determinant identity, Gramians, moving-frame terms, QR ordering, symplectic integration |
| `ch03_superposition.qmd` | 534 | Same-state force decomposition, double-pendulum derivation, power/passivity, actuator dynamics and affinity, brackets, feedback linearization |
| `ch03b_induced_acceleration_biomechanics.qmd` | 221 | Mobility symmetry versus normalized directional indices, muscle channels, constrained-force attribution, baseline counting, scientific scope |
| `ch04_contraction.qmd` | 1,064 | Regional and finite-distance hypotheses, metric derivatives, cascade weighting, partial versus full contraction, CCM hypotheses, controller integrability, discrete rates, disturbance and stochastic caveats |
| `ch05_optimal_control.qmd` | 480 | Cost cross terms, Riccati/DDP recursions, regularized-policy substitution, convergence hypotheses, pendulum regulator, MPC terminal argument and physiological limitations |
| `ch06_duality.qmd` | 484 | Continuous/discrete completion, norm versus value rates, finite horizons, geodesic counterexample, common-gain and return-difference arguments, game Riccati identity, filtering/observer derivatives and separation |
| `ch07_counterfactuals.qmd` | 717 | Intervention definitions, existence, constrained branches, capacity versus realized ratios, event sensitivities, energy differences, identification, contraction and worked two-link example |
| `ch08_applications.qmd` | 423 | Independent rigid/flexible kinetic-energy assembly, Schur elimination, causal interventions, output covariance, robot reachability, spacecraft cost and vehicle scheduling |
| `ch09_parallel_mechanisms_constrained_dynamics.qmd` | 394 | Constraint regularity, vector/covector projections, reactions, redundancy, screw transformations, contact power, reachability, geometric phase and numerical constraints |
| `index.qmd` | 89 | Series status, frame convention, edition and volume framing |
| `volume0.qmd` | 34 | Primer overview and declared prerequisites |
| `volume1.qmd` | 36 | Local/infinitesimal scope, drift/input and finite-intervention framing |
| `volume2.qmd` | 29 | Feasibility, event objectives, transverse-scope and evidence framing |
| **Total** | **6,199** | **Full source read** |

The included generated LQR example and Volume II contents are covered by the parent/global-include and separate Volume II review; they are not silently added to this table's count. Other agents are completing Volume 0 and canonical LaTeX Volumes III–V. Archived/pinned LaTeX Volumes 0–II have not received exhaustive source-by-source parity verification against these QMD editions. Complete prose reading means the readable source was examined, not that all linked literature was independently replicated, all diagrams were inspected, or every exercise was solved.

## GCI-01 — Constraint Mobility Is Called Operational-Space Inertia

- **Severity:** P3 / Low, terminology and dimensions.
- **Confidence:** High.
- **Evidence:** `articles/The_Geometry_of_Motion/quarto/ch03b_induced_acceleration_biomechanics.qmd:176` defines “the operational-space inertia” as `K_c = J_c M^{-1} J_c^T`.
- **Why this is incorrect:** For ordinary Cartesian task coordinates, the inertia mapping task acceleration to task force is `Lambda = (J M^{-1} J^T)^{-1}` under the stated full-row-rank assumptions. The displayed `K_c` is its inverse, the constraint/task mobility (also called an inverse task inertia or Delassus operator). For one translational coordinate with `M = 2 kg` and `J = 1`, this definition gives `K_c = 0.5 kg^{-1}`, whereas task inertia is `2 kg`. The distinction is already important to this chapter's otherwise correct emphasis on reciprocals versus inverse-matrix elements at lines 145–154.
- **Practical scope:** The equations for the multiplier, curvature acceleration and constrained response at lines 178–185 correctly use `K_c^{-1}`. This is not evidence that the mechanics or numerical results are wrong. General constraint rescaling also changes the matrix units, so “constraint mobility” is the least ambiguous generic name.
- **Remediation:** Replace only the noun phrase with “constraint-space mobility (inverse operational-space inertia for Cartesian task coordinates).” Preserve the definition and subsequent inversions.
- **Independent check:** The scalar example above follows directly by applying a force `F` to a `2 kg` mass: `a = F/2`; its acceleration-per-force response is `0.5 kg^{-1}`.

## Existing Finding Confirmed, Not Counted Again

`geometry-books.md` GOM-01 remains supported by the full surrounding chapter. At `ch07_counterfactuals.qmd:181`, the text correctly writes `a(q,0,u) = a_0(q,0) + B_a(q,0)u`, but then says this “matches pointwise ZVCF (control).” Its preceding sentence declares the site-wide control operand to be `M^{-1} tau`; a retained nonzero baseline makes these different. The scalar pendulum counterexample in the initial report applies. The surrounding ZVBL renaming and careful intervention definitions improve the chapter, but do not remove this remaining equality error. The velocity-reset exercise near the chapter end also retains “zero-input and control-preserved ZVCF” wording and should be reconciled when fixing the existing finding.

## Independent Mathematical Checks and Positive Results

These checks supplement, rather than replace, the 13 executed literal Python examples in the initial geometry report. The additional calculations below ran with NumPy 2.3.5 and SciPy 1.17.0. Randomized checks used `numpy.random.default_rng(20261202)` and are finite consistency tests, not proofs over the full parameter domain.

1. **Rigid three-link inertia, independent construction.** For 100 random relative-angle postures sampled uniformly from `[-3,3]^3`, assembled each center-of-mass Jacobian directly from the position chain, then formed `sum_i(m_i J_i^T J_i + I_i w_i w_i^T)` using the masses, lengths and inertias specified in `ch08_applications.qmd`. Compared with all six entries of its closed-form matrix. Maximum absolute discrepancy: `8.881784197001252e-16`. This checks the otherwise easy-to-miss doubled coupling coefficients.

2. **Constraint elimination and dual projections.** For 100 random five-coordinate/two-constraint systems, used `M=A^T A+I`, full-row-rank random `J`, random applied force and random curvature term. Independently checked `P^2=P`, `P^T M=MP`, `J a=-gamma`, and `M a=F+J^T lambda` with the displayed multiplier and reduced acceleration. Maximum projector/mass-adjoint residual: `5.2735593669694936e-15`; acceleration-constraint residual: `2.55351295663786e-15`; force-balance residual: `4.440892098500626e-15`. These calculations support the sign and projector placement in Chapters 3b, 7 and 9, including the required curvature offset. They do not test unilateral contact feasibility.

3. **Explicit pendulum Riccati solution.** Substituted Chapter 5's displayed `p11`, `p12`, `p22` into the CARE for `A=[[0,1],[10,-0.1]]`, `B=(0,1)^T`, `Q=diag(100,10)`, `R=0.1`, and separately called `scipy.linalg.solve_continuous_are`. CARE residual norm: `7.105427357601002e-15`; maximum difference from independent solver: `1.4210854715202004e-14`. Feedback gains: `(43.1662479,13.55073243)`; closed poles: `(-3.16211956,-10.48861287)`. The source correctly limits this to linearized balance and does not claim demonstrated swing-up.

4. **SISO return-difference identity.** For the independently chosen coupled system `A=[[0,1],[-2,-0.4]]`, `B=(0,1)^T`, `Q=diag(3,2)`, `R=1`, solved the CARE and evaluated the Chapter 6 identity at 100 frequencies from 0 to 10. Maximum residual in `|1+K(jwI-A)^{-1}B|^2-1 = z^*Qz`: `2.1316282072803006e-14`. The chapter correctly treats this as a frequency-response disk, distinguishes pole locations and structured uncertainty, and excludes automatic transfer of full-state margins to LQG or saturated implementations.

5. **Analytical qualifications preserved.** The full read found explicit limitations where an abbreviated review could otherwise create false positives: the contraction chapter retains invariant/path-domain and uniform metric assumptions; CCM synthesis requires input-dependent Jacobian/metric terms and controller construction; the DDP chapter distinguishes local numerical convergence from global optimality and includes nonidentity regularization metrics; the duality chapter distinguishes coordinate Hessians from tensors and optimal paths from geodesics; the applications chapter explicitly labels its golf model manufactured and its two modal frequencies incompatible with one uniform-beam stiffness. These are not reported as missing safeguards.

6. **Counterfactual and energy accounting.** Chapter 7's finite-branch drift difference, signed work versus effort distinction, dissipative energy-gap correction, moving-support caveats, bounded-input isolated-time observation and event-time derivative are consistent with their declared assumptions. Chapter 9's ideal stationary-contact zero power does not assert zero momentum exchange; its geometric-phase example explicitly requires symmetry and the appropriate momentum boundary condition. No additional substantive defect was established in these portions.

## Limits of This Completion

This review closes the listed Volume I/overview prose gap. It adds one low-severity terminology finding and independently confirms the previously reported ZVCF mismatch. It does not certify every theorem, numerical table, citation attribution, physiological statement or edition match. The finite randomized checks cannot establish global positivity, controller feasibility, contact admissibility, or biological validation; those claims remain governed by the hypotheses and evidence declared in each source.
