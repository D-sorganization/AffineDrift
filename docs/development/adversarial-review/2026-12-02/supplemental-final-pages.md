# Final Standalone Article and Page Expansion

## Scope and Checkpoint

This report closes specific partial-reading gaps identified by `coverage-ledger.md`. Source review on 2026-12-02 is recorded separately from primary-literature validation, runtime execution and live publication checks. Earlier findings remain in their domain reports; repeated occurrences are not counted as new independent scientific errors.

## FP-01 — Axial-Couple Bounds Alone Cannot Move the Stated Force-Square Optimum

**Severity:** P2. **Confidence:** high. **Location:** `articles/affine-nature-golf-swing.qmd:783–816`, particularly line 814.

The page derives the fixed-couple force family and correctly gives

```text
||f_L||² + ||f_R||² = ||F||²/2 + 2||(u cross m')/d||² + 2 alpha².
```

It then restricts each hand couple to the axial direction `u`, and says its bounded variant keeps those axial components within a bound. The next sentence claims that an active bound can make the squared-force minimizer occur away from `alpha=0`.

Under the specified model, that conclusion does not follow. Axial forces `±alpha u` contribute no net moment, because their lines of action are along the hand-separation vector. Changing axial couples changes only the axial residual moment, not `u cross m'`. Couple-only bounds therefore do not constrain alpha or change its isolated `2 alpha²` objective term. If the axial moment can be supplied, alpha=0 remains optimal. If the couple bounds cannot supply it, the declared force family cannot supply the missing axial moment at any alpha: the problem is infeasible, not shifted to a nonzero-alpha optimum.

**Concrete example:** Choose `u=e_z`, `d=1 m`, any fixed resultant F, and a net axial moment of 1 N m. With each axial couple bounded by 0.5 N m, both couples must sit at the active upper bound. Their sum supplies the moment; `m'=0`, and the force objective remains `||F||²/2+2alpha²`, minimized at zero. Tighten both bounds below 0.5 N m and no choice of alpha repairs the axial moment deficit. This argument holds generally because the axial forces have zero moment.

**Correction:** Retain the infeasibility warning for axial-couple bounds. Say that nonzero-alpha optima require additional constraints involving hand forces, such as friction, unilateral loading, constitutive coupling or combined force/couple limits. State those constraints before discussing a shifted optimum. A generic statement that constraints can alter an optimum is true, but is not the couple-only model written here.

## FP-02 — The Planned Book-Review List Misclassifies Penner's Journal Review

**Severity:** P3. **Confidence:** high. **Locations:** `pages/book-reviews.qmd:28–36`; `references/affine-drift.bib:82–89`.

The page lists “The Physics of Golf (A. Raymond Penner, 2003)” among books proposed for review. The repository's own bibliography identifies that item as an `@article` in *Reports on Progress in Physics*, DOI `10.1088/0034-4885/66/2/202`. The nearby Jorgensen title is a separate book. This is bibliographic taxonomy, not a finding against Penner's physics.

**Correction:** Call the planned section “Books and Review Articles” or move Penner into a clearly labeled review-article list. Keep author/year and publication identity distinct from the Jorgensen book.

## FP-03 — The Offline Policy Omits Automatic App-Shell Prefetching

**Severity:** P3. **Confidence:** high for source behavior. **Locations:** `pages/privacy-policy.qmd:42–45`; `service-worker.js:44–56,68–83`.

The policy says the service worker “only fetches and stores public site content that your browser already requested.” The worker's install handler instead loops over a fixed `PRECACHE_ASSETS` list and calls `cache.add(asset)`. That list includes `/`, `/index.html`, `/offline.html` and app-shell assets; the install handler does not check that a navigation or asset request for each one occurred previously. `cache.add` itself fetches the resource, so a first visit can trigger fetches for pages the person did not previously request.

**Correction:** Describe two behaviors separately: automatic prefetching/caching of named public app-shell assets on installation, and caching of subsequent supported requests. This finding does not establish analytics transmission, personal-data collection or a privacy breach; it corrects the technical description of automatic network activity. No live network capture was performed.

## Newly Completed Reading

