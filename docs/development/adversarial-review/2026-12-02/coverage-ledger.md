# Consolidated Technical Coverage Ledger

## How to Read This Ledger

This reconciles the source inventory with the actual review reports on 2 December
2026. It records evidence of work, not a percentage of scientific correctness.
“Full read” means the source text was read; “independent check” means the report
identifies a calculation or execution used to challenge it. Neither certifies every
equation, citation, numerical implementation, historical edition or human inference.
“Screened” means searches or selected passages, and must not be promoted to a full
mathematical review. Work assigned to an active reviewer is explicitly distinguished
from work recorded as completed.

The CSV has **443 QMD candidates**: 358 match a root inclusion pattern, 61 match an
explicit exclusion, and 24 lie outside those patterns. These are pattern categories,
not 358 independent published scientific articles. The list includes generated blocks,
underscore-prefixed chapter fragments and shared includes. Inclusion can be indirect:
for example, the directly excluded Geometry-of-Motion `volume2_content.qmd` is included
by `volume2.qmd`. Root patterns alone cannot resolve final publication reachability.

`additional-render-sources.txt` supplies **40 Markdown candidates**: 39 critique files
and `reports/scientific-claim-audit.md`. They are absent from the QMD count. PDFs,
LaTeX sources, JS/Python, bibliography, fixtures, generated HTML and historical pinned
companions add separate surfaces; none should be silently folded into a QMD completion
count. Generated mirrors of one fact are not independent scientific evidence.

## Major Source Families and Evidence of Review

Counts and line totals below come from the inventory. They are corpus sizes,
not claimed completed-review totals. Families do not overlap in this table.

