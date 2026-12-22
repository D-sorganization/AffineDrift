# AD-K: Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates

Findings in this domain: 9 (1 High, 5 Medium, 3 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

The JavaScript physics on the public site is, for the most part, a careful mirror of the Python kernels:
the three-link ZTCF explorer, the scalar DCR visualizer, the SO(3) rotation converter and the
momentum–energy ledger were re-derived and/or cross-checked numerically and are correct, and the fixed-step
RK4 integrators conserve the work–energy balance to 3e-6 relative across the whole slider envelope. The
exception is the drift-control sandbox on `articles/theory-part1.qmd`: its "Club length" and "Club mass"
sliders do not update the club's centre-of-mass distance or inertia, so club length has no effect on the
dynamics at all and the slider can place the centre of mass beyond the club tip.

The larger weaknesses are in the verification machinery around the site. The render-scope planner that
decides whether CI re-renders the site treats 34 files that are included into published pages (among them
`PARAMETERS.md`, `NOTATION.md` and all 30 chapters of the proximal–distal companion book), every directory
`_metadata.yml`, and extension/template files as "not render content"; for those edits the Playwright, axe
and claim-audit-coverage steps run against the base commit's site and the stale tree is saved under the new
commit's cache key. The pull-request path filter separately skips the whole E2E lane for edits to the service
worker, the offline page, Lua filters, post-render scripts, bibliographies and data files (the merge queue
does run it). The cross-reference gate reads 63 of 434 rendered documents; two unresolved cross-document
references exist today on pages it does not read. The service worker's 100-entry FIFO trim evicts the
precached offline page and app shell, after which offline navigation to an uncached page produces a browser
network error.

Nine findings: 2 High, 3 Medium, 4 Low. No DOM-XSS sink was found in the JavaScript that was read.

## Coverage Ledger

**Read in full**

- JS physics and view models: `js/ztcf-explorer.js`, `js/ztcf-explorer-ui.js`, `js/drift-control-sandbox.js`,
  `js/drift-control-sandbox-ui.js`, `js/dcr-visualizer.js`, `js/dcr-visualizer-ui.js`,
  `js/rotation-converter.js`, `js/rotation-converter-ui.js`, `js/rotation-converter-viz.js`,
  `js/momentum-energy-ledger.js`, `js/counterfactual-ledger-rollout.js`, `js/cf-cp-explorer.js`,
  `js/cf-cp-explorer-ui.js`, `js/swing-viewer.js`, `js/arm-viewer.js`, `js/motion-clip-viewer.js`,
  `js/dataset-explorer.js`, `js/dataset-explorer-ui.js`, `js/main.js`.
- Python counterparts: `src/affine_control/golf_model.py`, `src/affine_control/ztcf_explorer.py`,
  `src/affine_control/double_pendulum_affine.py`, `scripts/generate_swing_viewer_data.py`.
- Service worker: `service-worker.js`, `js/service-worker-utils.js`, `js/service-worker-updates.js`,
  `scripts/update_sw_cache_version.py`, `_includes/site-after-body.html` (registration), `manifest.json`.
- CI and render pipeline: `scripts/e2e_relevant_paths.py`, `scripts/quarto_cache_key.py`,
  `scripts/quarto_render_scope.py`, `scripts/quarto_render_git.py`, `scripts/check_quarto_xrefs.py`,
  `.github/workflows/deploy-website.yml` (lines 1–290), `.github/workflows/ci-standard.yml` (lines 1–140,
  426–935), `jest.config.js`, `playwright.config.js`, `package.json`, `_includes/mathjax-loader.html`.
- Prior reviews: `docs/development/adversarial-review/2026-10-16/README.md`,
  `docs/development/adversarial-review/2026-12-02/README.md`, `docs/audits/sri-csp-adr0002-5252.md`,
  `docs/audits/workflow-hardening-5249.md`, `docs/audits/widget-url-hash-state-spec-5255.md`.

**Swept (grep/skim)**

- `.github/workflows/*.yml` for `pull_request_target`, `continue-on-error`, `|| true`, runner routing.
- `ci-standard.yml` lines 140–425 (gate step list), `seed-quarto-e2e-cache.yml`, `link-checker.yml`.
- `js/*.js` for `innerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`, `location.hash`,
  `URLSearchParams`, `localStorage`, `postMessage`, `fetch`, `sendBeacon`.
- `src/tools/wrist_universal_joint/grip_angle_simulator.html` and `grip_angle_polynomial_evaluator.js`
  (physics functions, slider ranges, disclosures).
- `scripts/check_display_math.py`, `scripts/check_critical_module_coverage.py`,
  `scripts/regenerate_claim_audit_evidence.py` (header and mechanism), `config/module_size_budget.json`,
  `Dockerfile`, `requirements.txt`, `pyproject.toml` coverage section, `PARAMETERS.md`,
  `tests/e2e/ztcf-explorer.spec.js`, `tests/e2e/drift-control-sandbox.spec.js`, `tests/e2e/offline.spec.js`,
  `tests/test_quarto_render_scope.py` (test names and the reuse tests), widget CSS (`css/drift-control-sandbox.css`,
  `css/dcr-visualizer.css`, `css/ztcf-explorer.css`), widget markup in `articles/theory-part1.qmd` and
  `articles/drift-control-ratio.qmd`.
- `docs/development/fleet-critic-review/2026-12-11/weaknesses.md` and
  `docs/development/adversarial-review/2026-12-02/supplemental-final-pages.md` (keyword scan for this slice).

**Not examined**

- Most of `scripts/**` (about 50k lines). Only the gates named above were read; the remaining validators
  (title case, bibliography quality, citation resolution, tech-debt budget, DRY, contract coverage, CSS
  budget and architecture, image budget, claim-audit inventory generator) were not audited.
- `js/accessibility.js`, `js/navigation.js`, `js/ui-components.js`, `js/forms.js`, `js/bibliography.js`,
  `js/metrics.js`, `js/history.js`, `js/notes-workspace.js` (only the sink sweep), `js/dark-mode-toggle.js`,
  `js/symbol-hover.js`, `js/home.js`, `js/search-lazy-loader.js` (tail only).
- `_extensions/**` Lua, `scripts/filters/*.lua`, `_templates/**`, `custom.scss`, CSS contrast and
  responsive-math rules, `404.qmd`, `offline.html` body, `articles/vis-site/**`, `static/**`.
- `cross-browser-nightly.yml`, `compile-textbooks.yml`, `release.yml`, `ci-benchmarks.yml`,
  `local-only-runner-guard.yml`, `docker-compose.yml`, `Makefile`, `environment.yml`, `package-lock.json`
  (no vulnerability scan was run), `requirements-docker.lock`.
- `scripts/verify-public-site.js` and `scripts/verify-public-site-visual.js` internals.
- Nothing was rendered: Quarto is not installed in this sandbox and there is no `_site/`. The repository
  is not a git checkout here, so the git half of the render planner was read, not executed, and no history
  check was possible.
- No browser was launched; Playwright and the full Jest suite were not run (`node_modules` absent; the
  brief forbids `npm install`).

**Executed checks** (scripts in `<audit-workdir>/AD-K/`)

| #   | Check                                                                                                                                          | Result                                                                                                              |
| --- | ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------- |
| 1   | `node dcsb_club_length.js` — sandbox `compute()` replicated for club length 0.8 / 1.1 / 1.3 m                                                  | **Defect confirmed**: identical trajectory and mass matrix for all three (AD-K-01)                                  |
| 2   | `node rc_dump.js` + `python rc_check.py` — rotation converter vs `scipy.spatial.transform.Rotation`, 452 cases incl. near-0, near-π and gimbal | Pass: max error 7e-14                                                                                               |
| 3   | `node widget_physics.js` — work–energy balance of both JS RK4 integrators; 32 slider corners for the sandbox                                   | Pass: ZTCF residual 2.5e-10 J; sandbox worst relative residual 3.1e-6                                               |
| 4   | inline node check of `js/swing-viewer-data.js` against the page's noscript text                                                                | Pass: 70 frames, t_end 0.344 s, 43.45 m/s                                                                           |
| 5   | schema keyword scan of `data/ztcf/ztcf_intervention_v1.schema.json` vs the dataset-explorer mini validator                                     | Pass: only supported keywords                                                                                       |
| 6   | `python3 scripts/e2e_relevant_paths.py < e2e_probe_paths.txt` — 38 existing site-affecting paths                                               | **Gap confirmed**: 29 not selected (AD-K-05)                                                                        |
| 7   | `python render_scope_probe.py`, `render_scope_git_shape.py`, `render_scope_census.py` — real planner on the real `_quarto.yml` catalog         | **Defect confirmed**: 34 included sources and `_metadata.yml`/extension/template files planned as `reuse` (AD-K-02) |
| 8   | `node sw_trim_repro.js` — real `trimCacheEntries`/`networkFirstWithTimeout` with an insertion-ordered Cache mock                               | **Defect confirmed**: `/offline.html` evicted; fallback returns `undefined` (AD-K-04)                               |
| 9   | `node sw_slow_and_dcr.js` — slow successful fetch; DCR hash decoding of ordinary anchors                                                       | **Defects confirmed** (AD-K-06, AD-K-07)                                                                            |
| 10  | `python xref_census.py` — the repo's own `check_quarto_xrefs.scan` applied to every rendered document                                          | **Gap confirmed**: gate reads 63 of 434 rendered documents; 2 unresolved references outside it (AD-K-03)            |
| 11  | `python display_math_census.py` — the repo's own `check_display_math.scan` applied to 422 ungated sources                                      | Pass: 0 odd `$$` counts, 0 undelimited display equations                                                            |

## Verified Correct

- **ZTCF explorer** (`js/ztcf-explorer.js`): line-for-line mirror of `src/affine_control/golf_model.py` and
  `ztcf_explorer.py` — COM Jacobians, mass matrix, potential, central-difference gravity and Christoffel
  terms (step 1e-6), partial-pivot solve, RK4 at 1 ms. Work–energy residual over the driven run 2.5e-10 J
  of 13.67 J. Defaults match the Python module. Gravity 9.81 is a declared rounded default in
  `data/canonical_parameters.json:549`.
- **Drift-control sandbox kernel** (`js/drift-control-sandbox.js`): mass matrix, potential, generalized
  torque `[shoulder − wrist, wrist]` and tip Jacobian match `double_pendulum_affine.py`. No clamping; RK4 at
  1 ms is adequate across the slider envelope (max |q̇₂| 69.5 rad/s, relative work–energy residual ≤ 3.1e-6).
  The defect in AD-K-01 is in the UI glue, not the kernel.
- **DCR visualizer** closed forms: reachable interval centre `e^{aT}x0 + ((e^{aT}−1)/a) b`, radius
  `((e^{aT}−1)/a) ū`, additive limit and `|a x + b|/ū`.
- **Rotation converter**: quaternion, matrix, axis–angle, ZYX Euler and Rodrigues-vector paths agree with
  SciPy to 7e-14 including near-π and gimbal-lock inputs; silent normalization is stated in the UI.
- **Momentum–energy ledger**: angular impulse uses `∫r dt = r0 T + v0 T²/2 + a T³/6`; work is
  `F·Δr_com + τΔθ`.
- **Wrist Cardan demonstration** (`grip_angle_simulator.html:580-598`): velocity ratio
  `cos δ / (1 − sin²δ sin²φ)` is the derivative of `atan2(cos δ sin φ, cos φ)`; torque ratio is its inverse
  (lossless joint). The 89° clamp, the illustrative `Iγ = 0.5 Iα`, and "not a calibrated wrist or
  golf-swing model" are all disclosed in the page (`:364`, `:380`, `:434`, `:1305`). The expression
  evaluator is a hand-written parser, not `eval`.
- **Precomputed viewers** (swing, arm, motion clip) are labelled as illustrative/prescribed/synthetic; the
  swing viewer's noscript numbers match its data file.
- **Dataset explorer**: the schema it validates uses only keywords the mini validator implements.
- **Display maths**: the repo's display-math scanner finds nothing in the 422 sources it does not gate.
- **Fork pull requests** are routed to `ubuntu-latest` in every `ci-standard.yml` job, including
  `pick-runner` and `quality-gate`; `anti-phantom-merge.yml` (`pull_request_target`) does not check out head
  code.
- **Fan-in gate**: `quality-gate` fails on `failure|cancelled|skipped` of any constituent lane and the
  Playwright step runs with `--retries=0`, so flaky retries do not mask failures in the PR lane.
- **Build pins**: Docker base image pinned by digest, Quarto `.deb` verified by SHA-256,
  `pip install --require-hashes -r requirements-docker.lock`, `npm ci`, single Quarto pin in
  `.quarto-version`.
- **XSS**: every `innerHTML` assignment found receives numeric strings or constants; user-controlled text
  goes through `textContent`/`createElement`.
- **MathJax** is loaded with SRI and `crossOrigin=anonymous`.

## Prior-Review Status

| Prior ID                        | Title                                                                                              | Status Now                                         | Evidence                                                                                                                                                                                                                                                                                                                                      |
| ------------------------------- | -------------------------------------------------------------------------------------------------- | -------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------- | ------ | ------------------- |
| F-AD-005                        | Claim-audit gate verifies bytes, not claims                                                        | Still present                                      | `scripts/regenerate_claim_audit_evidence.py:17-19`: "Only digest values are rewritten, in place … the declared evidence paths, rationales, reviewers and commits are never touched"; CI runs `--check`                                                                                                                                        |
| F-AD-010                        | Service worker cache-first for non-precached assets; SVG/JSON/PDF not in hash                      | Partly fixed                                       | `.json/.csv` and navigations are now network-first (`service-worker.js:123-147`); images/PDF remain cache-first with background revalidation and `HASH_GLOBS` is still `js/*.js`, `css/**/*.css` (`scripts/update_sw_cache_version.py:45-48`), while the comment at `service-worker.js:149` still calls images "content-hashed by CACHE_NAME" |
| F-AD-012                        | Toolchain versions disagree                                                                        | Still present                                      | `requirements.txt:31-33` ruff 0.17.8 / black 26.12.0 / mypy 2.5.0 vs `ci-standard.yml:106` ruff 0.15.6 / black 26.3.1 / mypy 1.19.1                                                                                                                                                                                                           |
| F-AD-016                        | Module-size budget; explicit limits name nonexistent files                                         | Still present                                      | `config/module_size_budget.json` still lists `src/js/bibliography.js` and `src/core/contracts.py`; neither exists; `.py` limit 750                                                                                                                                                                                                            |
| F-AD-017                        | Test-count ratchet cannot fire                                                                     | Still present                                      | `ci-standard.yml:436` `BASELINE_TEST_COUNT: 2282`                                                                                                                                                                                                                                                                                             |
| F-AD-018                        | Critical-module coverage gate omits physics kernels                                                | Still present for the widget kernels               | `scripts/check_critical_module_coverage.py:28-78` lists `golf_simulation.*`, `ilqr_solver`, `swing_optimizer`; not `golf_model`, `double_pendulum_affine`, `ztcf_explorer`                                                                                                                                                                    |
| F-AD-019, F-AD-020              | Substring-grep gates; CSS budget saturated                                                         | Not re-examined                                    | —                                                                                                                                                                                                                                                                                                                                             |
| F-AD-021                        | CSS mirror gate skipped in PR CI                                                                   | Still present                                      | `sync_frontend_assets.py --check` appears only in `deploy-website.yml:173`; the PR E2E lane runs the sync, not the check                                                                                                                                                                                                                      |
| F-AD-022                        | Jules Control Tower documented but absent                                                          | Fixed                                              | `AGENTS.md` "Retired" section                                                                                                                                                                                                                                                                                                                 |
| F-AD-025                        | E2E request listener attached after page load                                                      | Still present                                      | `tests/e2e/ztcf-explorer.spec.js:28` (`goto`) then `:41` (`page.on("request")`); same order in `tests/e2e/drift-control-sandbox.spec.js:27` and `:44`                                                                                                                                                                                         |
| F-AD-033                        | ZTCF explorer torque/horizon are module constants                                                  | Still present                                      | UI exposes only the intervention step                                                                                                                                                                                                                                                                                                         |
| F-AD-034                        | CLAUDE.md claims executable cells; corpus has none                                                 | Still present                                      | 0 files match `` `{ojs                                                                                                                                                                                                                                                                                                                        | javascript | python | r} ````across`.qmd` |
| Audit #5252                     | three.js / OrbitControls and plotly loaded without SRI; CSP `'unsafe-inline'` plus all of jsDelivr | Still present                                      | `articles/rotation-converter.qmd:285-286`; `src/tools/wrist_universal_joint/grip_angle_simulator.html:7`; `_includes/site-head.html:35`                                                                                                                                                                                                       |
| Audit #5249                     | Workflow hardening                                                                                 | Not re-audited; spot check consistent              | fork routing and `pull_request_target` handling as described                                                                                                                                                                                                                                                                                  |
| Spec #5255                      | Widget URL hash state                                                                              | Implemented in the DCR visualizer with a deviation | see AD-K-07                                                                                                                                                                                                                                                                                                                                   |
| FP-03 (2026-12-02 supplemental) | Privacy policy omits app-shell prefetch                                                            | Still present                                      | `pages/privacy-policy.qmd:44` "only fetches and stores public site content that your browser already requested"; `service-worker.js:44-54` precaches unconditionally                                                                                                                                                                          |

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                                                                   |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | --------------------------------------------------------------------------------------------------------------------------------------- |
| [`AD-K-01`](../issues/AD-K-01-drift-control-sandbox-club-length-and-club-mass-sliders-do-n.md) | High     | scientific-accuracy | Confirmed-Reproduced | M    | Drift-Control Sandbox "Club Length" and "Club Mass" Sliders Do Not Update the Club's Mass Properties                                    |
| [`AD-K-02`](../issues/AD-K-02-render-scope-planner-reuses-the-base-commit-s-site-for-edits.md) | Medium   | validation-gap      | Confirmed-Reproduced | M    | Render-Scope Planner Reuses the Base Commit's Site for Edits to Included Sources, `_metadata.yml`, Extensions and Templates             |
| [`AD-K-03`](../issues/AD-K-03-cross-reference-gate-reads-63-of-434-rendered-documents-two.md)  | Medium   | validation-gap      | Confirmed-Reproduced | S    | Cross-Reference Gate Reads 63 of 434 Rendered Documents; Two Unresolved References Exist Outside It                                     |
| [`AD-K-04`](../issues/AD-K-04-service-worker-cache-trim-evicts-the-precached-offline-page.md)  | Medium   | implementation-bug  | Confirmed-Reproduced | S    | Service-Worker Cache Trim Evicts the Precached Offline Page and App Shell                                                               |
| [`AD-K-05`](../issues/AD-K-05-pull-request-e2e-path-filter-skips-the-lane-for-service-work.md) | Medium   | build-ci            | Confirmed-Reproduced | S    | Pull-Request E2E Path Filter Skips the Lane for Service Worker, Offline Page, Lua Filters, Post-Render Scripts, Bibliographies and Data |
| [`AD-K-06`](../issues/AD-K-06-three-second-network-race-serves-the-offline-page-for-slow-b.md) | Low      | implementation-bug  | Confirmed-Reproduced | S    | Three-Second Network Race Serves the Offline Page for Slow but Successful Navigations and a Non-Response for Slow Data Requests         |
| [`AD-K-07`](../issues/AD-K-07-dcr-visualizer-treats-any-url-fragment-as-widget-state-and-i.md) | Low      | implementation-bug  | Confirmed-Reproduced | S    | DCR Visualizer Treats Any URL Fragment as Widget State and Its Fallback Phase Differs From the Page Default                             |
| [`AD-K-08`](../issues/AD-K-08-javascript-coverage-is-measured-but-has-no-floor-and-the-san.md) | Medium   | build-ci            | Confirmed-By-Reading | S    | JavaScript Coverage Is Measured but Has No Floor, and the Sandbox UI Module Has No Jest Test                                            |
| [`AD-K-09`](../issues/AD-K-09-drift-and-input-series-are-distinguished-only-by-colour-in-t.md) | Low      | accessibility       | Confirmed-By-Reading | S    | Drift and Input Series Are Distinguished Only by Colour in the Sandbox and DCR Charts                                                   |

## Open Questions

1. `js/counterfactual-ledger-rollout.js:26-28` checks the identities `a_total = ztcf + zvcf` and
   `zvcp = zvbl + zvcf` with absolute tolerances (1e-12 on accelerations, 1e-11 W, 1e-9 J). For
   accelerations of order 1e3–1e4 rad/s² one float64 ulp is already about 1e-12, so a correct bundle could
   be rejected. Not reproduced (the module is not loaded by any published page today); worth a relative
   tolerance before it is wired to one.
2. `js/cf-cp-explorer-ui.js`, `js/counterfactual-ledger-rollout.js` and `js/momentum-energy-ledger.js` are
   published under `/js/` (the whole directory is a Quarto resource) but no page loads them. Is a page
   planned, or should they be excluded from the published resources?
3. `src/affine_control/golf_model.py:303-311` (outside this slice): `modal_stiffness` squares
   `modal_frequencies = (40.0, 120.0)` directly. If those are in Hz, a `(2π)²` factor is missing; if they are
   rad/s, 40 rad/s (6.4 Hz) is a plausible first shaft mode and the name should say so. The owning slice
   should confirm the unit.
4. `js/swing-viewer.js` shows per-link "input share" computed as
   `|Σ input| / (|Σ drift| + |Σ input|)`. That is a ratio of magnitudes, not an additive partition; the
   site's own doctrine elsewhere says such shares are metric-dependent. Is the readout label acceptable as
   it stands?
5. Does the merge queue for this repository actually require `quality-gate` on `merge_group`? AD-K-05 is
   rated Medium on the assumption that it does (the workflow triggers on `merge_group` and the fleet rules
   say so); if a repository setting allows direct merges, AD-K-05 becomes High.
6. Quarto's behaviour for an unresolved `@eq-` reference on a website (AD-K-03) was not observed here
   because Quarto is not installed in the audit sandbox; the claim rests on the gate's own description of
   the failure mode and on per-document cross-reference resolution in website projects. A single
   `quarto render articles/theory-part1.qmd --to html` and a search of the output for
   `eq-pendulum_flex_block` settles it.

---

`<audit-workdir>` was a temporary directory. Only the scripts and output that an issue cites were kept; they are in [evidence/AD-K](../evidence/AD-K/).
