# Supplemental Model-Protocol and Engine-Guide Review

Review date: 2026-12-02. This pass extends the evidence review to three previously uncovered protocol pages and eight engine/model guides. Source-only review; no claim that a live deployment or physical device was tested. No scientific source files were changed.

## Confirmed Finding

### MOD-01: Equipment Contrast Measurement Variance Is Understated Under Independent Trial Errors

**Severity: Medium. Confidence: High for the independent-error counterexample; the current uncertainty model is insufficiently specified.**

**Sources:** `models/equipment-individual-response.qmd:125` through 158; `src/affine_control/equipment_response_analysis.py:259` through 272 and 288–294; `src/affine_control/equipment_response_protocol.py:198` through 209; `src/affine_control/equipment_response_fixtures.py:136` through 166.

The public protocol defines the contrast as mean B minus mean A and labels its displayed interval “95% Conditional.” Each retained trial carries `measurement_standard_uncertainty`, with stock value 0.08 m/s. The evaluator adds `2 * mean(uncertainty)**2 / trial_count` to the cycle-mean sampling variance. Here `trial_count` counts **both conditions**: 30 trials, consisting of 15 A and 15 B observations per participant.

For independent, equal-standard-uncertainty trial errors, the exact measurement variance of this contrast is

```text
Var(mean(B)-mean(A)) = sigma²/n_B + sigma²/n_A
                     = sigma²/15 + sigma²/15
                     = 4 sigma²/N_total.
```

The implementation instead uses `2 sigma²/N_total`, half that variance. Under this ordinary error model the measurement-only standard error is too small by sqrt(2). No paired-error covariance or other model is declared that would justify the smaller expression. If measurement uncertainty instead represents a common calibration error, independence is inappropriate too: covariance must be propagated explicitly rather than silently using this factor.

**Executed reproduction:** `analyze_equipment_response(build_protocol(), manufactured_observations())` returns P01 raw effect 1.4 and interval [1.3595144141, 1.4404855859], matching the public table. P01 has no cycle-effect dispersion, so its entire half-width comes from the measurement term. Independent propagation gives

```text
coded 95% half-width = 1.96 * sqrt(2 * .08² / 30) = .0404855859 m/s
correct independent-error half-width
                    = 1.96 * sqrt(.08²/15 + .08²/15) = .0572552647 m/s.
```

This changes the uncertainty envelope even though the displayed P01 positive classification survives. Near the 0.5 m/s decision boundary it can change the class: an otherwise identical constant-cycle contrast of 0.55 has coded lower bound 0.5095 (“Positive”) but independently propagated lower bound 0.4927 (“Indeterminate”). This is a synthetic reporting defect, not evidence about any golfer or product.

There is a related propagation error when trial uncertainties differ: averaging standard uncertainties and then squaring is generally not the variance of a weighted contrast. With independent observation errors and contrast coefficients `a_j`, the measurement component is `sum(a_j² * sigma_j²)`. With correlated errors it is `aᵀ Sigma a`. The current scalar mean cannot represent either general case. The page explicitly defers human-study covariance and heteroscedasticity, which appropriately limits authority, but it should also declare and correctly implement the simpler synthetic model it uses now.

**Correction:** Declare the synthetic error model and compute contrast coefficients from the actual cycle/condition averaging scheme. Propagate independent trial variances or a supplied covariance matrix using those coefficients. Separate known instrument uncertainty from estimated cycle dispersion to avoid double counting, and state why the normal multiplier 1.96 is appropriate. Regenerate the displayed intervals, between-participant sampling-variance adjustment, and shrinkage/sensitivity summaries. Test unequal group sizes if allowed, heterogeneous uncertainties, shared calibration errors, and a near-threshold contrast. Preserve the existing manufactured/synthetic and no-guidance boundaries.

## Hybrid Impact-Contact Protocol: Checks With No New Finding

Read all 275 lines of `models/hybrid-impact-contact.qmd`, then examined the relevant solver and uncertainty functions in `impact_contact_models.py`, `impact_contact_uncertainty.py`, and nominal fixtures. Independently checked the displayed rigid normal impulse as `(1+e)*44/(1/.2+1/.04593)`, equal/opposite momentum updates, ball torque sign for a contact point on its negative-x surface, and sticking-slip denominator including `r²/I`. These are consistent under the declared planar geometry and sign convention. No off-center club rotational inertia is promised by this reduction.

Executed `compare_contact_models(centered_impact_state(), build_protocol())` and `propagate_outcome_interval(build_protocol(), oblique_impact_state())`. Actual results:

