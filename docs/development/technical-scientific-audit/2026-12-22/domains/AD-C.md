# AD-C: The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations

Findings in this domain: 7 (4 Medium, 3 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

Volume 0 is twelve Quarto chapters (7,432 lines) with LaTeX twins, a shared `nomenclature.tex`, a glossary, and
eight small Python teaching modules behind the chapter listings.

**The chapter mathematics is sound.** I re-derived every displayed equation, theorem statement, worked number and
printed exercise answer in all twelve web chapters, and re-ran every code listing. Independent sympy Lagrangian
models and Pinocchio reproduced the RNEA, ABA, CRBA and two-rod results to 1e-9 or better. I found no sign,
index, transposition or hypothesis error in SO(3)/SE(3) exp/log, the left Jacobian and its inverse, Ad/ad,
twist/wrench laws, PoE, Christoffel/skew identities, the Hamiltonian and symplectic material, or the
machine-learning formulas. The two prior reviews' "no defect" conclusions for these chapters hold.

**One new mathematical defect sits in text added by the GMB01 fix.** The ABA chapter's physical-acceleration
recovery `a^phys = a + g_phys` adds base-frame gravity components to body-frame accelerations (AD-C-01).

**The other six findings are in ancillary files and cross-edition parity:**

- a false statement about an UpstreamDrift default (AD-C-02);
- a reciprocal mislabel in the nomenclature shared by all six volume PDFs (AD-C-03);
- a stale ZVCF entry in the same file (AD-C-04);
- Chapter 1 existing as two unrelated texts, with a README that endorses an overwriting converter (AD-C-05);
- primary citations missing from the print edition (AD-C-06);
- one conflated bibliography record (AD-C-07).

Counts: Critical 0, High 0, Medium 4, Low 3. I did not pad to reach ten; fewer real defects exist.

## Coverage Ledger

**Read in full**

- `articles/The_Geometry_of_Motion/quarto/vol0_ch01_linear_algebra.qmd` (450 lines), `vol0_ch02_state_space.qmd`
  (608), `vol0_ch03_configuration.qmd` (610), `vol0_ch04_rotations_se3.qmd` (884), `vol0_ch05_screw_axes.qmd` (561),
  `vol0_ch06_exponential_coordinates.qmd` (413), `vol0_ch07_recursive_algorithms.qmd` (583),
  `vol0_ch08_spatial_algebra.qmd` (501), `vol0_ch09_product_of_exponentials.qmd` (699),
  `vol0_ch10_articulated_body_algorithm.qmd` (876), `vol0_ch11_lagrangian_mechanics.qmd` (681),
  `vol0_ch12_machine_learning.qmd` (566), `volume0.qmd` (34).
- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch01_linear_algebra.tex` (1,318; a different text from the
  web chapter, so read separately), `glossary.tex` (108), `further_reading.tex` (36),
  `Volume_0/generated/ch07_rnea_example.tex`, `articles/The_Geometry_of_Motion/nomenclature.tex` (119).
- `articles/The_Geometry_of_Motion/quarto/_includes/gom_rotation_notation_note.qmd`,
  `gom_spatial_algebra_notation_note.qmd`; `articles/_includes/upstream-implementation/gom-vol0-ch01.qmd` …
  `gom-vol0-ch12.qmd` (all twelve).
- `src/tools/articulated_body_examples.py` (256), `articulated_chain_examples.py` (60),
  `spatial_inertia_examples.py` (74), `exponential_coordinates_examples.py` (78), `screw_examples.py` (105),
  `configuration_examples.py` (145), `lagrangian_examples.py` (151), `learning_examples.py` (163),
  `state_space_examples.py` (90); `src/affine_control/dynamics.py` lines 60–210;
  `articles/The_Geometry_of_Motion/Volume_0/code/quaternion_demo.py` (byte-identical to the Chapter 4 listing).
- `tests/test_exponential_coordinates_examples.py`, `tests/test_aba_fixed_base_gravity_contract.py`,
  `articles/The_Geometry_of_Motion/README.md`, `articles/The_Geometry_of_Motion/quarto/convert_tex_to_qmd.py`
  (lines 1–30, 84–146).
- Prior review: `docs/development/adversarial-review/2026-12-02/geometry-books.md`,
  `supplemental-gom-foundations.md`, `supplemental-gom-completion.md`, `supplemental-geometry.md`,
  `supplemental-gom-biomechanics.md` (GMB01), `findings-index.csv`.

**Swept (pattern search or sampled)**

- `Volume_0/chapters/ch02_*.tex` … `ch12_*.tex` (5,818 lines): compared with their web twins by two scripts, not
  read line by line. `mathdiff.py` compares normalised math; `prosediff.py` compares words. Word-level similarity
  is 0.97–0.99 for ten chapters and 0.91 for Chapter 4 (the web edition inlines the code listing). All differing
  runs longer than six tokens were inspected. `ch04_rotations_se3.tex` lines 1–330 and
  `ch10_articulated_body_algorithm.tex` lines 176–246 were also read directly.
- `NOTATION.md` lines 1–330, 400–490, 690–770.
- `articles/The_Geometry_of_Motion/geometry_of_motion.bib`: the 47 records cited by Volume 0 checked for existence;
  37 checked for author, title, venue, year.
- `articles/The_Geometry_of_Motion/figures/*.svg`: text labels of the 14 Volume 0 figures compared with chapter
  numbers.
- Test function names in the eleven Volume 0 test modules, compared with what the chapters say the tests cover.
- `scripts/generate_worked_examples.py` (structure, write sites), `scripts/check_tree_parity.py` (docstring; run).
- UpstreamDrift at local HEAD `06eb3654b6e3d92c4af002e5fe4f95a20a7621c1`: the files the chapter includes and the
  Chapter 12 callout make claims about.

**Not examined**

- `Volume_0/main.pdf` and any rendered `_site/` output; `Volume_0/main.tex` preamble (lines 1–249).
- Exercises that have no printed answer were not all solved; every printed answer and number was recomputed.
- `src/affine_control/rnea.py` internals (its outputs were verified numerically); `dynamics.py` lines 1–59 and
  211–382; the bodies of ten of the eleven test modules.
- The pinned UpstreamDrift commits `27b6eead…` and `3dff1dde…` named by the includes were not checked out; claims
  were compared with the local HEAD only.
- External URLs in the "Notes/Review/Supplement" bibliography records were not fetched.
- No repository test was run with pytest, to keep the checkout free of cache files.

**Executed checks** (all from `<audit-workdir>/AD-C/`, venv Python,
`PYTHONDONTWRITEBYTECODE=1`, `timeout 120`)

| Script                                               | What it does                                                                        | Result                                                                                                                                               |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| `run_cells2.py`                                      | Executes every Python listing in the twelve web chapters                            | 15 of 16 run and print the numbers the text states. The sixteenth is a fragment that is not meant to run alone (Chapter 12 backpropagation excerpt). |
| `ch07_check.py`                                      | sympy Lagrangian and Pinocchio `rnea` against the Chapter 7 example                 | Torques (13.904004, 2.408379, 0.669970) and cylinder torques (13.447676, 1.977061, 0.315835) reproduced.                                             |
| `ch10_check.py`                                      | sympy Lagrangian, an ABA written from the printed equations, Pinocchio `aba`/`crba` | Accelerations (2.023035078, −79.465503634, 175.204404572), pivots, efforts, `M`, `h` reproduced.                                                     |
| `ch10_recovery_check.py`                             | Tests the printed recovery `a^phys = a + g_phys` in body coordinates                | **Fails**; see AD-C-01.                                                                                                                              |
| `ch11_check.py`                                      | sympy Lagrangian for two uniform rods against `RodPair`                             | Mass matrix, bias, acceleration agree to 4e-15; skew residual 5e-11; det M(0) = 7/36.                                                                |
| `ch06_check.py`                                      | (YX)(XY)ᵀ example, BCH orders, inverse left Jacobian                                | 120°, vector (2π/(3√3))(−1,1,−1), 1/12 limit, all reproduced.                                                                                        |
| `mathdiff.py`, `prosediff.py`                        | Web/print parity, Chapters 1–12                                                     | Chapter 1 ratio 0.0995; Chapter 10 gravity passage differs; rest equivalent.                                                                         |
| `scripts/check_tree_parity.py --root … --baseline …` | Repository's own parity gate                                                        | "No new divergences. 2 known" — it checks chapter coverage only.                                                                                     |

The shared venv lacks `pydantic`, which `src/tools/__init__.py` imports. The scripts register a stub `src.tools`
package pointing at the real directory; no repository file was touched.

## Verified Correct

Each item was re-derived by hand; items marked ▶ were also executed.

- **Chapter 1.** Projections, cross-product moment shift, rank/four subspaces, shear singular values (1±√5)/2,
  nonnormal growth example √101/e, pseudoinverse and damped-least-squares numbers ▶, manipulability scaling,
  congruence versus similarity; the print edition's Eckart–Young, spectral theorem, dyad and LU/QR/Cholesky
  statements.
- **Chapter 2.** Motor model and poles (0, −99.594297, −1.405703) ▶, tank equilibrium and trajectory values ▶,
  Kalman rank, PBH with left eigenvectors, double-integrator Gramian det T⁴/12, hidden-mode realisation, ZOH block
  exponential ▶, held-feedback multiplier 3e^{−T}−2 with T < log 3 ▶, sampled oscillator A_d = −I, LaSalle
  hypotheses, ζ ≈ 0.176777.
- **Chapter 3.** Grübler counts, four-bar determinant −bc sin(θ₃−θ₂), stereographic charts and transition
  v = 1/u, metric factor 4/(1+u²)², 2R/3R Jacobians, inverse branches ▶, bracket convention and unicycle
  four-step displacement ε²[X₁,X₂] ▶, Frobenius example.
- **Chapter 4.** ZYX matrix and numeric example, spatial rate map with det = cos θ, condition number 114.59 at
  89°, manifold proof (rank six of D(RᵀR)), Hamilton product, double cover, largest-component matrix→quaternion,
  q̇ = ½(0,ω_s)⊗q = ½q⊗(0,ω_b), SLERP and NLERP rates, all 18 answer checks.
- **Chapter 5.** Chasles decomposition and the (1,−1,0.2)→(1,0,0), h = 0.4/π example ▶, adjoint
  [[R,0],[[p]×R,R]], wrench law X^{−T}, reciprocity, four-bar statics (τ_A = W(2−x_E)) ▶.
- **Chapter 6.** Rodrigues, trace/axis recovery, half-turn R + I = 2uuᵀ, SE(3) exponential with J_l, inverse
  coefficient (1 − (θ/2)cot(θ/2))/θ² with limit 1/12 ▶, perpendicular singular values 2|sin(θ/2)|/θ, κ(π) = π/2,
  BCH to third order ▶, ω_s = J_l(φ)φ̇ and ω_b = J_l(−φ)φ̇, offset-axis example ▶.
- **Chapter 7.** RNEA passes, a₀ = (0,−g)ᵀ convention, spatial versus classical acceleration, CRBA recursion,
  constraint Schur complement Wλ = −J̇q̇ − J_cM⁻¹r, worked torques ▶; figure bar values sum to the stated torques.
- **Chapter 8.** Motion/force cross products and duality, spatial inertia with the parallel-axis term added,
  inertia transport X^{−T}ℐX^{−1} ▶, composite assembly ▶, worked M(q₂) and K = 0.15875 J, worked answers
  including the constrained example (reduced inertia 5, q̈ = (0.2,−0.2), λ = −0.6).
- **Chapter 9.** Space/body PoE order, J_s and J_b columns, spatial 3R pose and Jacobian ▶, planar 3R tip
  (1.635139, 1.493718), ellipse semiaxes (2.07313, 0.34108) and (2.23339, 0.04470), damped inverse, IK solution
  (−0.230011, 1.230959), De_b = −𝓛(e_b)J_b.
- **Chapter 10.** Articulated inertia and bias elimination against Featherstone's three-pass structure ▶, armature
  in the pivot, floating-root solve, 𝓗*M = P_M M⁻¹, frictionless LCP, impact impulse sign, worked example ▶. The
  fixed-base gravity \_initialisation* a₀ = −g_phys is correct (GMB01 fixed).
- **Chapter 11.** Christoffel symbols, Ṁ − 2C skew ▶, non-uniqueness of C, energy balance, Hamilton's equations,
  Noether, KKT multipliers, two-rod model ▶, symplectic Euler for the nonseparable example ▶
  ((0.2,0.4), h = 0.1 → (0.227573, 0.411342)), Verlet, oscillator invariant, Jordan block at h = 2.
- **Chapter 12.** Sigmoid derivative bound and 4⁻¹⁰, backpropagation shapes ▶, Adam bias correction, Bellman
  equations, policy gradient with γᵗ, PPO clip examples, tanh log-density, adjoint sign and e^{2θ} check, LNN
  acceleration formula, potential-based shaping; regression numbers 0.158078703 / 0.001261210 / 0.001021767 ▶.
- **Ancillary.** Glossary entries for ZVBL, ZVCP, ZVCF now match `NOTATION.md` identifiers. Eleven of twelve
  upstream-implementation includes match the local UpstreamDrift tree (thresholds 1e6/1e10/1e12, `jcalc` return
  triple, `S_RX`, intrinsic-XYZ-degrees docstring, `Twist.reference_point`, `xrot`/`xlt`/`xtrans`/`inv_xtrans`).
  Chapter statements about what the tests cover are accurate for the module I checked in full (Chapter 6) and
  consistent with test names for the rest. 36 of 37 inspected bibliography records are accurate.

## Prior-Review Status

| Prior ID | Title                                                                                 | Status now                                                                                                                                                        | Evidence                                                                                                                           |
| -------- | ------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| GMB01    | Fixed-Base ABA Gravity Initialization Reverses Gravity                                | **Fixed on the web** (sign). Two residuals: the new recovery relation is frame-inconsistent, and the print twin never received the fix wording. Both are AD-C-01. | `quarto/vol0_ch10_articulated_body_algorithm.qmd:285`, `:330`, `:363`; `Volume_0/chapters/ch10_articulated_body_algorithm.tex:183` |
| GOM-02   | The Book Route Still Publishes Incompatible ZVCF Definitions (Volume 0 glossary part) | **Fixed** in the Volume 0 glossary. A sibling residual in the shared nomenclature was not in GOM-02's location list (AD-C-04).                                    | `Volume_0/chapters/glossary.tex:88–107`; `nomenclature.tex:83`                                                                     |
| GOM-01   | A Full Velocity-Reset Acceleration Is Incorrectly Equated With the Control Operand    | Not in this slice (Volume I Chapter 7). Not assessed.                                                                                                             | —                                                                                                                                  |
| (no ID)  | `supplemental-gom-foundations.md`: no defect in Chapters 1–5, 8                       | **Confirmed** by independent re-derivation.                                                                                                                       | Verified Correct list above                                                                                                        |
| (no ID)  | `geometry-books.md:117`: no defect in Chapter 6                                       | **Confirmed.**                                                                                                                                                    | `ch06_check.py`                                                                                                                    |
| (no ID)  | `supplemental-gom-biomechanics.md:35–39`: Chapters 7, 9, 11, 12 internally consistent | **Confirmed** for the mathematics. The Chapter 12 UpstreamDrift callout is factually wrong (AD-C-02); that review did not compare it with UpstreamDrift.          | `vol0_ch12_machine_learning.qmd:433`                                                                                               |

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                                              |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | ------------------------------------------------------------------------------------------------------------------ |
| [`AD-C-01`](../issues/AD-C-01-aba-physical-acceleration-recovery-adds-base-frame-gravity-t.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | ABA Physical-Acceleration Recovery Adds Base-Frame Gravity to Body-Frame Accelerations                             |
| [`AD-C-02`](../issues/AD-C-02-chapter-12-callout-misstates-upstreamdrift-s-default-gravity.md) | Medium   | docs-vs-code        | Confirmed-By-Reading | S    | Chapter 12 Callout Misstates UpstreamDrift's Default Gravity Randomisation                                         |
| [`AD-C-03`](../issues/AD-C-03-shared-nomenclature-labels-the-inverse-operational-space-ine.md) | Medium   | scientific-accuracy | Confirmed-By-Reading | S    | Shared Nomenclature Labels the Inverse Operational-Space Inertia as the Inertia                                    |
| [`AD-C-04`](../issues/AD-C-04-shared-nomenclature-still-defines-zvcf-with-the-legacy-zero.md)  | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Shared Nomenclature Still Defines ZVCF With the Legacy Zero-Velocity Signature                                     |
| [`AD-C-05`](../issues/AD-C-05-chapter-1-exists-as-two-unrelated-texts-and-the-readme-endor.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | M    | Chapter 1 Exists as Two Unrelated Texts, and the README Endorses a Converter That Would Overwrite the Web Chapters |
| [`AD-C-06`](../issues/AD-C-06-print-edition-omits-primary-citations-that-the-web-edition-c.md) | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Print Edition Omits Primary Citations That the Web Edition Carries                                                 |
| [`AD-C-07`](../issues/AD-C-07-bibliography-record-strang2019-describes-no-published-book.md)   | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Bibliography Record `strang2019` Describes No Published Book                                                       |

## Open Questions

1. **Which edition is the book?** `README.md` says LaTeX is authoritative; `AGENTS.md` says author in `.qmd`;
   `check_tree_parity.py` says both are hand-maintained. AD-C-05 needs an owner decision before Chapter 1 can be
   reconciled.
2. **When did UpstreamDrift's gravity default change?** The local history is shallow, so I could not tell
   whether the Chapter 12 note was wrong when written or went stale. The fix is the same either way.
3. **Are the pinned UpstreamDrift commits still representative?** The twelve includes pin `27b6eead…` and
   `3dff1dde…`. I compared their claims with local HEAD `06eb3654…` only; eleven match and the twelfth makes no
   checkable code claim beyond file names.
4. **Duplicate operator names in `NOTATION.md`.** The same matrices appear as `W` and `K_c`, as `P_M`, `Π_M` and
   `P_v`, and as `H` and `𝓗_M` (lines 87–91, 556, 746–750). Volume 0 uses the first of each. This is a
   `NOTATION.md` matter outside this slice; AD-C-03 only adds the Volume 0 names to the nomenclature.
5. **Does the shipped `Volume_0/main.pdf` match the current `.tex`?** I did not open the PDF.
6. **Floating-root frame convention.** AD-C-01 assumes the floating root's `a_0` is expressed in the root body
   frame, as `vol0_ch10_articulated_body_algorithm.qmd:80` states for every body. If the author intends
   inertial-frame components for the root alone, the text should say so instead; the fixed-base distal-body case
   in the reproduction is wrong under either reading.

---

`<audit-workdir>` was a temporary directory. Only the scripts and output that an issue cites were kept; they are in [evidence/AD-C](../evidence/AD-C/).
