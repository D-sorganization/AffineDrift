# AD-H: Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages

Findings in this domain: 8 (5 Medium, 3 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

The slice is expository mathematics: the seven-part Tangent-Space Series and its long companion
articles, an unrendered contraction workspace, the archival _Control Is Motion_ LaTeX monograph, the
27-chapter _Forward Dynamics Matching_ (FDM) book, a framework-comparison article, the `books/` hub
pages, and the small `src/tangent_models` example library. Its technical health is good. The text is
heavily hedged, worked numbers are reproducible, and every worked example I recomputed (about sixty
across the slice) matched. No Critical or High finding was found.

The one new substantive defect is in the newly added SO(3) section of Part 1 of the series: it states
a body-to-spatial similarity rule for linearised one-step maps that is false whenever the attitude
changes over the step, and it cites a test that checks a different, attitude-independent map. The
other open items are five findings from the 2026-12-02 review that are still present verbatim at the
current checkout (four Medium in the FDM book, one Low in the series). Two further Low items are new:
a trivialisation label on the exponential-map Jacobian, and two published provenance digests in the
FDM `source_manifest.json` that do not verify.

The biggest residual risk is not a wrong number but drift between artefacts: the FDM PDF preview
predates several QMD passages, and the FDM pin to an UpstreamDrift commit could only be checked against
vendored snapshots and the current UpstreamDrift head, not against the pinned commit itself.

Counts: Critical 0, High 0, Medium 5 (1 new, 4 carried forward), Low 3 (2 new, 1 carried forward).

## Coverage Ledger

- Read in full:
  - `articles/tangent-hyperplanes-series/part-1-geometry.qmd` … `part-7-residual-aware.qmd` (1,003 lines).
  - `articles/motion-control/Control_Is_Motion_Complete.tex` (3,727 lines). The eleven `chapterN.tex`
    files were confirmed to be exact substrings of it by script, so they were not read separately.
  - `articles/calculation-framework-comparison/multibody-drift-control-v3.qmd` (616 lines).
  - `articles/tangent-hyperplane-contraction/` — `manuscript/tangent-hyperplane-contraction.tex` (582),
    `textbook-main.qmd` (223), `chapters/01`–`08` (320), `index.qmd`, README.
  - `books/*.qmd` (six pages, 853 lines).
  - `src/tangent_models/examples.py` (431), `src/affine_control/residuals.py` (373),
    `src/tools/so3_tangent_transform.py`, `src/tools/fdm_worked_examples.py`.
  - FDM chapters 05, 06, 07, 10, 12, 14, 18, 22, 27 in full; the worked-example and exercise sections
    of 04, 08, 09, 11, 13, 15, 16, 17, 20, 21; `index.qmd`; `source_manifest.json`; `link_validation.json`.
  - Tests: `tests/test_lie_group_tangent_transform.py`, `tests/test_forward_dynamics_matching_claims.py`,
    `tests/test_fdm_content_guards_5608.py`, the manifest test in
    `tests/test_forward_dynamics_matching_book.py`, `tests/test_issue_5612_tangent_corpus.py` (part).
  - Prior review: `docs/development/adversarial-review/2026-12-02/` — `supplemental-tangent-series.md`,
    `supplemental-advanced-theory.md`, `supplemental-forward-matching.md`,
    `supplemental-forward-completion.md`, `supplemental-forward-late-completion.md`, `biomechanics.md`,
    `findings-index.csv`. Also `CLAUDE.md`, `AGENTS.md`, and the relevant parts of `NOTATION.md`.
- Swept (search or structural read):
  - `articles/tangent-hyperplane-articles/Tangent_Hyperplanes_Unified_Thesis.qmd` (2,065 lines): outline,
    rate-set definition, coordinate-change rule, Part III worked examples and all three case studies
    read and recomputed; the remainder relied on the prior review's full read.
  - `Advanced/*.qmd` (prior review read them in full): the four static Python blocks were executed;
    the double-integrator certificate and the saltation passage were re-derived.
  - `Advanced/Contraction_Tangent_Unification.tex` (1,008 lines): compared sentence-by-sentence and
    number-by-number with its `.qmd` by script.
  - FDM chapters 01, 02, 03, 19, 23, 24, 25, 26: display equations extracted and checked; quoted
    upstream numbers in 02 and 03 checked against `upstream_snapshot/`.
  - `PHILOSOPHICAL_MANIFESTO.md`, `TECHNICAL_ASSESSMENT.md`, `PUBLISHING_NOTES.md`, `CRITICS_CORNER.qmd`,
    `Drafts_Original_Articles/**` (16 files, 700 lines): sampled; see Open Questions.
- Not examined:
  - `Advanced/*_CRITIC.qmd` and `*_LAYMAN.qmd` beyond their one executable block (render-excluded
    critiques and lay summaries; no equations of their own were found by search).
  - The four PDFs under `articles/tangent-hyperplane-articles/pdf/` (not linked from any page; the
    directory README says the Part 1 PDF is stale).
  - The pinned UpstreamDrift commit `d7c7d07a…` itself: it is not present in the local shallow clone.
  - `articles/The_Geometry_of_Motion/**` (other slices), except the one mirrored sentence in AD-H-07.
  - Git history before 2026-12-18: the clone is shallow, so I could not see what changed after the
    2026-12-02 review. Prior-finding status was judged from the current text only.
- Executed checks (all scripts are in `<audit-workdir>/AD-H/`):
  - `so3_adjoint_claim.py` — body/spatial one-step Jacobians on SO(3) (AD-H-01).
  - `so3_chart_step.py` — quaternion-to-Euler chart change for step Jacobians (AD-H-01).
  - `prior_recheck.py` — counterexamples for BIO-01, BIO-02, BIO-05, FDM-01 at the current checkout.
  - `motion_control_checks.py` — controllability determinants, exponential-map Jacobian trivialisation,
    Riccati closed form, minimum-jerk and cubic costs.
  - `cfc_verify.py` — framework-comparison article: embedded NumPy block, symbolic Lagrangian, screws,
    constrained projector.
  - `thesis_cases.py` — Unified Thesis spacecraft, arm and quadrotor case studies.
  - `tangent_models_check.py` — `src/tangent_models` linearisations and dynamics.
  - `run_qmd_blocks.py` — the four static Python blocks in `Advanced/*.qmd`.
  - `fdm_manifest_check2.py`, `fdm_ch03_numbers.py`, `fdm_ch03_numbers2.py`, `fdm_pdf_sync.py` — FDM
    provenance, quoted numbers and PDF parity.
  - `tex_qmd_sync.py`, `cim_sync.py` — LaTeX/QMD and LaTeX/PDF parity.
  - `scripts/reproduce_fdm_worked_examples.py --check` — exit 0.
  - `pytest` (targeted, from the work directory): `tests/test_multibody_v3_rigor.py` 16 passed;
    `tests/test_forward_dynamics_matching_claims.py`, `tests/test_forward_dynamics_matching_book.py`
    and `tests/test_lie_group_tangent_transform.py` together 59 passed.
  - The shared venv has no `pydantic`, which `src/tools/__init__.py` imports. Runs that needed
    `src.tools.*` used an import-only stand-in at `work/AD-H/stubs/pydantic/`; no repository code that
    was under test uses pydantic.

## Verified Correct

- **Tangent-Space Series, Parts 2–7.** Re-derived: the Part 3 one-step feedforward example
  (`Q_u=-1`, `Q_uu=2`, `k=1/2`, cost 1/2 → 1/4); the Part 4 Gronwall tube bound, the residual bound
  `½ κ_Φ H C_0² (e^{LT}−1)/L ε²` and the `ẋ=x²` example (`r=ε²t/(1−εt)`, ratio `4(1−εt)/(1−2εt)`);
  the Part 5 Riccati identity and the `ẋ=x+u`, `Q=0` counterexample; the Part 6 saltation matrix and
  the bouncing-ball result `[[−e,0],[−(1+e)g₀/v⁻,−e]]`.
- **Unified Thesis case studies** (`thesis_cases.py`). Spacecraft: terminal position
  `(1.66617e-6, 3.04859e-7, 1.48660e-7)` m, velocity `(−0.0507127, 0.0117398, −0.00839610)` m/s, cost
  `1.22796775`, peak force `0.09360394` N, accumulated `39.39750874` N·s, propellant `0.00421483` kg —
  all match the text to every printed digit. Arm: the symbolic Euler–Lagrange residual against the
  printed `M`, `C`, `g` is identically zero; inverse-kinematics angles match to 8 decimals. Quadrotor:
  input rank 4, controllability rank 12. Part III: minimum-time `T=2` with `H≡0` on both arcs, the
  box-constraint optimum `(1, 1/2)` with multiplier `3/2`, and the rest-to-rest cost `6D²/T³ = 6.75`.
- **Advanced articles.** All four static Python blocks run. The double-integrator certificate gives
  gain `[4, 3]` and metric rate `1.276393 s⁻¹`, as printed.
- **Motion-control monograph.** `det[g,Ag,A²g,A³g] = −1` and `det[Ax,…,A⁴x] = −1`;
  `det J = (2 sin(α/2)/α)²` (`4/π²` at a half-turn); the Riccati `tanh` closed form has zero residual;
  minimum-jerk cost `720D²/T⁵`; cubic cost `6D²/T³`. By reading: ZYX rate matrix `det = cos θ`, the
  saltation and transverse-dynamics examples, Hermite–Simpson cubic exactness, Euler–Maruyama and
  iterative-learning recursions. The compiled PDF is in sync with the LaTeX (13 of 919 plain sentences
  unmatched, all extraction artefacts).
- **Framework comparison** (`cfc_verify.py`). The embedded NumPy block reproduces acceleration
  `[−5.50283449, 22.01026874]` and drift `[−8.0358084, 28.79300972]`; the symbolic Lagrangian
  reproduces `M`, the bias vector and `det M = m₂l₁²l₂²(m₁+m₂ sin²θ₂)`; `P²=P`, `PᵀM=MP`, `J_cP=0`;
  constrained-particle reactions `(−9,0)` and `(−13,0)`. The article's claimed regression checks exist
  and pass (16 tests).
- **Contraction workspace.** All scalar Riccati and LMI examples re-derived by hand, including the
  two-step example `S=(1.6,1.5,1)`, `K=(0.6,0.5)`, `ρ=0.21875`.
- **`src/tangent_models`** (`tangent_models_check.py`). Analytic `linearize()` agrees with central
  differences to `5e-10` (pendulum), `1.2e-9` (quadrotor) and `1.1e-13` (rendezvous). The rendezvous
  model has the Clohessy–Wiltshire limit (`3n²`, `−n²`, `±2n`). `RobotArm.dynamics` satisfies the
  symbolic Euler–Lagrange equations to `6e-15`.
- **FDM book.** Hand-checked: second-difference noise `6σ²/Δt⁴`; the scalar shooting gradient
  `(−1.61, −1.725)`; the Kalman update `K=0.2`, `x⁺=0.6`, `P⁺=0.8`; trapezoid quarter-period value
  `π/(2ω)`; the impact energy example; the ILC condition `‖I−GL‖<1`; the KKT system in chapter 1.
  Every number chapters 02 and 03 quote from UpstreamDrift appears in the vendored snapshots (four are
  rounded: 20.041→20.0 mm, 14.818→14.8 mm, 5.582→5.6°, 4.408→4.4°). All 27 chapter body digests in
  `source_manifest.json` verify. The chapter 27 gate thresholds and the chapter 18 statement that the
  shared segment scaler keeps mass and scales inertia by `s²` match the current UpstreamDrift head.
- **Books pages.** Chapter counts match the canonical `main.tex` input lists (Volume 0: 12; Volume I:
  10). The 250–350 ms downswing figure is consistent with the cited source's `0.307 ± 0.04 s`.
- `Contraction_Tangent_Unification.tex` carries no number or sentence that differs from its `.qmd`.

## Prior-Review Status

| Prior ID | Title                                                           | Status now                                                         | Evidence                                                                                                                                             |
| -------- | --------------------------------------------------------------- | ------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------- |
| TS-01    | State Which Dimension Appears in the Hyperplane Criterion       | Still present; also at two locations the prior review did not list | `articles/tangent-hyperplanes-series/part-1-geometry.qmd:51`; `NOTATION.md:603`; `articles/tangent-hyperplane-articles/LAYMANS_TERMS_SUMMARY.qmd:36` |
| BIO-01   | Whole-Period Hermite–Simpson Also Misses the Excursion          | Still present; the requested reproducer case was not added         | `articles/forward_dynamics_matching/07_collocation.qmd:81`; `src/tools/fdm_worked_examples.py` (no Hermite–Simpson function)                         |
| BIO-02   | Posterior Information Needs Explicit Nuisance-Prior Assumptions | Still present                                                      | `articles/forward_dynamics_matching/18_adaptive_design.qmd:115-119`                                                                                  |
| BIO-05   | An Unobserved Correlated Parameter Can Learn Marginally         | Still present                                                      | `articles/forward_dynamics_matching/14_bayesian.qmd:83`                                                                                              |
| FDM-01   | A General Feedback Gain Is Not Positive Semidefinite            | Still present                                                      | `articles/forward_dynamics_matching/22_learning_tracking.qmd:17`                                                                                     |

The other 2026-12-02 findings in the files I was pointed to (BIO-03, BIO-04, BIO-06 and later) concern
paths outside this slice. `supplemental-advanced-theory.md`, `supplemental-forward-completion.md` and
`supplemental-forward-late-completion.md` record no finding for this slice.

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                               |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | ----------------------------------------------------------------------------------- |
| [`AD-H-01`](../issues/AD-H-01-correct-the-body-to-spatial-rule-for-one-step-jacobians-on-s.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Correct the Body-to-Spatial Rule for One-Step Jacobians on SO(3)                    |
| [`AD-H-02`](../issues/AD-H-02-replace-the-additive-posterior-information-formula-with-the.md)  | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Replace the Additive Posterior-Information Formula With the Schur Complement        |
| [`AD-H-03`](../issues/AD-H-03-separate-conditional-from-marginal-learning-in-the-two-dampi.md) | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Separate Conditional From Marginal Learning in the Two-Damping Example              |
| [`AD-H-04`](../issues/AD-H-04-state-which-hermite-simpson-layout-resolves-the-sine-excursi.md) | Medium   | numerical-method    | Confirmed-Reproduced | S    | State Which Hermite–Simpson Layout Resolves the Sine Excursion                      |
| [`AD-H-05`](../issues/AD-H-05-replace-the-positive-semidefinite-condition-on-the-feedback.md)  | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Replace the Positive-Semidefinite Condition on the Feedback Gain                    |
| [`AD-H-06`](../issues/AD-H-06-write-the-hyperplane-criterion-with-the-tangent-space-dimens.md) | Low      | scientific-accuracy | Confirmed-By-Reading | S    | Write the Hyperplane Criterion With the Tangent-Space Dimension                     |
| [`AD-H-07`](../issues/AD-H-07-name-the-trivialisation-of-the-exponential-map-jacobian-by-i.md) | Low      | scientific-accuracy | Confirmed-Reproduced | S    | Name the Trivialisation of the Exponential-Map Jacobian by Its Multiplication Order |
| [`AD-H-08`](../issues/AD-H-08-make-every-digest-in-the-fdm-source-manifest-verifiable.md)      | Low      | validation-gap      | Confirmed-Reproduced | S    | Make Every Digest in the FDM Source Manifest Verifiable                             |

## Open Questions

- **Pinned UpstreamDrift commit.** The FDM book pins `d7c7d07add0d7407a5a3376d5fe4a97aee9112a0`. That
  commit is not in the local shallow clone (head `06eb3654…`). I checked chapter 27's gate thresholds,
  the contact-law formulas and the chapter 18 scaling-law statement against the current head, and the
  chapter 02/03 numbers against the vendored snapshots. Sixteen upstream artefacts are `digest_only`
  and could not be re-verified. A fetch of the pinned commit would settle this.
- **FDM PDF preview is older than the QMD.** `matching-forward-dynamics-draft.pdf` (135 pages,
  2026-10-05) lacks chapter 27 and has earlier wording in places: in chapter 22 it prints
  `u_t = ū_t + K_t(x_t − x̄_t)` with no gain condition. `index.qmd:14` labels it a "local PDF preview
  … review artifact", so I did not raise a finding. Whoever fixes AD-H-02 to AD-H-05 should decide
  whether to rebuild it or strengthen the label.
- **"TS-01" naming collision.** `src/affine_control/ts_ev_repro_gate.py` (issue #5565) implements a
  "TS-01" discrete contraction-metric gate. It is unrelated to the 2026-12-02 finding TS-01 (hyperplane
  criterion), which is still open. If that gate was meant as TS-01 remediation, it does not address it.
  The module is outside this slice; I did not review it.
- **Related label outside the slice.** `src/affine_control/se3_contraction_step_jacobian_5186.py:241`
  describes right-perturbation Jacobians as "right-trivialized", the same convention clash as AD-H-07.
  The code itself agrees with my derivation. The owning slice should decide whether to align the wording.
- **Unrendered legacy documents.** `PHILOSOPHICAL_MANIFESTO.md` asserts that "Residual = geometric
  feature (second fundamental form)" and "No asterisks. No 'up to O(ε²).' Exact.", which the rendered
  series explicitly retracts (Part 4, "Curvature Is a Geometric Interpretation"). `TECHNICAL_ASSESSMENT.md`
  grades the series "B+ / 8.5" under a model's name. Neither file is rendered, linked from a page, or
  marked superseded; the `Drafts_Original_Articles/` files do carry deprecation banners. I did not
  raise a finding because nothing presents them as current. Adding the same banner would remove the
  ambiguity.
- **Motion-control monograph scope.** The domain brief asked about PID, impedance control, optimal
  feedback control, equilibrium-point and uncontrolled-manifold concepts and neurophysiological timing.
  `Control_Is_Motion_Complete.tex` contains none of these; it is a trajectory-geometry text. It is
  archival and unrendered (`BOOK_SUMMARY.md`); `books/control-is-motion.qmd` links to Volume II instead.
  Those topics live in Volume IV, which is another slice.
- **API reference.** `docs/api-reference.md:23` lists `DoublePendulum` as a class of
  `src.tangent_models.examples`; no such class exists there (the module has `SimplePendulum`,
  `SpacecraftRendezvous`, `PlanarQuadrotor`, `RobotArm`). Outside this slice; noted for the docs owner.
- **Two files I could not reconcile.** `articles/motion-control/chapter5.pdf` is missing while the
  other ten chapter PDFs exist. The four PDFs in `articles/tangent-hyperplane-articles/pdf/` are not
  linked from any page and their README says one is stale. Neither affects a published claim.

---

`<audit-workdir>` was a temporary directory. Only the scripts and output that an issue cites were kept; they are in [evidence/AD-H](../evidence/AD-H/).
