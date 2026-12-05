# Final Resource-Catalog and Model-Prose Review

Review date: 2026-12-02. This pass closes readable substantive-prose gaps left in the resource catalogs and selected model pages. “Full substantive read” below includes every scientific description, teaching question/answer, displayed equation, warning, and catalog-summary paragraph. Repetitive HTML structure, navigation markup, and history scripts were screened, not audited as executable software. Reading a catalog description does not verify the external work it describes.

## Findings

### CAT-01: The On-Ramp Teaches Readers to Infer Scientific Status From Software Maturity

**Severity: Medium. Confidence: High; direct cross-source contradiction.**

**Locations:** `resources/on-ramp-paths.qmd:143` and 144; `models/programming/programs.qmd:12` through 16; active manifest `data/companion/snapshots/d56e3709e65a01f70dbd1a8db86856a160a8559d-062555ae7fd9cf3e/manifest.json`, each program's `maturity` and `scientific_qualification` fields.

The experimentalist self-check asks which directory column tells whether a program's **output is more than exploratory**. Its answer is the `Maturity` column (`stable` / `beta` / `experimental`). These are software-maturity labels, not evidence tiers for the scientific output. The active provider independently labels every listed program's scientific qualification `unqualified`, with scope “Program listing and launch metadata only” and limitation “Catalog inclusion is not scientific validation or engineering approval.” A stable launcher can run an uncalibrated scientific model; stable software alone does not make its outputs scientifically qualified.

The second half of the answer correctly says the inventory does not establish experimental validation or clinical applicability. That boundary reduces the scope of the overclaim but does not correct the first half: an educational self-check explicitly trains readers to use a software column as an output-evidence classifier. The model/program catalog itself is more conservative.

**Correction:** Ask which column describes software maturity, and answer that it says nothing by itself about scientific qualification. Direct the reader separately to claim-specific evidence tiers, current model assumptions, uncertainty, validation envelope, and the provider's `scientific_qualification` record. Show a stable-but-scientifically-unqualified example. Do not alter the provider's maturity classification to fix a teaching error.

### CAT-02: SwingNet Percentages Omit Their Metric and Evaluation Conditions

**Severity: Medium. Confidence: High for the missing metric/protocol; no allegation that the paper's quoted percentages are fabricated.**

**Location:** `resources/resources-software.qmd:223` says SwingNet detects eight events at an average rate of 76.1%, with six events at 91.8%, and uses that description to motivate mobile field deployment. It does not identify PCE, its temporal tolerance, the excluded-event subset, data/training conditions, or a field-validation envelope.

Checked the canonical author's repository at immutable commit `a63b4ce8c0900d09abbe92519223efe16810f5f4`:

