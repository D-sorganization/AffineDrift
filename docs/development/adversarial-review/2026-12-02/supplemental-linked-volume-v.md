# Linked Geometry of Motion Volume V: Complete Source Review

Review date: 2026-12-02. This supplements the technical-pages reports. Scope is the linked implementation volume, not another full reading of Volumes 0–IV. No publication source or implementation was changed. No new confirmed technical finding was identified in the material below; this is bounded positive evidence, not an end-to-end platform or human-model validation.

## Exact Inventory and Depth

All lines of each listed file were read, including every displayed equation, listing, exercise and methodological limitation. Counts refer to source at review time.

| Path under `articles/The_Geometry_of_Motion/Volume_V/` | Lines | Adversarial focus |
|---|---:|---|
| `main.tex` | 214 | Draft disclosure, synthetic/example boundaries, companion-platform distinction and inclusion tree |
| `chapters/ch01_platform_overview.tex` | 210 | Engine capability versus wrapper support; quaternion velocity distinction; cylinder hinge inertia; dissipative energy balance; listing |
| `chapters/ch02_engine_comparison.tex` | 166 | Model equivalence; energy-reference dependence; nonuniform time-weighted error; contact/solver/integrator distinction; quaternion errors |
| `chapters/ch03_building_models.tex` | 156 | URDF/MJCF distinction; joint types/defaults; rotated/translated inertia; physical triangle inequalities; full pendulum XML; seven-DOF sketch |
| `chapters/ch04_simulation.tex` | 171 | FD/ID/RNEA/ABA distinction; canonical model state and gravity conventions; inverse/forward listing; sampling and finite-difference error; work identity |
| `chapters/ch05_trajectory_optimization.tex` | 186 | iLQR/DDP distinction; Schur signs and cross terms; regularization; actual acceptance loop; local versus global optimality; torque cost versus work |
| `chapters/ch06_controller_design.tex` | 199 | Gravity-PD LaSalle assumptions; moving-reference counterexample; computed torque; uniform contraction metric bounds; finite-time funnel/reset conditions |
| `chapters/ch07_parameter_estimation.tex` | 188 | Linear inertial parameters; rank/scaling; heteroscedastic whitening; physical rod inversion; unforced scale ambiguity; errors-in-variables |
| `chapters/ch08_reinforcement_learning.tex` | 191 | Markov state/action mapping; discount and sample-time dependence; exact Pendulum-v1 equations, reward and clipping; termination/truncation/bootstrap |
| `chapters/ch09_visualization.tex` | 216 | Relative versus absolute angles; task-rate ellipsoid and scaling; rank/box distinction; full rigid energy and power accounting |
| `chapters/ch10_golf_swing_project.tex` | 263 | Prescribed-motion versus forward simulation; vector speed geometry; signed same-state attribution; curvature; counterfactual drift differences; evidence limits |
| `generated/ch10_swing_analysis.tex` | 221 | Complete generated Python listing, input checks, canonical model parameters, analytic path derivatives, signed decomposition and descriptive summary |

Total: 2,381 lines in these 12 files. Shared nomenclature/style/bibliography are dependencies, not 12 additional independently reviewed chapters. Citation identities were screened in context; original external papers and all engine adapters were not independently re-audited here. Earlier technical-pages findings about companion conventions remain applicable to their specific pages; this volume carefully warns that adapters must be checked at the selected software revision.

## Independent Mathematical and Executable Checks

A scratch program `/tmp/review_volume_v.py` extracted and executed the actual Python `lstlisting` blocks from chapters 1, 2, 5, 6, 7 and 9. Its results were:

- Cylinder pendulum with default parameters, initial `(0.4,0)` and 121 times on `[0,3]`: maximum `|E+Wd-E0| = 1.1307849101527268e-10` J. The hinge inertia and gravity moment agree with the declared cylinder geometry.
- Nonuniform-grid metric on times `(0,1,3)` and errors `(0,1,3)`: RMS `1.8708286933869707 = sqrt(3.5)`, maximum 3, matching the chapter's quadrature distinction.
- One hundred seeded random state/control quadratics with positive-definite control Hessian and potentially indefinite state block: optimal-control stationarity and full-versus-reduced quadratic values agree; maximum value difference `2.6645352591003757e-15`. This checks the Schur-complement signs and cross terms independently of the printed scalar example.
- Analytic two-frequency rod motion with heterogeneous torque standard deviations recovers `(J,b,c)=(0.4,0.1,2)` from the chapter-7 listing. This is a manufactured fixed-regressor test, not a noisy-motion identification claim.
- Non-diagonal SPD PD gains produce the independently checked torque `(0.01,1.86)` for the declared two-coordinate state, target and gravity vector.
- Rectangular `3x2` Jacobian and unequal rate scales: returned axes/radii reconstruct `(JD)(JD)^T`, including the zero task semiaxis. This supports the stated scaled-ball image, not an independent joint-rate box or dynamic reachability assertion.

The conceptual proofs were also checked: the PD invariant set requires `v=0` throughout and hence zero position error; computed torque cancels the exact-model dynamics under the stated full-actuation assumptions; the contraction prefactor `sqrt(b/a)` follows from uniform metric bounds and path length; the funnel condition is a boundary-invariance condition rather than an asymptotic convergence claim. Parameter recovery formulas `L=3gJ/(2c)` and `m=4c²/(3g²J)` follow from the specified uniform-rod relations. The chapter-10 folded speed `13.3` versus straight `22.5` m/s uses absolute rates `(5,10,15)` and correctly retains directional cancellation.

## Repository Regression Verification

Targeted source-extraction tests were run with `/workspace/review-venv/bin/python` against:

```text
tests/test_trajectory_quadratic_listing.py
tests/test_simulation_feedback_listings.py
tests/test_model_urdf_listing.py
tests/test_parameter_estimation_listing.py
tests/test_platform_contract_listings.py
tests/test_visualization_analysis_listings.py
tests/test_rl_pendulum_listing.py
```

The exact book dependency `gymnasium==1.3.0` was installed into the disposable review environment to execute the RL tests rather than retain an avoidable dependency skip. MuJoCo 3.4.0 was available for the real URDF import check. Final command used `-q -o addopts=''` with the seven paths above: **154 passed in 2.00 seconds, zero skips**. The initial default interpreter lacked pytest; using the prepared interpreter resolved that environment issue, and the final result supersedes the earlier RL dependency skip.

## Linked PDF Boundary

`pdftotext` successfully extracted 3,480 lines from `Volume_V/main.pdf`. Spot checks of the preface, local quadratic core, Gymnasium section and capstone show the current scoped claims, including the explicit absence of a validated end-to-end golf pipeline. This is stronger than assuming the PDF matches source, but it is not a complete normalized text diff, historical-revision equivalence audit or visual/typesetting inspection. The complete reading above applies to the current LaTeX source and generated listing. No claim that every historical PDF download carries identical equations is made.
