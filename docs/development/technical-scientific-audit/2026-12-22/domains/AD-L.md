# AD-L: Evidence Governance, Claims, Bibliography and Citation Integrity

Findings in this domain: 12 (2 High, 9 Medium, 1 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

Audited at `HEAD d3e1c0dd8822dcde78a981f9c28bb25846050c15` (2026-12-21; shallow clone, 50 commits).
The slice covers the bibliography databases (22 `.bib` files, 1346 entries, 1099 distinct keys), the public
"Interactive Bibliography" (`data/bibliography.yaml` → `data/bibliography.json`, 170 entries), the
claim/critique/audit ledgers under `data/trust/`, their gates and generators, the evidence-rung labels in
article front matter, the falsification atlases and the research-readiness records.

Two things are true at once. **The recently reviewed article prose is in good shape**: every `.qmd`/`.md`
citation key resolves, none of about 35 sampled quantitative literature claims contradicts what the cited
source is known to report, and a sweep for uncited "studies show"-style assertions found nothing substantive. **The machinery
that is supposed to guarantee that state does not**: the public bibliography still carries references that
do not exist as recorded (one provably, by the repository's own other entries; about a dozen more probably),
author lists were filled in by hand in the published JSON with names that its declared YAML source does not
contain, the claim-audit "reviewed" state is a file hash that the mandated workflow re-computes after any
edit, and the published critique response timelines (14/30/60/90 days) are enforced by nothing — all 25 open
critiques are at least 114 days old.

No web access was available (the proxy rejects `api.crossref.org`), so bibliographic truth was judged from
internal consistency (Confirmed-By-Reading) or from domain knowledge (Plausible, with the exact lookup to run).

Counts: **3 High, 7 Medium, 1 Low** (11 findings).

## Coverage Ledger

**Read in full**

- `scripts/claim_audit_evidence.py`, `scripts/regenerate_claim_audit_evidence.py`,
  `scripts/generate_claim_critique_ledger.py`, `scripts/check_bibliography_quality.py`,
  `scripts/check_citation_resolution.py`, `scripts/check_qmd_citation_keys.py`,
  `scripts/generate_bibliography_data.py` (data path), `src/tools/utils/evidence_ladder.py` (rung check)
- `config/bibliography_quality_budget.json`, `config/maturity.yml`, `resources/bibliography.qmd`,
  `docs/THE_PHYSICS_OF_GOLF_CITATIONS_AUDIT.md`
- `references/affine-drift.bib` (all 176 entries, compact view), `articles/The_Physics_of_Golf/golf_physics.bib`
  (all 326), `articles/The_Geometry_of_Motion/geometry_of_motion.bib` (all 287)
- `data/trust/claim_registry.json`, `claim_critique_ledger.json` (structure + every disposition),
  the three `*_falsification_atlas.json`, `data/research_protocols/manufactured_dry_runs.json`
- Prior reviews: `docs/development/adversarial-review/2026-10-16/README.md` and `findings/F-AD-005-*.md`;
  `2026-12-02/{README.md,findings-index.csv,evidence-audit.md,supplemental-critiques.md,supplemental-publication.md}`

**Swept (grep/scripted, not line-by-line)**

- All 22 `.bib` files through a tolerant parser (duplicate keys, shared DOIs, key-year mismatches, same
  title with different authors); 276 documents with citations (761 distinct cited keys)
- `data/trust/claim_audit_inventory.json` (304 routes, 5789 evidence references), `book_publication_audit.json`,
  `site_trust_surface_audit.json`; `data/research_protocols/library.json`
- `articles/*-bibliography.md` (22 files), `data/bibliography.yaml`/`.json`
- `articles/**/*.qmd` front matter for `evidence-rung`/`status`; quantitative-claim greps over
  `articles/`, `pages/`, `index.qmd`
- `scripts/check_bibliography_cross_file.py`, `scripts/check_bibliography_metadata.py` (docstrings,
  baselines, exemptions); `schemas/claim-critique-ledger-v1.schema.json` (first 150 lines)
- `reports/` (607 files mapped; `reports/technical-review/` = 533 files: 435 JSON, 96 Markdown)

**Not examined**

- `books/**`, `content/**`, Launch-Monitor `references.bib` beyond a lint pass (≈70 vendor `@misc` entries)
- `src/affine_control/{evidence_presentation,research_releases,historical_research}/**` code (only their
  generated registries were inspected; the release registry is empty)
- `scripts/check_proximal_distal_evidence.py`, `scripts/check_textbook_claims.py`, `scripts/audit_book_citations.py`
- Full text of any cited paper; DOI resolution (no network)
- `critiques/*.md` bodies beyond the files named in prior findings

**Executed checks** (scripts in `<audit-workdir>/AD-L/`)

| Check                                                                                                                                  | Result                                                                                                                                              |
| -------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| `evidence_stats.py` — classify every `evidence_paths` entry in `data/trust/*.json`                                                     | 1116 distinct paths; 224 (20.1%) are tests/src/scripts, 27 (2.4%) are `tests/...::symbol`; 892 (79.9%) are prose, PDFs, images, CSS, JSON logs      |
| `inventory_selfevidence.py` — per-route evidence in the claim-audit inventory                                                          | 301 reviewed routes; 144 (47.8%) cite only their own source file; 233 (77.4%) cite no Python at all; 3 cite a test symbol                           |
| `digest_rebind_repro.py` — temp-dir reproduction of digest refresh                                                                     | review fields unchanged, digest re-bound, `validate_digest_map` passes for a test that would fail                                                   |
| `registry_provenance.py` — claim-registry `software_provenance` pins vs. tree                                                          | 14/14 match; 0 of 6 referenced commits resolvable in this clone                                                                                     |
| `cite_check.py` — every cite key in `.qmd/.md/.tex` vs. all `.bib`                                                                     | 0 unresolved in `.qmd`/`.md`; 6 `.tex` files with unresolved keys (inline `thebibliography` or unrendered staging)                                  |
| `bib_dups.py`, `bib_lint.py`                                                                                                           | 151 keys defined in more than one of the 11 globally merged files; one DOI on two different papers                                                  |
| `etal_expansion.py` — YAML source vs. published JSON authors                                                                           | 23 `et al.` entries in YAML; 19 expanded in JSON only                                                                                               |
| `refgraph_chronology.py` — `references_out_ids` edges                                                                                  | 47 of 91 edges have the citing work older than the cited work                                                                                       |
| `python -B -m scripts.check_bibliography_quality` (read-only)                                                                          | `passed (170 entries, 0 violations)`                                                                                                                |
| `python -B -m scripts.check_bibliography_cross_file` (read-only)                                                                       | passes                                                                                                                                              |
| `pytest tests/test_modal_pendulum_rigor.py tests/test_modal_pendulum_foreshortening.py tests/test_issue_5627_sandbox_club_defaults.py` | **not executed**: collection fails in the shared venv (`pydantic` missing through `src/tools/__init__`); environment limit, not a repository defect |
| `python -m scripts.regenerate_claim_audit_evidence --check`                                                                            | **not executed**: `jsonschema` missing from the shared venv                                                                                         |

## Verified Correct

- **Citation-key resolution.** All 761 distinct keys cited from `.qmd`/`.md` resolve to an entry in some
  `.bib`; no document names a missing bibliography file. Independent of the repository's own checkers.
- **Claim-registry provenance pins.** All 14 `software_provenance.sha256` values in
  `data/trust/claim_registry.json` equal the current file digests.
- **Research-readiness records are honestly labelled.** `data/research_protocols/manufactured_dry_runs.json`
  declares `"authorizes_claim_promotion": false`, `"evidence_origin": "manufactured-synthetic"`; all 8
  `workflow_sha256` values match the current files; the public summary shows all 8 protocols as
  `simulation-ready`, none higher. `data/trust/generated/research_releases_registry.json` has
  `"total_releases": 0`. Nothing there asserts a result that did not run.
- **Evidence ladder for measured rungs.** `src/tools/utils/evidence_ladder.py:108-130` rejects any rung above
  `qualified-simulation` without a `data/datasets.yml` record; no page currently declares such a rung.
- **Citation–claim fit, about 35 sampled quantitative or causal claims** (knowledge-based; no full texts
  available): 26 judged consistent, 9 not verifiable from memory, 0 judged wrong. Consistent
  with the cited source as I know it: Sprigings & Neal 2000 (≈9% clubhead-speed gain, activation near 30° below
  horizontal; `_ch02_mechanics.qmd:276`, `ch30_kinetic_chain.qmd:137`); Sprigings & MacKenzie 2002 (small
  delayed-release gain; `:277`); Pickering & Vickers 1999; White 2006; Sharp 2009; Putnam 1991/1993; Feltner &
  Dapena (eight collegiate pitchers); Herring & Chapman 1992; Marshall & Elliott 2000 (`:124-129`, `:275-279`);
  Nesbit & Serrano 2005 (four amateurs; efficiency 20.2–26.8%; joint-work shares) stated consistently in
  `ch14_complete_swing.qmd:387`, `ch30_kinetic_chain.qmd:214` and `proximal-distal-energy-transfer.qmd:353`;
  McHardy 2007 (1,634 golfers, 17.6%, low back 25%) and the prospective follow-up (`ch21_spine_modeling.qmd:58`);
  Pruszynski 2011 (≈50 ms; four places); Saunders & Knill 2003; Burdet 2001; Neptune 2001. Not verifiable from
  memory, flagged for a full-text check rather than as findings: MacKenzie & Sprigings 2009 "41.9 m/s … 0, 0.07,
  0.16, 0.17 s" and "six drives from one 3-handicap male" (`_ch02_mechanics.qmd:319`), Balzerson 2016 (`:320`),
  McNally & McPhee 2018 (`:321`), Miura 2001 "0.08 m … 46.8 to 50.1 m/s" (`proximal-distal-energy-transfer.qmd:337`).
- **Uncited empirical assertions.** A sweep of `articles/`, `pages/`, `books/`, `index.qmd` for "studies
  show / research shows / on average / tour average / elite golfers generate" without a citation returned only
  hedged or definitional sentences.
- **Well-known references with correct metadata** (sample of 90+ judged; the wrong ones are in the findings):
  Lohmiller & Slotine 1998; Manchester & Slotine 2014 and 2017; Murray–Li–Sastry 1994; Featherstone 1983/1987/2008;
  Bullo & Lewis 2004; Lynch & Park 2017; Penner 2003 and 2002; Nesbit 2005 and Nesbit & Serrano 2005; Jorgensen
  1970; MacKenzie & Sprigings 2009 (in the proximal-distal files); Putnam 1991; White 2006; Pickering & Vickers
  1999; Sharp 2009 (R. S. Sharp); Todorov & Jordan 2002; Todorov 2004; Harris & Wolpert 1998; Flash & Hogan 1985;
  Hogan 1984; Hill 1938; Zajac 1989; Zajac, Neptune & Kautz 2002/2003; Neptune 2001; Delp 2007 (venue/pages);
  Holzbaur 2005; Thelen 2003; Millard 2013; de Leva 1996; Grood & Suntay 1983; Wu 2002/2005; Scholz & Schöner
  1999; Kalman 1960; Khatib 1987; Marsden & West 2001; Al-Mohy & Higham 2009; Shoemake 1985; Kong et al. 2024;
  Haken–Kelso–Bunz 1985; Burdet 2001; Mazzoni & Krakauer 2006; Wolpert 1995; Churchland 2012.

## Prior-Review Status

| Prior ID                                                                | Title                                                         | Status now                                                                                                                                                                                                                                | Evidence (path:line)                                                                          |
| ----------------------------------------------------------------------- | ------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| F-AD-005 (2026-10-16)                                                   | Claims machinery verifies bytes, not science                  | **Still open.** Paths grew 1016 → 1116; non-executable share 87% → 80%; claims 11/12 → 12/13 `not_reviewed`; critiques 27 → 25 open; no `opened_on`, no SLA gate, no test execution. Re-reported with new evidence as AD-L-02 and AD-L-03 | `scripts/regenerate_claim_audit_evidence.py:17-20`; `data/trust/claim_critique_ledger.json:5` |
| F-AD-008 (2026-10-16)                                                   | Declarative protocols/atlases                                 | **Unchanged, honestly labelled.** 12 atlas records carry thresholds but no outcome field; 8 protocols `simulation-ready`                                                                                                                  | `data/trust/dcr_falsification_atlas.json` (records)                                           |
| F-AD-009 (2026-10-16)                                                   | Session transcripts used as evidence                          | **Still open.** `reports/technical-review/` holds 533 files (e.g. a checkpoint recording a `user_instruction`), referenced 4034 times by the inventory                                                                                    | `reports/technical-review/2026-09-28-stop-checkpoint.json:2-3`                                |
| F-AD-026 (2026-10-16)                                                   | Unverifiable commit strings                                   | **Still open.** 83 distinct `review_commit` values in the inventory; 0 of the registry's 6 resolve in a 50-commit clone; validators only regex-match 40 hex                                                                               | `scripts/generate_claim_critique_ledger.py` (`verification_commit`)                           |
| EVID-01 (2026-12-02)                                                    | Population outcome labels hard-coded                          | **Changed.** The cited lines now compute outcomes from the calibration (`_evaluate_calibration_outcome`); not re-verified in depth                                                                                                        | `src/affine_control/population_generalization_evidence.py:130-140`                            |
| CQ-01 (2026-12-02)                                                      | "Impact evasion" defense                                      | **Still open.** Defense text unchanged, including an uncited "400 μs" contact time that the site elsewhere calls equipment- and speed-dependent                                                                                           | `critiques/04_impact_evasion.md:24`; `articles/technology-heavy-hit-impact-coupling.qmd:109`  |
| CQ-04 (2026-12-02)                                                      | Stale present-tense critique status                           | **Still open.** The critique still says the tip mass is "explicitly omit[ted]"; ledger disposition `responded` on a different artifact (see AD-L-05)                                                                                      | `critiques/tip_mass_omission.md:10`; `data/trust/claim_critique_ledger.json:533`              |
| 2026-12-02 README scope note                                            | "author/year/DOI fields were not independently authenticated" | **Partly addressed here** (AD-L-01, -04, -07, -08, -09); DOI resolution still needs network                                                                                                                                               | —                                                                                             |
| Repo issues #1531/#1532 (in `config/bibliography_quality_budget.json`)  | Missing DOIs / unresolved `et al.`                            | **Open, and the budget now shields wrong entries** (AD-L-01, AD-L-04, AD-L-10)                                                                                                                                                            | `config/bibliography_quality_budget.json:2,63`                                                |
| Repo issue #4547 / #3611 (in `scripts/check_bibliography_*` docstrings) | Fabricated or spliced bibliography entries                    | **Class known; residual instances remain** in files and entries those tools exempt or skip                                                                                                                                                | `scripts/check_bibliography_metadata.py:8-17`                                                 |

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                           |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | ----------------------------------------------------------------------------------------------- |
| [`AD-L-01`](../issues/AD-L-01-remove-or-correct-nonexistent-and-chimeric-references-on-the.md) | High     | scientific-accuracy | Confirmed-By-Reading | M    | Remove or Correct Nonexistent and Chimeric References on the Public Bibliography                |
| [`AD-L-02`](../issues/AD-L-02-make-the-claim-audit-reviewed-state-depend-on-executed-evide.md) | High     | validation-gap      | Confirmed-Reproduced | L    | Make the Claim-Audit "Reviewed" State Depend on Executed Evidence, Not a Refreshable Hash       |
| [`AD-L-03`](../issues/AD-L-03-record-critique-open-dates-and-enforce-the-published-respons.md) | Medium   | validation-gap      | Confirmed-By-Reading | M    | Record Critique Open Dates and Enforce the Published Response Timelines                         |
| [`AD-L-04`](../issues/AD-L-04-regenerate-the-published-bibliography-json-from-its-source-a.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | S    | Regenerate the Published Bibliography JSON From Its Source and Remove Hand-Entered Author Lists |
| [`AD-L-05`](../issues/AD-L-05-stop-critique-dispositions-from-overstating-what-was-adjudic.md) | Medium   | validation-gap      | Confirmed-By-Reading | M    | Stop Critique Dispositions From Overstating What Was Adjudicated                                |
| [`AD-L-06`](../issues/AD-L-06-require-a-simulation-record-before-a-page-may-declare-qualif.md) | Medium   | docs-vs-code        | Confirmed-By-Reading | S    | Require a Simulation Record Before a Page May Declare "Qualified Simulation"                    |
| [`AD-L-07`](../issues/AD-L-07-delete-the-nonexistent-counterparts-that-the-case-collision.md)  | Medium   | scientific-accuracy | Confirmed-By-Reading | S    | Delete the Nonexistent Counterparts That the Case-Collision Baseline Calls "Different Papers"   |
| [`AD-L-08`](../issues/AD-L-08-reconcile-conflicting-metadata-for-the-same-work-across-bibl.md) | Medium   | scientific-accuracy | Confirmed-By-Reading | M    | Reconcile Conflicting Metadata for the Same Work Across Bibliography Files                      |
| [`AD-L-09`](../issues/AD-L-09-remove-fabricated-citation-graph-edges-and-doubtful-entries.md)  | Medium   | scientific-accuracy | Confirmed-Reproduced | S    | Remove Fabricated Citation-Graph Edges and Doubtful Entries From Article Bibliography Pages     |
| [`AD-L-10`](../issues/AD-L-10-close-the-blind-spots-in-the-bibliography-gates-and-retire-s.md) | Medium   | validation-gap      | Confirmed-Reproduced | M    | Close the Blind Spots in the Bibliography Gates and Retire Stale Exemptions                     |
| [`AD-L-11`](../issues/AD-L-11-validate-the-dcr-and-ztcf-falsification-atlases-against-the.md)  | Medium   | docs-vs-code        | Confirmed-Reproduced | S    | Validate the DCR and ZTCF Falsification Atlases Against the Ledger They Name as Authority       |
| [`AD-L-12`](../issues/AD-L-12-extend-the-citation-resolution-gate-to-every-rendered-tree.md)   | Low      | validation-gap      | Confirmed-By-Reading | S    | Extend the Citation-Resolution Gate to Every Rendered Tree                                      |

## Open Questions

1. **Crossref confirmation.** Every "Plausible" bibliographic judgement here needs one title or DOI lookup; the audit environment had no access to `api.crossref.org`. The exact keys are listed in AD-L-01, -07, -08 and -09.
2. **Which bibliography JSON is deployed?** The page loads `../data/bibliography.json`; the generator writes `_site/data/bibliography.json` and is called from `scripts/build-html.py`. If the deploy workflow runs that script after `quarto render`, the public page shows the YAML-derived data (with 23 "et al." entries) rather than the committed, gate-checked file. I did not trace the deploy workflow.
3. **Does pandoc fold citation-key case in this project's pinned Quarto?** `scripts/check_bibliography_cross_file.py:62-66` asserts it does. If so, `[@Sprigings2000]`-style citations resolve by load order (AD-L-07); if not, the capitalised keys are simply unused. Not tested (no Quarto run).
4. **Full-text checks outstanding** for four specific numeric attributions (`articles/proximal_distal_energy_transfer/chapters/_ch02_mechanics.qmd:319-321`, `articles/proximal-distal-energy-transfer.qmd:337`); see Verified Correct.
5. **`tucker2014` DOI** (`10.1080/14763141.2013.873817`) and the `zheng2008` DOI: I could not determine which record is right.
6. **Critique evidence tests** for the one resolved and one critical-responded critique could not be executed here (`pydantic` absent from the shared venv); whether they pass at HEAD is unverified.
7. **Critique open dates**: a full-history clone is needed to date each `critiques/*.md` file; the 114-day figure is a lower bound from `CHANGELOG.md`.

---

`<audit-workdir>` was a temporary directory. Only the scripts and output that an issue cites were kept; they are in [evidence/AD-L](../evidence/AD-L/).