- [README lines 9–13](https://github.com/wmcnally/golfdb/blob/a63b4ce8c0900d09abbe92519223efe16810f5f4/README.md#L9-L13) says the provided implementation/checkpoint was trained on split 1 without augmentation and achieves **71.5% PCE**; the **76.1%** paper result is credited to augmentation, including horizontal flips and affine transforms.
- [util.py lines 22–39](https://github.com/wmcnally/golfdb/blob/a63b4ce8c0900d09abbe92519223efe16810f5f4/util.py#L22-L39) defines an event as correct when its predicted frame is within `tol = int(max(round((impact_frame-address_frame)/30), 1))` frames of the labeled event.
- [eval.py](https://github.com/wmcnally/golfdb/blob/a63b4ce8c0900d09abbe92519223efe16810f5f4/eval.py) aggregates this indicator into PCE. It is not exact-frame accuracy, arbitrary-video detection probability, pose accuracy, or a demonstration of field reliability.

The threshold is consequential. With address-to-impact span 300 frames, the default tolerance is 10 frames, so an event 5 frames from its label is counted correct. With a 30-frame span, tolerance is one frame and the same error is incorrect. A percentage without its correctness criterion does not specify the reported technical performance. Also, a reader running the author's downloadable checkpoint should expect the documented 71.5% benchmark, not silently inherit the augmented model's 76.1%.

**Correction:** Name “percentage of correct events (PCE),” state the tolerance rule and benchmark/model/training conditions, identify which six-event subset yields the second statistic from the paper, and separate the paper result from the distributed checkpoint. Describe mobile deployment as an implementation possibility unless a device/runtime and field evaluation is cited. Preserve the useful resource link; do not replace the benchmark with an invented general accuracy number. This review independently verified the canonical README/evaluation code, not the paper's full experiment or the 91.8% subset calculation.

## Additional Loci of Existing Findings

These are not new independent findings:

- `resources/on-ramp-paths.qmd:315` says Part 4's test suite independently integrates energy and verifies power balance. TH-01/02 show why the shared Jacobian error and unbalanced executable bias invalidate an unqualified assurance that this verification succeeds. Update the teaching pointer when those model/check corrections are made; the pedagogical value of genuinely independent checks remains sound.
- `resources/educator-resources.qmd:537` calls a three-coordinate drift-acceleration sample a sample of `f(x)`. It is the acceleration block of the full state field, the same notation issue as TH-06. The numerical acceleration itself matches the implementation.
- The on-ramp learner explanation of ZVCF at line 56 compresses the operational definition into a velocity-reset state. Reconcile it with the canonical definition and TH-03/04 corrections; a generic velocity reset with retained elastic/static bias is not automatically the pure input operand.

## Resource Files Read and Interpretation Checks

All fifteen files below received a full substantive-prose read in this pass (4,518 source lines total). The four long learning-path pages and four detailed research-review stubs were already covered by `supplemental-resources.md`; this pass does not count their previous work again.

| File Under `resources/` | Lines | What Was Challenged |
|---|---:|---|
| `articles.qmd` | 213 | Editorial-status boundaries, textbook/monograph distinctions, summaries of tangent methods, energy transfer, measurement and mechanics articles; catalog descriptions are not independent evidence for linked arguments. |
| `bibliography.qmd` | 95 | The visible page is a loading/search/detail shell, not a literature synthesis; no claim that bibliography existence proves entailment. Dynamic bibliography execution not tested here. |
| `educator-resources.qmd` | 551 | All four modules, objectives, exercises and worked solutions; rotation conventions, universal-joint reaction direction, constrained reaction dependence, Cardan ratios, inertia, energy, torque-error propagation, affine superposition, reachable intervals and pointwise versus forward counterfactuals. |
| `learning-paths.qmd` | 162 | Persona include, module design, sequencing, durations and progression; durations are estimates, not tested learning outcomes. |
| `on-ramp-paths.qmd` | 325 | Every persona/time path and self-check; CAT-01 plus additional loci above. The program/data comparison explicitly denies compatible pendulum trajectories in the listed golf datasets. |
| `research-reviews.qmd` | 50 | Explicit planned/scaffold state, lack of paper-by-paper synthesis, expected completion date; an incomplete planned review is not silently treated as completed evidence. |
| `resources-books.qmd` | 889 | Every named book/paper recommendation, its topic description and interpretation; evaluative adjectives are recommendations, not objective benchmarks. The Lohmiller/Slotine item is expressly called a journal article despite being in the book resource page. |
| `resources-datasets.qmd` | 291 | Every third-party dataset description, modality, sample size, license/access statement and local-artifact description; local fixture authority is carefully synthetic. Dataset counts/licenses were read, not independently authenticated against every original data deposit. |
| `resources-notebooklm.qmd` | 195 | All eight notebook descriptions and machine-generated-source warning. The page explicitly says summaries can be wrong and source publications remain authoritative. Private notebook content was not inspected. |
| `resources-papers.qmd` | 189 | All six research-pointer groups; Putnam cross-sport transfer and induced-acceleration attribution are expressly qualified. Search links are not paper-level validation. |
| `resources-researchers.qmd` | 321 | All ten profiles and claims about research relevance; most transfer claims are appropriately qualified. Biographies/current appointments and the Sonic Golf benefit claim need independent primary-source checking before certification. |
| `resources-software.qmd` | 275 | All engine/software and machine-learning descriptions; CAT-02. GolfPose official README independently corroborates detector, 2D/3D, HRNet/ViTPose/DEKR and golfer/club model-family descriptions. |
| `resources-videos.qmd` | 454 | All course/video descriptions, intermediate-axis example and dead-fish passive-dynamics analogy. A relevance analogy does not establish a golf intervention effect; video claims are not treated as tests of the site's models. |
| `resources-websites.qmd` | 368 | Every website/lab/course description. The Waterloo paragraph's broad model-validation assertion and 600,000 fps camera specification remain external claims requiring a lab/primary-source check, not a demonstrated falsehood in this review. |
| `resources.qmd` | 140 | All navigation summaries and readable-versus-validated implication; resource availability is not a validation claim. |

HTML tags were removed for readable catalog extraction; scripts were omitted from that extraction. The long catalog batch that returned truncated output was followed by separate reads of the on-ramp, learning-path hub, article-index tail and relevant software entries; truncated output was not counted as completed reading. All external notebooks, videos, books and lab websites behind the links remain separate external surfaces.

## Independent Educator-Module Checks

Performed additional algebra and direct calculations rather than relying only on citation-key scans:

- ZYX lock derivation at pitch 90 degrees depends on yaw minus roll, as stated. The arbitrary-axis preset has trace `1+2*cos(47.3 degrees) = 2.3563193397`, agreeing with the printed matrix/trace rounding. Quaternion and rotation-vector formulas use the declared active/Hamilton conventions.
- For the three-coordinate constrained inertia example, direct Schur-complement calculation gives `d lambda/d(u_x,u_y) = (0.25, 0)`, agreeing with the substitution solution. No inference of freely selectable reactions is made.
- The supported Cardan speed ratio at 30-degree bend/60-degree phase evaluates to `1.0658774200`; its reciprocal and the phase-zero values match the printed answers. The module correctly distinguishes fixed-bearing driveshaft power transmission from a moving wrist.
- Club transverse inertia computes to `0.1778333333 kg m²`; the arbitrary half-value assigned to the other axis is openly described as illustrative, not measured.
- Constant torque-error standard deviations are `0.0015` and `0.05` rad for the two illustrative inertias. These follow from one constant random torque over the window, not temporally white torque noise; the exercise explicitly states the constant assumption.
- Point-tip versus distributed-rod club energies are 8 J and 4 J; the module uses the discrepancy as a warning about inconsistent models. The equal/opposite two-hand forces yield a +y 1 N m pure couple independent of origin.
- The rigid pendulum drift and linearization, constant-drift reachable widths, and fixed-state affine superposition arithmetic agree with their stated assumptions. Width invariance does not establish unchanged reachability of any particular fixed target; the exercise concerns width.
- Executed `GolfModel().drift_acceleration(zeros(3), zeros(3))`: `[-31.40452157, 29.97923538, 1.56914225]`, matching the rounding in Exercise 4.4. The acceleration/full-state notation correction above remains necessary.

These checks do not establish the correctness of every underlying interactive implementation. In particular, they do not negate TH-01/02 or turn a model identity into a participant result.

## Model-Prose Gap Closure

Completed substantive reading of the portions that were previously only sampled in these model pages:

- `models/active-impedance-identification.qmd` (267 lines): all protocol/source-register, perturbation/safety, phase-window, impedance mapping, EMG proxy, rank/conditioning, recovery/confounding, uncertainty and promotion prose. The source distinguishes the normalized envelope-overlap proxy from force/stiffness, flags unknown physiological partitions, and conditions inverse endpoint mapping on rank/geometric terms. No new confirmed defect was established in this full read; primary-paper claims still need full-text entailment verification.
- `models/neural-timing-feedback.qmd` (201 lines), including `_includes/neural-timing-authority-boundary.qmd` and `_includes/neural-timing-human-boundary.qmd`: full modality/sham/frame/timing/source-register, manufactured latencies, serial-versus-parallel mechanism, sensitivity, equivalence and human-boundary discussion. A direct mechanical effect is allowed before EMG and timing alone is not treated as a unique causal source. No new confirmed defect established.
- `models/model-ladder.qmd` (215 lines): completed task-metric, selection, outcome and next-gate sections in addition to the earlier viewer/fixture read. The text discloses that its exact convergence curve is prescribed, runtime unavailable and spatial arm sweep kinematic with assumed axes. No new clean fidelity percentage was inferred from zero projection residual.
- `models/models.qmd` (282 lines): completed reading-map, installed-provider/draft-status, onboarding, readiness and deferred-guide sections in addition to the earlier authority/featured-study read. It directs scientific authority to bounded claims and labels the legacy guides deferred. Its installed-date text says 2026-11-11 while the active acquisition/freshness record says 2026-11-12; this is a localized metadata synchronization issue, not evidence of a wrong scientific model or failed installation.
- `models/research-protocol-readiness.qmd` (178 lines): full readable lifecycle, exact-revision, evidence-origin, private-record, promotion and example prose. The page explicitly denies collection authority and explains manufactured examples. This is a complete prose read, not an adversarial reimplementation of every lifecycle transition.

Other direct model pages, generated maps, companion pages and all repository catalogs were already covered in `evidence-audit.md`, `supplemental-models.md` and `supplemental-integration.md`. This supplement does not duplicate their numerical checks or silently upgrade source correspondence to successful engine execution.

## External Evidence and Remaining Limits

Fetched the canonical GolfDB README/evaluation utility and re-fetched README/util at the exact Git SHA above; byte comparisons matched. Also inspected the official GolfPose README at observed HEAD `0b749c6df4bb7f060ab42fa3dbd71de91bde17c1`, confirming the listed detector and pose model families. No models/checkpoints or datasets were downloaded or executed. Official code/README evidence supports the bounded software statements, not independent replication of benchmark statistics.

No primary-text verification was performed for every named book, paper, biography, video, lab validation claim, course enrollment term, third-party license, or commercial-device benefit. These are explicit external-evidence gaps rather than unreadable local prose left for a later pass. No empirical educational effectiveness, mobile field accuracy, actual participant inference, live browser rendering, or every dynamic catalog behavior is certified here.
