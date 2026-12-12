# Pragmatic Programmer Report — AffineDrift (Week Ending 2026-12-11)

- **Portfolio:** work (rotation week 1)
- **Repository:** D-sorganization/AffineDrift
- **Window:** merged to `main` 2026-12-04 .. 2026-12-11 (67 commits, of which 20 are
  `chore(changes): collate` bookkeeping commits)
- **Reviewer:** Pragmatic Programmer staff role (advisory; files no issues)
- **Diffs read:** #6035, #6036, #6034, #6029, #5972, #5985, #5992, #5965, #6004, #5987,
  #6020, #5924, #6016

## Executive Summary

**Overall: Healthy, with one Concerning hotspot.**

1. **Generated-evidence hotspot (Concerning).** `data/trust/generated/claim_audit_report.json`
   changed in **29 of 67** commits this week. It records a SHA-256 per evidence file, so
   every content edit to a bound chapter rewrites it. That is the same shared-file hotspot
   that change fragments removed for `SPEC.md`, now moved to a generated JSON. A
   one-function change to `src/affine_control/golf_model.py` in #6035 touched **34 files**
   (all 13 trust panels, the claims ledger, the registry, and six re-encoded explainer videos and
   posters). It took three commits and one red CI run to land, because a figure exemption
   still pinned the old `ztcf.webm` digest.
