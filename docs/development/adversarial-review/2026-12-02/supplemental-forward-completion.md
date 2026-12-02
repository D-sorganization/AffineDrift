# Forward Matching Early-Chapter Completion Review

## Scope And Result

Completed full source reading of chapters 01–14, including every long source line, displayed derivation, exercise, solution and reference/caveat paragraph. This closes the earlier partial-depth coverage rather than replacing previous findings. The 14 chapters total 1,493 lines. Also fully read `index.qmd`, `_quarto.yml` and `_metadata.yml`. The book has 27 numbered chapters plus the index: `_quarto.yml` lists 01–27, and there is no numbered 28 source chapter. The prior supplement covers 15–27.

One additional bounded teaching inconsistency is recorded below. Existing BIO01 (Hermite–Simpson aliasing), BIO05 (conditional-prior versus marginal inference), BIO02 (adaptive-design assumption boundary) and FDM01 (feedback-gain semidefiniteness) retain their original reports and are not duplicated as new findings. No test repeats were run for this source-reading completion.

## FDC01 — Muscle-Count Exercise Overstates What Rank Proves About Feasible Uniqueness

**Severity:** Medium, localized exercise/solution inconsistency. **Confidence:** High.

**Evidence:** `articles/forward_dynamics_matching/05_inverse_methods.qmd:77` answers the 18 muscle/6 coordinate exercise by deriving algebraic nullity and concludes the count “immediately rules out uniqueness from six net moments alone.” Earlier line 23 explicitly recognizes a unique nonnegative solution can exist in a special case. The detailed nullity explanation at 59 correctly says `n-rank(R)` applies before inequality and muscle-force constraints. The exercise's final unconditional inference drops that qualification.

**Counterexample:** Let `R=.03[I6 I6 I6]` in metre moment arms,18 nonnegative tensile forces `f>=0`, and six measured net moments `tau=0`. This matrix has full row rank 6 and unconstrained nullity 12. Nonetheless each row requires the sum of three nonnegative forces to equal zero, uniquely giving all 18 forces zero. Its nonzero algebraic null directions leave the admissible nonnegative cone. If a nonzero bounded example is preferred, impose `0<=f_i<=100N` and `tau_j=9Nm`: each group of three must attain its upper bound, uniquely giving every force 100 N. These are declared mathematical configurations, not assertions that real golfers attain those conditions.

**Impact:** The exercise teaches that raw redundancy counts prove nonuniqueness of the physically admissible inverse at every load. Generic muscle-allocation ambiguity is well supported, but this stronger statement is false and conflicts with the chapter's own caveat. A bound/prior selecting a solution still must not be represented as a new measurement.

**Remediation:** State that the count proves an unconstrained force-map kernel of dimension at least 12 (exactly 12 at full row rank), so six moments alone do not generically identify 18 freely varying forces. Whether the admissible set at a particular moment is empty, unique or nonunique additionally depends on nonnegative tension, capacity, internal state and constraints. Preserve the valid general redundancy lesson without asserting uniqueness is impossible in every case.

## Exact Full-Read Inventory

| Source Under `articles/forward_dynamics_matching/` | Lines | Depth |
|---|---:|---|
| `01_problem.qmd` | 174 | Full source |
| `02_upstream_inventory.qmd` | 61 | Full source |
| `03_historical_lessons.qmd` | 67 | Full source |
| `04_measurements.qmd` | 91 | Full source |
| `05_inverse_methods.qmd` | 93 | Full source |
| `06_shooting.qmd` | 120 | Full source |
| `07_collocation.qmd` | 120 | Full source |
| `08_control_bases.qmd` | 94 | Full source |
| `09_contact.qmd` | 102 | Full source |
| `10_gradients.qmd` | 101 | Full source |
| `11_muscles.qmd` | 119 | Full source |
| `12_state_estimation.qmd` | 131 | Full source |
| `13_validation.qmd` | 92 | Full source |
| `14_bayesian.qmd` | 128 | Full source |

## Positive Checks And False Positives Rejected

