# AD-E: "The Physics of Golf", Chapters 1–18

Findings in this domain: 4 (4 Medium).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

The nineteen chapter sources in this slice (ch01–ch18 plus ch09b), their LaTeX twins, the glossary, the nomenclature and the book front matter were read and every worked number, closed-form result and operator identity was recomputed independently (sympy/numpy scripts in the work directory). **No arithmetic, algebraic, dimensional or unit error was found in any worked example or derived equation in the current `.qmd` or `.tex` sources**; the empirical claims are consistently hedged and the citation keys are identical across the twins and all resolve. The defects that remain are consistency defects, not calculation defects: (1) the committed, hash-pinned "canonical deliverable" `main.pdf` was built on 2026-10-05 and still ships the pre-correction text for two prior-review findings (GP02, PBC-01) and the retired ZVCF definition, and the only gate on it can detect a changed file but not a stale one; (2) the PDF twin of Chapter 5 defines the Drift-Control Ratio as a different object from the site definition (state-space `f`, `G`, allowed to mix velocity and acceleration components), and Chapter 14 uses a third convention; (3) Chapter 6 gives the symbol `H` two incompatible definitions, so its canonical ZVCF formula `H B τ` is only correct under one of them, and the glossary/nomenclature/Chapter 15 quote the `B = I`, unconstrained special case as if it were the definition; (4) a hard-coded "Chapter 24" in the PDF twin of Chapter 4 points to the spine chapter, and the hand-written web table of contents carries stale chapter titles and a part structure that no longer matches the book. One prior finding (POG-P01) is still present in both twins. The slice is otherwise in good scientific condition; the finding count is low because the content is clean, not because coverage was thin.

## Coverage Ledger

**Read in full**

- `<checkouts>/AffineDrift/articles/The_Physics_of_Golf/quarto/ch01_why_physics.qmd` … `ch18_inverse_dynamics_parallel.qmd` (all 19 files, including `ch09b_passive_stabilization.qmd`)
- `<checkouts>/AffineDrift/articles/The_Physics_of_Golf/quarto/index.qmd`, `quarto/glossary.qmd`
- `<checkouts>/AffineDrift/articles/The_Physics_of_Golf/chapters/ch03_double_pendulum.tex`, `<checkouts>/AffineDrift/articles/The_Physics_of_Golf/nomenclature.tex`
- `<checkouts>/AffineDrift/articles/_includes/upstream-implementation/pog-ch{03..11,15..18}.qmd` (13 include boxes)
- `<checkouts>/AffineDrift/tests/test_muscle_torque_rigor.py`, `<checkouts>/AffineDrift/docs/development/technical-review/build_triple_pendulum_figures.py`
- `<checkouts>/AffineDrift/PARAMETERS.md`; `NOTATION.md` (operator, ZTCF/ZVCF and DCR sections)
- Prior reviews: `docs/development/adversarial-review/2026-12-02/golf-physics.md`, `supplemental-pog-physics.md`, `supplemental-pog-theory.md`, `supplemental-pog-coverage.md`, `supplemental-pog-final.md`, `findings-index.csv`; `docs/THE_PHYSICS_OF_GOLF_CITATIONS_AUDIT.md`

**Swept (targeted reads, greps and scripted comparison)**

- All other `.tex` twins `chapters/ch01…ch18*.tex`, `chapters/glossary.tex`: compared to the `.qmd` by script (numeric tokens, normalized display equations, sentences, citation keys) and read at every place the scripts or greps flagged
- `main.tex` (include order and part structure), `quarto/_quarto.yml`, root `_quarto.yml` (render and resources lists)
- `golf_physics.bib`: the 63 entries cited in this slice (author/year/title/journal dumped and reviewed)
- Committed `articles/The_Physics_of_Golf/main.pdf` (text extracted with `pdftotext`, metadata with `pdfinfo`)
- `src/tools/check_publishing_assets.py`, `scripts/check_tree_parity.py` (header and scope), `.github/workflows/compile-textbooks.yml` (header and upload step), `data/trust/generated/claim_audit_report.json` (entries that cite `main.pdf`)
- Chapter rigor test files `tests/test_*_rigor.py` (existence and test counts only, except the one read in full)
- Local UpstreamDrift checkout: the 28 files linked from the include boxes (existence, plus five spot-checks of the quoted behaviour)

