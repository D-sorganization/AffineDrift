# AD-K-05: Pull-Request E2E Path Filter Skips the Lane for Service Worker, Offline Page, Lua Filters, Post-Render Scripts, Bibliographies and Data

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-05`                                                                                                                          |
| Severity                 | Medium                                                                                                                             |
| Category                 | build-ci                                                                                                                           |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                      |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates   |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | S                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                    |
| Wave                     | 2                                                                                                                                  |
| Depends On               | `AD-K-02`                                                                                                                          |
| Related                  | None                                                                                                                               |
| Shares Files With        | `AD-J-06`, `AD-K-02`, `AD-K-03`, `AD-K-04`, `AD-K-06`, `AD-K-08`, `AD-L-02`, `AD-L-04`, `AD-L-09`, `AD-L-10`, `AD-M-28`, `AD-M-30` |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | None.                                                                                                                              |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Locations

- `.github/workflows/ci-standard.yml` (lines 569-593, 573-576)
- `_quarto.yml`
- `manifest.json`
- `offline.html`
- `package-lock.json`
- `playwright.config.js`
- `scripts/bundle_css.py`
- `scripts/e2e_relevant_paths.py` (lines 34-45, 9-66)
- `scripts/generate_claim_audit_inventory.py`
- `scripts/generate_swing_viewer_data.py`
- `scripts/prune_internal_docs_from_deploy.py`
- `scripts/public_site_manifest.py`
- `scripts/quarto_cache_key.py`
- `scripts/quarto_render_git.py`
- `scripts/quarto_render_scope.py`
- `scripts/sync_frontend_assets.py`
- `scripts/verify-public-site.js`
- `service-worker.js`
- `src/affine_control/golf_model.py`
- `tests/fixtures/widgets/ztcf-explorer.parity.json`

## Problem

For `pull_request` events the E2E job computes `run=false` unless a changed path is selected by
`scripts/e2e_relevant_paths.py`; every later step is conditional on `run == 'true'`, the job still succeeds,
and `quality-gate` passes. The selector knows `.qmd`, CSS, `js/`, `_includes/`, a few directories and a short
list of scripts. It does not know the service worker, the offline page, the web manifest, any Lua filter or
extension, the HTML templates, the four `post-render` scripts named in `_quarto.yml`, the bibliographies, or
the `data/` files that pages fetch at run time. The merge-group event always sets `run=true`, so these
changes are tested once, in the merge queue, after the pull request was shown green.

## Evidence

`.github/workflows/ci-standard.yml:573-576, 587-589`:

```bash
          if [ "${{ github.event_name }}" != "pull_request" ]; then
            echo "run=true" >> "$GITHUB_OUTPUT"
            exit 0
          fi
          ...
          if [ -z "$relevant_files" ]; then
            echo "No site-facing files changed; skipping E2E site render."
            echo "run=false" >> "$GITHUB_OUTPUT"