- Chapters 01–03 distinguish control reconstruction, IK, tracking and uninterrupted replay; mechanical, latent, anatomical and control-representation dimensions remain separate. The known pendulum-parameter/input ambiguity is valid: unrestricted torque can reproduce the same exact angle history for every admissible inertia/damping/gravity-moment triple. Free-decay data determine coefficient ratios without an independent absolute load scale. Historical run 102 is explicitly **unqualified**, not promoted because its partial fit improved. Source-pinned historical receipts are not claimed as new runs.
- Chapter 04 whitening with inverse Cholesky, force-plate moment shift, timing-offset linearization and constant-density length/mass/inertia scaling are consistent. Its parameter-dependent covariance paragraph explicitly retains the Gaussian log determinant; therefore earlier fixed-covariance quadratic shorthand is not a missing-normalization defect. Shared marker-placement uncertainty is distinguished from independent measurement noise.
- Chapter 05 second-difference variance `6sigma²/dt⁴` and worked24.5m/s²noise are correct; general weighted-estimator sandwich reduces correctly under inverse-noise weighting. The two-muscle examples balance the stated net moment. Only the final exercise overclaim in FDC01 was confirmed.
- Chapter 06 adjoint integration by parts has the correct backward costate sign, terminal condition and initial-state-parameter correction. The unstable scalar shooting sensitivity `(exp(aT)-1)/a` is correct, including its continuous limitTwhen a tends to zero. Local integration and continuity defects are not accepted as permission to reset an eventual replay.
- Chapter 07 trapezoidal and Hermite–Simpson formulas and smooth-order qualifications are standard; its specific whole-period Hermite–Simpson sentence remains the already recorded BIO01 issue. Dense checks and replay are expressly required; passing mesh defects is not advertised as global continuous feasibility. This read does not multiply the same aliasing defect into another finding.
- Chapter 08 basis convex-hull bounds require the stated basis properties; unconstrained cubic overshoot is acknowledged. Zero-coefficient warm-start wording can fail for changed B-spline bases, but the same paragraph explicitly requires old-rollout preservation and correction of the embedding. Treat this as an implementation obligation rather than alleging all adaptive bases are nested automatically. Homotopy is not claimed to prove global optimality.
- Chapter 09 transforms holonomic coordinate Jacobians through `Nkin` before solving generalized-velocity constraints. Its time-independent-reset saltation matrix includes the event-time term and a transverse-crossing denominator. Unit-mass collision−2to+1m/swith restitution.5loses1.5Jas stated. Shared contact-law parity is limited to the specified candidate and does not imply native solver equivalence.
- Chapter 10 scalar rollout gives `x2=.85` and gradients−1.61,−1.725as stated. Discrete/continuous gradients, event preservation, finite-difference epsilon sweeps and observation geometry are differentiated. The quoted upstream mixed integrator/sensitivity path is identified as a limitation, not silently certified as the derivative of every rollout.
- Chapter 11 excitation, activation, force and net moment are treated as separate quantities, and EMG is not identified directly with force. External-force tracking correctly warns against counting a prescribed driving wrench as an independently predicted observation. The equilibrium prose could label projected fiber tension more explicitly, but the force equation already includes `cos(alpha)` and the phrase “along the line of action” prevents an unambiguous missing-pennation-factor finding without a clearer symbol definition.
- Chapter 12 scalar Kalman update, RTS gain, parameter/process-noise confounding, missing-observation uncertainty and retrospective smoothing limitations are internally consistent. Estimated covariances explicitly require log determinants; parameter learning is not obtained merely by unconstrained noise inflation. A circle embedding is correctly distinguished from winding count.
- Chapter 13 distinguishes PSD from physical inertia realizability by explicitly requiring triangle inequalities; Cholesky alone in a list of positive parameterizations should not be read as overriding that requirement. Its parameter tradeoff and log-sensitivity example follows directly from multiplicative torque/inertia structure. Experiment-design criteria and held-out prediction have declared purposes rather than a universal estimator ranking.
- Chapter 14 marginal-evidence integration over an unused normalized conditional prior is correct. The later “data say nothing” phrase remains BIO05's conditional-versus-marginal overclaim if shared parameters have correlated priors. Laplace assumptions, boundary/nonlinearity failures, prior-scale sensitivity and posterior-predictive limits are explicitly present.

## Limits And Integration With Other Reports

Full source reading verifies what the manuscript says; it does not newly execute every referenced native engine or independently retrieve every external primary paper and historical checkpoint. Pinned upstream numerical receipts remain attributed statements, and the manuscript explicitly records its local draft/publication boundary. No new deployment acceptance, visual rendering, empirical golfer validation or external checkpoint benchmark was established. The later-chapter and runtime audits retain their separate execution and provenance limits. All findings are reporting-only; no website implementation or source text was changed.