| Source Family | Inventory Size | Recorded Review Depth and Report | Explicit Remaining Work |
| --- | ---: | --- | --- |
| Root `index.qmd`, `404.qmd` | 2 / 235 lines | Navigation/public scope inspection in the primary workflow; no standalone mathematical derivation report. | Live route/content parity and complete landing-page assertion audit. A 404 shell is not a technical monograph. |
| Top-level `articles/*.qmd` | 59 / 24,740 lines; one explicit exclusion | Distributed among `theory.md`, `technical-pages.md`, `biomechanics.md`, `golf-physics.md`, `supplemental-mechanics.md`, `supplemental-resources.md`. Exact subsets below. | Several substantial articles have only partial reads or active supplementary assignments. Do not mark this family complete as a unit. |
| Geometry of Motion | 31 / 17,248 lines, including four shared chapter-note includes | `geometry-books.md`: selected deep derivations, thirteen executable lesson blocks and citation scans. `supplemental-geometry.md`: full 3,466-line Volume II text read and fifteen independent check families. | Most other large chapter derivations received targeted rather than exhaustive proof review. Linked LaTeX Volumes III–V mostly remain beyond sampled chapters; PDF/current-source/historical-source equivalence is incomplete. |
| Physics of Golf | 36 / 18,844 lines | `golf-physics.md`: full or detailed review of named mechanics/impact/flight/putting chapters. `theory.md`: principal mathematics of 05,06,07,09,09b. `biomechanics.md`: selected sections of 16,17,24–27 and search of 18. | List of chapters lacking documented substantive reading appears below; seven sampled muscle/neural chapters are not fully certified. Figures, source/PDF parity and primary biomedical literature remain separate. |
| Compact tangent series | 7 / 975 lines | `supplemental-tangent-series.md`: all seven articles read; numerical/mathematical challenges documented. | Historical/advanced manuscripts are separate surfaces; no experimental validation or all-citation audit. |
| Long tangent-hyperplane family | 28 / 6,316 lines; 19 excluded | `theory.md`: claim screening of thesis, contents, lay summary, selected advanced manuscripts and lay summaries. | Complete equation-by-equation review of the nine pattern-included sources is not recorded; excluded historical/critic sources require reachability analysis before treating them as public claims. |
| Tangent-hyperplane contraction archive | 10 / 594 lines, all excluded | Inventoried; excluded from principal theory review. | Check indirect links/includes if treating archive as publication surface. No deep audit recorded. |
| Forward-dynamics matching | 28 / 3,130 lines | `biomechanics.md`: substantial reads of 07,14,15,18; sections of10,20 and selective screening. Active expansion assigned to biomechanics reviewer. | Until a supplementary report records completion, remaining chapters are partial/unreviewed. Linked manuscript/PDF and all examples are separate. |
| Proximal–distal energy-transfer monograph | 38 / 10,338 lines | `biomechanics.md`: selected two-hand and shoulder-transfer passages. `supplemental-proximal-distal.md`: eight full chapter fragments / 3,220 lines, with independent wrench, power-gate and KKT checks; exact eight-file list provided there. | Thirty remaining fragments/pages are not fully read in this lane; shaft/modal/spatial/model-ladder extensions and numerical archives retain explicit gaps. The eight-file review is about 31% of the monograph inventory. |
| Proximal–distal lay companion | 30 / 10,975 lines, all excluded | Inventoried, not deeply read in recorded reports. | Determine actual indirect publication before claiming either full review or complete irrelevance. Excluded chapter fragments can still be included elsewhere. |
| Same-motion/different-muscles draft | 1 / 200 lines | `biomechanics.md`: substantial read; BIO-03/04. | Preserve draft status in interpreting the findings; linked internal code/literature not comprehensively tested. |
| Multibody calculation comparison | 1 / 616 lines | `supplemental-mechanics.md`: complete text, printed code execution and independent mechanical checks. | External literature and all model variants not verified. |
| `articles/vis-site` draft | 1 / 43 lines | Inventory only at this checkpoint. | Check whether it introduces claims beyond linked ZTCF reference and whether a public route exists. |
| Article generated blocks | 30 / 853 lines | `evidence-audit.md`: trust/claim registry and representative route/evidence checks. | Every block is not separately scientifically adjudicated. Follow the generator/data authority and include graph rather than count duplicate blocks as reviewed articles. |
| Article local includes | 16 / 564 lines | Selected attribution/counterfactual/acoustics/model-boundary text inspected in domain reports; not every fragment read. | Full include graph and source-data equivalence. Impact acoustics fragments were explicitly not independently fully audited in `golf-physics.md`. |
| `books/*.qmd` | 6 / 851 lines | `geometry-books.md`: citation inventory and scientific-status/chapter-route/notebook/convention passages inspected. | Predominantly navigation/summaries, but they link substantial historical manuscripts; checking the summary is not checking the linked book. |
| `models/` direct pages | 20 / 3,631 lines | `evidence-audit.md`: population, neural timing, impedance, ladder, explorer/readiness scope. `supplemental-models.md`: three full protocol pages plus eight model/engine guides and selected upstream support facts. | Remaining model catalogs/maps have active evidence-review expansion; no full installed-engine parity or physical device validation. |
| Generated model maps | 3 / 288 lines | Active expansion assigned to evidence reviewer; initial report has representative authority/convention inspection only. | Require supplement before claiming all model maps checked. |
| Programming companion | 7 / 709 lines | `evidence-audit.md`: authority, provenance and freshness boundaries; active expansion assigned. | Complete command/provider-source correspondence and actual engine/workflow execution not all established. |
| `pages/*.qmd` | 33 / 5,199 lines | `technical-pages.md`: ten named technical pages deeply or substantially reviewed, selected other pages screened. | Full glossary, every source line and all integration examples not completed. Nontechnical privacy/contact/accessibility pages are not mathematical articles; browser behavior remains untested. |
| `repositories/*.qmd` | 7 / 1,341 lines | Initial integration/authority inspection; active evidence-review expansion. | Catalog presence is not scientific qualification or successful runtime demonstration. `repositories/tools.qmd` is substantial (632 lines), not automatically a tiny navigation stub. |
| `resources/*.qmd` | 23 / 6,445 lines | `supplemental-resources.md`: four research-review pages and four full learning paths; `golf-physics.md` independently overlaps two review pages. Dataset/claim authority covered by evidence lane. | Large book/paper/researcher/software/video/website catalogs not all read. These are mainly discovery/metadata but may contain evaluative scientific claims requiring primary-source review. |
| `evidence/claims.qmd` | 1 / 62 lines | `evidence-audit.md`: claim and authority reading. | Does not individually adjudicate every claim elsewhere on the site. |
| `critiques/index.qmd` | 1 / 86 lines | Index/governance context reviewed with registry. | The substantive Markdown critiques are additional sources, not implied reviewed by this index. |
| Global `_includes/` | 21 / 1,305 lines | Attribution-boundary and mechanics algorithm inspected; generated ledgers examined through evidence report. | Distinguish generated metadata and substantive embedded claims; full include graph not audited. |
| Generated critique QMD | 1 / 44 lines | Generated adjudication summary inspected with evidence structure. | Does not establish correctness of all source critiques. |
| Development QMD | 2 / 199 lines, outside root patterns | Inventory only. | Normally authoring/navigation infrastructure; verify any indirect public use before expanding scientific scope. |
| Additional Markdown render candidates | 40 files | Evidence lane inspected public claim-audit structure; full critique expansion assigned to theory reviewer. | Full-source critique review is not completed merely by a route inventory or previous adjudication label; await report recording which files were read. |

## Article Coverage: What the Shorthand Means

The following is an explicit mapping of the main completed article groups. It does
not count screened pages as independently proven mathematics.

- **Core theory:** `theory-part1` through `theory-part5`,
  `zero-torque-counterfactual`, `drift-control-ratio`, `screw-theory-reference`,
  `appendix-applications`, `drift-components-wrench-double-pendulum`, and
  `drift-is-the-past-control-is-the-present`: close source/equation review in
  `theory.md`. `affine-nature-golf-swing` and `drifter-manifesto` contain searched
  and compared modal passages, not a recorded complete independent read.
- **Supplemental mechanics:** `lagrangian-reference`, `sources-of-nonlinearity`,
  `nonlinear-control-insights`, `reference-point-problem` and the multibody-v3
  comparison: complete reads and stated independent checks in
  `supplemental-mechanics.md`.
