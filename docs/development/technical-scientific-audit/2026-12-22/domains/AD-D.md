# AD-D: "The Geometry of Motion", Volumes I to V

Findings in this domain: 7 (2 Medium, 5 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

Every chapter of Volumes I to V was read, and the numbered equations and worked numbers most likely to be wrong were re-derived by hand or by script. **No sign, frame, unit or arithmetic error was found in any displayed equation or worked number of Volumes I, III, IV and V.** In Volume II, two prose statements are wrong (AD-D-04 and AD-D-05). One of them was already reported as SG-01 and is still present.

The remaining defects are at the boundaries of the text:

- a code callout under Chapter 7 calls the zero-velocity baseline "ZVCF", which the chapter above it says is wrong (AD-D-01);
- the print twin of Chapter 7 defines the drift-control ratio with a different norm from the web twin and from `NOTATION.md` (AD-D-02);
- the committed PDFs predate the ZVCF correction, and only the Volume I page says so (AD-D-03);
- six references in the Volume I print sources name the wrong chapter number (AD-D-06);
- two pieces of LQR code reject or fail on valid input (AD-D-07, AD-D-08).

Findings: 0 Critical, 0 High, 2 Medium, 6 Low.

This slice was audited by two auditors in sequence. The ledger below says which one read what. Repository HEAD was `d3e1c0dd8822dcde78a981f9c28bb25846050c15`. Nothing in the repository was changed.

All `Locations` give the full repo-relative path. "W/" means the work directory `<audit-workdir>/AD-D/`.

## Coverage Ledger

"First" is the first auditor, whose reading is known from running notes, scripts and a handover digest. "Second" is the auditor who finished the slice and wrote this report. "Full" means every line of prose and mathematics was displayed and read. TikZ and figure code was skipped.

| Source                                                                       | Read by                                                     | Depth                                                                         | Recomputed                                                                                                                                    |
| ---------------------------------------------------------------------------- | ----------------------------------------------------------- | ----------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------- |
| Vol I `quarto/ch01_foundations.qmd`                                          | First                                                       | Full                                                                          | Listing outputs re-run                                                                                                                        |
| Vol I `quarto/ch02_variational.qmd`, `ch03_superposition.qmd`, `ch03b_…qmd`  | First                                                       | Full                                                                          | Hand checks; display math compared with `.tex`, identical                                                                                     |
| Vol I `quarto/ch04_contraction.qmd`                                          | First                                                       | Full                                                                          | Listing outputs 1.79289, 1.806625, 0.6 and 2.5 match                                                                                          |
| Vol I `quarto/ch05_optimal_control.qmd`, `ch06_duality.qmd`                  | First                                                       | Full                                                                          | Worked numbers re-derived (W/check_ch05_06_07.py)                                                                                             |
| Vol I `quarto/ch07_counterfactuals.qmd`                                      | First; second re-read the ZVCF and DCR parts                | Full                                                                          | Worked numbers and generated tables                                                                                                           |
| Vol I `quarto/ch08_applications.qmd`                                         | First                                                       | Full                                                                          | W/check_ch08.py                                                                                                                               |
| Vol I `quarto/ch09_parallel_mechanisms_…qmd`                                 | First                                                       | Full                                                                          | Hand checks, KKT sign convention                                                                                                              |
| Vol I `.tex` twins ch01–ch09, ch03b                                          | Both                                                        | By script (display math, inline math, numbers), then read at every difference | —                                                                                                                                             |
| Vol II `quarto/volume2_content.qmd`                                          | First; second re-read the cited parts                       | Full (lines 1–3466)                                                           | W/check_vol2.py                                                                                                                               |
| Vol II `.tex` twins ch01–ch11                                                | Both                                                        | By script (158 against 158 display blocks), then read at every difference     | —                                                                                                                                             |
| Vol III ch01–ch10 `.tex`                                                     | Second (first had displayed them without recorded verdicts) | Full                                                                          | All worked numbers by hand                                                                                                                    |
| Vol IV ch01–ch11 and ch07b `.tex`                                            | Second (same remark)                                        | Full                                                                          | All worked numbers by hand; the ch10 listing was run                                                                                          |
| Vol V ch01–ch10 `.tex` and the generated swing-analysis fragment             | Second (same remark)                                        | Full                                                                          | All worked numbers by hand                                                                                                                    |
| Vol I `main.tex`: preface, Notation Reference, Appendices A and B            | Second                                                      | Full                                                                          | Both Python listings run; Lyapunov vectorization, wrench map and pseudospectrum example checked numerically (W/run_vol1_appendix_listings.py) |
| Vol II to V `main.tex`: prefaces                                             | Second                                                      | Full                                                                          | —                                                                                                                                             |
| Vol I and II `glossary.tex` (identical files)                                | Second                                                      | Full                                                                          | —                                                                                                                                             |
| Vol I and II `further_reading.tex` (identical files)                         | Second                                                      | Full; the links were not opened                                               | —                                                                                                                                             |
| Shared `nomenclature.tex`                                                    | Both                                                        | ZVCF, DCR and constraint entries (the file belongs to AD-C)                   | —                                                                                                                                             |
| Callouts `articles/_includes/upstream-implementation/gom-ch01` to `gom-ch09` | Second                                                      | Full; 183 code identifiers checked against the pinned commit                  | Behaviour spot-checked for ch02, ch05, ch07, ch08, ch09                                                                                       |
| Committed PDFs, Volumes I to V                                               | Both                                                        | Text extraction only, compared with `.tex` by sentence and by number          | —                                                                                                                                             |
| `src/affine_control/lqr.py`                                                  | Both                                                        | Full                                                                          | W/check_lqr.py, W/fix_lqr_doubling.py                                                                                                         |

**Tests run.** The first auditor ran the listing and rigor tests for these chapters: 457 passed, 1 skipped, 32 errors. The 32 errors are all in `tests/test_contraction_chapter_examples.py` and come from `pydantic` missing in the shared environment. The skip is `gymnasium` missing. `tests/test_model_urdf_listing.py` could not be collected because `defusedxml` is missing. These are gaps in the audit environment, not repository defects, but those tests did not verify anything here.

**Not examined.**

- Volume 0 (slice AD-C).
- Rendered figures, TikZ sources and figure generators.
- Citations: the metadata service was blocked by the network policy, so no reference was checked online. Claims attributed to papers were judged only for internal consistency.
- Rendered pages: no Quarto or LaTeX build was run. PDF layout was not inspected.
- The landing pages `quarto/index.qmd`, `volume0.qmd` and `volume1.qmd`.
- Whether the MATLAB, Drake or reinforcement-learning environments named in Volume V behave as described at run time.

## Verified Correct

Recorded so that nobody repeats the work.

- **Rotation and Lie-group material (Vol I ch01, Vol II ch03).** The exponential, the coefficient limits and the determinant `(2 sin(α/2)/α)²` are right. Only the word "right-trivialized" is wrong (AD-D-05).
- **Counterfactual definitions (Vol I ch07, both twins).** `zvbl/1`, `zvcp/1` and `zvcf/2` agree with `NOTATION.md`. The prior findings GOM-01 and GCI-01 are fixed.
- **Contraction (Vol I ch04).** The convergence proof is sound, including the use of a transported curve in place of a minimizing geodesic. The counterexample with `M(t) = e^{-4t}` and the cascade rate 0.6 are right.
- **Optimal control and duality (Vol I ch05, ch06).** Riccati, DDP and Hamiltonian signs, the minimum-jerk cost 720, and the ch06 worked example from `src/affine_control/lqr.py` are right.
- **Double-pendulum numbers (Vol I ch07, ch08).** An independent symbolic model matches the repository model to 2e-16, 2.6e-9 and 1.1e-7. Gravity torques 15.7186, 7.0112 and 1.6187 and the peak speed 30.477 m/s at 0.300 s reproduce.
- **Vol I appendices.** The rotation logarithm and its half-turn case, the adjoint and wrench maps, the Jacobi-field examples, the Schur complement, the Lyapunov vectorization and the pseudospectrum example are right.
- **Constrained dynamics (Vol I ch09).** Multiplier, projector identities and the circle example (radial component −4) are right.
- **Vol II.** Accessibility and controllability examples (determinant −1, rank 4), orbital transient growth, zero dynamics for `c ≠ 1`, funnel conditions, Itô moments and the Stratonovich correction are right.
- **Vol III.** Force allocation, activation times 68.50 and 174.92 ms, the ligament and screw examples, joint power of ∓30 W, centre of pressure (0.10, −0.04), and beam frequencies 0.5596, 3.5069 and 9.8194 Hz are right.
- **Vol IV.** The Lyapunov counterexample, parameter counts 21,960, 21,958 and 62,010, the compass gait, HKB transitions, the CPG stability window, adaptation shares 21.43° and 8.57°, both LQR examples and the adaptive-law signs are right.
- **Vol V.** Energy balance, inverse and forward dynamics, DDP gains, the regulation and tracking Lyapunov arguments, pendulum identifiability (`L = 3gJ/2c`, `m = 4c²/3g²J`), the Pendulum-v1 dynamics and reward, and the swing-project numbers are right.
- **Web and print display equations.** They are identical in Vol I ch02, ch03 and ch03b. They differ only in formatting or in one local symbol in Vol II. Additions that exist only on the web are listed under Open Questions.
- **PDF numbers.** No worked number in a committed PDF differs from its current source.

## Prior-Review Status

| Prior ID                                               | Title                                                                               | Status now                                                                                                                                                                           | Evidence                                                                                                                                                        |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GOM-01                                                 | A Full Velocity-Reset Acceleration Is Incorrectly Equated With the Control Operand  | **Fixed** in both twins                                                                                                                                                              | `articles/The_Geometry_of_Motion/quarto/ch07_counterfactuals.qmd:172-188`; `articles/The_Geometry_of_Motion/Volume_I/chapters/ch07_counterfactuals.tex:133-146` |
| GOM-02                                                 | The Book Route Still Publishes Incompatible ZVCF Definitions                        | **Fixed in source, partly fixed as published.** The sources are right and an erratum covers the pinned Volume I snapshot. The committed PDFs still have the old definition (AD-D-03) | `articles/The_Geometry_of_Motion/Volume_I/chapters/glossary.tex:88-107`; `books/tangent-space-methods.qmd:133`                                                  |
| GCI-01                                                 | Constraint Mobility Is Called Operational-Space Inertia                             | **Fixed** in Chapter 3b. The shared nomenclature still has the error (AD-C-03)                                                                                                       | `articles/The_Geometry_of_Motion/quarto/ch03b_induced_acceleration_biomechanics.qmd:176`                                                                        |
| SG-01                                                  | The Resonance Explanation Invokes a Bounded Particular Solution That Does Not Exist | **Still present** (AD-D-04)                                                                                                                                                          | `articles/The_Geometry_of_Motion/quarto/volume2_content.qmd:2232`                                                                                               |
| BIO-04                                                 | Muscle Moment-Arm and Length-Velocity Maps Have Opposite Signs                      | **Fixed** (article belongs to another slice)                                                                                                                                         | `articles/same-motion-different-muscles/same-motion-different-muscles.qmd:190`                                                                                  |
| SM-01                                                  | The Lagrangian Reference Reintroduces ZVCF for the Baseline It Just Distinguished   | Outside this slice; AD-G reports it fixed                                                                                                                                            | —                                                                                                                                                               |
| GMB01                                                  | Fixed-Base ABA Gravity Initialization Reverses Gravity                              | Outside this slice (Volume 0); see AD-C                                                                                                                                              | —                                                                                                                                                               |
| `supplemental-linked-volume-iii.md`, `-iv.md`, `-v.md` | No findings in the prior review                                                     | This pass agrees for the equations. It adds AD-D-08 for a Volume IV listing                                                                                                          | —                                                                                                                                                               |

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                       |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | ------------------------------------------------------------------------------------------- |
| [`AD-D-01`](../issues/AD-D-01-correct-the-chapter-7-code-callout-that-calls-the-zero-veloc.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | S    | Correct the Chapter 7 Code Callout That Calls the Zero-Velocity Baseline ZVCF               |
| [`AD-D-02`](../issues/AD-D-02-make-the-drift-control-ratio-in-the-chapter-7-print-twin-mat.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Make the Drift-Control Ratio in the Chapter 7 Print Twin Match the Web Twin                 |
| [`AD-D-03`](../issues/AD-D-03-rebuild-the-volume-i-to-v-pdfs-which-still-print-the-retired.md) | Low      | docs-vs-code        | Confirmed-Reproduced | M    | Rebuild the Volume I to V PDFs, Which Still Print the Retired ZVCF Definition               |
| [`AD-D-04`](../issues/AD-D-04-replace-the-resonance-sentence-in-volume-ii-which-relies-on.md)  | Low      | scientific-accuracy | Confirmed-Reproduced | S    | Replace the Resonance Sentence in Volume II, Which Relies on a Solution That Does Not Exist |
| [`AD-D-05`](../issues/AD-D-05-call-the-volume-ii-exponential-differential-left-trivialized.md) | Low      | scientific-accuracy | Confirmed-Reproduced | S    | Call the Volume II Exponential Differential Left-Trivialized                                |
| [`AD-D-06`](../issues/AD-D-06-replace-hard-coded-chapter-numbers-in-the-volume-i-print-edi.md) | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Replace Hard-Coded Chapter Numbers in the Volume I Print Edition                            |
| [`AD-D-08`](../issues/AD-D-08-let-the-volume-iv-lqr-listing-accept-semidefinite-state-cost.md) | Low      | numerical-method    | Confirmed-Reproduced | XS   | Let the Volume IV LQR Listing Accept Semidefinite State Costs                               |

## Findings Merged or Left Without a Draft Issue

- `AD-D-07` Give the Discrete LQR Solver a Scale-Aware Stopping Rule: merged into [`AD-A-10`](../issues/AD-A-10-scale-the-riccati-convergence-test-and-report-the-real-failu.md).

## Open Questions

1. **Should the callout pin move?** UpstreamDrift has since redefined `zvcf_acceleration` and `CounterfactualAnalyzer.zvcf` to mean the control component, in agreement with `zvcf/2`. Moving all `gom-*` pins would simplify AD-D-01, but it needs a check of every callout against the new commit.
2. **Is web-only content intended?** Two passages of Volume I exist in the `.qmd` but not in the `.tex`: the ch04 section "Transformed Tangent Coordinates and the Jacobian $F$" (`articles/The_Geometry_of_Motion/quarto/ch04_contraction.qmd:136-148`) and the ch09 saddle-point system (`articles/The_Geometry_of_Motion/quarto/ch09_parallel_mechanisms_constrained_dynamics.qmd:112-118`). The mathematics is right, and the print chapters read correctly without it. It is listed here because the repository's rule is that twins change together.
3. **Which volumes should track a PDF?** AD-E-01 raises the same choice: rebuild on every source change, or publish the CI artifact and stop tracking the file.
4. **Nomenclature entry for ZVCF.** AD-C-04 changes `nomenclature.tex:83`. Whoever makes that edit should check it against the Volume I and II glossary entries (`glossary.tex:102-107` in each), which are already right.
5. **For the UpstreamDrift audit** (outside this repository, seen at commit `27b6eead`): the module docstring of `src/shared/python/pendulum_simulator/constraint_solver.py` puts the multiplier term on the other side of the equation from its own KKT code. `src/shared/python/spatial_algebra/manipulability.py` returns right singular vectors as "principal axes", whereas task-space ellipsoid axes are the left ones. The AffineDrift callouts describe both files correctly.
6. **Citations** in Volumes III and IV carry most of the empirical claims. They could not be checked online in this session.

---

`<audit-workdir>` was a temporary directory. Only the scripts and output that an issue cites were kept; they are in [evidence/AD-D](../evidence/AD-D/).