```

`scripts/e2e_relevant_paths.py:34-45`:

```python
PATH_PREFIXES = (
    "_includes/",
    "books/",
    "critiques/",
    "css/",
    "js/",
    "pages/",
    "posts/",
    "resources/",
    "src/js/",
    "tests/e2e/",
)
```

Reproduction (`python3 scripts/e2e_relevant_paths.py < work/AD-K/e2e_probe_paths.txt`; 38 paths that exist
in the tree). Selected: `scripts/prune_internal_docs_from_deploy.py`, `scripts/public_site_manifest.py`,
`scripts/sync_frontend_assets.py`, `scripts/bundle_css.py`, `scripts/verify-public-site.js`,
`.quarto-version`, `_quarto.yml`, `package-lock.json`, `playwright.config.js`. Not selected:

```text
service-worker.js
offline.html
manifest.json
scripts/post_render_citations.py
scripts/post_render_page_performance.py
scripts/move_skip_link.py
scripts/post_render_search.py
scripts/filters/schema-jsonld.lua
scripts/filters/symbol-hover.lua
scripts/generate_claim_audit_inventory.py
data/dataset_explorer_manifest.json
requirements.txt
_extensions/provenance/provenance.lua
_templates/latex_article.html
references/affine-drift.bib
```

(plus 14 more: the other extensions, seven further `.bib` files, `data/ztcf/*.json`,
`scripts/generate_swing_viewer_data.py`, `src/affine_control/golf_model.py`,
`tests/fixtures/widgets/ztcf-explorer.parity.json`).

Refutation attempts: confirmed the merge-group branch always runs the lane (so this is a
feedback-timing gap, not an unguarded merge); confirmed the render planner treats most of these as
`full`-render inputs (`.lua`, `.bib`, `project.resources`, post-render scripts), i.e. the repository already
has a second, better classifier that the PR filter does not use.

## Why It Is Wrong

`tests/e2e/offline.spec.js` exists to test `service-worker.js` and `offline.html`; a pull request that
changes only those files does not run it. The filters and post-render scripts rewrite every page's HTML
(citations, skip link, search index, JSON-LD). The "Enforce scientific claim-audit coverage" step lives in
this lane too, so a pull request changing only `scripts/generate_claim_audit_inventory.py` or `data/trust`
ledgers is not checked against the rendered manifest until the queue.

## Impact

Reviewers and authors see a green `quality-gate` on a pull request whose site-affecting change has not been
rendered, browser-tested or axe-scanned. A failure then appears in the merge queue, where it ejects the
entry and costs a full 90-minute lane. Combined with AD-K-02, some of these changes are not rendered there
either.

## Fix Specification

1. Make `scripts/e2e_relevant_paths.py` derive its decision from the Quarto project instead of a hand list:
   import `catalog_from_repo`, `_is_sensitive` (rename to a public `is_render_input`) and the render list
   from `scripts.quarto_render_scope`; a path is E2E-relevant if it is a rendered document, an include
   target (after AD-K-02), a render-sensitive input, or matches a `project.resources` pattern.
2. Keep the existing `EXACT_PATHS`/`PATH_PREFIXES` as an additional union (workflow files, Playwright
   config, verification scripts, `tests/e2e/`), and add `"_extensions/"`, `"_templates/"`,
   `"scripts/filters/"`, `"references/"`, `"data/"`, `"static/"`, `"fonts/"` plus the exact paths
   `service-worker.js`, `offline.html`, `manifest.json`, `scripts/generate_claim_audit_inventory.py`,
   `scripts/quarto_render_scope.py`, `scripts/quarto_render_git.py`, `scripts/quarto_cache_key.py`.
3. The script runs before Python dependencies are installed in the lane (`python3` only): `yaml` is needed
   by `catalog_from_repo`. Either install `pyyaml` in the detect step or fall back to `run=true` when the
   import fails. Never fall back to `run=false`.
4. On any exception in the classifier, print the error and emit every input path (fail open to "run").

## Tests to Add

In the existing `tests/test_e2e_relevant_paths.py`:

- `test_every_quarto_resource_and_post_render_script_is_relevant`: parse `_quarto.yml`; for each
  `project.resources` literal file, each `post-render` script and each `filters` entry assert
  `is_e2e_relevant(path)`.
- `test_service_worker_surface_is_relevant`: `service-worker.js`, `offline.html`, `manifest.json`.
- `test_lua_bib_extension_template_paths_are_relevant`: one real path of each kind.
- `test_pure_python_kernel_and_docs_are_not_relevant`: `src/affine_control/golf_model.py`,
  `docs/development/x.md`, `README.md` → not selected.
- `test_classifier_error_fails_open`.

## Acceptance Criteria

- [ ] Re-running the 38-path probe selects every path except `requirements.txt`,
      `src/affine_control/golf_model.py`, `scripts/generate_swing_viewer_data.py` and
      `tests/fixtures/widgets/ztcf-explorer.parity.json`.
- [ ] A pull request touching only `service-worker.js` runs `offline.spec.js`.
- [ ] A pull request touching only `README.md` still skips the lane.

## Size and Dependencies

S–M (≈120 lines). After AD-K-02 (shares the classifier).

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