- **Linear geometry and null-space mathematics:** `degrees-of-freedom-and-dimensionality`,
  `force-mobility-matrices`, `secondary-axis-stability` and portions of
  `null-space-constraint-jacobian` and `after-one-solution-null-space-exploration`:
  actual depths in `technical-pages.md`. The after-one-solution article's first340
  lines were read; later continuation/implementation sections are not implied
  deeply reviewed. TP-03 was independently cross-checked by geometry reviewer.
- **Biomechanics:** `wrist-universal-joint`, `inverse-dynamics`,
  `inverse-dynamics-inference`, `ideomotor-theory-and-predictive-brain`,
  `upstreamdrift-humanoid-balance`, `upstreamdrift-whole-body-control`:
  substantial source reads in `biomechanics.md`. `passive-distributed-control`
  and the large `proximal-distal-energy-transfer` overview are partial.
- **Physics/measurement:** `impact-mechanics-and-ball-flight`,
  `rotation-induced-spin`, `green-simulation`, `putting-roll-models`,
  `shot-pattern-analysis`, `technology-heavy-hit-impact-coupling`,
  `technology-launch-monitors`, `rotation-converter`,
  `rotation-representations-reference`: depths and code/round-trip tests in
  `golf-physics.md`; launch-monitor manuscript review is selected sections,
  not the whole linked TeX manuscript or all vendor evidence.
- **Hypothesis and curriculum pages:** `intentional-constraint-collapse` and
  `slack-management-linked-systems` were fully read in
  `supplemental-resources.md`. `core-theses-registry`, model workbench/atlas and
  generated claim records have governance/evidence inspection rather than full
  mechanical-model reimplementation.

At this checkpoint the parent has assigned supplementary expansion of
`impact-optimality-and-model-limits`, `superposition`, `strokes-gained-limitations`
and impact/acoustics includes to the physics reviewer; technology/mocap/vendor and
remaining UpstreamDrift integration articles to the technical-pages reviewer;
remaining forward-matching chapters to biomechanics; all critique MD to theory;
model maps/programming and repository catalogs to evidence. **Assignment is not
completion**. Any newer supplement documenting actual reading supersedes the
corresponding gap in this ledger.

## Physics of Golf Chapters Requiring Further Depth

No substantive chapter-specific read is recorded in the initial reports for
chapters **01,02,04,12,13,14,15,20,21,22,23,29,30,30b**, or the full 951-line glossary.
Some ideas overlap reviewed articles, but overlap does not prove every chapter's
prose and equations were checked. Chapters 16,17,18,24,25,26,27 have explicitly
bounded samples in `biomechanics.md`; chapter10 and chapter31 have selected detailed
ranges rather than every passage. Chapters05,06,07,09,09b have a separate theory
review of principal mathematics. This taxonomy deliberately avoids calling all36
files reviewed because the book's major equations were sampled.

## Small Additional Article Reads in This Reconciliation

Read `articles/upstreamdrift-educational-integration.qmd` in full (203 lines).
Its DCR versus realized DIR distinction, nonnormal stable-matrix counterexample,
periodic-versus-transient analysis and scientific qualification boundaries are
internally consistent. No new mathematical defect established. The exact provider
snapshot/workflow was not independently run in this check; this is a text/math
review, not an engine installation test. A separate technical-pages expansion may
supply additional pinned-source evidence.

Read the full 121-line `articles/the-seat-and-the-pedals-drift-and-control.qmd`,
which declares `draft: true` and `draft-mode: unlinked`. It repeats the conceptual
locations already identified by TH-04/05: its net-torque analogy calls inverse
outputs a blend of momentum/gravity and current effort, and its ZVCF pedal check
removes velocity/gravity without explicitly removing all retained static passive
loads. These are additional loci of existing findings, not two new independent
failures. The page's explicit model-conditioned/no-neural-inference warning should
be retained. Its draft status must accompany any publication-related conclusion.

The 146-line `upstreamdrift-learning-analytics.qmd` was inventoried and partially
seen during this reconciliation; it was not silently counted as fully read after
truncated output. Its full technical review remains with the assigned integration
lane.

## Residual Limits Across the Whole Review

Even after all active supplements are integrated, the following require separate
explicit evidence before claiming completion:

1. Full primary-paper/patent entailment checks, including manufacturer accuracy
   statements, biomedical cohort generalization and resource-catalog descriptions.
2. All six Geometry-of-Motion manuscript volumes, all Physics-of-Golf chapters,
   historical pinned PDFs/notebooks, and source-to-PDF/source-to-web equivalence.
3. Proximal–distal monograph chapter-level derivation and numerical-receipt review,
   beyond selected prose and overlapping teaching examples.
4. All rendering, browser widgets, accessibility behavior, deployed revision parity,
   and routes/includes that differ from simple root glob classification.
5. Independent regeneration of the entire shot-pattern study, all trust receipts,
   all external model engines and any human/device/clinical validation.

These are scientific and coverage limits, not allegations that unreviewed work is
incorrect. The deliverable is a reproducible adversarial review package with explicit
counterexamples, positive checks and remaining work; neither a clean scan nor a
passing repository test suite is an exhaustive scientific certificate.