| Quantity | Executed Value | Public Text |
|---|---:|---|
| Rigid normal ball speed | 63.692920750 m/s | 63.693 |
| Compliant normal ball speed | 60.529338936 m/s | 60.529 |
| Compliant duration | 0.000436 s | 0.436 ms |
| Compliant peak normal force | 13196.040809 N | 13.196 kN |
| Initial energy | 193.600000000 J | 193.600 |
| Rigid final energy | 179.440987286 J | 179.441 |
| Compliant final energy | 174.736799684 J | 174.737 |
| Paired linear-momentum residual, all three models | 0 | below 1e-10 kg m/s |
| Step-halving speed change | 3.507501276e-6 m/s | approximately 3.51e-6 |
| Four-input grid samples | 81 | 81 |
| Speed grid range | [62.198682206, 65.175681963] m/s | [62.199, 65.176] |
| Launch-angle grid range | [-0.346621669, 1.303797631] degrees | [-0.347, 1.304] |
| Spin grid range | [-86.894843276, -38.669951753] rad/s | [-86.895, -38.670] |

The page calls the solver Hunt–Crossley-like and explicitly says parameters are uncalibrated. It describes the finite 3-level grid rather than proving continuous parameter-box extrema. Its grid interval must continue to be read as a sampled sensitivity range, not a rigorous enclosure or confidence interval. No physical validation or universal model preference was inferred from these checks. Grazing and multiple-contact cases are explicitly outside the solver's permitted envelope.

## Bilateral Hand-Wrench Protocol: Checks With No New Finding

Read all 213 lines of `models/bilateral-hand-wrench-validation.qmd`, inspected the declared sensor/calibration fixture, the evidence-result records, and authority gate. Independently assembled two point-force grasp maps at distinct locations and obtained rank five, agreeing with the text; `[I6 I6]` has rank six/nullity six; separate complete six-axis observation blocks have rank twelve. The wrench transport `M_C = R M_S + r cross F_C` has the correct origin-shift sign for the declared club-origin-to-sensor-origin vector.

The full calibration matrix contains the stated small cross-talk terms. The reported total-closure, adverse-allocation, and regularized-advantage estimates and intervals agree with `manufactured_benchtop_results()`. They are prescribed fixtures, as the page openly states; they are not independent performance measurements. The page distinguishes structural rank from practical accuracy and biological source identification. Its sampled synthetic passband check does not physically qualify unsampled frequencies or device channels, and the text requires physical qualification before promotion. No new concrete contradiction was established.

## Engine and Model Guide Source Accuracy

Reviewed the technical prose and links of all eight guides: `models-drake.qmd` (192 lines), `models-mujoco.qmd` (176), `models-myosim.qmd` (20), `models-myosuite.qmd` (143), `models-opensim.qmd` (162), `models-pendulum.qmd` (158), `models-pinocchio.qmd` (191), and `models-simulink.qmd` (176). Repeated navigation/script boilerplate was not treated as scientific content. Also inspected the engine catalog's tier summary and selected golf-map authority/convention passages.

Used read-only `git show` against available UpstreamDrift commit `d56e3709e65a01f70dbd1a8db86856a160a8559d` to verify `docs/engines/support_tiers.md` and `src/engines/tiers.py`. The source confirms:

- MuJoCo is core/supported; Drake and Pinocchio extended; OpenSim and MyoSuite experimental.
- The legacy `myosim` alias resolves to `myosuite`, supporting the explicit correction on the former-name page.
- The experimental install profile is `pip install -e ".[dev,biomechanics]"`, agreeing with the MyoSuite guide.
- Extended engines use nightly/targeted validation; experimental engines are not a release gate.

The current UpstreamDrift `pyproject.toml` separately contains the `biomechanics` extra and dependencies for MyoSuite/OpenSim, corroborating the named install profile without establishing actual installation success. Repository inspection confirms pendulum/club URDF assets, OpenSim pendulum examples, and MyoSuite/OpenSim integration paths exist; this is availability evidence, not a full execution check. General descriptions of forward/inverse dynamics, Jacobians, contact simulation, musculoskeletal actuation, and reduced pendulum analogs are consistent with their declared scope. The Simulink guide explicitly marks legacy/research status and denies current production support. The MyoSim page is a textual move notice, not a demonstrated HTTP redirect; its wording in metadata should not be treated as evidence of redirect behavior.

No new high-confidence engine-support mismatch was established. Generic “Available Models” descriptions should be read alongside the linked draft provider catalog: the provider itself says 13 of 17 capabilities remain unqualified. The broad phrase about separating “passive dynamics from deliberate control” in `models-simulink.qmd` should be reconciled with the physiological attribution limitation already reported as TH-05; it is not a distinct new mathematical finding here.

## Coverage and Limits

This pass covers 1,973 source lines across the three protocols and eight guides, plus selected supporting code and provider policy. Numerical success verifies the published synthetic examples, not contact material validity, device traceability, treatment identification, calibration coverage, or clinical/population authority. Primary-paper full text and external documentation endpoints were not retrieved. No MATLAB, Drake, Pinocchio, OpenSim, or MyoSuite engine run was performed.

An attempted targeted pytest invocation did not run because this lane's default `python3` has no `pytest` module. No pytest pass is claimed. The independent Python/NumPy and direct library reproductions documented above did run successfully. Existing repository suites passing elsewhere would not rebut MOD-01 unless they check independently derived uncertainty propagation.