**Not examined**

- `supplemental-lay-biomechanics.md` and most of `supplemental-lay-physics.md` / `biomechanics.md` (other slices)
- Figure generators other than the triple-pendulum one; rendered figures were not regenerated
- Chapters 19–32 and their twins (other slices), except where a cross-reference from this slice lands there
- Rendered `_site/` output; no `quarto render` or LaTeX build was run
- Primary literature full texts: `pmc.ncbi.nlm.nih.gov` and `www.ncbi.nlm.nih.gov` are outside this session's network allowlist, so table-level numbers quoted from papers could not be checked (see Open Questions)

**Executed checks** (all scripts and outputs are in `<audit-workdir>/AD-E/`)

- `dp.py`, `ch03_check.py` … `ch08_check.py`, `ch10_check.py`: independent recomputation of every worked number in ch01–ch08 and ch10 (sympy-exact for the double- and triple-pendulum `M`, `c`, `g`); ch09, ch09b, ch11–ch18 recomputed inline
- The ch10 executable code cell was run against the repo module (package `__init__` stubbed, because the shared venv has no `pydantic`); it passed
- `numdiff.py` (numeric-token diff qmd vs tex), `mathdiff.py` (normalized display-equation diff), `prosediff.py` (sentence diff), `cites.py` (citation-key parity and bib resolution), `bibdump.py`
- `pdftotext` / `pdfinfo` / `sha256sum` on `main.pdf` (`full.txt`, `toc.txt`, `toc2.txt`); `pdfstale.py` (share of current tex sentences present in the PDF)
- `trust.py`, `trust2.py`: which trust-ledger findings cite `main.pdf`

## Verified Correct

Recomputed and found correct in both twins unless noted:

