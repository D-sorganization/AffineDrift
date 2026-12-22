# AD-F: "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles

Findings in this domain: 8 (3 Medium, 5 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

This slice is numerically and conceptually in much better shape than a typical textbook draft. I re-derived or recomputed essentially every worked number in ch19, ch23, ch28, ch29, ch31, ch32, the glossary and all eight articles, plus spot sets in ch20, ch27, ch30 and ch30b, and found no new arithmetic or derivation error in the chapter bodies beyond the two the 2026-12-02 review already recorded. Quarto/LaTeX twin parity is tight: display-equation parity is exact for ch19–ch32, numeric-token parity is near exact, and the citation-key mismatches from `docs/THE_PHYSICS_OF_GOLF_CITATIONS_AUDIT.md` are resolved for this slice.

The defects that remain are of four kinds:

1. **A rendering defect that silently changes published numbers** (new): 14 bare `%` signs inside inline math in ch23 and ch31 `.qmd`. MathJax treats `%` as a comment, so the site prints "76" for `76%±8%`, "0.0222" for `0.0222%`, and "12.1 of the specified segment length". The `.tex` twins are correct. The repo's percent lint only scans `.tex`.
2. **All four prior findings in this slice are still uncorrected** (GP01, GP03, POG-F01, POG-F02). For ch31 the two editions now also disagree with each other (qmd column ends at 165 yd, tex prose says 169 yd), and the rigor test does not cover the wrong cell or the drag-only column.
3. **A normative-notation error** (new): `NOTATION.md`'s "Golf delivery angles (site default Z-up target frame)" table assigns `+Z` to both "golfer's right" and "up". This is the page ch28 sends readers to for the Y-up → Z-up permutation.
4. **Low-severity documentation drift** (new): parameter-registry rule citations (46 in called the regulation maximum; wrong rule locators; MOI axis), a stale UpstreamDrift bridge for ch32, a missing frame warning in the ch28 PDF twin, and a wrong symbol in `putting-roll-models.qmd`.

Counts: 0 Critical, 0 High, 3 Medium, 5 Low (8 findings).

## Coverage Ledger

**Read in full (every line, numbers recomputed):**

- `articles/The_Physics_of_Golf/quarto/ch19_aerodynamic_drag.qmd` (+ `.tex` twin compared equation by equation)
- `articles/The_Physics_of_Golf/quarto/ch23_dof_urdf_models.qmd`
- `articles/The_Physics_of_Golf/quarto/ch28_impact_collision.qmd` and `chapters/ch28_impact_collision.tex`
- `articles/The_Physics_of_Golf/quarto/ch29_joint_damping_friction.qmd`
- `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd` (+ the corresponding `.tex` sections)
- `articles/The_Physics_of_Golf/quarto/ch32_putting.qmd` (+ `.tex` twin; figure `putting_break_capture.svg` labels)
- `articles/The_Physics_of_Golf/quarto/glossary.qmd`
- `articles/impact-mechanics-and-ball-flight.qmd`, `impact-optimality-and-model-limits.qmd`, `rotation-induced-spin.qmd`, `putting-roll-models.qmd`, `green-simulation.qmd`, `technology-heavy-hit-impact-coupling.qmd`, `off-plane-angular-momentum-transfer.qmd`, `secondary-axis-stability.qmd`
- `src/affine_control/off_plane_angular_momentum.py`, `tests/test_affine_control/test_off_plane_angular_momentum_6118.py`, `tests/test_swing_plane_launch_rigor.py`
- `PARAMETERS.md`; `articles/_includes/upstream-implementation/pog-ch19.qmd`, `pog-ch28.qmd`, `pog-ch31.qmd`, `pog-ch32.qmd`
- Prior reviews: `docs/development/adversarial-review/2026-12-02/{golf-physics,supplemental-impact,supplemental-pog-physics,supplemental-pog-final,supplemental-pog-coverage,supplemental-pog-theory}.md`, `findings-index.csv`, `docs/THE_PHYSICS_OF_GOLF_CITATIONS_AUDIT.md`

**Swept (twin parity by script, plus hand recomputation of the worked numbers listed under Verified Correct):**

- `ch20_soft_tissue_pliable.qmd`, `ch27_passive_distributed_control.qmd`, `ch30_kinetic_chain.qmd` — every worked numeric example recomputed by hand; prose not read line by line.
- `ch30b_induced_acceleration.qmd` — lines 20–200 read in full and recomputed; remainder swept.
- `ch21`, `ch22`, `ch24`, `ch25`, `ch26` — equation, numeric-token and citation-key parity against the `.tex` twins only. (The 2026-12-02 coverage review read ch15–ch30b in full.)
- `NOTATION.md` — frame-convention sections (lines 441–497) read; rest skimmed.
- `articles/_includes/impact-acoustics.qmd` — numeric statements grepped and read; no recomputation needed (symbolic).
- UpstreamDrift symbols named in the ch19/ch28/ch31/ch32 bridges and callouts: `impact_model/utils.py`, `impact_model/rigid_gear.py`, `simulation_backends/ztcf_zvcf.py`, `putting_dynamics/solver.py`, `putting_dynamics/friction.py`, `docs/adr/0058-one-shared-putting-core.md`.

**Not examined:**

- `articles/The_Physics_of_Golf/chapters/glossary.tex` and `nomenclature.tex` (only glossary citation-key parity, 7/7, was checked).
- `articles/_includes/impact-research-program.qmd`; `pog-ch23.qmd`, `pog-ch27.qmd`, `pog-ch29.qmd`, `pog-ch30b.qmd` bridges.
- Prose of ch21, ch22, ch24, ch25, ch26 (biomechanics/motor-control chapters outside the slice's domain focus).
- Rendered output: no `_site/` exists and Quarto was not run. Rendering behaviour in AD-F-01 was reproduced with Pandoc 3.1.3 and MathJax 3.2.2 directly.
- Primary literature (Wood 2018, Naruo 2004, Miura 2001, Nesbit 2005, Holmes 1991, Penner 2002, de Leva 1996) could not be opened: `www.mdpi.com` and `mdpi-res.com` are outside this session's allowed network domains. Cited values were checked for internal consistency only.
- UpstreamDrift commit `27b6eead…` (the pin used by the bridges) is not in the local object store; pinned content could not be inspected.

**Executed checks** (all scripts in the work directory; `PASS` = reproduces the published value):

| Script                        | What it checks                                                                    | Result                                                                                                                                                                                                     |
| ----------------------------- | --------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `naruo_flight.py`             | Impact article §V.5 flight example                                                | PASS: carry 85.43193197 m, time 2.720636161 s, final spin 184.2220335 rad/s; ±0.01 C_D → 84.345 / 86.556 m                                                                                                 |
| `article_block_0.py`          | Impact article coupled-collision listing (extracted verbatim)                     | PASS: impulse (3.15422, 0, 0.0599562) N s, ball velocity (68.6746, 0, 1.30538) m/s, spin 152.963 rad/s, ΔKE −15.2936 J                                                                                     |
| `dragonly.py`, `dragonly2.py` | ch31 drag-only carry column                                                       | **FAIL**: declared inputs give 146.21 / 154.09 / 157.88 / 168.70 yd; printed 143 / 151 / 154 / 165 (see AD-F-05)                                                                                           |
| `ch31_checks.py`              | ch31 quadratic surface, conditional optimum, plane geometry                       | 14°/2,200 cell **FAIL** (229.6, printed 228.8); all other cells PASS                                                                                                                                       |
| `gear_flat_face.py`           | Flat-face off-centre impact with no-slip closure                                  | Counterexample to ch28 claim: d = 0.04 m, b = 0.02 m → −177.25 rad/s (−1,693 rpm), required μ = 0.021 (see AD-F-02)                                                                                        |
| `pctmath.py` + `mj/render.js` | Bare `%` in math, and how MathJax renders it                                      | **FAIL**: 14 occurrences; `76%\pm8%` renders as `<mn>76</mn>` (see AD-F-01)                                                                                                                                |
| `numdiff2.py`                 | Numeric-token parity qmd ↔ tex, ch19–ch32                                        | PASS except ch31 (qmd-only `0.02135`, `228`; tex-only `143`, `169`)                                                                                                                                        |
| `mathdiff.py`                 | Display-equation parity qmd ↔ tex                                                | PASS: ch19 24/24, ch20 21/21, ch21 25/25, ch22 23/23, ch23 21/21, ch24 14/14, ch25 7/7, ch26 11/11, ch27 16/16, ch30 19/19, ch30b 18/18, ch31 31/31; ch28, ch29, ch32 differ only by layout/macro spelling |
| `citecheck.py`                | Citation keys exist in `golf_physics.bib`; qmd and tex key sets equal per chapter | PASS for ch19–ch32 and glossary                                                                                                                                                                            |
| `sec_axis.py`                 | `secondary-axis-stability.qmd` numbers                                            | PASS: 0.767090, 0.485291, 36.74 %, 1.15303, 0.54135, 0.06867 N·m, ratio 137.34                                                                                                                             |

## Verified Correct

Recomputed and found correct (not exhaustive of everything read):

- **ch28:** centred ball-speed ratio (1+e)/(1+m/M) = 1.488; 1/M_eff = 5.889 kg⁻¹, M_eff = 0.170 kg; offset ratio 1.440 (3.2 % lower); Δω_z ≈ 137 rad/s at J = 3.08 N s; 0.15 N s grip-force comparison; e = 0.83 described as the historical conformance limit (0.822 + 0.008). The spin-loft section's Y-up frame is internally consistent.
- **ch19:** all drag/lift/Magnus worked values; 24 display equations identical in both editions.
- **ch31:** plane geometry (Z-up, positive-left azimuth) is internally consistent; `tan α = tan β sin(ψ−d)`; azimuth gain −tan 15° = −0.2679; conditional optimum 14.5° → 229.7 yd; 1-yd ellipse intercepts 1.581° and 316.2 RPM; 3.316 yd/deg lateral gain; the claim that C_L = 0.25 makes carry nearly flat at much larger yards (318.1 / 317.6 / 317.3 / 315.8 yd). The "In UpstreamDrift" callout (qmd:895) matches `ztcf_zvcf.py` (`ztcf_acceleration`, `drift_and_control_split`, pointwise only).
- **ch32 and `putting-roll-models.qmd`:** slip-to-roll transition, 5/7 factor, Stimpmeter release speed 1.83 m/s and the deceleration calibration, break integrals, Holmes/Penner capture expression and 1.63 m/s centre value; the article's disclosure that UpstreamDrift's chord-based ~1.64 m/s capture bound differs from the finite-ball derivation is accurate (`putting_dynamics/solver.py:20, 166–192`).
- **ch23:** Grübler–Kutzbach counts (20, 14, 26−12, 32, 38, 38+6−24 = 20; four-bar 1, spatial −2); elbow circle (c = 0.234375, r ≈ 0.18727); M = diag(2,1) null-space counterexample; URDF inertias; M(q), h(q,v) and q̈ = (−33.50, 47.75) at q = (0.3, 0.7); de Leva fractions; 0.014641 mL²; 0.0222 % sensitivity.
- **ch29:** two-mass matrix, 20 / 180 W split, gyroscopic counterexample, LuGre example (−0.6 W), 110 J ledger, Q = 50, −0.224 mph.
- **ch30:** spring–damper power split (−70 / 42 / 20 / 8 W); two-rotor response (Ω² = 250, 20 + 5 cos Ωt, 0.19869 s, energy = 50 θ₁); moving-grip club (I_H = 0.22, θ̈ = 9.2636, −8.9182, grip force (−0.8, −0.18527) N, 0.55582 W); ground-reaction moment (435.44, −570.88, 70) N m; 78.48 J; 0.50 / 0.595 ratios.
- **ch20, ch27:** all listed roots, frequencies, energies and pressure resultants (e.g. 70.7107 rad/s, 91.2871 rad/s, 9.43396 rad/s, 533.29 N, 418.84 N; poles −2.5 ± 9.6825i, −2.0871, −47.9129; 0.07358; 0.003679).
- **ch30b (lines 20–200):** constrained operator, particle-on-circle (ẍ = −9, λ = −18 − F_x), two-rod mass matrix and induced-acceleration ratios 2.5 and 0.3125.
- **Glossary:** ΔT formula, 240–280 cpm = 4.00–4.67 Hz, cantilever 3EI/L³, COR definition. It contains no equipment-rule numbers to check.
- **`impact-optimality-and-model-limits.qmd`:** B = −0.0268027, threshold 0.0698027 (1.62×), r₂ ≈ 1.005 m, (M⁻¹c)₁ = L₁B/det, all table ratios.
- **`off-plane-angular-momentum-transfer.qmd` and `src/affine_control/off_plane_angular_momentum.py`:** Cardan ratio ρ = cos δ/(1 − sin²δ sin²φ), dρ/dφ, the equation of motion in `rhs`, and energy tests that compute T + V independently of `rhs`.
- **`impact-mechanics-and-ball-flight.qmd`:** equipment numbers (CT 239 + 18 µs; COR 0.822 + 0.008 = 0.830) are stated with their regulatory origin and are correct; the Wood 2018 ratio table is internally consistent with ch31 and with the paper's reported 61–83 % range (secondary source only).
- **Equipment numbers in the slice:** 45.93 g and 42.67 mm (radius 0.021335 m) are used correctly wherever they appear, except the `0.02135` typo noted in AD-F-05.

## Prior-Review Status

| Prior ID                 | Title                                                               | Status now                                                  | Evidence                                                                                                   |
| ------------------------ | ------------------------------------------------------------------- | ----------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| GP01 (Medium)            | Flat Faces Can Produce Gear-Effect Sidespin                         | **Still present**, both editions                            | `quarto/ch28_impact_collision.qmd:148`, `:178`; `chapters/ch28_impact_collision.tex:131`, `:157` → AD-F-02 |
| GP03 (Low)               | COM and Rotational Contact Velocity Changes Are Equated             | **Still present** in qmd; tex wording has no false equality | `quarto/ch28_impact_collision.qmd:148` → AD-F-02                                                           |
| POG-F01 (Low)            | Manufactured Carry Table Contains an Arithmetic Error               | **Still present** (qmd only; the tex table has no such row) | `quarto/ch31_swing_plane_launch.qmd:613`, dependent range `:626` → AD-F-05                                 |
| POG-F02 (Low)            | Drag-Only Carry Column Does Not Reproduce Its Declared Inputs       | **Still present**, and the two editions now disagree        | `quarto/ch31_swing_plane_launch.qmd:612–615`; `chapters/ch31_swing_plane_launch.tex:580` → AD-F-05         |
| GP02 (Medium)            | Triple-Pendulum Notation Is Internally Contradictory                | Out of slice (ch08); not checked                            | —                                                                                                          |
| POG-P01 (Low)            | The Ordering Warning Names the Same Ordering Twice                  | Out of slice (ch04); not checked                            | —                                                                                                          |
| PBC-01 (Medium)          | The Reaction Reset Zeros Control in Prose but Retains It in Algebra | Out of slice (ch15); not checked                            | —                                                                                                          |
| `supplemental-impact.md` | (no defects reported for the impact article)                        | Re-verified independently; agree                            | `naruo_flight.py`, `article_block_0.py`                                                                    |
| Citations audit          | qmd/tex citation-key mismatches                                     | **Resolved** for ch19–ch32 and glossary                     | `citecheck.py`: key sets identical, all keys in `golf_physics.bib`                                         |

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                           |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | ----------------------------------------------------------------------------------------------- |
| [`AD-F-01`](../issues/AD-F-01-escape-the-14-bare-percent-signs-in-ch23-and-ch31-inline-mat.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | S    | Escape the 14 Bare Percent Signs in Ch23 and Ch31 Inline Math                                   |
| [`AD-F-02`](../issues/AD-F-02-correct-the-ch28-claim-that-gear-effect-sidespin-needs-bulge.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Correct the Ch28 Claim That Gear-Effect Sidespin Needs Bulge, Roll, or a Tilted Normal          |
| [`AD-F-03`](../issues/AD-F-03-fix-the-mixed-frame-rows-in-the-notation-md-delivery-angle-t.md) | Medium   | scientific-accuracy | Confirmed-By-Reading | S    | Fix the Mixed-Frame Rows in the NOTATION.md Delivery-Angle Table                                |
| [`AD-F-04`](../issues/AD-F-04-correct-the-driver-length-rule-rule-locators-and-moi-axis-in.md) | Low      | citation            | Confirmed-By-Reading | S    | Correct the Driver-Length Rule, Rule Locators, and MOI Axis in the Canonical Parameter Registry |
| [`AD-F-05`](../issues/AD-F-05-recompute-the-ch31-carry-table-and-align-the-two-editions.md)    | Low      | validation-gap      | Confirmed-Reproduced | S    | Recompute the Ch31 Carry Table and Align the Two Editions                                       |
| [`AD-F-06`](../issues/AD-F-06-update-the-ch32-upstreamdrift-bridge-that-describes-a-retire.md) | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Update the Ch32 UpstreamDrift Bridge That Describes a Retired Putting Simulator                 |
| [`AD-F-07`](../issues/AD-F-07-add-the-y-up-frame-warning-to-the-ch28-latex-twin.md)            | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Add the Y-Up Frame Warning to the Ch28 LaTeX Twin                                               |
| [`AD-F-08`](../issues/AD-F-08-replace-the-slip-speed-symbol-with-the-slope-acceleration-in.md) | Low      | scientific-accuracy | Confirmed-By-Reading | S    | Replace the Slip-Speed Symbol With the Slope Acceleration in Putting-Roll-Models                |

## Open Questions

1. **Primary sources not verifiable from this session.** `www.mdpi.com` and `mdpi-res.com` are outside the allowed network domains, so the Wood, Henrikson and Broadie (2018) table values quoted in ch31 and the impact article (76 ± 8 %, 69 ± 3 %, 61 ± 7 %, 63 ± 4 %; 83 / 81 / 72 % vertical; shot counts 89 / 172 / 28 / 15) were checked only against each other and against a search-result summary that confirms the 61–83 % range. The same applies to Naruo 2004, Miura 2001, Nesbit 2005, Holmes 1991, Penner 2002, Chiementin 2019 and de Leva 1996. Someone with the papers should confirm these once.
2. **Pinned UpstreamDrift commit.** All bridges pin `27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da` (ch28 callout pins `d56e3709…`). Neither is in the local clone. Symbol existence was verified at local HEAD only: present for the ch19, ch28 and ch31 bridges and the ch30b callout; absent for ch32 (AD-F-06).
3. **ch23 MJCF weld fragment.** The listing uses `relpose="0 0 0  1 0 0 0"` on the trail-hand weld. That is an identity relative pose, which forces the two frames to coincide; MuJoCo's convention for "use the reference configuration" is a zero quaternion. Whether identity is intended depends on where the hand and club frames are defined in the full model, which the chapter does not show. Worth a maintainer's look; not raised as a finding.
4. **`off-plane-angular-momentum-transfer.qmd` gravity direction.** The gravity torque `mgl sin ψ · ρ` assumes gravity is perpendicular to the output axis. The article does not state this. The module and tests are self-consistent under that assumption.
5. **Consumers of the 46 in driver length.** The registry lists PoG ch02 and ch11 as users of `DRIVER_LENGTH_MAX_M`. They are outside this slice; if they call 46 in "the Rules maximum", AD-F-04 extends to them.
6. **Severity of AD-F-05.** I kept the prior review's Low rating. If the coordinator weights "site and PDF publish different numbers for one calculation" more heavily, it could be Medium.
