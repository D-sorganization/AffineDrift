# Supplemental Launch Monitor Manuscript Review

## Scope and Outcome

Baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6`. Full source reading completed for the authored LaTeX launch-monitor manuscript, closing the previously selected-section coverage in `golf-physics.md`. This review covers **3,913 TeX source lines**: all eleven chapters, all five appendices, abstract, main assembly and preamble. It establishes one new confirmed frame-consistency finding, LMM01. Source review does not establish equivalence to the currently downloadable PDF or deployed HTML; those publication routes/artifacts require their own comparison.

| File under `articles/Launch_Monitor_Technology_Review/` | Full lines read | Depth |
|---|---:|---|
| `sections/01-introduction.tex` | 1–81 | Scope, sensing and coordinate definitions |
| `sections/02-parameters.tex` | 1–208 | Full definitions, reference transport, exact obliquity and spin components |
| `sections/03-impact-physics.tex` | 1–317 | Full geometry, launch inference, scalar impact and coupled gear-effect equations |
| `sections/04-radar-systems.tex` | 1–280 | Full Doppler, interferometry, harmonic ambiguity, axis inversion and inference sensitivity |
| `sections/05-camera-systems.tex` | 1–167 | Full stereo, silhouette projection, rotation, pose and calibration claims |
| `sections/06-commercial-survey.tex` | 1–146 | All architecture/product descriptions and qualifications |
| `sections/07-patents.tex` | 1–291 | All technical mechanism descriptions and stated evidentiary limits |
| `sections/08-ball-flight-models.tex` | 1–148 | Full force/torque, wind derivative, landing event and uncertainty mathematics |
| `sections/09-accuracy.tex` | 1–141 | Full statistics/evidence interpretation; prior reading completed again |
| `sections/10-design-guidance.tex` | 1–131 | Full sensitivity and proposed capability/acceptance chain |
| `sections/11-validation-program.tex` | 1–303 | Full cohort, paired estimands, clustering, planning and readiness qualifications |
| `sections/appendix-a-references.tex` | 1–417 | Every annotation and URL entry read; external sources not all retrieved |
| `sections/appendix-b-implementation.tex` | 1–276 | Full signal, sensor Jacobian, filtering, timing, optical and validation mathematics |
| `sections/appendix-c-hardware.tex` | 1–199 | Full specification interpretations, waveform/timing arithmetic and CFAR derivation |
| `sections/appendix-d-patent-compendium.tex` | 1–312 | Every catalog row and technical annotation read; no claim-by-claim external re-audit |
| `sections/appendix-e-screw-kinematics.tex` | 1–326 | Full rigid-motion, rank/nullspace, waveform, estimator and delivery calculations |
| `sections/abstract.tex` | 1–23 | Full scope and evidence framing |
| `main.tex` | 1–54 | Full included-section assembly and bibliography groups |
| `preamble.tex` | 1–93 | Full notation macros and document setup |

The `.bib` database, working research dossiers, remote implementations, primary vendor/patent records and restricted campaign rows are **not newly fully audited** by this supplement. Their manuscript descriptions were read; this is not a broad literature or vendor-benchmark certification. Vendor/date/version claims remain conditional on their cited records. Private-corpus statistics and checksum claims were not independently regenerated, and are not treated as public measurement validation.

## LMM01 — Appendix E Mixes Z-Up Formulas Into Its Explicit Y-Up Delivery Frame

**Severity:** Medium. **Confidence:** High.

**Location:** `sections/appendix-e-screw-kinematics.tex:265`–`:290`, especially `:278`–`:285` and `:290`.

Step 7 explicitly declares the monograph frame as **x downrange, y up, z right** and warns against mixing it with alternate article frames. Its path and attack formulas at lines 270–272 correctly use `atan2(v_z,v_x)` and vertical `v_y`. The next paragraph nevertheless defines a target-frame normal's **horizontal** azimuth as `gamma=atan2(n_y,n_x)`, differentiates that expression, and says a right-positive face-angle convention reverses its sign. In this frame `(x,y)` is the forward/up plane. The expression is not the horizontal azimuth. A correct right-positive horizontal face angle is `f=atan2(n_z,n_x)` with derivative

```text
fdot = (n_x ndot_z - n_z ndot_x) / (n_x²+n_z²),
ndot = omega × n,      n_x²+n_z² > 0.
```

There is no additional sign reversal for this explicitly right-positive definition. A separately named left-positive angle could reverse the sign only after that alternate definition is stated. The printed quotient is a valid derivative of its own `atan2` expression, but that algebra does not give it the claimed physical meaning.

**Independent counterexamples:** Set the face normal `n=(cos(15 degrees),sin(15 degrees),0)`, representing upward loft and zero horizontal face angle. Evaluate both the printed expression and the correct right-azimuth derivative:

| Angular velocity (rad/s), in declared frame | Printed derivative (rad/s) | Correct right-positive face derivative (rad/s) |
|---|---:|---:|
| `(0,-1,0)` | 0 | 1 |
| `(0,0,1)` | 1 | 0 |

The first turns the face right about the vertical axis while the printed output is zero. The second rotates it within the forward/up plane and yields no first-order horizontal azimuth change, yet the printed output is one. Negating the printed rate cannot repair the channel substitution. These values were executed using `numpy.cross` and both quotients, not inferred from naming alone.

The same paragraph group at line 290 requires a low point to satisfy **`v_z=0`**, although height is y. For the smooth manufactured trajectory `p(t)=(t,t²,t)`, the true local height minimum is at t=0 with `v_y=0` and `v_z=1`. The printed condition would reject it. The local-minimum qualification does not rescue an incorrect necessary velocity component.

**Effect:** An implementation following the appendix can confuse loft-changing motion with horizontal face closure and reject legitimate low points. The correctly framed path/attack formulas immediately above make this especially consequential: outputs from the same explicitly named target frame would use incompatible axes.

**Correction:** Use `atan2(n_z,n_x)` and its matching derivative for right-positive face azimuth; remove the inherited sign-reversal sentence or explicitly define a different convention. Replace the low-point condition with `v_y=0` plus a genuine local height minimum. If a Z-up sensor formula is useful elsewhere, retain it only under a separate named frame and give the actual conversion before target-frame reporting.

**Verification gap:** `tests/test_radar_screw_appendix_review.py::test_face_azimuth_rate_is_not_a_shaft_axis_component` checks the printed `(x,y)` derivative against a finite difference of the same `(x,y)` angle. It passes and verifies that calculus identity, but does not check horizontal meaning in the manuscript's declared frame. Add a physical-axis check using the two counterexamples above and a low-point example with nonzero lateral speed. This is a meaningful frame-contract test rather than another copy of the quotient.

## Mathematical and Evidentiary Checks That Passed

### Impact, Sensing and Observability

The exact spin-loft dot product retains both elevations and the azimuth difference. Independently recomputing the parameters chapter's `a=-5 degrees`, loft `15 degrees`, face/path separation `10 degrees` gives **22.3205021602 degrees**, consistent with its 22.32. Spin components distinguish total spin from transverse spin and retain the axial component; one tilt angle is not presented as a general three-dimensional axis specification.

The impact chapter's planar inverse-mobility matrix includes ball tangential translation, ball rotational response, head recoil and the `-Cx/Ih` coupling. This is the correct missing mechanism in the POG flat-face gear-effect issue GP01; this manuscript explicitly supplies it and does not repeat that false prerequisite. Its simple historical gear estimate is labeled a heuristic with its omitted contact terms, rather than claimed as a complete sticking solution. Normal-only speed ratios are labeled normal components and not universal measured smash-factor ceilings.

Doppler factor two and phase wrapping are consistent. Executed arithmetic at 24.125 GHz gives **71.9487079291 Hz/mph**, complex-sampling radial-speed half-width **208.481853695 mph** at 30 kHz, unpadded 128-sample spacing **3.25752896398 mph**, and 4096-point padded spacing **0.101797780124 mph**. The manuscript correctly separates grid spacing, precision and accuracy; zero padding is not credited with new observation cycles. Receiver ambiguity, endfire conditioning, missing spin harmonics and projected versus full axes are explicitly retained.

The trajectory-lift projection removes the acceleration parallel to air-relative velocity before seeking a common spin-axis null direction; rank one/two, unit norm, sign choice and unknown wind are appropriately distinguished. Its patent-delay dimensional/algebraic critique checks internally: eliminating the stated normalized relations gives `tan(Phi)=S_V T_H/(S_H T_V)`, not the swapped separation factor. This confirms the displayed algebra, not the original patent's full physical interpretation or legal scope.

Appendix E's single-origin Doppler rank argument is correct: since `p_i cross u_i=0`, each row sees `v_O-omega cross p_O`, retaining the exact three-dimensional null family. Multiple samples, lower noise or a pseudoinverse cannot remove that instantaneous ambiguity. The distinction between local Doppler rows and richer temporal/feature/bistatic observations is explicit. Body/spatial pose integration correctly uses different linear components and multiplication sides. The frame error LMM01 occurs in later output reporting, not in those rank or pose identities.

### Imaging, Waveforms and Timing

The stereo depth propagation includes `sqrt(2)` for independent equal image errors. Differentiating the perspective sphere contour gives ellipse center `(X,Y) Z/(Z²-r²)` rather than projected physical center `(X,Y)/Z`, consistent with the text. A near-zero rotation does not supply a stable axis, and finite-rotation logarithms are not universally unaliased angular velocities. Marker count is not substituted for noncollinear known geometry.

The TDM waveform budget correctly uses the same-transmitter revisit interval. For wavelength 5 mm, chirp interval 25 microseconds and 128 samples per transmitter, single-TX speed half-width/spacing/dwell are 50 m/s, .78125 m/s and 3.2 ms; three-TX values are 16.6667 m/s, .260417 m/s and 9.6 ms. A 4-GHz ramp at 250 MHz/microsecond needs at least 16 microseconds and cannot fit a sub-8.333-microsecond chirp interval under that simple three-TX unaliased-speed requirement. These are explicitly arithmetic constraints, not an achieved hardware configuration.

The acoustic correction subtracts propagation and detection delay from the timestamp without assuming that the sound event equals separation. One metre at 343 m/s is 2.915 ms; 100 microseconds at 150 mph is 6.7056 mm. Optical blur, overlapping strobe silhouettes, pulse duration and camera interval remain separate quantities. The CA-CFAR expression follows from exponential Laplace transforms of independent training powers; the warning about correlated padded/windowed bins is technically appropriate.

### Flight, Statistics and Research Claims

The physical-spin versus spin-ratio derivative includes the airspeed term, and varying-wind differentiation follows the ball path. Landing sensitivity includes the implicit event-time term and explicit output terms; its vacuum example correctly recovers a vertical-speed contribution erased by fixed-clock evaluation. No universal yardage-per-RPM or per-axis-degree rule is asserted.

The accuracy chapter distinguishes median-centered research bands from zero-error tolerance, ICC from absolute agreement, and successful-return error from availability. The validation-program chapter correctly shows that pairing cancels the shared physical shot but not reference bias or correlated measurement errors. Its block mean variance `tau²/B+sigma²/(Bm)` retains clustering. The sample-planning expression executes to **70.6399176091**, rounded to 71 complete independent pairs; `ceil(71/.85)=84` expected-yield attempts is explicitly distinguished from the software's operational gate of 84 **accepted** pairs. The manuscript identifies the missing attrition reserve and incomplete confirmatory specification itself; these qualified limitations are not new findings.

The commercial survey, patent chapters and reference annotations consistently separate public vendor claims, disclosed mechanisms, actual deployed algorithms, accuracy evidence and rights determinations. Their outside factual claims were not independently reverified in this final pass. The manuscript's private-campaign aggregates and hashes likewise remain source-reported, not independently reproduced results. No new empirical vendor ranking is inferred here.

## Executed Tests and Limits

This targeted command completed successfully, **41 tests passed**:

```bash
/workspace/review-venv/bin/python -m pytest \
  tests/test_radar_screw_appendix_review.py \
  tests/test_launch_monitor_release_program_contract.py \
  tests/test_launch_monitor_estimation_rigor.py -q --no-cov
```

The numerical derivative counterexamples and arithmetic above were executed separately. The passing azimuth calculus test does not negate LMM01 because it never tests the declared frame's physical horizontal plane. No source, implementation, tests or published artifacts were modified in this review. Full hardware experiments, fresh patent/vendor verification, restricted-data reproduction and source-to-downloadable-artifact equivalence remain outside this supplement's completed scope.