| File | Depth and Result |
|---|---|
| `articles/affine-nature-golf-swing.qmd` (1,335 lines) | Complete text read in four bounded chunks; flexible assembly, Schur complement, state ordering, counterfactuals, event bounds, two-hand allocation, beam appendices and spatial mechanics examined. FP-01 found. Existing modal foreshortening and ZVCF findings remain in theory reports. |
| `articles/drifter-manifesto.qmd` (1,263) | Complete content review through exact line comparison against the fully read consolidated article, plus reading every inserted/replaced passage. Used `difflib.SequenceMatcher(...,autojunk=False)`; equal passages reuse the prior reading, rather than pretending the copies are independent evidence. Metadata and explicit noncanonical/opinion status retained. |
| `articles/passive-distributed-control.qmd` (442) | Complete text read, including series-spring topology, massless-junction equation, passivity, force changes, orbital example and evidence boundaries. Independent runtime/energy checks below passed. |
| `articles/null-space-constraint-jacobian.qmd` (527) | Completed previously unread first 300 lines, including reduced-speed versus chart distinction, full curvature/DAE formulation, force/velocity projectors, rank and Gramian example. Later sections were already read in technical-pages lane. |
| `articles/after-one-solution-null-space-exploration.qmd` (391) | Completed final 51 lines on feasible hulls, level subfibres, ensembles and upstream API map; prior first 340 lines and TP-03 remain in technical-pages report. |
| `articles/null-space-constraint-jacobian-bibliography.qmd` (84) | Complete reading of annotated evidence map and explicit reading boundaries. No fresh external source retrieval; no new finding. |
| `articles/proximal-distal-a-journey-through-the-swing.qmd` (222) | Complete wrapper, glossary and evidence-pin reading. Its 30 chapter include directives make the individually excluded lay-companion fragments an indirect publication surface. The included chapters require their own coverage entries; the 222-line wrapper is not the complete book. |
| `articles/slack-takeup-identifiability.qmd` (262) | Substantial/full narrative and equation reading, including solved-start counterexample and rank5 rotational sensing result. Some long combined tool output was truncated; no complete independent regeneration of synthetic classification rates claimed. It is explicitly a draft and excluded from root render patterns. |
| `articles/vis-site/ztcf-explainer-draft.qmd` (43) | Complete source read. Synthetic video, missing traced export and unpublished/draft status are explicit. Media/render execution not performed. |
| `articles/proximal-distal-energy-transfer.qmd` (1,445) | Complete source read in four bounded chunks: model assumptions, transfer definitions, rod example, GRF decomposition, synthetic studies, optimized programs, evidence limitations and appendices. No additional confirmed mathematical finding; the overview explicitly limits causal/experimental interpretation. Local evidence-pin check passed as described below. |
| `pages/glossary.qmd` (1,447) | All technical-definition blocks, including multiline equations, and all plain-language definitions now read without truncation. HTML navigation and individual context-link operation remain separate. Motion-matching gate constants not all independently verified against upstream source. |
| `pages/about.qmd`, `pages/accessibility.qmd`, `pages/book-reviews.qmd`, `pages/collaborate.qmd`, `pages/contact.qmd`, `pages/contributor-guide.qmd` | Complete visible-text reading via HTML-tag removal; accessibility source/behavior claims screened rather than running assistive technology or all axe routes. FP-02 found. |
| `pages/daydreams-doodles.qmd`, `pages/development-roadmap.qmd`, `pages/drifter-manifesto.qmd`, `pages/how-to-read.qmd`, `pages/privacy-policy.qmd`, `pages/start-here.qmd` | Expanded visible-text reading of technical/status/measurement claims. Combined output truncated some how-to-read/manifesto navigation passages; all central evidence-ladder and privacy paragraphs seen. FP-03 independently checked against worker source. |

`pages/content-inventory.qmd` remains a generated catalog screened for scope and metadata; its individual entries are not 299 new lines of mathematical derivation. All other technical pages have their explicit depths in technical-pages and supplemental-technology reports.

## New Independent Checks

**Passive series-spring program:** Ran the published `simulate_series_elastic` with its default parameters and exact three-stage 100 N/80 N/0 N schedule. The trace has 301 samples. Directly calculated total kinetic and both spring-storage energies, then compared `E-E0-W+D`; maximum absolute residual was `7.411493641029665e-11` J.

An independent exact affine matrix-exponential evolution was applied separately across the three force intervals, using mass 0.45 kg, damping 50 N s/m and equivalent stiffness `1000*5000/(1000+5000)` N/m. Its terminal `(x,v)=(0.00081470,-0.01663552)` agreed with the published solver to `atol=1e-10`. These verify the manufactured model, not measured tendon mechanics or a golf release strategy.

**Null-space controllability example:** Reconstructed the four-state matrix using two unit masses and `K=[[2,-1],[-1,2]]`. Independent `scipy.linalg.expm` and `scipy.integrate.quad_vec` integration of the controllability Gramian at T=2 gives minimum squared force `59.63940852941044` N²s for the stated target, matching the reported 59.6394. Its comparison with the maximum50 N²s allowed by a 5 N force cap is valid.

An initial scratch invocation used a nonexistent `total_energy` attribute; it was corrected to the actual documented trace energies before calculating and reporting the checks. No repository implementation was changed.

**Proximal evidence consistency:** `python3 scripts/check_proximal_distal_evidence.py --require-pinned` exited 0 with “proximal-distal evidence is pinned and publishable.” This validates the local evidence manifest and required pins, not independent replication of every referenced optimization program.

## Remaining Scope

The full 1,445-line proximal overview reading is now complete. The linked monograph and lay-companion included chapters are distinct larger surfaces assigned elsewhere. No full external literature, historical-source/PDF equivalence, live route parity, browser interaction or deployed privacy/security claim is certified by these source reads.
