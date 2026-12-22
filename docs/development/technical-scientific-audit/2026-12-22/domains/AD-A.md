# AD-A: Python Scientific Kernel

Findings in this domain: 12 (1 High, 9 Medium, 2 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

The rigid-body core of this kernel is sound. The three-link golf model, the planar inverse dynamics, the double-pendulum affine split, the constrained affine fields and the flexible-shaft equations all agree with independent implementations (Pinocchio, SymPy, a direct KKT solve) to rounding or finite-difference error. The defects sit around that core: in the golf-shot simulators, in the optimiser wrapper, and in checks that are presented as verification but cannot detect a wrong result.

Three findings are rated High. The round simulator almost never finishes a hole (AD-A-01). The ZTCF/ZVCF decomposition gates pass a deliberately wrong drift and reject valid systems at realistic load levels (AD-A-02). `SwingOptimizer` never passes its own cost weights to the solver, yet reports `converged=True` (AD-A-03). Seven findings are Medium and two are Low.

The simulator, optimiser and Alpha War figure modules have no caller on a published page that I could find. AD-A-04, AD-A-05 and AD-A-09 are therefore Medium although the numerical errors are large. The equipment-response interval in AD-A-06 does feed a published table.

This slice was audited in two sessions. The second session reopened the cited source for every finding. It re-ran the scripts behind the main results and re-read the saved output of the others (`reach_checks.py`, `se3_checks.py`, `lqr_check3.py`, `golf_carry.py`, `golf_trackman.py`, `swing_opt.py`, `impact_check.py`, `filter_sweep_check2.py`, `kernel_verify.py`).

## Coverage Ledger

**Read in full.**

- `src/affine_control/`: `dynamics.py`, `golf_model.py`, `golf_model_3d.py`, `double_pendulum_affine.py`, `rnea.py`, `lqr.py`, `ddp.py`, `residuals.py`, `swing_optimizer.py`, `swing_types.py`, `swing_analysis.py`, `reachability.py`, `ucm_analysis.py`, `impact_contact_models.py`, `ztcf_contract.py`, `ztcf_explorer.py`, `ztcf_zvcf_nullspace.py`, `ztcf_zvcf_order_parity_5122.py`, `instantaneous_ledger_partition.py`, `momentum_energy_ledger.py`, `rollout_ledger_conservation.py`, `off_plane_angular_momentum.py`, `so3_rotation_vector.py`, `so3_representations.py`, `se3_contraction_step_jacobian_5186.py`, `shaft_flex_counterfactuals.py`, `nc05_gramian_contract.py`.
- `src/core/constants.py`, `src/core/optimizers/ilqr_solver.py`, `src/core/optimizers/optimizer_factory.py`.
- `src/golf_simulation/`: `ball_flight.py`, `putting.py`, `round_simulator.py`, `clubs.py`, `terrain.py`, `course.py`.
- `src/tangent_models/examples.py`; `src/affinedrift/grf/{cop_bounds,friction_cone,wrench_split,support_hull}.py`; `src/alpha_war/filter_sweep.py`.

**Swept (searched or read in part).** `impedance_*`, `hand_wrench_*`, `series_elastic_demo.py`, `ideomotor_demo.py`, `population_generalization_evidence.py` (lines 80–160), `equipment_response_analysis.py` (lines 200–322), `correction_authority_*`, `counterfactual_teaching_bundle.py`, `src/alpha_war/figures.py` (lines 200–311), `docs/api-reference.md`, and the tests named in the findings.

**Not examined.** `neural_timing_*`, `model_ladder_*`, `option_a_*` and `src/option_a/**`, the other `src/alpha_war` modules (`claim_verifier`, `couple_bands`, `roll_projection`, `shaft_rebound_separation`, `study6_snapshot`, `unowned_obligations_audit`), `src/core/citation_parity_checker.py`, `src/core/two_schema_reporting.py`, `src/core/lifecycle.py`, `src/core/result_contract.py`. Core-theory simulations, the programming companion and the falsification atlases were left to slices AD-B, AD-J and AD-L.

**Executed checks.** Scripts are in `affinedrift/work/AD-A/`, outputs in `affinedrift/work/AD-A/out/`. All ran headless with a timeout. No repository test suite was run.

| Script                                                                                                                                   | What it checks                                                                     |
| ---------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| `kernel_verify.py`, `kernel_verify2.py`                                                                                                  | Three-link model against Pinocchio; energy; RNEA; affine split; constrained fields |
| `parity_checks.py`, `concrete_cases.py`                                                                                                  | Decomposition gates against an independent KKT solve; concrete regression inputs   |
| `shaft_flex_check.py`, `shaft_contact_ledger.py`                                                                                         | Shaft kernel against a SymPy Lagrangian; contact energy ledger                     |
| `golf_round.py`, `golf_rollout.py`, `golf_carry.py`, `golf_trackman.py`                                                                  | Round completion, rollout, carry, drag and lift laws                               |
| `golf_bounce_proto.py`, `golf_round_proto.py`                                                                                            | Prototype of the AD-A-01 repair, outside the repository                            |
| `putting_slope.py`                                                                                                                       | Rolling-sphere slope law                                                           |
| `swing_opt.py`, `swing_opt2.py`                                                                                                          | Optimiser weights against the exact linear-quadratic minimiser                     |
| `lqr_check.py`, `lqr_check2.py`, `lqr_check3.py`, `lqr_concrete.py`                                                                      | `discrete_lqr` against `scipy.linalg.solve_discrete_are`                           |
| `fix_checks.py`, `lqr_reltol.py`                                                                                                         | The repairs specified in AD-A-10 and AD-A-12                                       |
| `reach_checks.py`, `se3_checks.py`, `impact_check.py`, `filter_sweep_check.py`, `filter_sweep_check2.py`, `mod01.py`, `api_ref_check.py` | Reachability, SE(3), impact, filter sweep, MOD-01 variance, API names              |

**Repository side effect to note.** 44 git-ignored `.pyc` files dated 2026-12-22 01:40–01:49 exist under `src/`. They postdate the checkout and probably come from an early audit run made without `PYTHONDONTWRITEBYTECODE`; I could not establish which one. No tracked file is modified.

## Verified Correct

- **Three-link `GolfModel`** against Pinocchio on 100 random states: mass matrix 1.8e-15, bias 2.3e-8, accelerations 2.4e-7. The last two are limited by the finite differences in the check. `(Ṁ − 2C)` is skew to 5.9e-9.
- **Energy.** A zero-torque RK4 rollout drifts 9.0e-9 J at 150 steps and 4.8e-10 J at 600 steps, from 19.927 J.
- **Planar RNEA** matches Lagrangian inverse dynamics to 3.0e-8 and `GolfModel` to 1.5e-9.
- **Double-pendulum affine split.** The equation-of-motion residual is 1.5e-10 and the control part is exactly zero at zero torque.
- **`constrained_affine_fields`** equals a direct KKT solve to 3.3e-16 under its convention `J a = −constraint_bias`.
- **ZTCF and total acceleration in `ztcf_zvcf_nullspace.py`** match an independent KKT solve to 2.2e-16, and `zvcf(u) − zvcf(0)` matches to 2.9e-16. The algebra is right; AD-A-02 is about the checks.
- **Flexible-shaft kernel without contact** matches a SymPy Lagrangian to 3.6e-15. Lossless energy drift falls from 5.7e-7 J to 6.4e-10 J as `dt` goes from 2 ms to 0.5 ms.
- **Rigid impact.** Momentum residual 0, restitution 0.78 reproduced, 2000 random oblique impacts with no energy gain and no friction-cone violation. The compliant model has an effective restitution of 0.692 against the declared 0.78; `models/hybrid-impact-contact.qmd` prints both ball speeds and calls the force law uncalibrated, so this is not a finding.
- **`discrete_lqr`** on well-scaled problems matches SciPy: 3e-12 on `S`, 9e-14 on `K`.
- **SE(3) step Jacobians** at a generic state match central differences to 4.6e-11.
- **By reading or derivation:** iLQR backward pass and line search for the solver's own cost; the NC-05 minimum-energy formula; ball-flight RK4, landing interpolation and spin sign; the Stimpmeter relation `v² = 2 a S`.

## Prior-Review Status

| Prior ID                                           | Title                                          | Status now                                                                                                            | Evidence                                                                                                                                                 |
| -------------------------------------------------- | ---------------------------------------------- | --------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| F-AD-002                                           | ZTCF contract is forward-integrated only       | Partly fixed (see AD-G)                                                                                               | `src/affine_control/ztcf_contract.py:176` still has `construction: Literal["forward"]`                                                                   |
| F-AD-003                                           | No ZVCF implementation                         | Partly fixed; see AD-G-04 for `zvcf()` and AD-A-02 for its checks                                                     | `src/affine_control/ztcf_zvcf_nullspace.py:154`                                                                                                          |
| F-AD-004                                           | Mock DDP is the default solver                 | Fixed: the mock needs an explicit flag and a test/demo environment                                                    | `src/affine_control/swing_optimizer.py:122-131`                                                                                                          |
| F-AD-007                                           | Copies of the same RK4 loop                    | Still present; eight `k4` stages in `src/affine_control` and `src/golf_simulation`                                    | `src/affine_control/golf_model.py:291`, `src/affine_control/ddp.py:270`, `src/affine_control/dynamics.py:323`, `src/affine_control/ztcf_explorer.py:111` |
| F-AD-008                                           | Protocol declarations that validate prose      | Could not determine; protocol modules were only swept                                                                 | —                                                                                                                                                        |
| F-AD-014                                           | Exact float equality on replayed branch        | Still present                                                                                                         | `src/affine_control/ztcf_explorer.py:161`                                                                                                                |
| F-AD-015                                           | Gravity constant defined repeatedly            | Still present, with both 9.81 and 9.80665 in use                                                                      | `src/affine_control/rnea.py:36`, `src/affine_control/shaft_flex_counterfactuals.py:22`                                                                   |
| F-AD-018                                           | Critical coverage gate omits physics kernels   | Partly fixed: golf simulation, iLQR and optimiser are listed; a search found no `golf_model`, `dynamics.py` or `rnea` | `scripts/check_critical_module_coverage.py:46`                                                                                                           |
| F-AD-023                                           | Two mass matrices share a name                 | Still present; the second copy moved                                                                                  | `src/affine_control/dynamics.py:212`, `src/tools/rl_funnel_support.py:42`                                                                                |
| F-AD-024                                           | Clamped-free shaft modes without tip mass      | Still present in the model                                                                                            | `src/affine_control/golf_model.py:38`                                                                                                                    |
| F-AD-029                                           | Unused putting constants                       | Still present; used only by tests                                                                                     | `src/core/constants.py:114-117`                                                                                                                          |
| F-AD-030                                           | `solve_ivp` reference at default tolerance     | Still present for the RL-funnel reference (AD-B area)                                                                 | `src/tools/rl_funnel_dynamics.py:117`                                                                                                                    |
| F-AD-033                                           | Declared torque and horizon outside the record | Still present                                                                                                         | `src/affine_control/ztcf_explorer.py:55-57`                                                                                                              |
| F-AD-035                                           | LQR absolute tolerance                         | Still present; measured in AD-A-10                                                                                    | `src/affine_control/lqr.py:31`                                                                                                                           |
| EVID-01                                            | Hard-coded population outcome labels           | Fixed: outcomes are computed from the fit                                                                             | `src/affine_control/population_generalization_evidence.py:130-151`                                                                                       |
| EVID-02                                            | Sample range used as an uncertainty interval   | Fixed: a participant-cluster t-interval is used                                                                       | `src/affine_control/population_generalization_evidence.py:111-127`                                                                                       |
| MOD-01                                             | Equipment contrast variance understated        | Still present, unchanged; AD-A-06                                                                                     | `src/affine_control/equipment_response_analysis.py:272`                                                                                                  |
| 2026-12-11 critic review, `modal_frequencies` unit | Unit not stated                                | Still present; see Open Questions                                                                                     | `docs/development/fleet-critic-review/2026-12-11/weaknesses.md:190`                                                                                      |

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                  |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | -------------------------------------------------------------------------------------- |
| [`AD-A-01`](../issues/AD-A-01-make-the-round-simulator-able-to-finish-a-hole.md)               | Medium   | scientific-accuracy | Confirmed-Reproduced | M    | Make the Round Simulator Able to Finish a Hole                                         |
| [`AD-A-02`](../issues/AD-A-02-replace-the-self-referential-ztcf-zvcf-decomposition-gates-w.md) | High     | validation-gap      | Confirmed-Reproduced | S    | Replace the Self-Referential ZTCF/ZVCF Decomposition Gates With an Independent Check   |
| [`AD-A-03`](../issues/AD-A-03-pass-the-configured-cost-weights-to-the-solver-in-swingoptim.md) | Medium   | implementation-bug  | Confirmed-Reproduced | M    | Pass the Configured Cost Weights to the Solver in `SwingOptimizer`                     |
| [`AD-A-04`](../issues/AD-A-04-move-the-golf-ball-drag-crisis-to-a-supported-reynolds-numbe.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | M    | Move the Golf-Ball Drag Crisis to a Supported Reynolds Number and Refit Drag With Lift |
| [`AD-A-05`](../issues/AD-A-05-apply-the-rolling-sphere-5-7-factor-to-slope-gravity-in-the.md)  | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Apply the Rolling-Sphere 5/7 Factor to Slope Gravity in the Putting Simulator          |
| [`AD-A-06`](../issues/AD-A-06-correct-the-halved-measurement-variance-in-the-equipment-res.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Correct the Halved Measurement Variance in the Equipment-Response Interval (MOD-01)    |
| [`AD-A-07`](../issues/AD-A-07-account-for-impact-energy-in-the-resolved-contact-shaft-roll.md) | Medium   | numerical-method    | Confirmed-Reproduced | M    | Account for Impact Energy in the Resolved-Contact Shaft Rollout                        |
| [`AD-A-08`](../issues/AD-A-08-rewrite-the-api-reference-to-match-the-code.md)                  | Medium   | docs-vs-code        | Confirmed-Reproduced | M    | Rewrite the API Reference to Match the Code                                            |
| [`AD-A-09`](../issues/AD-A-09-stop-presenting-filter-edge-effects-as-a-property-of-the-cou.md) | Medium   | numerical-method    | Confirmed-Reproduced | S    | Stop Presenting Filter Edge Effects as a Property of the Couple in Alpha War Figure 4  |
| [`AD-A-10`](../issues/AD-A-10-scale-the-riccati-convergence-test-and-report-the-real-failu.md) | Medium   | numerical-method    | Confirmed-Reproduced | S    | Scale the Riccati Convergence Test and Report the Real Failure                         |
| [`AD-A-11`](../issues/AD-A-11-correct-the-gramian-quadrature-weight-and-the-small-gradient.md) | Low      | numerical-method    | Confirmed-Reproduced | S    | Correct the Gramian Quadrature Weight and the Small-Gradient Reachable Interval        |
| [`AD-A-12`](../issues/AD-A-12-use-the-accurate-logarithm-near-and-a-wider-series-range-in.md)  | Low      | numerical-method    | Confirmed-Reproduced | S    | Use the Accurate Logarithm Near Π and a Wider Series Range in the SE(3) Module         |

## Open Questions

1. **Unit of `modal_frequencies = (40.0, 120.0)`** (`src/affine_control/golf_model.py:52`). The stiffness is mass times the **square** of the value with no `(2π)²` (`src/affine_control/golf_model.py:310`), so the code treats it as rad/s. No docstring, caller, contract or schema states a unit; `data/ztcf/ztcf_intervention_v1.schema.json` accepts any two numbers. Only tests call `modal_stiffness` and `modal_potential_energy`, and no rollout or printed number that I found uses them. If Hz was intended, stiffness is too small by 39.5. The 2026-12-11 critic review already asks for the unit, so this is not raised as a new finding. The owner should confirm rad/s and rename the field `modal_frequencies_rad_s`.
2. **Turf restitution and impact friction** for AD-A-01. The restitution formula in the prototype is recalled, not checked. Which measured source does the project want to adopt?
3. **Reference carries** for AD-A-04. Only the older TrackMan driver and 7-iron rows were confirmed. A primary table should be fetched before more rows become test values.
4. **Status of Alpha War Figure 4.** I found no published use. Is it intended for the article, or superseded?