- **ch01:** string tension 257.962 N; kinetic energy 160 J; release illustration numbers.
- **ch02:** Jacobian and trajectory examples; rigid-body velocity/acceleration relations.
- **ch03:** double-pendulum `M(q)`, velocity bias and gravity vector (sympy-exact against the Lagrangian); drift acceleration `a_0`; Schur effective inertia 0.113156508; small-oscillation frequencies 3.644 and 7.553 rad/s; endpoint normal acceleration 147.988215 m/s² = 15.085 g₀.
- **ch04:** joint and endpoint powers; hinge force (7.10025523, 90.02356869) N; centripetal/centrifugal bookkeeping; the declared angular-first twist/wrench pairing is self-consistent.
- **ch05:** capacity 651.113 rad/s² and the four capacity ratios 0, 0.04158, 0.02723, 0.07705 (identical in both twins and consistent with the acceleration-block definition).
- **ch06:** `a_0 = (11.699484, −119.253631)` rad/s²; DCR 1.914208 and 10.693292; the identity `M⁻¹ − M⁻¹JᵀW⁺JM⁻¹ = M⁻¹P_c`.
- **ch07:** multiplier 5.35099959; inelastic-capture loss 25.23860043 J; constrained projection formula; `test_complete_dynamics_against_independent_newton_euler` exists as the chapter states.
- **ch08:** triple-pendulum `M`, `c`, `g` (sympy-exact); lock/release saddle system; rollout table; energy conservation of the rollout; the figure generator uses the chapter's parameters.
- **ch09:** Grübler–Kutzbach counts (four-bar 1; UPS N=14, J=18 → 6; SPS N=8, J=12 → 6); two-arm Jacobians; reaction example (λ = −1/3, −4/3); COP example (M_O = (−80, −160, 13), T_z = 5); 405 N; Coriolis 480 N; weight 29.43 N; Gosselin–Angeles singularity classes stated correctly.
- **ch09b:** `C_y = 5/6`; preload-stiffness sign cases (20 N/m, −10 N/m).
- **ch10:** `K = (2/3, 8/3)`; hinge power ±1 W; braking case `(−12/7, 18/7)`, `−8/7` W, `−6/7` W; impact `v_h = 29.8724`, `v_b = 65.8724` m/s, energy-transfer ratio 0.492094, loss 13.6148 J; all exercise answers.
- **ch11:** static tip deflection 16.67 mm; modal mass `33μL/140` (re-derived by integration); tip stiffness `3EI/L³`; 4.00–4.67 Hz; axial load 270 N against the fixed-free Euler scale `π²EI/4L² = 98.7 N`; `NL²/EI = 6.75`.
- **ch12–ch18:** standard-linear-solid relaxation values, Gramian, laminate `Q̄`, collision fractions, COP offset example (M_O = (−38, −76, 8)), `λ = u/2`, muscle-Jacobian example τ = (31, 12) with null vector (13, −8, 12), Hill-curve values, `c = 4/35`, `t50`/`t95`, RNEA examples, noise amplification `6σ²/Δt⁴`, KKT example, and the constrained-operator formulas of ch14 (`A_c`, `D_c`, `a_0`, `B_c`, λ) and ch18.
- **Twin parity:** numeric tokens agree; all 19 chapters have equal display-equation counts and only three normalized equations differ (ch05 DCR definition, ch06 DCR definition, and an equivalent rewriting of the ch09b cost function); citation-key sets are identical per chapter and all 63 keys resolve in `golf_physics.bib`.
- **Glossary:** all formula-bearing entries checked (COR, centripetal/Coriolis, effective mass, elastic energy, generalized momentum, units) are correct except the ZVCF entry (AD-E-03).
- **Include boxes vs. UpstreamDrift:** all 28 linked files exist in the local checkout; spot-checks match (angular-first spatial Jacobian order; activation time-constant law; the analyzer's ratio is a realized DIR with `np.maximum(control_norm, epsilon)`; GRF tolerances 5 % / 10 mm / 10 %; the drift/control split solves `M a = τ`).
- **Chapter claims about verification:** ch16's "nine independent checks" matches the nine numerical tests in `tests/test_muscle_torque_rigor.py`; a rigor test file exists for every chapter in the slice.
- **Literature attributions that could be checked** (search snippets or well-known facts): Nesbit 2005 (85 golfers), Nesbit & Serrano 2005 (four amateurs), Choi & Park 2020 (nine professionals), Murray 1995 (two specimens), Konrad et al. 2017 authorship. No citation was found supporting a claim it does not make.

## Prior-Review Status

| Prior ID                                                        | Title                                                               | Status now                                                                                           | Evidence                                                                                                                                                                                                                                                                                                                                                          |
| --------------------------------------------------------------- | ------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| GP02                                                            | Triple-Pendulum Notation Is Internally Contradictory                | **Partly fixed** — fixed in both sources; the committed PDF still has the old notation (see AD-E-01) | Sources: `articles/The_Physics_of_Golf/quarto/ch08_triple_pendulum.qmd:44,84,115,120`; `chapters/ch08_triple_pendulum.tex:25,51,70,73`. PDF: Definition 8.1 still reads "COM distance c_i from its proximal joint"                                                                                                                                                |
| PBC-01                                                          | The Reaction Reset Zeros Control in Prose but Retains It in Algebra | **Partly fixed** — fixed in both sources; the committed PDF still has the old text (see AD-E-01)     | Sources: `quarto/ch15_ground_reaction_forces.qmd:355–377`; `chapters/ch15_ground_reaction_forces.tex:227–235,318,338`. PDF §12.6.3 still titled "Pointwise Ground-Reaction ZVCF"                                                                                                                                                                                  |
| POG-P01                                                         | The Ordering Warning Names the Same Ordering Twice                  | **Still present** (both twins and PDF)                                                               | `quarto/ch04_forces_and_torques.qmd:437`; `chapters/ch04_forces_and_torques.tex:301`: "Other texts use moment-first ordering; the matching twist must change too." The chapter's own `w_H=(n_H,f)` is already moment-first. Correction: "Other texts use force-first (linear-first) ordering, $w=(f,n)$ with $V=(v,\omega)$; the matching twist must change too." |
| Citations audit (`docs/THE_PHYSICS_OF_GOLF_CITATIONS_AUDIT.md`) | qmd/tex citation-key gaps                                           | **Fixed**                                                                                            | `cites.py`: identical key sets in every chapter pair; all keys resolve in `golf_physics.bib`                                                                                                                                                                                                                                                                      |
| GP01, GP03, POG-F01, POG-F02                                    | (chapters outside this slice)                                       | Could not determine (not in slice)                                                                   | —                                                                                                                                                                                                                                                                                                                                                                 |

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                 |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | ------------------------------------------------------------------------------------- |
| [`AD-E-01`](../issues/AD-E-01-rebuild-the-committed-physics-of-golf-pdf-and-gate-it-on-sou.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | M    | Rebuild the Committed Physics of Golf PDF and Gate It on Source Freshness             |
| [`AD-E-02`](../issues/AD-E-02-make-the-drift-control-ratio-definition-identical-in-the-sit.md) | Medium   | scientific-accuracy | Confirmed-By-Reading | S    | Make the Drift-Control Ratio Definition Identical in the Site and PDF Twins           |
| [`AD-E-03`](../issues/AD-E-03-give-the-constrained-inverse-inertia-and-the-input-map-diffe.md) | Medium   | scientific-accuracy | Confirmed-By-Reading | S    | Give the Constrained Inverse Inertia and the Input Map Different Symbols in Chapter 6 |
| [`AD-E-04`](../issues/AD-E-04-replace-hard-coded-chapter-numbers-and-regenerate-the-web-ta.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | S    | Replace Hard-Coded Chapter Numbers and Regenerate the Web Table of Contents           |

## Open Questions

1. **Canonical status of the tracked PDF.** Is `articles/The_Physics_of_Golf/main.pdf` meant to be a release artifact rebuilt on a schedule, or a continuously current twin of the tex sources? AD-E-01 is written for the second reading; under the first, the fix is to label the PDF with its build date and source commit and remove it from the trust ledger's evidence.
2. **Trust-ledger entries for ch01, ch02 and ch09b.** These cite the PDF hash as evidence of corrections. A sentence-match (`pdfstale.py`) finds 94–100 % of the current plain-prose sentences of those three chapters in the PDF, so the corrections may be present; this was not verified finding by finding. The demonstrably stale content is in ch06, ch08, ch15, the glossary and the nomenclature.
3. **Literature numbers that could not be checked** because the PubMed/PMC hosts are outside this session's network allowlist: Nesbit & Serrano "20.2–26.8 %" attributed to their Table 3 (`quarto/ch14_complete_swing.qmd:387`); the Bonaldi et al. fascia values 191.9 / 6.9 MPa with SD 54.5 / 2.0, four donors aged 54–89, 0.5 %/s (`quarto/ch12_fascia.qmd:257–266`); Arakawa 2006 details; Robinson 2024 ("five months" in the text versus "one season" in the title). None contradicts what could be found, but each should be checked against the source table by someone with access.
4. **`frontiers2026footground`** (`golf_physics.bib:2624–2632`; cited at `quarto/ch15_ground_reaction_forces.qmd:472` and `chapters/ch15_ground_reaction_forces.tex:271`): a web search for the DOI `10.3389/fspor.2026.1790645` and for the exact title returned no matching record. This may only mean the article is not yet indexed; it needs a direct DOI resolution check. The companion 2026 citation `watson2026grf` (DOI `10.1007/s40279-025-02391-3`) was found and its stated aim matches the sentence that cites it.
5. **`MacKenzie2010Deflection`** carries year 2010 in the bib; the journal volume cited may be dated 2009. Not verified.
6. **Symbol `W`.** `NOTATION.md` itself uses `W` both for the Delassus operator `J M⁻¹ Jᵀ` and for the DCR weighting, and Chapter 6 inherits both on the same pages (`qmd:150` and `qmd:286`). The chapters in this slice also name the Delassus operator `S` (ch07, ch09), `A_c` (ch14) and `A` (ch15). This was not raised as a finding because it starts in the site-wide notation file, which is outside this slice; whoever owns `NOTATION.md` should decide on one letter.
7. **Pinned upstream commits** in the thirteen "upstream implementation" include boxes could not be verified: the local UpstreamDrift tree was compared by file path and content only.
8. **Rigor tests are not bound to chapter text.** The `tests/test_*_rigor.py` modules hard-code the expected numbers; they would keep passing if a number in a chapter were edited. No drift was found (every chapter number was recomputed for this audit), so this is recorded as an observation, not a finding.

---

`<audit-workdir>` was a temporary directory. Only the scripts and output that an issue cites were kept; they are in [evidence/AD-E](../evidence/AD-E/).