2. **Unwired checks and unconsumed modules (Needs Attention).** #6036 added
   `scripts/check_upstream_pinned_links.py`. However, no workflow, pre-commit hook, or
   `scripts/agent-check` calls it. Its only remote assertion, `test_every_pinned_blob_link_exists`,
   is marked `requires_network`, and `pyproject.toml:70` deselects that marker by default.
   Separately, `src/alpha_war/` (#5987, 1,155 lines) and `scripts/grf_observability/`
   (#5972, 1,474 lines) are imported only by their own tests. No page renders their figures
   or artifacts yet.
3. **Last report's broken windows were repaired (Commendation).** The 2026-10-02 finding
   reported 150 entries in `DEVELOPMENT_LOG.md` and 993 concatenation defects. Today the log
   has 73 entries, only 3 of them `in_progress`/`in_review`, and zero matches for the defect
   pattern. #6022 archived 23 shipped entries. #6016 cut the collate cadence to weekly, which
   stops one-fragment collate commits from crowding the history.

## Principle Assessment

### 1. DRY: Needs Attention

- **Observation:** Evidence digests are restated in many places. Each of the 13
  `articles/_generated/trust/*.qmd` panels embeds the *whole-registry* SHA-256 in its
  header comment (`Registry SHA-256: …`). So any registry change rewrites every panel,
  whether or not that panel's claim changed. In #6035 the `ztcf.webm` digest was stored in
  both `data/explainers/manifest.json` and `evidence/projections/figure_exemptions.json`.
  The two copies drifted, and CI failed until the second copy was re-pinned by hand.
- **Pathway:** Keep one authoritative digest per artifact (the explainer manifest), and have
  `figure_exemptions.json` refer to the manifest entry by id instead of copying its hash.
  Put a per-claim digest in each trust panel instead of the registry-wide one, so that only
  panels whose claim changed are regenerated.
- **Minor:** `assets/branding/banner.png` and `assets/branding/social-preview-affinedrift.png`
  are byte-identical (SHA-256 `167a2b2e…`, 40 KB each). If the fleet branding contract does
  not require both file names, the generator could write one file and let the README point
  at it.

### 2. Orthogonality: Concerning (Hotspot Coupling)

- **Observation:** A content-only PR such as #6029 (POG ch18 bridge) has to regenerate
  `claim_audit_report.json` and `claim_audit_inventory.json`. As a result, two unrelated
  documentation PRs conflict with each other through a 22,761-line generated file. A model
  change (#6035) also forces explainer media to be re-rendered, because the explainer
  provenance is keyed to the `golf_model.py` file digest instead of the model outputs the
  videos actually show. Each re-render rewrites binary blobs (~650 KB across six files in #6035). That has
  happened four times in 30 days (#5629, #5692, #5887, #6035).
- **Pathway:** (a) Have the post-merge collate step regenerate
  `data/trust/generated/*.json`, as it already does for `SPEC.md`, instead of every PR
  committing it, and have PR CI check only that regeneration succeeds. (b) Key explainer
  provenance to a digest of the rendered trajectory data, not the source file, so that
  refactors which leave outputs unchanged do not re-encode video. Either change alone removes
  most of the week's generated churn.

### 3. Reversibility: Healthy

- #5924 retired four provably inert CI gates and added
  `tests/test_ci_standard_retired_gates.py`, which pins that they stay retired. The
  decision is documented and reversible.
- #5985 (`scripts/quarto_render_scope.py`, `scripts/quarto_render_git.py`) puts render-scope
  selection in testable Python (450 lines of tests) instead of workflow YAML. That is the
  right place for a decision that will be revisited.

### 4. Tracer Bullets: Needs Attention

- **Observation:** `src/alpha_war/figures.py` builds Figures 2 and 4, and
  `scripts/grf_observability/` writes `docs/development/grf-observability/nullspace-counts.json`
  and `plate-schematic.svg`. No `.qmd` page imports either module or embeds either artifact.
  `articles/grf-observability-and-loop-decoupling.qmd` (#5970) does not reference the
  verification artifacts that #5972 produced for it. Both are deep, well-tested slices with
  no end-to-end path to the reader yet.
- **Pathway:** For figure and verification work, ship the one-line page consumer, such as an
  `{python}` cell that calls the module or an `![](…)` reference with alt text, in the same
  PR or in an immediately following one. `check_quarto_render_coverage.py` could warn when a
  new `src/` package has no `.qmd` importer.

### 5. Design by Contract: Exemplary

- #5965 derives the modal-pendulum bias from the published mass instead of a literal.
  Its tests assert the derivation.
- #6036 rejects `max_workers=0` with a clear error (`test_zero_workers_is_rejected`) and
  reports abbreviated pins explicitly.
- #5992 fixes unary-minus precedence in the grip-angle evaluator with a regression test that
  states the contract (`-x^2 == -(x^2)`).

### 6. Broken Windows: Needs Attention

- **Observation:** A check that nothing calls is a broken window that looks like a repair.
  `check_upstream_pinned_links.py` passes `--skip-remote` in tests and is never run with
  network access anywhere in CI. The pinned links it was written to protect can rot
  silently.
- **Observation:** Change-fragment file names show a small, repeated tooling defect:
  `changes/5620-5620-checkpointable-contract.md` and
  `changes/5911-5911-counterfactual-invariants.md` repeat the issue number, and
  `changes/6032-add-deterministic-1280x640-social-previe.md` is cut off mid-word.
  `slugify` in `shared_scripts/changes_fragment_schema.py:277` truncates at 40 characters
  without respecting word boundaries, and `new_fragment` does not strip a slug that already
  starts with `<issue>-`.
- **Pathway:** Run the remote link check from a scheduled (weekly) workflow on a hosted runner
  and let failures surface as a job. Fix the fragment slug in `Repository_Management`, where
  `shared_scripts/` is canonical, not locally.

### 7. Good Enough Software: Healthy

- #6020 (symbol registry in the agent entry point) is 49 lines including tests. It is exactly
  as large as the need.
- #5985 is large (1,224 lines) but justified: it replaces a ~14-minute full render on every
  content PR with reuse of the exact base render.

### 8. The Power of Plain Text: Healthy

- Contracts (`data/companion/upstream_pinned_links.json`,
  `data/agent/symbol_registry.json` with a JSON schema) are plain text and diffable. The
  social preview is generated from `assets/branding/social-preview.tex` by a deterministic
  script, instead of being hand-edited.

### 9. Use the Shell: Healthy

- Generators and checkers are scripted and wired into tests. The exceptions are the unwired
  link check (Principle 6) and the manual re-pin in #6035 (Principle 1).

### 10. Transforming Programming: Healthy

- #6004 turned `check_notation.py` from hard-coded rules into a transformation over
  `symbol_registry.json`, with the data validated against a schema. That is a good example of
  data-driven gating.

## Patterns Observed

| Pattern                                                  | Evidence                         | Systemic? |
| -------------------------------------------------------- | -------------------------------- | --------- |
| Generated evidence JSON changed in most PRs              | 29/67 commits touch the report   | Yes       |
| Duplicated digests drift and fail CI                     | #6035 (3 commits, 1 red run)     | Yes       |
| New modules land without a page consumer                 | #5987, #5972                     | Emerging  |
| New checks land without a caller                         | #6036                            | One-off   |
| Fragment file-name defects                               | 3 of 21 open fragments           | Tooling   |

## Improvement Pathways (for Board Consideration)

1. **Move trust-evidence regeneration to the post-merge collate step** (Orthogonality,
   highest value). PRs stop committing `data/trust/generated/*.json`, and CI checks only that
   regeneration succeeds. Expected effect: the most frequently edited file stops appearing in
   PR diffs, and the cross-PR conflicts it causes go away.
2. **Store each artifact digest once** (DRY). `figure_exemptions.json` references
   `data/explainers/manifest.json` by id, and each trust panel carries a per-claim digest
   instead of the registry-wide one.
3. **Key explainer provenance to rendered data, not source bytes** (Orthogonality).
   Refactors that leave outputs unchanged would stop re-encoding binary media.
4. **Add a weekly scheduled run of `check_upstream_pinned_links.py` with network access**
   (Broken Windows). A small, self-contained workflow change.
5. **Fix change-fragment slugging upstream** (Broken Windows). Cut at word boundaries and
   strip a leading `<issue>-` from the slug. This belongs in Repository_Management's
   canonical `changes_fragment` scripts.
6. **Require a page consumer for new `src/` figure packages** (Tracer Bullets). Either
   land it in the same PR or as a lint warning.

## Commendations

- Development-log bookkeeping, the headline finding of the 2026-10-02 report, is fixed:
  150 entries became 73, 993 concatenation defects became 0, and shipped entries are now
  archived (#6022).
- #6016 responded to collate-commit noise by changing the cadence instead of adding
  tooling. That is a good-enough fix.
- #5924 retires dead CI gates and adds a test so they stay retired. This is how to remove
  scaffolding without losing the decision.
- #6004 makes the notation gate data-driven, with a schema-validated registry.
