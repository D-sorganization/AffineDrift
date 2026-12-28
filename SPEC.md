# SPEC.md — Repository Specification Document

Last-Updated: 2026-09-03T09:00:00Z

## 1. Identity

| Field                   | Value                                            |
| ----------------------- | ------------------------------------------------ |
| **Repository Name**     | `AffineDrift`                                    |
| **GitHub URL**          | `https://github.com/D-sorganization/AffineDrift` |
| **Owner**               | D-sorganization                                  |
| **Primary Language(s)** | Python 3.12, JavaScript ES6+, Quarto             |
| **License**             | MIT                                              |
| **Current Version**     | 1.0.9                                            |
| **Spec Version**        | 1.0.300                                          |
| **Last Spec Update**    | 2026-10-03                                       |

## 2. Purpose & Mission

AffineDrift is a research platform that explores golf swing biomechanics through the lens of affine control theory. The project combines rigorous mathematical modeling with interactive educational content, publishing research-quality materials via a Quarto-based website hosted on GitHub Pages. It demonstrates how differential dynamic programming and iterative linear-quadratic regulation (iLQR) can optimize swing trajectories, while serving as an educational bridge between control theory and biomechanics for the broader scientific community.

## 3. Goals & Non-Goals

### Goals

- Model golf swings as affine controllable systems with mathematical rigor, enabling trajectory optimization via iLQR.
- Publish research-quality educational content via Quarto website (AffineDrift.com) on GitHub Pages with revision-bound route validation.
- Model golf-ball flight with velocity-dependent drag and spin-dependent Magnus lift using standard aerodynamic formulations.
- Maintain property-based testing (Hypothesis) and test coverage at or above the single floor declared in `pyproject.toml` (`[tool.coverage.report] fail_under`, currently 75%) across all critical modules.
- Present planar models within a declared model ladder; withhold quantitative 2D-to-3D claims without governed comparative datasets.
- Maintain mechanical-claim contracts keeping generalized torque distinct from power, energy, tissue load, and muscle force.
- Maintain normative induced-acceleration attribution records declaring model, coordinates, frame, contact constraints, and identifiability.
- Require executable ZTCF results to carry versioned, fail-closed intervention records freezing model authority and boundary states.
- Maintain schema-validated scientific trust panels binding accessible summaries to bounded claims, falsifiers, and uncertainty.
- Maintain fail-closed Drift-Control Ratio (DCR) validation protocols and versioned claim/critique adjudication ledgers.
- Publish evidence-linked companions to the proximal-distal technical treatment with explicit model and hypothesis boundaries.
- Pin upstream momentum-transfer agendas, timing-policy viability, and typed-slack identifiability evidence to immutable upstream commits.
- Maintain textbook bibliographies, citation integrity, and consistent algorithm notation across the series.
- Keep long-form mechanics and paired textbook arguments consistent about inverse dynamics, constraint reactions, impedance, finite-horizon control, and impact vector geometry; bind numerical examples to independently checked identities and distinguish model predictions from human evidence.
- Publish technology overviews covering launch-monitor qualification, force measurement, and markerless motion capture.
- Enforce strict repository root hygiene with an explicit allowlist gating pull requests.

### Non-Goals

- Not a production game engine (QuatEngine serves that purpose).
- Not a real-time physics simulator (UpstreamDrift provides real-time simulation).
- Not a general-purpose mathematics library.

## 4. Architecture Overview

### System Context

AffineDrift operates as an educational and publication platform within the D-sorganization fleet. Its site build and local solvers have no runtime or import dependency on external game engines. Cross-repository publications maintain a governed evidence dependency: UpstreamDrift owns executable models, scientific claims, and release records, while AffineDrift publishes explanatory and immutable projections from exact protected provider revisions. AffineDrift acts as an immutable companion consumer (`src/affine_control/programming_companion/`), validating schemas and manifests published by upstream fleet repositories without arbitrary runtime imports.

### Markerless Mocap Publication Boundary

AffineDrift owns public pedagogy, sanitized visualization, compatibility reporting, and immutable evidence projection for the cross-repository markerless mocap program. It does not own or import camera capture, synchronization, calibration, pose inference, reconstruction, or session orchestration runtime.

The versioned `affinedrift/mocap-publication-projection/v1` contract accepts only qualified Tools or UpstreamDrift releases pinned by commit and SHA-256. The executable verifier rejects moving branch links, raw video, PII, secrets, incompatible licenses, unqualified claims, and missing artifacts.

### Markerless Mocap Camera Evidence Registry

`data/markerless_mocap/camera_evidence_registry_v1.json` is the canonical AffineDrift camera-selection evidence surface. The strict `affinedrift/mocap-camera-evidence-registry/v1` schema requires dated primary sources, explicit evidence classes, review expiry, and default-deny procurement.

The public guide at `articles/markerless-mocap-camera-selection.qmd` records shop evaluations for cameras (FLIR BFS-U3-16S2C-CS, Basler a2A1920-160ucBAS, Allied Vision Alvium, LUCID Triton2, ZED X One GS) scoped strictly to camera bodies. Tools owns camera adapters; UpstreamDrift owns physical qualification and operator workflows.

### Module Map

```
AffineDrift/
├── src/
│   ├── affine_control/          # Swing optimization, control algorithms, companion consumer
│   ├── core/                    # Constants, contracts (DbC), optimizers (iLQR), protocols
│   ├── tangent_models/          # Tangent space and hyperplane mathematical methods
│   ├── golf_simulation/         # Ball flight, clubs, course, putting, terrain simulation
│   └── tools/                   # CI/CD utilities, site health, and code quality checkers
├── scripts/                     # Content gates, validators, generators, and CI scripts
├── articles/                    # Research articles, Quarto (.qmd), and LaTeX source books
├── books/                       # Comprehensive textbook projects
├── content/                     # Supplementary publication materials and presentations
├── models/                      # Quarto model pages and generated programming catalogs
├── critiques/                   # Falsification ledgers, scientific critiques, and peer review
├── reports/                     # Claim audit reports and verification summaries
├── resources/                   # Interactive simulations, bibliography viewer, learning paths
├── schemas/                     # Strict JSON schemas for contracts, manifests, and registries
├── references/                  # Canonical BibTeX bibliography databases
├── tests/                       # Pytest, Jest, and Playwright test suites
├── css/                         # Canonical stylesheets (CSS budget enforced)
├── docs/                        # Quarto rendered output directory (built at deploy time)
├── config/                      # Quality budgets, terminology baselines, tree parity
└── .github/workflows/           # 12 active CI/CD and governance workflows
```

### Key Components

| Component             | Location                                    | Purpose                                                                |
| --------------------- | ------------------------------------------- | ---------------------------------------------------------------------- |
| Swing Optimizer       | `src/affine_control/swing_optimizer.py`     | iLQR-based trajectory optimization for golf swings                     |
| DDP Mock              | `src/affine_control/ddp.py`                 | DDP mock placeholder; iLQR is the active optimizer                     |
| Companion Consumer    | `src/affine_control/programming_companion/` | Immutable consumer for upstream companion packages and manifests       |
| Core Optimizers       | `src/core/optimizers/`                      | iLQR solver implementations (`ilqr_solver.py`, `optimizer_factory.py`) |
| Design Contracts      | `src/core/contracts/`                       | Design-by-contract assertions (`definitions.py`, `validators.py`)      |
| Golf Simulation       | `src/golf_simulation/`                      | Aerodynamic ball flight, clubs, course, terrain, and putting physics   |
| Tangent Models        | `src/tangent_models/`                       | Tangent space and hyperplane mathematical abstractions                 |
| Root Hygiene Checker  | `scripts/check_root_hygiene.py`             | Validates root allowlist and blocks untracked/stray clutter            |
| Site Health Monitor   | `src/tools/check_site_health.py`            | Automated website health and performance checks                        |
| Code Quality Analyzer | `src/tools/code_quality_check.py`           | AST-based Python code quality analysis                                 |
| Rotation Converter    | `js/rotation-converter.js`                  | Interactive 3D rotation visualization and converter                    |

## 5. Desired Functionality

### Core Features

| #   | Feature                                 | Status | Description                                                                                                                                                                                                                                                                  |
| --- | --------------------------------------- | ------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| F1  | Quarto Website Rendering and Deployment | ✅     | Renders Quarto markdown (.qmd) and LaTeX into static HTML/PDF; deploys to GitHub Pages.                                                                                                                                                                                      |
| F2  | Affine Control Theory Swing Optimizer   | ✅     | Implements iLQR solver with backward pass, regularization, and line search.                                                                                                                                                                                                  |
| F3  | Tangent Space and Hyperplane Models     | ✅     | Mathematical models for tangent space methods with educational examples.                                                                                                                                                                                                     |
| F4  | Interactive JavaScript Visualizations   | ✅     | Rotation converter, search interface, and mathematical visualization components.                                                                                                                                                                                             |
| F5  | Mathematical Notation Rendering         | ✅     | MathJax and KaTeX support for rendering LaTeX equations in web content.                                                                                                                                                                                                      |
| F6  | Property-Based Testing with Hypothesis  | ✅     | Property-based testing for physics and numerical solvers across parameter spaces.                                                                                                                                                                                            |
| F7  | CSS Budget Enforcement                  | ✅     | Automated CI enforcement of stylesheet size limits to maintain performance.                                                                                                                                                                                                  |
| F8  | Mirror Validation                       | ✅     | Ensures duplicate stylesheets and assets match canonical versions across the codebase.                                                                                                                                                                                       |
| F9  | GitHub Actions Automation               | ✅     | 12 production workflows with third-party actions pinned to immutable commit SHAs.                                                                                                                                                                                            |
| F10 | Progressive Web App Support             | ✅     | Service worker and web manifest for offline access and installability.                                                                                                                                                                                                       |
| F11 | Textbook Compilation Pipeline           | ✅     | Compiles LaTeX books with latexmk, strict error stops, and page-count floors.                                                                                                                                                                                                |
| F12 | Textbook Claim Guardrail                | ✅     | CI blocks unsupported quantitative claims in textbook content without citations.                                                                                                                                                                                             |
| F13 | PR Site Build & Dependency Audit        | ✅     | Checks coverage, runs `pip-audit`, validates sitemap, and executes Playwright smoke tests.                                                                                                                                                                                   |
| F14 | Bibliography Duplicate-Alias Guardrail  | ✅     | Reference-integrity tests require duplicate bibliography records to carry compatibility notes.                                                                                                                                                                               |
| F15 | Bibliography Synchronization            | ✅     | Synchronizes chapter-level citations with shared references in `references/affine-drift.bib`.                                                                                                                                                                                |
| F16 | Citation Resolution Guardrail           | ✅     | CI validates that all QMD citation keys map to known entries in configured .bib files.                                                                                                                                                                                       |
| F17 | Textbook Algorithm Convention Sharing   | ✅     | Shared algorithm and pseudocode style macros across textbook volumes.                                                                                                                                                                                                        |
| F18 | Verified Container Build Inputs         | ✅     | Pins Python base image, verifies Quarto checksum, and generates build provenance records.                                                                                                                                                                                    |
| F19 | Script CLI Output Contracts             | ✅     | Maintenance scripts route terminal output through `scripts/cli_output.py`.                                                                                                                                                                                                   |
| F20 | Stimpmeter-Calibrated Putting Physics   | ✅     | Putting roll simulation sharing USGA Stimpmeter deceleration models.                                                                                                                                                                                                         |
| F21 | Opt-In Performance Benchmark Suite      | ✅     | `benchmarks/` provides pytest-benchmark timing checks for stable computational paths.                                                                                                                                                                                        |
| F22 | Distributed Review Guard                | ✅     | `block-self-merge.yml` blocks PR authors from self-approving changes.                                                                                                                                                                                                        |
| F23 | Programming Companion Consumer          | ✅     | Validates and pins immutable upstream companion packages and manifests from UpstreamDrift.                                                                                                                                                                                   |
| F24 | Software Freshness Dashboard            | ✅     | `data/companion/pins.json` + generated `/models/programming/freshness.html`; every UpstreamDrift SHA linked from the site is reconciled by `scripts/check_companion_pins.py`, which respects `_quarto.yml` render exclusions and resolves include partials to the rendered pages that publish them (#4027, #4123, #4142, #4145). |
| F24 | Scientific Claim-Audit Inventory        | ✅     | Governed route classification, digest binding, and audit reports for all public claims.                                                                                                                                                                                      |
| F25 | Repository Root Hygiene Enforcement     | ✅     | CI quality gate (`scripts/check_root_hygiene.py`) enforces strict root allowlist.                                                                                                                                                                                            |

## 6. Data & Configuration

### Reader Entry and Publication Metadata

- The homepage offers one primary **Start Here** action and a curated **Featured Reading** list without duplicate book entries. Existing `latest` and `books` anchors remain valid.
- Start Here offers three goal-based paths before linking to all specialist reading plans.
- Both entry and reference pages include `_includes/generated/publication-states.qmd`, generated by `python3 -m scripts.generate_publication_states` from `config/maturity.yml`. The freshness test rejects stale definitions; no independent copy is maintained.
- Article prerequisite routes resolve to authored page titles. Metadata links accept web URLs, site-root routes, or fragments; unsafe targets remain plain text. Publication dates already shown by Quarto are not repeated in the metadata card. Unknown dates remain explicitly unverified.
- Navigation pages opt out of Google Scholar exports; scholarly article exports remain enabled. Browser tests enforce document-size limits in addition to the existing runtime budgets, and verify entry paths, metadata, keyboard access, and accessibility on desktop and mobile.

### Input & Output Data

- **Input**: Swing trajectories (YAML/JSON), Quarto Markdown (.qmd), LaTeX book sources (.tex), configuration parameters (`_quarto.yml`).
- **Output**: Optimized swing trajectories (NumPy/JSON), static website (HTML/CSS/JS in the git-ignored `_site/` build output), test and coverage reports (`coverage.xml`), claim-audit reports.

### Configuration

- **Quarto** (`_quarto.yml`): Output directory `docs`, theme, navigation dropdowns (`Read`, `Technology`, `Build`, `Connect`), MathJax/KaTeX configuration.
- **Python** (`pyproject.toml`): Python 3.12, 100-character line length (Black), Ruff lint rules, Mypy type-checking, pytest configuration.
- **Root Allowlist** (`scripts/check_root_hygiene.py`): Enforces allowed files and directories in repository root.

## 7. Testing Specification

### Strategy & Requirements

AffineDrift follows a test pyramid: fast unit tests, integration tests, property-based tests (Hypothesis), JavaScript tests (Jest), and browser end-to-end tests (Playwright).

- Minimum `src/` coverage: the `pyproject.toml` `fail_under` floor (75%; measured 92.6% on 2026-09-03), enforced by `pytest --cov=src` — no CLI ever restates the number (#4126).
- Critical physics and optimization modules maintain >=70% coverage.
- Code quality gates: `ruff check .`, `black --check --line-length 100 .`, `mypy .`.

### Required Scenarios

- [x] iLQR solver converges and produces lower-cost trajectories than zero-control rollout.
- [x] Quarto website renders without build errors and passes title, math, and cross-reference checks.
- [x] CSS budgets and stylesheet mirror parity pass validation.
- [x] Website citations resolve against configured BibTeX files.
- [x] Playwright smoke tests pass on desktop and mobile viewports.
- [x] Programming companion consumer validates manifests and rejects conflicting/unverified packages.
- [x] The active pin is the committed companion snapshot (`data/companion/active-lock.json` names `data/companion/snapshots/<id>/`, not an expiring GitHub Actions artifact; `acquisition.json` records that durable path). `python -m scripts.install_programming_companion --verify` checks the pin from a clean checkout. `models/programming/*` regenerate from that snapshot, never from the fixture, while a pin exists.
- [x] Root hygiene allowlist passes with zero untracked or forbidden artifacts.

## 8. Quality Standards

- **Code Quality Tools**: Ruff (linting), Black (formatting at 100 chars), Mypy (type checking), Pytest (testing), Jest (JS), Playwright (E2E).
- **Design Principles**: Test-Driven Development (TDD), Design by Contract (DbC), Don't Repeat Yourself (DRY), Law of Demeter (LoD).
- **Logging**: Use `logging` in `src/`. `print()` is forbidden in application code.

## 9. Dependencies

- Quarto 1.8.26, pinned once in `.quarto-version` (CI, deploy-website.yml, and the Dockerfile read it; #4126).

- **Runtime**: `numpy>=2.0.0`, `scipy>=1.14.0`, `matplotlib>=3.9.0`, `pydantic>=2.8.0`, `PyYAML>=6.0.1`, `requests>=2.32.0`, `beautifulsoup4>=4.12.0`.
- **Development**: `pytest>=9.0.3,<9.2.0` (9.2.0 breaks pytest-benchmark 5.3.0 and nested `pytest.approx`), `pytest-cov>=5.0.0`, `hypothesis>=6.100.0`, `ruff>=0.5.0`, `black>=24.0.0`, `mypy>=1.10.0`.
- **Fleet Dependencies**: UpstreamDrift (governed evidence provider for executable models, companion manifests, and benchmark releases).

## 10. Deployment & Operations

### Build & Test Commands

```bash
# Lint and format checks
ruff check .
black --check --line-length 100 .
mypy src/ scripts/

# Run tests and root hygiene
pytest tests/ --cov=src
python scripts/check_root_hygiene.py

# Render Quarto website
quarto render
```

### Build Artifacts

Static website in `_site/`, public site manifest (`_site/public-site-manifest.json`), coverage report (`coverage.xml`), and claim-audit inventory reports.

## 11. Roadmap & Open Issues

- **Active Development**: Maintain coverage above the `pyproject.toml` floor, refine affine swing optimization models, expand educational textbook materials.
- **Current Priorities**: Complete programming companion consumer integration (#4022-#4030), maintain root hygiene allowlists (#4128).
- **Known Boundaries**: Real-time simulation is delegated to UpstreamDrift; DDP backward pass is a gated mock; markerless mocap runtime capture is external.

## 12. Change Log

Rows are keyed by pull request, not by a serial spec version: `| YYYY-MM-DD | #<pr> | summary |`. Add exactly one row for your own pull request and do not renumber anybody else's; the `Spec Version` field in section 1 is bumped at release time by `scripts/bump_spec_version.py`, never by an individual pull request. See [Repository_Management#1520](https://github.com/D-sorganization/Repository_Management/issues/1520).

The `Archived entry (spec X.Y.Z)` paragraphs below are frozen: they are the pre-#1520 serial-versioned narrative entries, kept verbatim for traceability. Do not add new ones — new detail goes in the row summary or the pull request.

| Date       | PR    | Changes    |
| ---------- | ----- | ---------- |
| 2026-12-28 | #6405 | Publish the Directional Torque Authority Stage-1 theory article and companion bibliography, gate the prose to the preregistered unavailable status, and register the route in the claim-audit inventory. |
| 2026-12-28 | #6403 | Publish the machine-readable Stage-1 preregistration for the Directional Torque Authority track: a digest-pinned thresholds file (geometric moment-arm null with null-result policy, held-out swing split, S_j pulse tolerances, contact-switch and missing-impact exclusions, pre-declared dead-zone fraction) plus a fail-closed Stage-2 ancestry gate that refuses publication until protocol_revision is an ancestor of every registered real-swing UpstreamDrift revision. Contracts live under data/research_protocols/directional_torque_authority/ so the review-bound datasets catalog stays byte-identical. Theory article and bibliography remain in a follow-up slice. |
| 2026-12-27 | #6396 | Warning-only documentation-sprawl audit, agent search exclusions and reversible superseded markers for the doc-sprawl pilot |
| 2026-12-27 | #6397 | Add live ignore-safety guard and Design-by-Contract validation to scripts/check_doc_sprawl.py |
| 2026-12-27 | #6369 | Cleared both pre-push reds that blocked every origin/main sync: the MORAD ingest CLI now reports through logging (no-print-in-src green on shipped content, pinned by a config-driven scan test), and .gitattributes pins *.xml eol=lf plus *.npz binary so bound claim-audit digests are host-stable (pinned by a ledger-driven EOL test). |
| 2026-12-27 | #6367 | Recompute wall-free #5911 ledger operators from plant in rollout_ledger_conservation |
| 2026-12-27 | #6363 | Scale the #5911 ledger acceleration-closure bounds with each row's largest acceleration (Python gates and browser), so correct high-load bundles are no longer refused |
| 2026-12-27 | #6357 | Share one probe timeout for live UpstreamDrift link checks, mark the live probes requires_network, and run the remote checks on the weekly link-checker schedule. |
| 2026-12-27 | #6356 | Bound live remote fetches in upstream-link checks: stop after 5 consecutive transient failures, fetch duplicates once, and gate live tests behind AFFINEDRIFT_LIVE_REMOTE_TESTS=1 |
| 2026-12-27 | #6377 | Pin multiline plain-scalar continuation refusals in _reject_published_spans and document parse_frontmatter_flags listing scope (#6354) |
| 2026-12-27 | #6378 | Harden _reject_published_spans against multiline plain-scalar continuations (including non-ASCII Unicode whitespace) and document parse_frontmatter_flags listing scope (#6354) |
| 2026-12-27 | #6341 | Added the mid-span frozen-reaction probe harness and tests pinning the #6346 verifier fix |
| 2026-12-27 | #6344 | Accept honest mid-span frozen-reaction switches and fine time grids in the rollout work-energy verifier: held work is exact, quadrature weights are origin-independent, and P_ext must match the held reaction |
| 2026-12-27 | #6346 | Accept honest mid-span frozen-reaction switches in the rollout ledger verifier by rebuilding the held reaction from the plant and switch state, and refuse any P_ext that disagrees with it |
| 2026-12-27 | #6324 | fix(alpha-war): reject quoted draft/listing bools in frontmatter parser (#6310) |
| 2026-12-27 | #6307 | Port verdict-level test depth from superseded #6125 to the shared-oracle unpublished guard |
| 2026-12-27 | #6309 | Port #6125's unpublished-guard test depth onto main's shared Quarto oracle delegation: 108 vectors pinning oracle agreement, divergence-pinned glob shapes, live sitemap-escape answers, taint refusals, frontmatter strictness; Refs #6305 without closing (retirement half open). |
| 2026-12-27 | #6331 | quarto_unpublished frontmatter: BOM/CRLF handling, column-0 closing fence (---/...), empty-vs-absent block distinction, duplicate-key and non-finite refusals, pinned by tests/test_alpha_war_quarto_frontmatter_6303.py (Refs #6303) |
| 2026-12-27 | #6299 | Reconcile the DL-#5917 and DL-#6039 change fragments so collation no longer creates a shipped entry that a later fragment tries to reopen |
| 2026-12-27 | #6302 | Alpha War unpublished guard delegates to shared quarto_render_scope oracle, keeping only the taint flow check |
| 2026-12-27 | #6294 | Run the closes-link check from the default-branch script and report a missing checker explicitly |
| 2026-12-27 | #6295 | Pin the sitemap exec oracle's refusal of a symlink inside its root that targets a script outside it. |
| 2026-12-27 | #6288 | Run PR Body Lint on pull_request so it can start; update the trust-boundary test |
| 2026-12-27 | #6286 | Sitemap exec oracle refuses scripts outside its root, passes an allowlisted environment and pins the child cwd to the root. |
| 2026-12-27 | #6284 | Volume I Chapter 3 notebook links (Colab and GitHub) now open the measured superposition notebook merged in #6252 |
| 2026-12-27 | #6278 | Share one relative-path guard between the render-glob and bib-path checks and reject render globs Path.glob cannot parse |
| 2026-12-27 | #6370 | Wire approval-gated episode rendering and stored audio/log verification into scripts/podcast/generate_episode.py via src/tools/podcast/episode_render.py; fail closed on missing/stale reviews, unconfigured TTS provider, or forged render logs and audio files. Concrete Gemini TTS provider binding, R2 upload, store submission and flipping ep001 to approved remain open on #6275. |
| 2026-12-27 | #6279 | Verify hosted podcast audio (HTTPS, byte ranges, exact length) before the site deploys |
| 2026-12-27 | #6359 | Route podcast R2 audio verification through one shared probe and refuse duplicate lesson ids |
| 2026-12-27 | #6394 | Publish the daily podcast on its own clock: deploy-website.yml now also triggers on a daily schedule, because the feed withholds episodes dated after the build day and main can stay untouched for days, and a new podcast-queue job runs scripts/podcast/check_queue.py after the site deploys so a thinning pre-reviewed queue turns the run red without holding back the episode that is due today. release_queue.releases_started makes the runway obligation start at the first approval, and check_queue refuses a negative or non-integer --min-days. Live R2 provisioning, flipping ep001 to approved and store submission remain open on #6275. |
| 2026-12-27 | #6353 | Publish and read episode render logs past transient Windows file locks |
| 2026-12-27 | #6300 | Release queued podcast episodes one per day in alternating series: the deployed feed withholds future-dated episodes, and scripts/podcast/check_queue.py reports whether a week is queued. |
| 2026-12-27 | #6381 | Add immutable Cloudflare R2 SigV4 MP3 uploader (src/tools/podcast/r2_upload.py) and verified-render CLI (scripts/podcast/upload_episode.py) with post-upload byte-range verification via verify_hosted_audio. Concrete Gemini TTS provider binding, live R2 bucket provisioning, store submission and flipping ep001 to approved remain open on #6275. |
| 2026-12-27 | #6345 | Podcast passage binding refuses regions it cannot classify (nested code fences, comments opening after inline code) and no longer quotes mid-document YAML metadata blocks |
| 2026-12-27 | #6304 | Gate the reviewable two-host podcast episode script: src/tools/podcast/episode_script.py enforces alternating two-host dialogue, spoken-form cues for acronyms, identifiers, digit-letter mixes, math symbols and a listed set of units, single-line rendered fields, a cited allowlisted source per claim, one objective and one recall question, and a deterministic review render; scripts/podcast/generate_episode.py renders or freshness-checks it. Gemini drafting, multi-speaker TTS render with cost logging, pages/podcast.qmd player and store submission remain open on #6275. |
| 2026-12-27 | #6373 | Extract passage-level claim candidates from the allowlisted articles, refusing markdown, TeX, Quarto cross-reference and emphasis markup; the candidate's own underscore inside an identifier is still quoted |
| 2026-12-27 | #6398 | Enforce the multi-speaker clause of deliverable 1 in tts_render._valid_voices: two hosts routed to one TTS voice is refused instead of rendering an episode that sounds like a single narrator while every record still claims two hosts. The voice map is checked at the one shared chokepoint used by render_episode, verify_render_log, episode_render.RenderOptions and render_log_store.verify_stored_render_log, so scripts/podcast/generate_episode.py --render, --verify-render and scripts/podcast/upload_episode.py all fail before any paid provider call, and case or whitespace variants of one prebuilt voice name such as Kore and kore count as the same voice. Live R2 provisioning, flipping ep001 to approved and store submission remain open on #6275. |
| 2026-12-27 | #6388 | Add src/tools/podcast/script_draft.py and --draft mode in scripts/podcast/generate_episode.py so extracted allowlisted claims flow through an injected ScriptDrafter provider seam into a validated, passage-bound two-host script YAML and review markdown; verify_drafted_script recomputes claim grounding, pronunciation-cue gating, passage binding, and review freshness from disk. Concrete Gemini drafter/TTS bindings, live R2 provisioning, store submission, and flipping ep001 to approved remain open on #6275. |
| 2026-12-27 | #6387 | Bind the concrete Gemini multi-speaker TTS provider to the podcast render seam: src/tools/podcast/gemini_tts.py sends one generateContent request per approved turn in that host's prebuilt voice (120 s timeout), recomputes cost from both promptTokenCount and candidatesTokenCount against declared input and output USD prices per million tokens, refuses any reply missing usage or token counts, never retries a request timeout because the audio may already be billed, and decodes real Gemini audio/L16 PCM or audio/wav replies into publishable MP3 frames via the tested src/tools/podcast/audio_transcode.py transcoder seam, naming the amount already billed when a decode or encode fails after payment; the ffmpeg command now carries -id3v2_version 0 and an ID3v2-prefixed encoder output is refused so consecutive turns concatenate as headerless MP3 frames; scripts/podcast/generate_episode.py --render builds the provider from GEMINI_API_KEY, GEMINI_TTS_MODEL, GEMINI_TTS_INPUT_USD_PER_MTOKEN, and GEMINI_TTS_OUTPUT_USD_PER_MTOKEN, fails fast before spending if ffmpeg is absent or the environment is half-configured, and never echoes keys or response bodies. Live rendering of ep001, R2 bucket provisioning and store submission remain open on #6275. |
| 2026-12-27 | #6332 | Bind podcast script claims to verbatim passages of their allowlisted article sources |
| 2026-12-27 | #6392 | Bind the concrete Gemini script-drafter provider (src/tools/podcast/gemini_draft.py) to the ScriptDrafter seam in scripts/podcast/generate_episode.py --draft, validating environment config, hiding API keys from repr/URLs/errors, refusing malformed/truncated replies, and documenting GEMINI_SCRIPT_MODEL in .env.example. |
| 2026-12-27 | #6325 | Publish the feed-driven podcast web player: pages/podcast.qmd renders the episode list from podcast/feed.xml at read time and js/podcast-player.js refuses every record the feed builder refuses (non-https audio, a non-audio/mpeg type, a byte length that is not a canonical positive integer within the safe-integer range, a repeated guid, an item with zero or two enclosures), so no episode is authored on the page; the page ships a subscribe path for readers without JavaScript. Store submission to Apple Podcasts Connect and Spotify, and the hosted R2 audio itself, remain open on #6275. |
| 2026-12-27 | #6338 | Add src/tools/podcast/render_log_store.py so an approved episode's cost/retry RenderLog is written as deterministic JSON and read back only through boundary validation (bool is not an int, NaN/Infinity refused, indices run 1..n, no missing or extra keys); verify_stored_render_log recomputes the verdict from the script and host voices via tts_render.verify_render_log, so a forged record with a wrong voice, spoken text, identity, index or a total that disagrees with its segments fails closed. Per-segment cost and byte count remain unverified provider data. Gemini provider binding, R2 upload, store submission and flipping ep001 to approved remain open on #6275. |
| 2026-12-27 | #6322 | Render approved two-host podcast scripts to MP3-ready audio chunks with a per-episode cost/retry log: src/tools/podcast/tts_render.py applies pronunciation cues longest-first, routes each turn to its host voice through an injected synthesizer, retries transient provider failures a bounded number of times, and verify_render_log rejects a wrong voice, index or spoken text and totals that disagree with their segments (per-segment cost and byte count are provider data and are not independently verified). A concrete Gemini provider binding, pages/podcast.qmd player, R2 publishing and store submission remain open on #6275. |
| 2026-12-27 | #6289 | Add the podcast episode manifest, its JSON Schema, and a deterministic RSS 2.0 + Apple Podcasts feed builder; only approved episodes with hosted audio render, every source must pass the public allowlist, and rebuilds are byte-identical. |
| 2026-12-27 | #6276 | Add the fail-closed public source allowlist for the podcast pipeline |
| 2026-12-27 | #6273 | Add Coit PGA strokes-gained and golf course layouts Zenodo preview datasets (#6272) |
| 2026-12-27 | #6296 | Add typed Quarto frontmatter YAML errors so malformed later metadata blocks raise instead of being skipped |
| 2026-12-27 | #6271 | Pin every #5923 width-budget guard to CPU time by re-running each one under a stalled wall clock |
| 2026-12-27 | #6266 | Time the #5923 width-budget tests in CPU time so runner stalls no longer evict PRs from the merge queue |
| 2026-12-27 | #6260 | Declare all seventeen authors of the seth2018opensim OpenSim overview paper in references/affine-drift.bib, add Joy P. Ku between Michael A. Sherman and Scott L. Delp, and re-sign the neural-timing-feedback claim-audit review whose bib evidence moved |
| 2026-12-27 | #6257 | Declare the pinned matplotlib build the core-theory figure freshness gate is reproducible on, attribute mismatches on other builds to build drift, and raise the pyproject floor to the pin |
| 2026-12-27 | #6263 | Run the bibliography author- and citation-parity gates in CI so a published value the sources do not declare fails the build (AD-L-04) |
| 2026-12-27 | #6267 | Retire the fabricated block2007control book that no catalogue holds, after Crossref, OpenLibrary and OpenAlex lookups (AD-L-01) |
| 2026-12-27 | #6261 | declare every published citation field of the shared bibliography records in its source and gate citation parity (AD-L-04) |
| 2026-12-27 | #6258 | declare every published bibliography author list in its source and gate author parity (AD-L-04) |
| 2026-12-27 | #6297 | Declare 31 published bibliography records in data/bibliography.yaml after matching each DOI against Crossref, and test that published DOI records have a source (AD-L-04) |
| 2026-12-27 | #6254 | Aligned the public bibliography with verified sources (AD-L-01/AD-L-04): removed 11 CrossRef-unmatched entries, corrected 5 to their verified DOI records, fixed 2 invented author lists, and shrank both quality budgets. |
| 2026-12-27 | #6252 | Vol1 Ch3 notebook measures the real superposition residuals by RK4 instead of plotting a polynomial; core-theory figures are checked against their pinned series and --check detects stale SVGs |
| 2026-12-27 | #6249 | Scale the drift-control sandbox club's centre-of-mass distance and inertia with the club length and mass sliders, reject a COM beyond the tip, and pin the geometry corners in the parity fixture. |
| 2026-12-27 | #6246 | Check ZTCF drift and total acceleration against an independent constrained block solve so reversed or scaled drift fails |
| 2026-12-27 | #6256 | Bound the null-space ZTCF invariance residual relative to the load scale so valid large-load systems pass |
| 2026-12-27 | #6248 | Reconcile #6243 with the staleness gate already merged in #6247: a refreshed digest marks the route review stale and --check fails until the route is reviewed again |
| 2026-12-27 | #6247 | A claim-audit digest refresh no longer launders the review it invalidated: a signed review whose evidence bytes moved is marked review_state=stale, the inventory gate fails while it is, and refreshing again cannot clear it. |
| 2026-12-27 | #6250 | Expire pip-audit exceptions on their expiry date and require the ledger's advisory to be the GHSA id its url names |
| 2026-12-27 | #6240 | Carry the unfixed Pillow CVE as one documented, expiring pip-audit exception so the blocking dependency audit stops reddening every branch |
| 2026-12-27 | #6383 | make security now audits requirements.txt through the pip-audit exception ledger, and a guard test refuses any audit entry point that bypasses it |
| 2026-12-27 | #6281 | Expire the Pillow CVE-2026-137940 pip-audit exception on 2027-01-04, matching the other fleet waivers |
| 2026-12-27 | #6235 | Bind citation registry symbol source_anchor to upstream_sha and reject inverted line ranges |
| 2026-12-27 | #6227 | Regenerate requirements-docker.lock and refresh the pypdf pin assertion for the weekly-deps bump |
| 2026-12-27 | #6230 | Pin every payload-bound validator with a non-vacuous table and refuse a cycle before charging the node budget, so cycle refusals stay distinguishable from width refusals. |
| 2026-12-27 | #6226 | Cap _reject_bool nesting depth at 100 to prevent raw RecursionError on cyclic or deeply nested inputs (F1) and use atan2 plus canonical largest-magnitude component positive sign extraction at 180 deg in _helical_axial_deg (F2) (Refs #5408) |
| 2026-12-27 | #6221 | Seed the collate-changes Python tool cache from the runner cache and announce incomplete seeds (#6222) |
| 2026-12-27 | #6220 | Pin that a shared-diamond evidence-ledger payload is charged linearly against MAX_PAYLOAD_NODES, so revisited nodes cannot multiply the walk's total visits. |
| 2026-12-27 | #6231 | Require citation-registry symbol provenance and bound the container walk node budget |
| 2026-12-27 | #6228 | Pin citation parity rule codes (undefined symbol, equation id drift, unit drift, path escape) with valid controls |
| 2026-12-27 | #6311 | Close self-returning helper residuals (alias, rebind-to-copy, cyclic, typed depth contract) in the Alpha War sitemap guard |
| 2026-12-27 | #6229 | Replace the file-local AST sitemap guard in src/tools/quarto_render_scope.sitemap_content_dirs with an exec oracle: single-literal bodies stay static, everything else runs in an isolated interpreter so all six mutation escapes (map-of-append, lambda arg, functools.reduce, instance attr, setattr, imported mutator) plus augassign/append/rebind/alias now report the import-time dirs and undecidable scripts fail closed; the oracle tags its answer with a per-call random nonce (secrets.token_hex) and accepts exactly one nonce line as the last non-empty output, refusing duplicates, trailing output and non-zero exits; the scanned script shares the interpreter, so deliberately hostile forgeries are out of scope (documented; #6211 rates them non-blocking) and the timeout error no longer echoes the runner source; 22 new tests. |
| 2026-12-27 | #6217 | Walk the evidence-ledger cycle/depth guard by abstract container interface so custom Sequence and Set payloads can no longer escape it, with an explicit MAX_PAYLOAD_NODES width budget that refuses over-wide caller containers instead of materialising them, a shared memoised twin whose recorded descendant depth is revalidated at every reuse so visit order cannot launder an over-deep path, one snapshot per caller container so a lazily produced or one-shot collection is never guarded on one read and consumed from another, a refusal of any array leaf whose member count exceeds the remaining node budget before its tuple exists so a wide array keeps exiting 2 instead of raising an uncaught MemoryError, and a separate MAX_PAYLOAD_MATERIALIZED_BYTES budget with identity memoisation so a binary leaf cannot dwarf its single counted node and one array referenced N times is copied once |
| 2026-12-27 | #6270 | Add ABC-based evidence-ledger payload cycle/depth guard (affine_control.evidence_ledger_payload) with TDD tests incl. custom Sequence/Mapping, DAG, depth, NaN/inf |
| 2026-12-27 | #6225 | Add repository anchor verifier (tgm_evidence_ledger_5923_anchors) for BibTeX line-range checks (quoted-brace aware), Quarto/sim registries with in-root render-glob rechecks and masked raw-text section reads, and caller-supplied chapter/page anchors failing closed with EXIT_CONTRACT_ERROR |
| 2026-12-27 | #6233 | Refuse an absolute _quarto.yml render glob in the #6209 anchor loader so a config the walker cannot honour fails closed with AnchorVerificationError (EXIT_CONTRACT_ERROR) instead of leaking pathlib NotImplementedError on Linux or silently matching nothing on Windows |
| 2026-12-27 | #6196 | Harden affine_control.so3_rotation_vector input coercion and angle unwrapping to fail closed with ValueError on nested booleans, non-real NumPy dtypes (timedelta64, datetime64, void, complex, object), cyclic sequences, and float64 step/accumulation overflow (#6195) |
| 2026-12-27 | #6179 | docs(proximal-distal): cite Baek (2026) Study 2 on kinematic-sequence method sensitivity beside Marsan (2019) |
| 2026-12-27 | #6375 | Wire pr-body-lint to the bounded event-payload closes-link CLI in report-only mode |
| 2026-12-27 | #6199 | Run report-only closes-link check on trusted base script only (#6174 slice 3074) |
| 2026-12-27 | #6202 | Reject verdict records missing a string reason in closes-link verifier |
| 2026-12-27 | #6380 | Bind github.event_name in pr-body-lint CLI and harden merge_group/exempt workflow tests |
| 2026-12-27 | #6389 | Close fail-open DbC gaps in closes-link event payload extraction and bound CLI event reads |
| 2026-12-27 | #6218 | Enforce Closes-link gate semantics: strip non-counting markdown, strict target grammar, closes-waiver label is the exemption (#6174); Resolve closes-link fences, code spans and comments positionally: blockquotes stripped before the scan so quoted markers cannot swallow later author prose, indented closers close, longer closer runs close, comment markers inside code spans stay inert (single left-to-right scan); a captured target list stops at the first non-target character so trailing prose cannot invalidate a valid link, the pinned target contract refuses a glued ascii suffix (#6174abc), and exactly one grammar decides a declaration: the leading target is the one bound to the keyword (GitHub documents KEYWORD reference, repeated in full per issue), so a list led by an invalid member never passes, while rejected members are reported only as a fixed reason code plus a count, never as their text |
| 2026-12-27 | #6183 | Adopt report-only closes-link check on feat/fix PRs (#6174 slice 2811) |
| 2026-12-27 | #6340 | Add the bounded DbC closes-link event adapter delegating to the shared checker on main, report-only (#6174 slice 3074); preparatory, not yet wired into pr-body-lint |
| 2026-12-27 | #6400 | Adds the #6174 closes-link adoption baseline measurer: a script that recomputes every merged-PR verdict through the one shared parser on main and reports the adoption rate the owner-gated flip-to-required step is waiting on. Measured on the 296 most recently merged PRs: 25.43% adopted (44 of 173 enforced), against the 75% target, and 106 enforced PRs carry Refs without the closes-waiver label - so flipping to required today would block most lanes. Report-only stays untouched; the measurer only advises. |
| 2026-12-27 | #6120 | Add off-plane angular momentum transfer and non-coplanar body-segment loss article, RK4 verification kernel, and TDD tests |
| 2026-12-27 | #6103 | Adopt Two-Schema Angular-Speed and Energy-Transfer Reporting Standard (src/core/two_schema_reporting.py, docs, tests) |
| 2026-12-27 | #6091 | Regenerate Docker lockfile and update pypdf version assertion for weekly-deps bump (#6091) |
| 2026-12-27 | #6085 | Integrate the wrist universal-joint numerical companion, ZTCF regime bounds and verified primary citations |
| 2026-12-27 | #6080 | Add DbC physical-realizability guards (PSD, triangle inequality, Steiner parallel-axis) for spatial inertia tensors, with failing-first pytest coverage |
| 2026-12-27 | #6072 | Correct the codemap docs/ description, map every tracked top-level directory, and test the map for drift |
| 2026-12-27 | #6045 | Trim redundant post-merge push-to-main reruns from ci-standard.yml (th_4a45cb84153f) |
| 2026-12-27 | #6041 | Add Fleet Critic review 2026-12-11: one-foot GRF plate overstatement, swing-phase contact scope, definitional zero-gravity/preload invariants (#6040) |
| 2026-12-27 | #6042 | Resolve the five P1 notation follow-ups from PR 6037: all-chapter POG heading, g_0 scalar gravity, real heading anchors, concrete-index forbidden patterns, and .tex/.qmd parity tests. |
| 2026-12-27 | #6048 | Anchor the Physics of Golf multibody notation heading and validate the registry rows against it |
| 2026-12-27 | #6038 | Center the branding banner, add the latest-release badge, add a short Code section linking UpstreamDrift as the companion engine, and link datasets from the reading table. |
| 2026-12-27 | #6034 | Add deterministic 1280x640 social preview and README banner generator |
| 2026-12-27 | #6022 | Mark 23 development-log entries shipped whose listed pull requests have all merged. |
| 2026-12-27 | #6154 | grf: two_foot_support_polygon hull so double-support CoP is gated against the combined foot region (Refs #5968) |
| 2026-12-27 | #6326 | GRF support-polygon validators refuse self-crossing polygons |
| 2026-12-27 | #6086 | GRF slice: re-derive the two-hand grip rank account and 6/5/3 closure ladder exactly in grip.py and split rank-deficient decoupling |
| 2026-12-27 | #6090 | GRF slice: re-derive the articulated lower-loop rank account and the full base-leg-trunk-arm direct sum exactly in lower_loop.py, replacing the generic-rank numerical check in the article ledger |
| 2026-12-27 | #6074 | GRF slice: re-derive @tbl-grf-foot-models exactly in contacts.py, pin each row to the article, and cross-link the module |
| 2026-12-27 | #6321 | GRF rank-bundle verifier requires the article to cite the bundle upstream commit |
| 2026-12-27 | #6318 | GRF rank-bundle verifier refuses a bundle that pins no input |
| 2026-12-27 | #6149 | add SHA-256-pinned GRF rank-test reproducibility bundle and ADR-0001 figure provenance gate |
| 2026-12-27 | #6315 | GRF rank bundle builds from the committed counts artifact and the verifier recomputes the one-sided verdict |
| 2026-12-27 | #6323 | GRF provenance gate checks blame, commit and raw-host UpstreamDrift links for a pinned commit |
| 2026-12-27 | #6061 | GRF slice: link the verification module and its artifacts from the article, cite article anchors from the module, and pin article/module/artifact agreement with cross-link invariant tests |
| 2026-12-27 | #6207 | Add a clean-room DbC verifier for the upper/lower closed-loop GRF decoupling contract: upfront type/cycle/finite gates, L5/S1 signal-boundary isolation, centroidal Newton-Euler GRF observability, a sampled grip-nullspace basis check with rank-verified declared coverage, a two-sided L/R split audit that pins opposed foot-wrench alternatives, partition-closure checks with scale-safe (max-abs pre-scaled) residual norms so no verdict is ever derived from an overflowed float64 norm, and width budgets that refuse an over-wide container from its own size before copying it so a cheap to declare input cannot escape the typed contract as a raw MemoryError (#5968 Band 2). |
| 2026-12-27 | #6330 | GRF headline table upper-loop column is pinned to the exact full-model count |
| 2026-12-27 | #6320 | GRF generator writes and commits a SHA-pinned rank bundle of the heel-lift contact maps |
| 2026-12-27 | #6374 | GRF gates unify bool/scalar validation and fail closed on wrench-split and polygon overflow |
| 2026-12-27 | #6313 | GRF gates refuse text-typed numbers and cap the CoP and wrench-split tolerances |
| 2026-12-27 | #6328 | GRF fixture selector table is re-derived exactly and pinned |
| 2026-12-27 | #6173 | grf: Coulomb friction-cone gate for ground wrenches, and a contract error instead of recursion for opaque scalar inputs (Refs #5968) |
| 2026-12-27 | #6155 | grf: check_wrench_split verifies the two-foot wrench sum and unilateral loading (Refs #5968) |
| 2026-12-27 | #6056 | GRF article Slice 1: one-sided checks and lead/trail detector asymmetry, phase-local count caveats, per-table evidence ledger without the internal panel ID, and compliance conditioning on measured kinematics |
| 2026-12-27 | #6169 | Document the double-support hull and wrench-split closure in the GRF article, with a test that recomputes its worked example |
| 2026-12-27 | #6327 | GRF article detector-scene numbers are pinned to the constants the detectors run on |
| 2026-12-27 | #6316 | GRF article and exact module state the trail-heel-lift lower-loop sequence 6, 5, 3, 0 with one contact model per foot |
| 2026-12-27 | #6308 | Docs audit: correct GRF article claims that contradicted lower_loop.py, cop_bounds.py and the artifact generator, repair the articles README commands and front-matter recipe, and pin the mechanically checkable claims with tests |
| 2026-12-27 | #6094 | Add the impulse-observability verification slice: angular impulse transport, shift-invariant pitch, the centre-of-pressure free-moment leak and the weight impulse. |
| 2026-12-27 | #6201 | Add single-plate detector-asymmetry recompute verifier with forged-record rejection and report postconditions (Claim 4) |
| 2026-12-27 | #6184 | Add pelvis-rooted loop decoupling and GRF observability gate |
| 2026-12-27 | #6190 | Add offline article-to-evidence figure and equation crosscheck gate |
| 2026-12-27 | #6186 | Add floating-base loop-decoupling observability and grip-block conditioning gate |
| 2026-12-27 | #6128 | Add float64 oracle for upper/lower closed-loop multiplier decoupling and its falsifiable breakdowns |
| 2026-12-27 | #6093 | Add CoP support-polygon bounds and Fz positivity gate |
| 2026-12-27 | #6198 | Add contact-phase transition gate recomputing differential nullities across heel lift, toe contact, and trail swing |
| 2026-12-27 | #6182 | Add Claim 4 single-plate feasibility and lead-vs-trail detector asymmetry verifier |
| 2026-12-27 | #6076 | Add a content-lint regression test that locks zvcf/2, zvbl/1, and zvcp/1 in the Geometry of Motion glossaries, Chapter 7, and the pinned Chapter 7 erratum. |
| 2026-12-27 | #6188 | Add WP-2 counterfactual physics audit gate (C02-27, CG-03, PR #5922 hold-lock) |
| 2026-12-27 | #6203 | Add the immutable claim-to-citation evidence ledger and falsification verifier (tgm_evidence_ledger_5923): frozen schema, DbC pre-coercion guards, WP-1 access-parity and live #5923 rulings recomputed offline with deterministic exit codes |
| 2026-12-27 | #6133 | Add TGM adverse-evidence auditor: adverse verdicts need full-text bib keys, hashed in-repo artifacts and excerpts of at most 25 words (WP-1 slice) |
| 2026-12-27 | #6386 | Decode embedded CF/CP explorer JSON strictly in the browser (refusing duplicate keys, float64-overflowing numbers, and embedded null) and require top-level objects in assertExplorerPayload |
| 2026-12-27 | #6364 | Fail closed on float64 overflow in CF/CP explorer payload difference, tolerance, and relative-difference checks across Python and JS, and prevent Infinity% percentage formatting |
| 2026-12-27 | #6101 | CF/CP WP-6: derive the explorer payload only from the owner-pinned bundle and add the CLI that emits it |
| 2026-12-27 | #6107 | Pin one CF/CP explorer payload document across the Python projector and the browser view model with paired pytest and Jest parity tests. |
| 2026-12-27 | #6109 | Add the executable CF/CP explorer payload contract and strict JSON serialization for the WP-6 article gate |
| 2026-12-27 | #6236 | Make the CF/CP explorer's browser check refuse every payload the Python contract refuses |
| 2026-12-27 | #6337 | CF/CP explorer labels never show a nonzero value, difference or relative change as zero: numbers that fixed decimals would round to zero now show two significant digits. |
| 2026-12-27 | #6087 | Bind the CF/CP explorer payload to a fail-closed DOM view and register the new JS module for deployment |
| 2026-12-27 | #6065 | Add the fail-closed CF/CP explorer payload contract shared by the WP-6 article and OJS explorer |
| 2026-12-27 | #6157 | Add the CF/CP explorer pipeline reference with a two-way doc-drift test |
| 2026-12-27 | #6314 | Reproducibility bundle verifier refuses NaN, Infinity and overflowing numbers in manifests and evidence |
| 2026-12-27 | #6360 | Pin the approved MORAD CF/CP bundle manifest SHA-256 (pin schema v2) and refuse ingest when the staged manifest bytes differ |
| 2026-12-27 | #6336 | CF/CP explorer mount verifier refuses any bundle the owner approval pin does not name |
| 2026-12-27 | #6384 | fix(cf-cp): harden claim-gate and mount hygiene quarantine, Holm p-value bounds, and strict DbC contracts |
| 2026-12-27 | #6348 | fix(cf-cp): the explorer mount verifier refuses repeated JSON keys and unrepresentable numbers in its payload and settings |
| 2026-12-27 | #6152 | Read-only verifier binding the CF/CP explorer payload to the claim-gated reproducibility bundle |
| 2026-12-27 | #6343 | CF/CP bundle verifier, ingest pin and claim gate refuse repeated JSON keys at any depth, and oversized integers raise each stage's typed error |
| 2026-12-27 | #6317 | Reproducibility bundle verifier refuses repeated declared-result names and repeated artifact paths |
| 2026-12-27 | #6066 | Add the MORAD CF/CP bundle ingestion gate: pinned-bundle fail-closed facts for WP-6 |
| 2026-12-27 | #6134 | Add fail-closed CF/CP claim-to-bundle evidence and CI/effect-size gate |
| 2026-12-27 | #6319 | WP-2b impulse ledger: declared zero_order control hold, per-episode W_impulse_J rebuilt from the recorded contact force history, and the 1e-9 J closure across impacts, frozen-reaction switches and joint torques |
| 2026-12-27 | #6347 | test: pin the shaft-flex ledger and teaching preload tolerances from both sides (tests only; no limit changed) |
| 2026-12-27 | #6129 | Add the shaft-flex ledger row schema and ledger-to-rollout parity verifier |
| 2026-12-27 | #6391 | Reject mixed boolean/numeric inputs before numeric coercion in #5911 contact-operator and rollout-ledger contracts |
| 2026-12-27 | #6350 | Refuse plantless verification of a frozen-reaction bundle with nonzero P_ext instead of approximating the held work |
| 2026-12-27 | #6333 | Refuse a teaching bundle whose declared initial preload is not its first-sample shaft elastic energy |
| 2026-12-27 | #6385 | Recompute post-switch contact-branch #5911 ledger operators against plant in rollout_ledger_conservation |
| 2026-12-27 | #6349 | Python-to-browser-JS contract probes now fail instead of skipping when node is missing on GitHub Actions. |
| 2026-12-27 | #6172 | Add gravity counterfactual notation audit: z_up_rh sign gates, potential-gradient and power-duality residuals, single-gravity attribution, canonical SI units with Buckingham-Pi scaling parity, and NOTATION.md gravity-prose audit |
| 2026-12-27 | #6358 | Declare the acceleration unit in the ledger-only view and require it in the browser validator |
| 2026-12-27 | #6205 | Add immutable counterfactual bundle v2 schema and pure recomputed-verdict SHA-256 verifier |
| 2026-12-27 | #6095 | Add the v2 counterfactual bundle schema and fail-closed validator for shaft-flex and gravity rollouts |
| 2026-12-27 | #6105 | Add the deterministic float64 shaft-flex counterfactual kernel and energy ledger |
| 2026-12-27 | #6156 | Add the settings-driven v2 teaching bundle builder and generator CLI (WP-2b) |
| 2026-12-27 | #6351 | Add the Instantaneous Ledger DOM presenter over the validated v2 ledger view (fail-closed, no rollout curves) |
| 2026-12-27 | #6170 | Add the counterfactual bundle v2 reference with a schema and pipeline drift test |
| 2026-12-27 | #6185 | Add instantaneous ledger power-balance and shaft-preload partition gate (WP-2/WP-3) |
| 2026-12-27 | #6151 | Add DOM-free counterfactual ledger/rollout view-model with fail-closed v2 validation and anti-stacking guard |
| 2026-12-27 | #6352 | Add a gated, atomic CLI that exports the teaching ledger-only view as JSON |
| 2026-12-27 | #6334 | Add a fail-closed Instantaneous-Ledger view projection of v2 teaching bundles and a ledger-only browser validator; the Matched Rollout projection stays absent pending an owner decision |
| 2026-12-27 | #6089 | Add the float64 rollout ledger energy-conservation and anti-stacking verifier |
| 2026-12-27 | #6035 | Pin shaft-flex preload and zero-gravity counterfactual numerical invariants |
| 2026-12-27 | #6116 | Add read-only cross-book NOTATION/PARAMETERS validator (reserved-symbol, ADR-0062 versioned identifiers, raw registry link, constant parity) |
| 2026-12-27 | #6024 | Record per-engine spatial Jacobian row order, constrained-provider implementers, and OpenSim drift control semantics on the pinned engine protocol page. |
| 2026-12-27 | #6018 | Document the Checkpointable contract (signatures, StateCheckpoint shapes, checksum) on the UpstreamDrift engine protocol page. |
| 2026-12-27 | #6025 | Mirror the Volume II uppercase input-map notation into the print chapters and pin web/print parity |
| 2026-12-27 | #6055 | Split the Chapter 7 joint-space bias into h_v and h_g in both editions |
| 2026-12-27 | #6053 | Rename the vol0 ch02 point-mass force law to F_ext so bare F is only the state vector field in both editions |
| 2026-12-27 | #6077 | Use varrho and psi_k for discrete contraction symbols in Chapter 4 |
| 2026-12-27 | #6017 | Correct transverse coordinate definition to z=E(t)^T delta x in maintained development logs; guard with regression test |
| 2026-12-27 | #6028 | Partial slice of #5602: declare the local reuse of u, phi and xi in the Volume 0 rotation notes and pin the remaining findings with tests (Refs #5602, does not close it) |
| 2026-12-27 | #6060 | Normalize Chapter 10 ABA spatial twist, wrench, inertia and parent-index symbols to NOTATION.md canonical set in the web and print editions |
| 2026-12-27 | #6058 | Name the product-of-exponentials space screws xi_i in both editions of Volume 0 Chapter 9, reserving S_i for the joint motion subspace as NOTATION.md requires. |
| 2026-12-27 | #6050 | Align Chapter 9 constrained acceleration symbols with Chapter 7 (a_0^c, B_a^c) in the web and print editions |
| 2026-12-27 | #6043 | Add the Volume II control-affine notation note to the print intro and pin it with a parity test |
| 2026-12-27 | #6075 | Chapter 3: distinguish the rolling angle from the chart, name the IK weights and damping so R stays an orientation and lambda stays the mobility dimension, use J_c for the Pfaffian constraint rows, and declare the chapter-local glyphs in a Notation Note; pin both editions with a notation test. |
| 2026-12-27 | #6069 | Chapter 2: write the configuration manifold as mathcal Q (matching Chapter 3) and the motor inertia as J_m so neither collides with the task Jacobian J(q); pin both editions with a notation test. |
| 2026-12-27 | #6019 | Correct the VAR-05 deferral reason in the Slack management article and guard the ZTCF fixture inventory against the chapters' published model description. |
| 2026-12-27 | #6036 | Verify every pinned UpstreamDrift code permalink in prose, add a link check, and repair three broken Forward Dynamics Matching links. |
| 2026-12-27 | #6013 | Add pinned UpstreamDrift implementation bridges for The Physics of Golf ch16 (muscle), ch29 (damping/friction) and ch30 (kinetic chain), wired into chapters via include fragments and covered by a new ledger test. |
| 2026-12-27 | #6044 | Scan every reader surface for unpinned UpstreamDrift refs and pin the model-page links. |
| 2026-12-27 | #6057 | Run the pinned UpstreamDrift link check from the weekly schedule and scan the repositories surface (#5601) |
| 2026-12-27 | #6088 | Register the GoM state-space UpstreamDrift bridge in the ledger and reject any bridge include the ledger does not cover. |
| 2026-12-27 | #6142 | Record U2: pin that the six cited AffineDrift-internal paths exist and are cited by their articles |
| 2026-12-27 | #6031 | Point the Physics of Golf notation links at the rendered notation page instead of the unpublished NOTATION.md source |
| 2026-12-27 | #6141 | PoG ch30b names UpstreamDrift loop_nullspace kkt_projector and constrained_acceleration as the constrained IAA operator (pog-d) |
| 2026-12-27 | #6146 | PoG ch28 In UpstreamDrift callout names the suite impact model RigidBodyImpactModel (ImpactSolverAPI default) at the active pin (pog-c) |
| 2026-12-27 | #6139 | PoG ch27/ch31 ZTCF sections: inline In UpstreamDrift notes with the pinned entry points and sign convention (pog-d) |
| 2026-12-27 | #6070 | Bridge The Physics of Golf ch21 and ch22 to verified UpstreamDrift multibody, musculotendon, spatial-algebra and joint-modeling modules pinned at 27b6eead, with refreshed claim-audit evidence. |
| 2026-12-27 | #6029 | Bridge The Physics of Golf ch18 (inverse dynamics) to the pinned UpstreamDrift RNEA and inverse-dynamics modules via an include fragment and ledger entry. |
| 2026-12-27 | #6068 | Bridge The Physics of Golf ch17, ch19 and ch20 to verified UpstreamDrift musculotendon, aerodynamics and compliant-contact modules pinned at 27b6eead, with refreshed claim-audit evidence. |
| 2026-12-27 | #6067 | Bridge The Physics of Golf ch15 and ch32 to pinned UpstreamDrift ground-reaction-force and putting-green modules via include fragments and ledger entries. |
| 2026-12-27 | #6059 | Bridge The Physics of Golf ch08, ch10 and ch11 to pinned UpstreamDrift triple-pendulum, energy-ledger and flexible-shaft modules via include fragments and ledger entries. |
| 2026-12-27 | #6136 | Bind The Physics of Golf ch06 UpstreamDrift code box to ztcf/1 and zvcf/2: pinned ztcf.py, ztcf_zvcf.py and counterfactuals.py entry points, the model-version-2.0 planar golf fixture, the rendered notation page, and a statement that the pinned zvcf_acceleration is the zvbl/1 baseline, not the zvcf/2 control operand. |
| 2026-12-27 | #6097 | Verify the PoG ch06 and ch08 UpstreamDrift bridges at their pinned commits and name the verified ch06 entry points |
| 2026-12-27 | #6073 | Bridge The Physics of Golf ch03 and ch09 to verified UpstreamDrift pendulum-dynamics, RK4, endpoint-Jacobian, constraint-solver and kinematics modules pinned at 27b6eead, with refreshed claim-audit evidence. |
| 2026-12-27 | #6137 | Finding pog-c: extend the ch23 'In UpstreamDrift' callout with the pinned modules that implement the 20/14-DOF tree and grip closure, with a note that the count is not the chapter's nine-body bookkeeping. |
| 2026-12-27 | #6054 | Point the ch06 TeX edition at the rendered notation page and name the verified RNE and constraint-force tests in the ch07 TeX edition (pog-a F9). |
| 2026-12-27 | #6145 | Link green-simulation.qmd Tools claims to their lines at the audit pin, correct the stopping row to include the capture exit, and disclose the unopened explorer pin (ball F7) |
| 2026-12-27 | #6106 | Harden pinned UpstreamDrift link validation and chapter code bridges |
| 2026-12-27 | #6104 | Harden offline UpstreamDrift/Tools permalink validators and pin two floating Tools links (#5587 audit) |
| 2026-12-27 | #6140 | GoM vol0 ch07-ch12 UpstreamDrift boxes state each chapter's 6-D ordering (finding gom-b) |
| 2026-12-27 | #6052 | Bridge The Geometry of Motion vol0 ch02 state space to verified UpstreamDrift implementations with pinned links and refreshed claim-audit evidence. |
| 2026-12-27 | #6023 | Bridge The Geometry of Motion chapters 1 and 3-6 to verified UpstreamDrift spatial-algebra, screw-theory and rotation modules pinned at 27b6eead. |
| 2026-12-27 | #6098 | Bridge The Geometry of Motion ch08 to seven UpstreamDrift modules pinned at 27b6eead, naming the CRBA/RNEA, manipulability, coupled-shaft and iLQR entry points and stating the domains the suite does not implement. |
| 2026-12-27 | #6100 | Bridge The Geometry of Motion ch04 and ch05 to the UpstreamDrift modules pinned at 27b6eead, naming the contraction/Floquet estimator, the finite-horizon iLQR gains, the centroidal and whole-body specializations, the analytic-derivative FDDP and direct-transcription backends, and stating the metric-synthesis, Riccati, Pontryagin and terminal-guarantee domains the suite does not implement. |
| 2026-12-27 | #6110 | Bridge The Geometry of Motion ch03b (induced acceleration), ch06 (duality) and ch09 (parallel mechanisms) to UpstreamDrift modules pinned at 27b6eead. Each bridge states what the code does not implement: no Riccati solver behind the class named LQRController, no constraint term in the Pinocchio partition, and soft MuJoCo equality reactions. |
| 2026-12-27 | #6115 | Bridge The Geometry of Motion ch02 (variational) and ch03 (superposition) to UpstreamDrift's RK4, Floquet, divergence-rate, energy-monitor and drift/control split modules pinned at 27b6eead; each bridge states the free-standing state-transition, adjoint, Lie-bracket and port-Hamiltonian routines the pin does not have, credits its finite-difference parameter sensitivity and symplectic steps, and states that the MuJoCo drift/control decomposer omits constraint, contact and passive forces. |
| 2026-12-27 | #6113 | Bridge The Geometry of Motion ch01 (foundations) to UpstreamDrift's Lie-group, spatial-algebra, iLQR and contact modules pinned at 27b6eead; the bridge states the absent saltation, Lie bracket and parallel transport routines. |
| 2026-12-27 | #6138 | Disclose in the shot-pattern asset manifest that the legacy study commit does not resolve and the copied assets' source paths are absent upstream (ball F7) |
| 2026-12-27 | #6143 | ch07 companion-calculation UpstreamDrift links (rnea.py, aba.py, SCRIPT_ZVCF_GENERATOR.m) are governed remote paths (finding pog-a) |
| 2026-12-27 | #6082 | Bridge The Physics of Golf ch04 and ch05 to pinned UpstreamDrift spatial-vector, inverse-dynamics and control-affine modules via include fragments and ledger entries. |
| 2026-12-27 | #6092 | Bridge GoM ch07 counterfactuals to the pinned UpstreamDrift drift/control split, MuJoCo counterfactual analyzer and affine drift coupling. |
| 2026-12-27 | #6144 | Finding ball: verify the impact-optimality page's Tools claims at dcd4b2ae and Tools #4785, #5431, #5523; correct the stale #5523 sentence (completed by PR #5576) and label the preset changes as expected, not measured. |
| 2026-12-27 | #6135 | Add the Chapter 7 RNE cross-check code box linking rnea, aba and the spatial cross-product operators at the pinned UpstreamDrift commit |
| 2026-12-27 | #6037 | Harmonise Physics of Golf reserved glyphs: COM distance r_i, gravitational acceleration g_0, and a declared N coordinate-rate map |
| 2026-12-27 | #6187 | Replace overloaded A with K_{11}^{-1} for Ch. 5 free effective inertia |
| 2026-12-27 | #6124 | PoG Part IV: path-scoped notation lint rules; Ch. 26 schedule count N_sched; B(x) input-map guard |
| 2026-12-27 | #6237 | PoG Ch. 22 declares its universal-joint rate map as J_omega(alpha) instead of the reserved DCR weighting W, in both editions, with the #5597 pin extended to ch22 |
| 2026-12-27 | #6161 | Physics of Golf Ch. 18 (body-weight scale, RNEA base-acceleration vector, and the club and distal COM wrench balances) and Ch. 30b write scalar gravity as g_0 (web and print); four notation-baseline permits removed |
| 2026-12-27 | #6064 | Physics of Golf Chapters 5-7: g_0 for gravitational acceleration and I for COM inertia |
| 2026-12-27 | #6238 | Physics of Golf Ch. 9, 10, 14 and 30b write the equation of motion, passive loads, gravity and constraint Jacobian with NOTATION.md symbols, and the notation lint rejects p as a passive load |
| 2026-12-27 | #6119 | Physics of Golf Ch. 21 and Ch. 32 write scalar gravity as g_0 (web and print); four notation-baseline permits removed |
| 2026-12-27 | #6114 | Physics of Golf Ch. 19/23: constraint Jacobian, inverse inertia and projected inverse inertia use NOTATION.md's J_c, K_c and H_M |
| 2026-12-27 | #6063 | Part I gravity glyphs: g_0 for gravitational acceleration in Physics of Golf Chapters 1, 3 and 4 |
| 2026-12-27 | #6062 | Name the Chapter 9b constraint Jacobian J_c in the Quarto and both print sources |
| 2026-12-27 | #6026 | Harmonise Physics of Golf muscle and activation symbols (Ch. 12-18) with NOTATION.md |
| 2026-12-27 | #6192 | Document the shared ch24/ch25 delta_t TD-error convention in NOTATION.md and lint the superseded k-index form via the symbol registry |
| 2026-12-27 | #6181 | Harmonise PoG Ch. 30 and Glossary gravitational acceleration vector to g_0 (web and print), removing the remaining Physics of Golf baseline permits |
| 2026-12-27 | #6030 | Harmonise Physics of Golf spine equation-of-motion symbols with NOTATION.md |
| 2026-12-27 | #6108 | Harmonise Physics of Golf Ch. 10 generalized speeds v_i with the reserved control glyph u |
| 2026-12-27 | #6368 | Adds src/tools/pog_constraint_operator_notation.py, a standalone Physics of Golf lint that keeps the constraint Jacobian J_c, its Schur complement K_c, the constrained operator H_M and the metric glyphs W/P_W free of the superseded A/K/P/W spellings (pog-a F8, pog-c F2, pog-d F2), judging web and print sources alike and pinning the four claim-audit-bound Ch. 6/Ch. 8 sources byte-for-byte so their deferred rename cannot rot. |
| 2026-12-27 | #6379 | Guard the PoG COM-position c_i collision (pog-a F8): new src/tools/pog_com_position_c_notation.py pins Ch. 6 web+print byte-for-byte under their signed claim-audit routes and blocks the bias glyph c_i from naming a COM position vector in every other Physics of Golf source |
| 2026-12-27 | #6306 | guard the chapter-local H symbols of Physics of Golf (Refs #5597) |
| 2026-12-27 | #6376 | Adds src/tools/pog_gravity_moment_h_notation.py, a standalone Physics of Golf lint guarding NOTATION.md's lowercase h bias-load reservation against gravity first-moment constant h_i collisions (pog-a F8) across web and print chapters, byte-pinning the four claim-audit-bound Ch. 7/Ch. 8 sources, validating SI chain moments with relative tolerances, and recomputing verdicts against forged reports. |
| 2026-12-27 | #6371 | Adds src/tools/pog_grasp_map_notation.py, a standalone Physics of Golf lint guarding NOTATION.md's uppercase G(x) input-map reservation against bare grasp-map G collisions (pog-b F4) across web and print chapters, byte-pinning the four claim-audit-bound Ch. 9/Ch. 18 sources and recomputing verdicts against forged reports. |
| 2026-12-27 | #6382 | Adds src/tools/pog_ch14_eta_notation.py, a standalone Physics of Golf lint guarding against intra-chapter eta collisions between flexible-shaft modal coordinates and dimensionless impact energy fractions (pog-b F6) across web and print chapters, byte-pinning the claim-audit-bound Ch. 14 web/print pair, verifying collision energy-partition physics, and rejecting forged reports. |
| 2026-12-27 | #6390 | Adds src/tools/pog_ch10_head_speed_u_notation.py, a standalone Physics of Golf lint guarding against pre-impact clubhead/ball speeds written with reserved control-input glyph u_h/u_b (pog-b F6) across web and print chapters, byte-pinning the claim-audit-bound Ch. 10 web/print pair, verifying the 1D collision energy/momentum account, and rejecting forged reports. |
| 2026-12-27 | #6393 | Adds src/tools/pog_ch03_angle_map_a_notation.py, a standalone Physics of Golf lint guarding against the joint-to-absolute angle-map matrix A collision (pog-a F8) across web and print chapters, byte-pinning the claim-audit-bound Ch. 3 web/print pair, verifying virtual-work and congruence mass-matrix invariants, and rejecting forged reports. |
| 2026-12-27 | #6366 | Adds src/tools/pog_free_moment_notation.py, a standalone math-span lint for the PoG free (contact couple) moment: pins the eight measured alias lines (ch14 mu_k, ch15 M_{C,z}, ch18 T_{rm free}) to exact digests, reserves M_{rm free} as the canonical glyph, keeps mu_k as the Ch. 32 friction coefficient, expires a moved pin, and pins the signed NOTATION.md digest so the declaration cannot be skipped; 46 tests including forged-record and python -O parity. |
| 2026-12-27 | #6339 | Enforce PoG Ch. 25/31 reserved glyphs (delivery D, sigma_L, psi, v_w) in the notation registry lint |
| 2026-12-27 | #6232 | Chapter 23 writes the quaternion coordinate-rate map as N(q), declared as such, in web and print, and its pin retires E(q). |
| 2026-12-27 | #6312 | Adds src/tools/pog_ch29_damping_stability_notation.py, a standalone Ch. 29 lint that keeps uppercase G reserved for the control-affine input map and C for the Coriolis matrix in the linear perturbation model, and fails closed when the chapter loses its per-chapter declaration of Gamma (gyroscopic), D (frozen damping), G(x), C(q, q-dot) and xi versus the full state x. |
| 2026-12-27 | #6329 | Adds src/tools/pog_ch21_euler_rate_map_notation.py, a Ch. 21 guard that measures the Euler-angle rate map written as a bare E (also the chapter's mechanical-energy symbol) against Ch. 22's J_omega, pins each measured line and digest, fails closed on any unpinned occurrence, and expires a pin when its line moves, changes or is fixed. |
| 2026-12-27 | #6099 | Harmonise Physics of Golf Chapter 3 link masses m_i and COM distance r_i with NOTATION.md |
| 2026-12-27 | #6189 | Add offline Part I notation checker for Physics of Golf chapters |
| 2026-12-27 | #6291 | Adds src/tools/pog_ch10_ch24_27_notation.py, a standalone math-span lint that keeps uppercase G reserved for the control-affine input map, g for gravity, d for the sensorimotor delay, T_a for the activation time constant, R_t+1 for the shared TD reward and a stated episode condition for gamma at most 1, with 78 tests including numeric DbC guards and a checked deferral pin for the ch25 goal symbol. |
| 2026-12-27 | #6020 | Expose the reserved symbol registry through the agent entry point and validate its links |
| 2026-12-27 | #6027 | Emit TechArticle JSON-LD on the headless/agent entry page, citing its machine-readable contract and pinned UpstreamDrift sources |
| 2026-12-27 | #6164 | Repoint the 30 reader-surface links that still target the raw NOTATION.md source at the rendered notation page, fix the one ../ count that escaped the repo root, remap the DCR fragment to the id Quarto actually publishes, and add a dead-anchor gate so a repointed link cannot silently 404. Lowers the raw-link ratchet from 32 to 2 (the two survivors are absolute GitHub permalinks that resolve). |
| 2026-12-27 | #6132 | Add UpstreamDrift capability-to-onboarding gap manifest and read-only validator (slice 4) |
| 2026-12-27 | #6158 | Add fail-closed ZTCF v2 fixture float64/rigid-model parity gate and repo-wide raw NOTATION.md link ratchet |
| 2026-12-27 | #6204 | Add citation parity checker mapping UpstreamDrift equations constants and SHA-40 anchors to canonical definitions |
| 2026-12-27 | #6147 | Add the NC-05 discrete LTV backward reachability Gramian contract to affine_control, with tests. |
| 2026-12-27 | #6167 | Add the Wave 2 verification-batch validation and fail-closed draft-promotion gate to affine_control. |
| 2026-12-27 | #6159 | Add the TS-01/EV-01 held-repro gate: strict contraction-metric checks and a fail-closed trust-manifest verifier (duplicate keys, NUL and empty paths, deep nesting refused) |
| 2026-12-27 | #6150 | Option A amendment contract validator (Slice 2): machine-checks the frozen task coordinate, drift term, lead time, scope clause and claim boundary |
| 2026-12-27 | #6168 | IC grid determinism and A-4 threshold gate (src/option_a) |
| 2026-12-27 | #6280 | Add the Option A eight-trial exploratory report (n = 8, labelled exploratory) |
| 2026-12-27 | #6194 | Add IC FK manifest verifier that recomputes distal-tip positions and re-derives the manifest digest |
| 2026-12-27 | #6191 | Add A-4 FK disagreement and Jacobian remainder audit (Slice 3) |
| 2026-12-27 | #6122 | Separate the assumed 11 deg / 465 N shaft-rebound example from the stored Study 6 3-link results (loaded with provenance from PR #5327 head 7913da98), add a tip-point-load cantilever derivation, per-body grip couple sums, and Table 7.10 closure against the stored totals |
| 2026-12-27 | #6121 | Add pinned WSCG provenance JSON (single raw couple column, 86.15% ratio), held pointwise ZTCF interpretation note matching the audit (all applied joint torques disabled), and TDD tests for Alpha War v1 (Refs #5462). |
| 2026-12-27 | #6123 | Reconcile Alpha War v1 roll projection, FSP vs velocity-tangent frames, and sign conventions in src/alpha_war/roll_projection.py |
| 2026-12-27 | #6215 | Add the five X-factor variants, Cheetham stretch and stretch-rate kernels, and the kinematic-sequence peak gate, with pre-coercion representability, finite-output and vacuous-pass guards (#6215) |
| 2026-12-27 | #6112 | DbC hardening of the SO(3) kernel from the #6111 audit: exact-pole tests, python -O-proof postconditions, strict/gimbal_tol validation, canonical quaternion hemisphere |
| 2026-12-27 | #6111 | Add strict SO(3)/quaternion/Cardan kernel with gimbal-lock guard (TDD, 5408 slice 1) |
| 2026-12-27 | #6193 | Add rotation-vector conversions, angle wrap/unwrap, and quaternion hemisphere continuity (TDD, 5408 slice 2933) |
| 2026-12-27 | #6214 | Add pure DbC verifier for the five unowned #5371 -> #5395 obligation gaps |
| 2026-12-27 | #6262 | Alpha War Figures 2 and 4: tick labels state their exact values, every panel names its N·m axis, and both SVGs carry alt text |
| 2026-12-27 | #6301 | Alpha War Figure 4: panel (a) shows the record-end effect at one instant with the true value, and cutoffs are labelled as per-pass design values |
| 2026-12-27 | #6200 | Add Alpha War numeric claim verifier recomputing ZTCF share, transport zero, and roll zero-crossing from primitives with forged-record tests |
| 2026-12-27 | #6163 | Add the read-only Epic #5248 closure-readiness and #5253 Math-SSR audit gate |
| 2026-12-27 | #6131 | Add the machine-checked 12-idea #5248 disposition ledger and its ADR 0002 parity gate (slice 2; owner sign-off pending) |
| 2026-12-27 | #6160 | Add fail-closed cross-engine tangent and saltation bundle verifier with a zero-mock pytest suite |
| 2026-12-27 | #6166 | affine_control: add the SE(3) right-Jacobian, exact discrete retraction step-Jacobian, and tangent contraction verifiers (Refs #5186) |
| 2026-12-27 | #6049 | Add SE(3) hat/vee, Lie-bracket and adjoint-rate operators with TDD checks for the time-varying trivialisation rule |
| 2026-12-27 | #6130 | Retry transient resets in the UpstreamDrift bridge remote-path check; HTTP errors still fail at once; SE(3) trivialized variational dynamics: Jacobians, Barfoot Q block, chart-change rule (slice 2) |
| 2026-12-27 | #6162 | Add 12D SE(3) forced variational dynamics and Lie-midpoint benchmark (5186 slice 4) |
| 2026-12-27 | #6117 | Record #5171 UX close-out: Lighthouse median-of-3, axe A/AA, screenshots, slice targets met/not met |
| 2026-12-27 | #6127 | Add unpublished Managing Slack in Linked Systems page and site-exclusion tests |
| 2026-12-27 | #6081 | Fail closed on ZTCF/ZVCF state mismatch: reject x/q/u that differ from inputs |
| 2026-12-27 | #6078 | Add ZTCF + ZVCF additive decomposition and null-space visualization |
| 2026-12-27 | #6153 | Add two-order ZTCF/ZVCF resultant parity, UD#13624 provenance lock, and null-space ZTCF-invariance regression gate |
| 2026-12-08 | #6011 | Document the pinned UpstreamDrift --engine CLI routing, including the myosim/myosuite mismatch and engines that cannot be direct-launched. |
| 2026-12-08 | #6010 | Mirror the Volume 0 chapters 4-12 canonical notation notes into the LaTeX print edition so print and web no longer diverge. |
| 2026-12-07 | #6008 | Clear the High/Critical pip-audit findings in the Docker lockfile |
| 2026-12-07 | #6005 | Split colliding COM and constrained-dynamics symbols in the triple-pendulum and ABA chapters |
| 2026-12-07 | #6004 | Notation gate reads its forbidden patterns from data/agent/symbol_registry.json instead of hard-coding them; baseline support kept, gate fails closed on a rule-free registry |
| 2026-12-07 | #6003 | Align the pinned engine-protocol counterfactual table with ADR-0062 zvcf/2 and the three-tier engine equivalency contract, and complete the companion support-tier table with per-engine equivalency tiers and the engine ids that carry no support tile. |
| 2026-12-07 | #6000 | Sanitation: archive two orphaned April 2026 session reports to docs/archive/docs-ia-2026-12-07 with provenance |
| 2026-12-07 | #5998 | docs(datasets): add SportsPose/AthletePose3D zero-golf audit notes and catalog MultiSenseGolf, CMU subject 64, and Zenodo putting+GCQuad datasets |
| 2026-12-07 | #5972 | Verify GRF plate nullspace counts, loop direct-sum decoupling, and one-foot residual leak. |
| 2026-12-06 | #5781 | Correct the UpstreamDrift engine protocol page against a pinned commit: method shapes, per-engine drift and control contents, superposition conditions, defaults, validator tolerances, and a line-by-line cross-check of UpstreamDrift's own selection guide, capability matrix and runtime capability manifest (#5620). |
| 2026-12-06 | #5985 | Scope the e2e Quarto render cache so a content edit reuses the exact base render. |
| 2026-12-06 | #5987 | Add Figure 2 and Figure 4 with propagated bands and tested zero-lag filtering. |
| 2026-12-06 | #5992 | Bind grip-angle unary minus after exponentiation so -2**2 equals -4. |
| 2026-12-06 | #5984 | Name Chapter 9 constraint-space inverse inertia S to match NOTATION.md |
| 2026-12-06 | #5991 | Record Theory Part 1 mobile Lighthouse cost for client MathJax and a branch-local MathML prototype, including the warm build-time delta. |
| 2026-12-06 | #5982 | Record NOTATION.md context-overload meanings in the generated notation inventory. |
| 2026-12-06 | #5983 | Align the Geometry of Motion landing page with current chapter titles. |
| 2026-12-05 | #5979 | Update the About page author bio to the approved technical-hobbyist version (Nesbit removed; links UpstreamDrift and AffineDrift). |
| 2026-12-05 | #5924 | Retire four provably inert CI Standard steps and pin the retired state with contract tests (Wave-1 gate audit, RM #3125 Day-3) |
| 2026-12-05 | #5970 | Add the first-draft article on ground-reaction observability and upper/lower closed-loop decoupling (Epic #5968 Track 1, panel th_a48f2b9c13c0). |
| 2026-12-05 | #5965 | Derive the modal-pendulum velocity bias from the published mass so high-spin power balance holds (TH-02). |
| 2026-12-05 | #5898 | Repair base-velocity order, camera extrinsic name, and engine-protocol table leaks. |
| 2026-12-05 | #5963 | Correct the printed fixed-base ABA gravity sign so algorithmic acceleration opposes physical gravity (GMB01). |
| 2026-12-04 | #5964 | Correct the Roberts 2001 bibliography note so it records the perception comparison. |
| 2026-12-04 | #5961 | Extend the bibliography cross-file gate to catch within-file duplicate keys and divergent case-folded key collisions, with the six verified existing collisions frozen as a shrink-only baseline. |
| 2026-12-04 | #5941 | Geometry of Motion Ch. 3/3b use canonical constrained-dynamics symbols (J_c, gamma, K_c, Pi_M) on web and print; Ch. 5 separates the Hamiltonian from the control Hessian; Volume 0 Ch. 1-2 and Volume I Ch. 5 declare local symbol overloads. |
| 2026-12-04 | #5936 | Align NOTATION.md, mechanics includes, quick reference, and terminology record to canonical zvcf/2 (ADR-0062); Keep the actuation map in the unconstrained zvcf/2 quick reference |
| 2026-12-04 | #5955 | Physics of Golf Ch. 30/30b: constraint Jacobian J_c, constraint inverse inertia K_c, constrained acceleration operator \mathcal H_M and output Jacobian J_p per NOTATION.md (pog-d F2) |
| 2026-12-04 | #5956 | Export TechArticle JSON-LD on the Golf Model Maps reference page, citing its manifest, generated map data, generator and pinned UpstreamDrift tree |
| 2026-12-04 | #5950 | Evaluate population generalization outcomes dynamically and label participant range descriptively (EVID-01, EVID-02) |
| 2026-12-04 | #5562 | Lie-group SO(3) trivialisations, chart checks, and part-1 prose. |
| 2026-12-04 | #5935 | Correct the flexible-pendulum cross inertia so it follows the placement derivative. |
| 2026-12-04 | #5946 | Reconcile and deadline-order Dec 8 owner decision sheet with Dec 10 companion bundle |
| 2026-12-04 | #5948 | Harden companion installer and verifier fail-closed checks (A6.1) |
| 2026-12-04 | #5949 | Fix physics units, equations, reserve/null-space math, and companion anchor (ST-02/03/04/06, TP-02/03, INT-02/03) |
| 2026-12-04 | #5945 | Fix muscle length-velocity sign (BIO-04) and null-space dimension claim (BIO-03) |
| 2026-12-04 | #5933 | Fail closed when companion attestation is unverified, and add the Dec 8 owner decision sheet. |
| 2026-12-04 | #5938 | Align proximal-distal ch03b/ch03c and Physics of Golf ch06 to canonical zvcf/2 (ADR-0062); Relabel the GRF drift figure baseline traces to ZVBL and ZVCP |
| 2026-12-04 | #5939 | Align Geometry of Motion glossaries, Ch. 7, and pinned Ch. 7 erratum to canonical zvcf/2 (ADR-0062) |
| 2026-12-04 | #5947 | Align counterfactual definitions and intervals on non-overlapping chapters (TH-05/04, PBC-01, LC-P01, PD-01, CQ-02) |
| 2026-12-04 | #5937 | Align core theory, screw/Lagrangian reference, and ZTCF articles to canonical zvcf/2 (ADR-0062) |
| 2026-12-04 | #5934 | Add the Dec 8 owner decision sheet with one recommendation for each of the 37 open issues. |
| 2026-12-04 | #5921 | CF/CP WP-5: reproducibility bundle schema (schemas/reproducibility-bundle-v1.schema.json) and standalone offline verifier (scripts/verify_reproducibility_bundle.py) with fail-closed integrity, completeness, and declared-result evidence checks |
| 2026-12-04 | #5910 | Add The Seat and the Pedals layman article (WP-1 prose, citations, trust boundary) |
| 2026-12-04 | #5929 | pin browser/Python parity for multi-segment systems: analytic fixture v2, system ledger and balance mirrors in src and js |
| 2026-12-04 | #5881 | Document the pinned on-disk Drake/Pinocchio golfer URDF joint map and loader boundaries |
| 2026-12-04 | #5952 | Number the remaining Volume 0 Chapter 4 equation displays as Quarto labels (gom-a F7 slice) |
| 2026-12-04 | #5940 | Number every Volume 0 Ch. 3, 5 and 6 equation as a Quarto label and cite them by @eq- reference (gom-a F7 slice) |
| 2026-12-04 | #5903 | Reconcile Volume II manipulator bias and the Euler-rate matrix with NOTATION.md. |
| 2026-12-04 | #5942 | NOTATION.md cites the MATLAB ZVCF generator by a full-SHA UpstreamDrift permalink governed by the article link-pin contract (remote path verified). |
| 2026-12-04 | #5951 | Green-simulation Tools pin 96ab281e is checked for the cited 2 ms step, stop threshold, slope term, groove fraction, and hole radius. |
| 2026-12-04 | #5943 | Physics of Golf Ch. 24, 26 and 27 use NOTATION.md's delay d and activation time constant T_a (web and print); Ch. 24's TD error uses the Ch. 25 convention; Ch. 27's disturbance torque is w. |
| 2026-12-04 | #5944 | Generate data/agent/notation_inventory.json from every NOTATION.md symbol-table row (189), gated by check_agent_registries and listed in llms-full.txt |
| 2026-12-04 | #5953 | Export TechArticle JSON-LD on the canonical parameters reference page, citing its data source, generator and checker |
| 2026-12-04 | #5887 | Close-out #5590: model-ladder F15 caption, figure provenance manifest check, acceptance bundle |
| 2026-12-04 | #5927 | Fix the Quarto E2E render cache so unchanged-head reruns hit: explicit actions/cache/save right after the render replaces the job-end post save, the cross-browser nightly joins scripts/quarto_cache_key.py, and the PR axe lane reloads evidence after transient local-server connection drops |
| 2026-12-04 | #5926 | Remove Dead Pr-Body-Lint Reusable Caller From Public AffineDrift |
| 2026-12-04 | #5912 | WP-1 of #5911: ZVCF strictly control-only (preload stays in drift); gravity-only static acceleration named separately; taxonomy table anchor linked |
| 2026-12-04 | #5197 | Draft pending article on cross-engine and model-to-human parity beyond kinematics (#4530). |
| 2026-12-04 | #5919 | Project steward status 2026-11-29: refresh STATUS.md (CI green, 113 commits since last pass, stuck PRs #5868/#5781/#5562); no charter status change. |
| 2026-12-04 | #5920 | Add the biological credit-assignment swing-retraining article and repair its bibliography, captions, and citations. |
| 2026-12-04 | #5928 | Remove the net-new AGENTS.md size-test gate landed by PR 5925; the trim and the extracted owned docs stay |
| 2026-12-04 | #5925 | trim AGENTS.md to a 4k-token entry point with a mandatory local pre-push gate and drift tests (Repository_Management#3125) |
| 2026-11-27 | #5899 | Correct flexible-pendulum inertia units to kg/m and kg/m^2, the O(eta^2) axial potential, and the u_ax symbol. |
| 2026-11-26 | #5902 | Name the Chapter 23 mass-metric projector P_M instead of the null basis N. |
| 2026-11-26 | #5897 | Escape YAML tau in Theory Part 2 key-takeaways and label the worked example a_d(x). |
| 2026-11-26 | #5759 | Define handedness-signed golf turn separately from raw ISB axial rotation and document lead/trail angle mappings. |
| 2026-11-26 | #5892 | Re-audit #5590: cite teaching-model figure sources and label the lay schematic. |
| 2026-11-26 | #5901 | Pin planar momentum-energy ledger parity to one analytic fixture |
| 2026-11-26 | #5900 | Add a reserved notation symbol registry checked against NOTATION.md. |
| 2026-11-26 | #5891 | State the two-handed null-space account in layman and scientist registers, with figures pending verified exports. |
| 2026-11-26 | #5879 | Document backend sample/control alignment and executable single/batched HDF5 round-trips |
| 2026-11-25 | #5888 | Close-out #5593: pin frames to notation + UpstreamDrift conventions with CI gate |
| 2026-11-24 | #5843 | Complete canonical agent model-map discovery and reject duplicate page routes |
| 2026-11-24 | #5874 | Harmonise PoG ch14/18/19/28/31 notation (Q_p, psi, sigma_L, v_w); extend NOTATION.md PoG tables and pytest guards. |
| 2026-11-23 | #5866 | Remove placeholder src/learning anti-phantom path anchor |
| 2026-11-23 | #5871 | Pin Chapter 7c transmission ledger numbers to local study snapshots; correct contact-power residual |
| 2026-11-23 | #5863 | Close-out #5609: verify companion UpstreamDrift blob links at pin and bundle acceptance |
| 2026-11-23 | #5872 | Volume I chapter cross-links and Volume 0 ch04 equation-numbering pilot |
| 2026-11-23 | #5873 | Extend spatial-algebra notation notes to Volume 0 Ch.8–12 and harmonise Volume II control-affine G notation with NOTATION.md |
| 2026-11-23 | #5869 | Pin UpstreamDrift article links, loop_nullspace bridge include, and permalink CI gate |
| 2026-11-23 | #5880 | Record UpstreamDrift citation verification for the Slack articles; flag VAR-05 wording |
| 2026-11-23 | #5867 | Remove placeholder data/upstreamdrift/path_anchors_5624 anti-phantom tree |
| 2026-11-23 | #5862 | Pin the corrected proximal-distal monograph prose (energy ledger, closure claim, verdict strength) with regression tests |
| 2026-11-23 | #5858 | Bundle #5626 acceptance gates in one integration test for issue close-out |
| 2026-11-23 | #5859 | UpstreamDrift humanoid balance, WBC, and learning analytics reference completion |
| 2026-11-23 | #5860 | Close #5624: agent discovery for physics inventory and bundled acceptance gates |
| 2026-11-22 | #5856 | Document frame and spatial-vector conventions on remaining book landing pages |
| 2026-11-21 | #5854 | Let the workflow-file gate accept reusable-workflow callers, which GitHub forbids from setting timeout-minutes, and drop the invalid key from the PR body lint caller (#5853). |
| 2026-11-19 | #5749 | Lock #5612 tangent-hyperplane notation contracts and extend NOTATION.md hybrid symbols. |
| 2026-11-19 | #5762 | Book index frame callouts, LM article site-default maps, club/ball frame pins in NOTATION. |
| 2026-11-18 | #5810 | Fix check_latex_quotes missing a second LaTeX quote pair on one line and closing fences early on longer fence runs. |
| 2026-11-18 | #5758 | Re-audit UpstreamDrift physics inventory at main; CI contract for pin and site copy |
| 2026-11-18 | #5841 | Interpolate the ball-flight ground crossing instead of clamping z only, and test landing on the first integration step. |
| 2026-11-18 | #5825 | Serialize generated assessment issue titles as quoted YAML scalars. |
| 2026-11-18 | #5818 | Escape metadata scalars when generating Quarto YAML frontmatter |
| 2026-11-18 | #5789 | Remove the retired vendored GAAI tree, daemon launcher, and slash-commands |
| 2026-11-18 | #5743 | Document companion vs monograph UpstreamDrift evidence pins; extend #5609 regression tests for ch06/ch11 notation and atlas revision alignment. |
| 2026-11-18 | #5790 | Verify positive nonlinear metric examples in print and web; correct general-gain cubic feedback cross terms |
| 2026-11-18 | #5786 | Export structured metadata for notation and engine references and derive glossary DefinedTerm entries from their canonical definitions. |
| 2026-11-18 | #5846 | Distinguish ball and assembly masses and declare local angle/inertia notation in Chapter 32 print and web sources. |
| 2026-11-17 | #5845 | Putting simulation no longer freezes a ball at rest or at an uphill apex when the slope exceeds rolling resistance. |
| 2026-11-17 | #5842 | Share line-preserving matching fence parsing across citation and raw-theorem lints |
| 2026-11-17 | #5840 | Scan complete JavaScript sources for multiline imports and report dependency violations at the import start line. |
| 2026-11-17 | #5835 | link-checker compares full Quarto labels so undefined @fig-/@sec- references are reported; accepts attribute, chunk and colon labels |
| 2026-11-17 | #5836 | Count try blocks and bare excepts from the AST instead of substrings in analysis_utils (#5833). |
| 2026-11-17 | #5832 | Reference audit keeps cite keys with optional arguments and ignores comment, string and preamble blocks |
| 2026-11-17 | #5830 | Reject empty or ambiguous normalized maturity state and legacy alias keys |
| 2026-11-17 | #5829 | Validate benchmark counts before executing warmup or timed workloads |
| 2026-11-17 | #5823 | Development log: mark 91 entries with merged PRs shipped to clear the wip_ceiling |
| 2026-11-17 | #5824 | Match assessment category IDs case-insensitively and avoid partial-word classification. |
| 2026-11-17 | #5826 | Make the display-maths checker honour code-fence character and length so nested fences no longer invert its state. |
| 2026-11-17 | #5817 | Honor explicit extension filters including empty sets and extensionless files |
| 2026-11-17 | #5815 | Reject malformed conversion entries and directory sources before dispatch |
| 2026-11-17 | #5814 | Preserve literal backslashes and HTML escaping in generated page title and description fields |
| 2026-11-17 | #5808 | Respect explicit empty content scans and omit directory candidates |
| 2026-11-17 | #5809 | Reject nonfinite numeric widget URL-state payloads while retaining schema bounds |
| 2026-11-17 | #5806 | Preserve escaped percent signs and following prose in LaTeX comment cleanup |
| 2026-11-17 | #5802 | Preserve literal backslashes in HTML metadata and visible title replacements |
| 2026-11-17 | #5799 | Honor include_root=False in Quarto discovery without duplicate root entries |
| 2026-11-17 | #5800 | Reject non-finite and boolean runtime performance budget limits. |
| 2026-11-17 | #5798 | Preserve matching code fence boundaries in the Quarto cross-reference scanner. |
| 2026-11-17 | #5795 | Count actual Black per-file stderr diagnostics and retain read-only checks |
| 2026-11-17 | #5788 | Validate redirect ledger document and route types and reject duplicate source routes |
| 2026-11-17 | #5785 | Cover canonical and legacy frontmatter fallback boundaries without changing parser behavior |
| 2026-11-17 | #5784 | Preserve network-path footer URLs during rendering and validation |
| 2026-11-17 | #5780 | Separate URL queries and protocol-relative URLs from local link filenames |
| 2026-11-17 | #5779 | Validate Quarto YAML document mappings before inspecting render configuration |
| 2026-11-17 | #5776 | check_bibliography_metadata: field() no longer reads booktitle as title or drops quoted values; offline tests added |
| 2026-11-17 | #5773 | Render notation smoke-test documents separately instead of passing the second page as a Pandoc input. |
| 2026-11-17 | #5771 | Keep Slack Take-Up fragment checks valid after development-log archiving |
| 2026-11-17 | #5768 | Distinguish constraint inverse inertia K_c from operational-space inertia K_c^-1 and provide a dimensional example. |
| 2026-11-17 | #5756 | Add UpstreamDrift install and headless guides to the agent manifest, preserve the headless documentation contract, and refresh README parity pins. |
| 2026-11-17 | #5766 | Correct SG hole-MDP terminal semantics: green-terminal preprocessing excludes putting from the value function. |
| 2026-11-17 | #5767 | Document pinned capture-to-model commands, reconstruction and smoothing objectives, marker imports, scaling and model export. |
| 2026-11-17 | #5746 | Validate Geometry of Motion landing-page chapter titles and anchors against manuscript metadata; refresh publication evidence for corrected Volume II links. |
| 2026-11-17 | #5754 | Volume 0 numbering pilot, ch01 worked examples, books prerequisite map. |
| 2026-11-17 | #5764 | Correct GoM input-field notation, align print/web tangent and time-interval definitions, and declare damping units and contraction aliases. |
| 2026-11-17 | #5752 | Add PoG ch27/ch31 UpstreamDrift ZTCF bridge includes; verify ledger paths at pin via raw.githubusercontent.com. |
| 2026-11-17 | #5748 | Add a Physics of Golf citation-integrity gate for obsolete keys, bibliography years and required chapter sources. |
| 2026-11-17 | #5753 | Ch28 effective-mass derivation, gear-effect closure, and #5599 regression tests |
| 2026-11-17 | #5765 | Disambiguate Chapter 29 gyroscopic, damping, null-basis, rate-map and full-bias notation in print and web sources. |
| 2026-11-17 | #5747 | Align Big Idea and About onboarding with the declared control contract and refresh bound audit evidence |
| 2026-11-17 | #5770 | Correct pointwise drift descriptions and remove an unsupported reachability claim. |
| 2026-11-16 | #5741 | Add CI contract checker for learning-path citations, chapter pointers, and blocked resource URLs (#5618). |
| 2026-11-16 | #5745 | Add CI check_motion_control_companions gate for contradictory sidecars |
| 2026-11-16 | #5740 | Lock #5613 mechanics-reference notation contracts in pytest. |
| 2026-11-16 | #5751 | Canonical two-hand F_d in NOTATION.md and killswitch post-delivery horizon disclosure. |
| 2026-11-16 | #5760 | Add FDM content and notation regression guards, including Lin and Pandy DOI attribution and a mis-citation self-test. |
| 2026-11-16 | #5742 | Lock Physics of Golf #5598 content corrections with regression tests. |
| 2026-11-16 | #5755 | Add agent conventions registry and JSON Schema validation for conventions and canonical parameters. |
| 2026-11-16 | #5761 | Project steward status 2026-11-16: refresh STATUS.md, mark IA-THEORY done on #4253 closure, submit DV-4253 resourcing to the Board. |
| 2026-11-16 | #5735 | Align Bosch integration assembly instructions with rewritten motion-control chapters. |
| 2026-11-16 | #5734 | Add PoG ch06/ch07 UpstreamDrift implementation bridge callouts and ledger entries. |
| 2026-11-16 | #5725 | Site frames table, PoG wrench ordering, delivery-angle table, and launch-monitor appendix alignment (partial #5593). |
| 2026-11-15 | #5731 | Add #5643 onboarding and datasets licence regression tests |
| 2026-11-15 | #5733 | Lock Theory Part 1 front-matter control wording with regression tests. |
| 2026-11-15 | #5732 | Disambiguate PhysicsEngine.compute_zvcf from site ZVCF on engine protocol page. |
| 2026-11-15 | #5729 | Add learning-path regression tests locking #5618 citation and pedagogy corrections. |
| 2026-11-15 | #5728 | Unify lay companion lead-trail differential-force notation and add #5609 regression guards. |
| 2026-11-15 | #5730 | Align FDM Drake autodiff permalinks with link_validation evidence pin |
| 2026-11-15 | #5726 | Expose canonical_parameters.json in agent manifest and tighten symbol registry parity tests. |
| 2026-11-15 | #5727 | Document parameters JSON SSOT on the parameters page and add #5595 acceptance regression tests. |
| 2026-11-15 | #5723 | Trust panel–registry consistency and claim-audit --check regression tests. |
| 2026-11-15 | #5722 | Harmonise GoM ch08 LaTeX DIR vs DCR and add #5592 notation regression guards. |
| 2026-11-15 | #5719 | Document peak_per_channel default and record input_set_norm on Option A comparison JSON. |
| 2026-11-15 | #5634 | Correct UpstreamDrift accuracy on models, repositories, and programming pages; re-pin companion to d56e3709.; Align programming companion copy and generator with the 85-record program registry. |
| 2026-11-15 | #5717 | Companion launcher and UpstreamDrift README checks fetch only from https://raw.githubusercontent.com (bandit B310), so the pre-push security scan passes again |
| 2026-11-14 | #5654 | UpstreamDrift engine protocol reference page (drift/control, defaults, validation). |
| 2026-11-14 | #5681 | Harmonise Geometry of Motion notation with NOTATION.md: constrained symbols, transverse coordinates, chapter notation notes. |
| 2026-11-14 | #5651 | Physics of Golf content corrections (piezo form, shaft Cn, cross-refs, pedagogy) |
| 2026-11-14 | #5670 | Document UpstreamDrift humanoid balance, WBC, and learning/analytics gaps grounded in code. |
| 2026-11-14 | #5687 | Gate #5590 ZTCF and superposition figure embeds on pin provenance or explicit schematic labels. |
| 2026-11-14 | #5662 | Add llms.txt agent entry point, extend symbol registry v2 from NOTATION.md, and CI freshness gates. |
| 2026-11-14 | #5699 | Extend canonical parameters with ball MOI, chapter literal checks, and glob scanning |
| 2026-11-14 | #5686 | Companion pin bump, launcher-tile CI gate, README parity fetch, FDM dead links |
| 2026-11-14 | #5697 | Reconcile claim_registry.json, per-file provenance SHA-256 hashes, ZTCF/DCR wording, and companion software-artifact tiering. |
| 2026-11-14 | #5692 | Restore clean pre-push checks across PARAMETERS.md Prettier ignore, double-pendulum mypy, and model-map noqa. |
| 2026-11-14 | #5669 | UpstreamDrift capture-to-model pipeline reference (calibration through export). |
| 2026-11-14 | #5703 | Unify proximal-distal monograph differential hand-force symbol and normal-mode sign wording across Chapters 3b, 5, and 5b |
| 2026-11-14 | #5680 | Harmonise PoG ch08/ch10/ch25 notation with NOTATION.md; extend notation gate |
| 2026-11-14 | #5563 | Branch-local KaTeX metadata override and Theory Part 1 build-time compare script. |
| 2026-11-13 | #5704 | FDM runtime glossary: motion-matching terms of art and run-102 config keys |
| 2026-11-13 | #5702 | Re-pin proximal-distal workbench and Chapter 28 synthesis to UpstreamDrift 3462749d8 and align disclosure contracts |
| 2026-11-13 | #5691 | Fix broken ch12 companion link in upstreamdrift-physics-models article |
| 2026-11-13 | #5683 | Normalize SBOM git commit timestamps to UTC Z for CycloneDX determinism across Git %cI formats. |
| 2026-11-13 | #5647 | Programming Companion onboarding entrypoints; datasets ledger CC BY 4.0 alignment. |
| 2026-11-13 | #5648 | Gemini panel CVE-A3–A6: technology article citation fixes, launch-monitor figure generator, Cheetham significance. |
| 2026-11-13 | #5644 | Wrist article: evidence-aligned constraint takeaway, illustrative Iγ label, UpstreamDrift Simscape links. |
| 2026-11-13 | #5645 | Align theory-part1 front matter with the model-conditioned drift contract. |
| 2026-11-13 | #5646 | Shot-pattern article artifacts, generators, and trust ledger evidence paths. |
| 2026-11-13 | #5663 | Publish UpstreamDrift getting-started and headless/agent guides; README install CI gate; llms.txt |
| 2026-11-13 | #5664 | Document UpstreamDrift ball flight, impact, putting and injury models with site–code mismatch flags (Refs #5624). |
| 2026-11-13 | #5667 | FDM runtime reference: acceptance gates, two-window fit, ground-support pipeline, contact law, glossary |
| 2026-11-13 | #5689 | Use defusedxml in golf_model_map to satisfy pre-push bandit B314 |
| 2026-11-13 | #5698 | Add Simscape golfer-scapula/2.0 DOF/sign table generator, ISB Cardan conventions, and two-hand grasp map |
| 2026-11-13 | #5659 | MuJoCo golf model-map reference with vendored MJCF snapshots and generator (slice 1). |
| 2026-11-13 | #5650 | Add UpstreamDrift conventions reference page (pinned c8814a1b9d) with nav entry |
| 2026-11-13 | #5695 | Reconcile learning-path weekly schedules and module hour totals with 16-week path budgets. |
| 2026-11-13 | #5668 | Fix learning-path and resources citations, chapter pointers, and workflow install commands |
| 2026-11-13 | #5694 | Fix manifesto gravity/drift notation, Bosch .bib defects, and technology hub blurb |
| 2026-11-13 | #5665 | Remove stale motion-control JSX/transcript; align companions with rewritten chapters. |
| 2026-11-13 | #5678 | Align ball, putting, slack notation and toy-model prose with NOTATION.md |
| 2026-11-13 | #5656 | Mechanics reference notation: mobility disambiguation, fibre symbols, reciprocity, ICC front matter |
| 2026-11-13 | #5655 | Tangent-hyperplane notation, rate-set definition, citations |
| 2026-11-13 | #5677 | Disclose WSCG trace timing and planar wrist limits; fix Kao, Borzelli, and Tucker bibliography records; align articulated-engine versions with pinned JSON. |
| 2026-11-13 | #5637 | Proximal-distal energy ledger, closure claims, and H4 verdict strength. |
| 2026-11-13 | #5658 | Unify lay companion UpstreamDrift pin and fix review defects |
| 2026-11-13 | #5657 | FDM book: Hermite-Simpson, notation table, core equations, UD link fixes |
| 2026-11-13 | #5636 | FDM worked examples corrected; reproduction script and chapter consistency fixes. |
| 2026-11-13 | #5653 | Sync GoM book landing pages with rendered chapters and archive stale audit runbooks.; Confirm GoM book landing pages and archived audit runbooks (no further landing edits this PR). |
| 2026-11-13 | #5674 | Geometry of Motion citation defects: primary sources, contact ledger, and bibliography hygiene. |
| 2026-11-13 | #5676 | Geometry of Motion pedagogy: prerequisites map, cross-refs, KKT display, contraction pedagogy, Vol 0 numbering pilot |
| 2026-11-13 | #5649 | Geometry of Motion: cascade vs partial contraction, LQR rho, floating-base gravity, Van der Pol; GoM ch04: cascade vs partial contraction pedagogy, LaTeX parity, proof paragraph order. |
| 2026-11-13 | #5672 | Pinned UpstreamDrift implementation bridge includes for GOM vol0 and PoG algorithm chapters; added ledger and CI gate. |
| 2026-11-13 | #5675 | Physics of Golf citation metadata, impact sourcing, and motor-control literature |
| 2026-11-13 | #5660 | Physics of Golf: worked examples for impact, JCS, URDF, putting, calibration tables |
| 2026-11-13 | #5671 | Rebuild PARAMETERS.md from sourced canonical registry with CI check |
| 2026-11-13 | #5693 | Align onboarding control copy, single evidence ladder, canonical badges, and inventory counts (#5594). |
| 2026-11-13 | #5661 | Harmonize canonical DCR, DIR, and chart-dependence claims across site (#5592). |
| 2026-11-13 | #5666 | Replace hand-drawn core-theory ZTCF and superposition figures with pinned model simulations. |
| 2026-11-13 | #5633 | DgCR restitution (not aerodynamic); COR passive-impact qualifier; NOTATION lower half + glossaries: Euler, twist/wrench, COR, quaternion, RHR |
| 2026-11-13 | #5635 | Align ZVCF with NOTATION control operand; claim ad-zvcf-001; notation guard |
| 2026-11-13 | #5628 | Foreshortened flexible pendulum: geometric stiffening, quadrature tests, critique resolution |
| 2026-11-13 | #5690 | Restore existing JULES_APP secret fallback in collate-changes.yml |
| 2026-11-13 | #5568 | Peak-per-channel correction-authority support replaces Cauchy-Schwarz outer bound. |
| 2026-11-12 | #5652 | Harden CI apt bootstrap for static-checks and E2E Playwright system deps. |
| 2026-11-11 | #5629 | WEB-06.3 sandbox club defaults with COM/inertia; drift-plus-control caption units. |
| 2026-11-10 | #5585 | Switch Jules workflow credentials to the fleet app and remove Jules closer workflows |
| 2026-11-10 | #5583 | Add result contract, solver truth tables, and vocabulary gates |
| 2026-11-10 | #5564 | Option A A-4 comparison module, golden metrics JSON, claim ad-dcr-003, results note |
| 2026-11-10 | #5582 | Add stdlib lifecycle transition kernel and ADR-0004 per owner decision |
| 2026-11-10 | #5571 | Reject hosted runner routing guard runs on all PRs without bypass job |
| 2026-11-10 | #5569 | fix discrete-time LTV reachability Gramian backward recursion in correction_authority_evaluator |
| 2026-11-09 | #5552 | Freeze the dated Option A input definitions, rad-space bound scope, and single-fixture claim boundary for Slice 1 of #5550. |
| 2026-11-08 | #5548 | Clarify nested PDF/LFS intent and reproducible build-artifact retention policy |
| 2026-11-08 | #5545 | retry live public site verification on transient subresource 5xx and remote cell failures |
| 2026-11-07 | #5540 | VIS-SITE-4: first draft page with embedded UD render tracing the #5423 audit top pick through vis-video |
| 2026-11-07 | #5538 | Feynman corrections for Slack Take-Up as a Witness |
| 2026-11-07 | #5534 | MM-6: Quarto render verification with resolving citations and F1-F8 figures |
| 2026-11-07 | #5533 | Use pr_update_guard preflight in collate-changes.yml so dirty collation PRs can rebuild |
| 2026-11-07 | #5524 | Document redirect for unpublished Slack Take-Up article URL (#5362, deploy URL stability) |
| 2026-11-07 | #5511 | Extend deploy-pages timeout for large site sync (fleet-main-health) |
| 2026-11-07 | #5518 | Slack Take-Up witness Feynman/Karl pass as offline draft (#5518) |
| 2026-11-07 | #5492 | Lay review fixes for Drift vs Control article and ZTCF draft page |
| 2026-11-07 | #5525 | Feynman and Karl accuracy and prose corrections for Drift Is the Past |
| 2026-11-07 | #5491 | Correct Alpha War koike2019joint bibliography metadata |
| 2026-11-07 | #5498 | Align proximal-distal article ZVCF prose with NOTATION (#5498) |
| 2026-11-07 | #5506 | Align Physics of Golf ch06 ZVCF with NOTATION (control operand) |
| 2026-11-07 | #5474 | Draft 3D golfer viewer: vanilla-JS perspective SVG viewer playing a small synthetic stick-figure clip, offline, no new dependencies |
| 2026-11-07 | #5527 | MM-5: review panel critique across math, measurement, numerical, and pedagogy seats with draft refinements |
| 2026-11-07 | #5515 | MM-4: draft Part 1 and Part 2 for motion measurement with metric convention cards |
| 2026-11-07 | #5512 | MM-3: Figures F1-F8 and small interactive companion for motion measurement |
| 2026-11-07 | #5490 | MM-2: seeded analytic rotation fixtures and calculations for the motion-measurement article (tests first) |
| 2026-11-07 | #5479 | Wire build manifest and CycloneDX SBOM into Deploy Website; publish as a 90-day workflow artifact |
| 2026-11-07 | #5495 | Retarget Slack Take-Up witness article DL from #5136 (#5282 option a) |
| 2026-11-07 | #5520 | Add validated three-run Lighthouse math-cost summaries and diagnostic baseline receipts |
| 2026-11-07 | #5521 | Reconcile launch-outline candidates with pending rights-ledger rows |
| 2026-11-07 | #5516 | Add humanoid phase-0 index and upstream reuse map contract tests |
| 2026-11-07 | #5484 | Add the UpstreamDrift reuse map with contract-validation checklists (phase 0, docs only) |
| 2026-11-07 | #5523 | Leave modified keyboard shortcuts untouched by lazy search |
| 2026-11-07 | #5362 | Unpublish Slack Take-Up witness article pending publication gate (#5136) |
| 2026-11-07 | #5505 | Grandfather evidence-rung qualified token in drift lay guide front matter |
| 2026-11-07 | #5522 | Bump PR body lint caller pin to 3b5e9f54febbd730bc2a650dc9193d26922ff49f and drop report_only |
| 2026-11-06 | #5482 | MM-1: motion-measurement article plan, verified references and registry mapping (plan only, no publication) |
| 2026-11-06 | #5486 | Measure math-rendering cost on Theory Part 1 from the nightly Lighthouse report (script, test, evidence doc; no SSR prototype yet) |
| 2026-11-06 | #5477 | SBOM generator: scripts/write_sbom.py emits a deterministic CycloneDX 1.5 JSON SBOM from requirements-docker.lock and package-lock.json, with --check for staleness (publication and deploy wiring remain) |
| 2026-11-05 | #5471 | Draft-page support: vis-video reaches shared static media via leading ../, and drafts are skipped by the site gate, search index and public manifest |
| 2026-11-05 | #5468 | Add the VIS-SITE-4 draft page embedding the AD-generated ZTCF explainer through vis-video, honestly labelled as not a traced UpstreamDrift render; allow leading ../ media paths in the shortcode |
| 2026-11-05 | #5456 | Trace 201 proximal-distal figures through a UD figure-map record and check it against the pinned UD map in CI |
| 2026-11-05 | #5455 | Figure gate accepts UD figure-map records: a separate record kind that traces UD-projected figures to their run by sha256 and run_id, without mocap review attestations |
| 2026-11-05 | #5438 | Restore ZVCF=control and ZTCF=drift in NOTATION.md and mechanics includes (#5430) |
| 2026-11-05 | #5458 | Add the accessible vis-video shortcode for local WebM/MP4 embeds (poster, captions, lazy, no autoplay, provenance record) and trace embedded videos in the figure gate |
| 2026-11-05 | #5457 | Draft site visual-placement audit table for VIS-SITE (page, concept, proposed visual, UD source, priority) |
| 2026-11-04 | #5452 | Update critiques responses to reflect ZVCF = control and instant-vs-trajectory distinction. |
| 2026-11-04 | #5451 | Exactness box for ZTCF/ZVCF decomposition, control-affine / IAA comparison, and naming note. |
| 2026-11-04 | #5446 | Add lay guide to ZTCF and ZVCF reconciling time and active/passive lenses with snapshot caveats and mechanics baselines (#5440) |
| 2026-11-04 | #5449 | Figure exemptions now state provenance: the proximal-distal figures projected from the pinned UpstreamDrift release cite its commit with a hash pin and an explicit no-run-identity marker, the companion figures name their generator scripts, and the rest are marked origin unrecorded |
| 2026-11-04 | #5445 | CI gate: a non-draft page may embed a figure only when a verified projection record traces it or an explicit, reasoned exemption covers it; draft pages warn |
| 2026-11-04 | #5442 | Add the provenance caption shortcode: a figure caption naming the UpstreamDrift model, run_id, commit and claim class, linked only to the public UD repo (fail closed on bad values) |
| 2026-11-04 | #5436 | Retire hyperplane display titles in the compact tangent-space series (Parts 1–7) and hub. |
| 2026-11-04 | #5428 | Bind every markerless-mocap projection artifact to its UpstreamDrift model_id, run_id, ud_commit and claim class (fail closed) |
| 2026-11-04 | #5435 | Evidence check asserts drift+control=total and ZVCF=control |
| 2026-11-04 | #5437 | Rewrite Decision 4: ZVCF = control; terminology gate flags gravity-only ZVCF and ZTCF+control-preserved double count. |
| 2026-11-03 | #5390 | Add report-only pr-body-lint pull_request_target caller (RM reusable workflow) and contract test. |
| 2026-11-03 | #5386 | Build manifest writer: scripts/write_build_manifest.py records the commit, Quarto version and lockfile SHA-256 digests against schemas/build-manifest.schema.json, with --check for staleness (SBOM and deploy wiring remain) |
| 2026-11-03 | #5348 | Mobile MathJax minScale, math-mobile CSS, and diagram min-width floors |
| 2026-11-03 | #5385 | Phone layout audit manifest: Playwright mobile smoke and Lighthouse read one route and viewport set (iPhone 390x844, Android 360x800) |
| 2026-11-03 | #5382 | Seed the exact-key Quarto E2E render cache on main push so PRs and merge groups can restore it (WEB-13.1 #4595) |
| 2026-11-03 | #5309 | Panel-refined draft of Managing Slack in Linked Systems (do not merge); Publish panel-refined Managing Slack in Linked Systems (#5135, #5309) |
| 2026-11-02 | #5360 | Restore swallowed LaTeX escapes in After One Solution and gate articles/*.qmd control bytes |
| 2026-11-02 | #5361 | Add label-merge-guard workflow enforcing do-not-merge and do-not-automate holds |
| 2026-11-02 | #5328 | Add phone-side padding on full-layout main content (#5323) |
| 2026-11-02 | #5357 | Backlog slice delivery for #5317; Backlog slice delivery for #5318; Backlog slice delivery for #5321 |
| 2026-11-02 | #5349 | Backlog slice delivery for #5185 |
| 2026-11-02 | #5345 | Weekly Python and npm patch bumps; pytest held at 9.1.x per pyproject cap |
| 2026-11-02 | #5356 | Backlog slice delivery for #5320 |
| 2026-11-02 | #5343 | Service worker: update notice only when a cached asset really changed, network-first JSON/CSV data, compact phone notice |
| 2026-11-02 | #5340 | Phone-viewport Playwright smoke spec in e2e-tests and a warn-only nightly Lighthouse mobile baseline |
| 2026-11-02 | #5339 | Coarse-pointer 44px touch targets for site chrome: secondary-nav sidebar toggle, title-block category chips, Code tools button |
| 2026-11-02 | #5335 | Phones: the <=480px display-math step-down goes from 0.85em to 0.82em, so theory-part1's near-fit equations no longer scroll at 390px; title-block meta headings, category chips and the BibTeX citation block hold a 12px floor |
| 2026-11-02 | #5337 | Phone off-canvas docked sidebar: bounded width, 44px rows, current-page bar, dimmed scrim and close button |
| 2026-11-02 | #5333 | Conflict Disarm now calls the public fleet-workflows reusable workflow pinned to 367b182c instead of an inlined sweep; dry_run stays true by default, and a contract test guards the uses: ref and the full-SHA pin |
| 2026-11-02 | #5330 | Coarse-pointer 44px touch targets for sandbox, converter, dataset explorer, maturity badge |
| 2026-11-02 | #5311 | Slack take-up: first-publication date and open post-hoc pass-bar disclosure |
| 2026-11-01 | #5310 | Rename citation key koike2020 to choi2020grip (Choi and Park 2020) across the series |
| 2026-11-01 | #5308 | Apply Karl lay-reader and Feynman prose refinements to Slack Take-Up as a Witness |
| 2026-11-01 | #5270 | Retire remaining 'hyperplane' display text in the manuscript terminology heading and the book Ch.4 blurb; mathematical object names were already disambiguated |
| 2026-11-01 | #5305 | Cross-Browser Nightly renders the site once in a build-site job; the firefox and webkit legs download it instead of each rendering under a 45-minute timeout |
| 2026-11-01 | #5303 | Conflict Disarm App token scoped to AffineDrift and Repository_Management with contents read, pull-requests write and issues write |
| 2026-11-01 | #5297 | Close UX slice 3: component headings use scale tokens; axe/Lighthouse evidence on live pages |
| 2026-11-01 | #5296 | Conflict Disarm runs its job inline (reading RM's conflict_disarm script via an App-token checkout) instead of calling an internal Repository_Management reusable workflow, which a public repo cannot do, so it no longer fails every run with 0 jobs |
| 2026-11-01 | #5294 | Fence the GAAI ci-watch-and-fix skill in project rules and collapse the duplicated CI Watch section (RM #2567). |
| 2026-11-01 | #5290 | docs: root REVIEW.md with AffineDrift review rules (RM #2565 rollout) |
| 2026-10-31 | #5279 | Keep the phone search control in the single-row navigation header |
| 2026-10-31 | #5280 | Meet the measured reading-width target on Theory Part 1 and chapter 3. |
| 2026-10-31 | #5285 | Unblock Collate Change Fragments: drop the two re-added #5136 fragments and retarget the in-review slack take-up article fragment to #5284 (owner ruling, option a); Draft the Slack Take-Up as a Witness article (synthetic study, figures, Argon verification from PR #5140), revised with Feynman's prose pass and Karl's lay-review accuracy fixes; unpublished, do-not-merge pending the publication gate |
| 2026-10-31 | #5278 | Measure passive RK4 energy drift in ztcf-explorer and drift-control-sandbox; keep RK4 in both, enforced by a headless Jest threshold test |
| 2026-10-31 | #5283 | Expose the ZTCF explorer through a window.AffineDriftWidgets controller (getState/setParam/step) with a polite live readout, keyboard and axe e2e coverage |
| 2026-10-31 | #5281 | Run the Cross-Browser Nightly failure reporter as `python3 -m scripts.report_e2e_browser_failures` so its `scripts.*` import resolves, with a test that flags any workflow running a `scripts.*` importer by path |
| 2026-10-31 | #5265 | Bootstrap Python requirements before the nightly Quarto render |
| 2026-10-31 | #5277 | Close-out: hub and book Ch.1 summaries match manuscript affine wording (#5188 area). |
| 2026-10-31 | #5269 | Outline three humanoid launch series with rights and publication gates |
| 2026-10-31 | #5268 | Document humanoid audiences and planning metadata contract with UX handoff |
| 2026-10-31 | #5266 | Add phase-zero humanoid rights ledger with five pending artifact reviews and AMASS hold |
| 2026-10-31 | #5267 | Record proposed humanoid expansion scope, upstream boundary and phase gates |
| 2026-10-31 | #5276 | Reduce the site-search index, remove chrome text, rank the double-pendulum chapter, and fit the phone search panel to the viewport |
| 2026-10-31 | #5271 | Home hero first, balanced hero column, figure capped near design size, hub prose capped to reading measure |
| 2026-10-31 | #5273 | UX slice 5: compact article opening (title card, abstract, summary/takeaways/caveats cards) and a title-fallback filter for empty title headings |
| 2026-10-31 | #5272 | Apply shared typography tokens to rendered pages and the Physics of Golf book; update the PDF dependency baseline. |
| 2026-10-31 | #5275 | Bump pypdf to 6.21.4 to clear pip-audit CVE-2026-119203–119209 blocking CI.; Close-out: Volume I book chapter read links verified on main (#5188); no further content change. |
| 2026-10-30 | #5261 | Specify and implement versioned, bounded #state= URL-hash state contract for dcr-visualizer (#5255) |
| 2026-10-30 | #5260 | Draft JSON Schema and provenance field spec for asset_manifest.json (#5251) |
| 2026-10-30 | #5259 | Measure 60-day AGENT_HANDOFF.md and _quarto.yml conflict frequency and recommend no-go on .agent/state split (#5250) |
| 2026-10-30 | #5258 | Audit self-hosted assets, SRI, and CSP against ADR 0002 with post-render SRI check (#5252) |
| 2026-10-30 | #5257 | Audit CI workflow permissions, untrusted run interpolations, and action SHA pins (#5249) |
| 2026-10-29 | #5235 | UX slice 3: one heading face token, strict h1-h4 scale, 1rem body floor, no mid-word breaks, custom.scss mirrors tokens |
| 2026-10-29 | #5238 | UX slice 4: labelled in-header theme toggle, one-row phone header, unique nav landmarks, no first-visit update toast |
| 2026-10-29 | #5237 | Option A-4 prerequisite: vendor the UpstreamDrift Option A reference trace with sha256 and recomputed payload-digest verification, and a verified loader |
| 2026-10-29 | #5189 | Tighten Part 4/7 residual Gronwall bound; de-emphasize fixed-trajectory integral naming in thesis |
| 2026-10-29 | #5188 | Tangent-Space review PR A: affine hub/book summaries and Volume I chapter read links |
| 2026-10-29 | #5236 | Option A-4 prerequisite: drop the discarded discrete_lqr stabilisability probe from the #5208 correction-authority evaluator (0.38 s per call, result never used); red-then-green regression test |
| 2026-10-29 | #5239 | Record redirect for unpublished Slack article to restore URL stability check in deploy workflow |
| 2026-10-28 | #5231 | Pin merged UpstreamDrift companion commits and refresh article status |
| 2026-10-27 | #5145 | Draft the Managing Slack in Linked Systems article for panel review, with verified bibliography and number-pinning contract tests |
| 2026-10-27 | #5214 | Add offline LTV correction-authority evaluator with backward Gramian recursion and condition-number gate |
| 2026-10-27 | #5220 | Dedupe citation_reference meta tags in post-render performance and validate single emission |
| 2026-10-26 | #5222 | Neutralize dynamic page container inline min-height in post-render and CSS to eliminate mobile article CLS |
| 2026-10-26 | #5223 | Add intrinsic dimensions and aspect-ratio CSS to home hero graphic to reduce home page CLS < 0.1 |
| 2026-10-26 | #5221 | Switch page-feedback mailto fallback to dashboard@affinedrift.com |
| 2026-10-26 | #5218 | Archive old terminal development-log entries |
| 2026-10-26 | #5219 | Guard unguarded split on head closing tag in post-render scripts |
| 2026-10-26 | #5210 | Preregister simulation-only correction-authority analysis contract and edge-case oracles. |
| 2026-10-26 | #5150 | Add the Toy B two-hand take-up study, its event-time observability counts, the matched pair and the first-order check from PR #5140 for #5136 |
| 2026-10-26 | #5144 | Add the slack-representation sensitivity studies, counter-pair sweep, data builder and figures for the Managing Slack in Linked Systems article |
| 2026-10-26 | #5148 | Add the core slack-representation transmission model (dead-zone, smooth-spring, activation and unequal-lag channels, play operator, preparation split) with its tests for the Managing Slack in Linked Systems article |
| 2026-10-26 | #5142 | Port the lead-wrist preload dead-zone and muscle models with reproduction tests |
| 2026-10-26 | #5149 | Add the shared dead-zone chain core, the Toy A train study and the Toy C grasp-kernel counts for #5136 |
| 2026-10-25 | #5173 | UX slice 1: remove article page grid column-gap and restore mobile reading width |
| 2026-10-25 | #5199 | Exclude test HTML fixtures from repository link scan so Deploy Website passes |
| 2026-10-25 | #5179 | Scope Google Scholar exports, post-render head performance fixes, and deferred theme/search scripts for UX slice 2. |
| 2026-10-24 | #5162 | Add Cursor Cloud environment.json fleet bootstrap (RM cursor-cloud-bootstrap). |
| 2026-10-24 | #5157 | Refresh governance-vocabulary baseline after NSE and FDM reader-prose additions |
| 2026-10-24 | #5154 | Refresh NSE AD-3 agent handoff after article delivery on main |
| 2026-10-24 | #5152 | Correct the false if-and-only-if in the After One Solution level sub-fibre claim: end levels may be facets |
| 2026-10-24 | #5141 | Add nonlinear solution-manifold continuation examples (tangent predictor, Gauss-Newton corrector, rank-drop counterexample) and tests for the null-space exploration section (P6) |
| 2026-10-24 | #5133 | Bump pypdf to 6.21.2 to clear CVE-2026-115572/115580/115585 failing pip-audit |
| 2026-10-24 | #5128 | Add .oss-scanner/ security-scan contract (project.yaml, offline audit Dockerfile, threat model) for the fleet scanner pilot |
| 2026-10-24 | #5107 | Add the After One Solution article on exploring dynamically equivalent force allocations (propositions P1-P7, shared-example loader, verified bibliography); Register the After One Solution article: claim-audit route record, articles listing, reciprocal links, notation entries, bibliography registration and review-required UpstreamDrift draft-PR pins |
| 2026-10-23 | #5101 | Add nonlinear solution-manifold continuation examples (tangent predictor, Gauss-Newton corrector, rank-drop counterexample) and tests for the null-space exploration section (P6) |
| 2026-10-23 | #5114 | Add conflict-disarm caller workflow (dry-run) for RM rollout |
| 2026-10-23 | #5100 | Add null-space exploration companion examples and property tests for propositions P1-P5 and P7 (AD-1 of #5093) |
| 2026-10-22 | #5117 | Synchronize patched dependencies and repair accessible control names |
| 2026-10-22 | #5118 | Document CI Standard PR Job-Timing Profile |
| 2026-10-22 | #5119 | Protect the Pinned Shot-Pattern Review from Prettier; Filter CI Render Cache Inputs Without Reducing Validation; Keep companion pin writes offline by using only an installed local formatter with a bounded timeout. |
| 2026-10-22 | #5110 | Lock prettier drift contracts for shot-pattern and companion snapshots |
| 2026-10-22 | #5111 | Close FDM book provenance guards: link_validation contract, speedup lint helper, structural-integrity test labels (#5088) |
| 2026-10-20 | #5104 | Apply prettier to files already drifted on main; ignore the attested companion snapshot |
| 2026-10-20 | #5099 | Forward Dynamics Matching book: SHA-256 provenance for cited UpstreamDrift artifacts, gate-number regression tests, promoted-speedup lint |
| 2026-10-19 | #5090 | Fix WCAG 2.5.3 label-content-name-mismatch on reading-time and Quarto TOC landmarks |
| 2026-10-19 | #5076 | Add Fleet Critic review of the recovered Forward Dynamics Matching book: unverified cross-repo numeric claims, structure-only tests, unguarded editorial policy (#5088) |
| 2026-10-18 | #5082 | Reconcile 71 development-log review entries with merged delivery and outstanding acceptance evidence |
| 2026-10-17 | #5079 | Clarify that positive-dimensional null-space families remain uncountable while equality elimination reduces independent coordinates and finite-resolution candidates; add a checked optimization example and cross-link. |
| 2026-10-16 | #5074 | Adversarial review 2026-10-16: 35 findings with draft PR pitches under docs/development/adversarial-review/ |
| 2026-10-15 | #5070 | Recover Forward Dynamics Matching research book from cloud session and add structure verification tests |
| 2026-10-14 | #5068 | Import governed UpstreamDrift proximal-distal release fixing Koike (2016) proceedings metadata |
| 2026-10-14 | #5066 | Add Golf_Control_Theory and scope-and-limits pages to fix broken link resolution on main |
| 2026-10-14 | #5047 | Implement What This Means for Golfers and Coaches Lua filter with epistemic guardrails and roll out to core articles |
| 2026-10-14 | #5061 | Restructure navbar into six single-purpose menus with zero duplicate links |
| 2026-10-14 | #5046 | Add ZTCF and DCR falsification atlases and publish Model-to-Human Validation Roadmap |
| 2026-10-14 | #5058 | Redesign home page around audience routing, progressive math disclosure, and scientific trust strip |
| 2026-10-14 | #5060 | Remove global margin/padding reset from styles.css and document design tokens and component gallery |
| 2026-10-14 | #5052 | Register 12 core biomechanical and control-theoretic theses in claim_registry.json |
| 2026-10-14 | #5053 | Consolidate repeated inline caveats into structured caveats front-matter on software.qmd and philosophy.qmd |
| 2026-10-14 | #5051 | Add accessible theme-adaptive Drift Plus Control SVG vector-field diagram and embed on start-here.qmd |
| 2026-10-14 | #5050 | Rewrite plain-language summaries to pass Grade 10 readability gate and keep Layman's Terms blocks open |
| 2026-10-14 | #5054 | Withdraw the synthetic reader-validation study: its participant data was generated, not collected; remove the generator, schema, published JSON and partial |
| 2026-10-14 | #5045 | Retry live gate on transient subresource 5xx |
| 2026-10-14 | #5048 | Triage unknown critique severities in claim_critique_ledger.json and enforce non-unknown severity contract |
| 2026-10-14 | #5049 | Publish AffineDrift adversarial audit, document 3-tier engine equivalency in companion catalog, and link Big Idea explainer |
| 2026-10-13 | #5043 | Adjudicate historical screw-theory research outline (#4719) |
| 2026-10-13 | #5026 | Generate tools capability catalog and golden-vector parity suite |
| 2026-10-13 | #5038 | Disclose the Tools #5431 distributed-convention fix on the proximal-distal workbench and impact-optimality pages (historical numbers kept and labelled) |
| 2026-10-13 | #5030 | Educator Resources page: four teaching modules (rotations, wrist constraint torques, proximal-distal energy accounting, control-affine counterfactuals) with objectives, reading paths and worked solutions; footer link; tests recompute every answer |
| 2026-10-13 | #5024 | Wire JOHNSON_2015_ARM into a spatial arm viewer on the model-ladder page with caveats and joint table |
| 2026-10-12 | #5021 | WEB-12.4: plain-language rewrite of entry pages (home, Overview, About, Tools, Learning Paths, Books hub, Resources hub) with every caveat preserved; source digests re-pinned |
| 2026-10-12 | #5022 | Record the Verified Shot-Pattern Publication Closure; Keep a running revision-bound website deployment active while newer pushes coalesce |
| 2026-10-12 | #5020 | Add cited 3D arm chain JOHNSON_2015_ARM (axes, limits, lengths from Johnson 2015) and allow zero-length rotation-only segments in GolfModel3D |
| 2026-10-12 | #5016 | Keep the published shot-pattern article title readable on mobile |
| 2026-10-12 | #5012 | Consolidate pages/tools.qmd scope caveats into the WEB-03.4 caveats block (Refs 4589, page 1) |
| 2026-10-12 | #5013 | Add rigid SE(3) golf_model_3d forward-kinematics provider (slice 1; Refs issue 4973) |
| 2026-10-12 | #5005 | Prepare a model-conditional shot-pattern research article and share preview |
| 2026-10-12 | #5011 | Re-archive HANDOFF.md under the 200-line target |
| 2026-10-12 | #5008 | Consolidate Okabe-Ito palette CSS tokens into css/tokens/colors.css and add design token audit |
| 2026-10-12 | #5006 | Licensing: code MIT, written text and data CC BY 4.0 (LICENSE-CONTENT), README and COPYRIGHT updated (refs #4609) |
| 2026-10-11 | #5002 | Sync the agent-identity managed block and vendored automerge_guard.py: the owner's personal token is an approved agent identity |
| 2026-10-11 | #4999 | Clarify entry paths, share publication definitions, improve metadata, and reduce navigation HTML overhead |
| 2026-10-07 | #4995 | Move the Quarto output-dir from docs/ to the git-ignored _site/ so docs/ holds only tracked internal documentation; untrack the committed CSS/JS/PDF build mirrors, drop the markdown-pruning half of prune_internal_docs_from_deploy.py, and pin the separation in tests/test_site_output_dir.py. Supersedes draft #4683. |
| 2026-10-07 | #4991 | Archive HANDOFF.md (129 old sections) and shipped DEVELOPMENT_LOG.md entries (17) verbatim into docs/development/archive/ and the yearly DL archive (RM#1893). |
| 2026-10-06 | #4956 | Refresh requirements-docker.lock to match the python-minor-patch bump (hypothesis, markdown, mypy, ruff) |
| 2026-10-06 | #4988 | e2e touch-targets spec waits for fonts and finite animations/transitions before measuring, fixing sub-pixel (43.9998px) intermittent failures |
| 2026-10-06 | #4979 | WEB-01.1: Start Here entry page (what the site is, Drift Plus Control picture, persona cards, evidence labels, what the site is not), first navbar item and home primary CTA; grade 6.8; WEB-01.4: add The Big Idea in Five Minutes, an equation-free explainer of drift versus control, ZTCF and DCR with where-each-analogy-breaks notes, linked from Start Here, the home hero and Theory Part 1; share entry-page test contracts in tests/helpers/entry_pages.py; WEB-01.9: lay blocks on 18 core pages rewritten to grade <=10 and <=250 words with glossary links; tangent LAYMAN variants linked; content gate test added; Scientific falsifier, named measurement modality and honest power statement for all 8 research protocols (backward-compatible schema extension); WEB-06.3 Drift vs Control double-pendulum sandbox on theory Part 1: src/affine_control/double_pendulum_affine.py split, checked JS mirror, widget-parity v1 generator and fixture, Jest/pytest/Playwright class A checks; WEB-06.4: ZTCF counterfactual explorer on the ZTCF page; branches replayed through execute_ztcf_intervention; JS mirror parity-pinned to golf_model, dynamics, ztcf_contract and the v2 fixture; fixture SHA-256 and ledger critiques shown; Planar swing viewer on the model-ladder page: precomputed golf_model.py frames with drift vs input colouring; Phase 2 blocked on #4973; WEB-08.2: Drift Plus Control signature graphic, an inline theme-aware SVG generated from the SimplePendulum control-affine split, on the home page and theory Part 1 header; WEB-08.4: two captioned, data-generated animated explainers (drift vs control, ZTCF) with a reproducible encoder, manifest and --check gate; WEB-11.6 symbol hover references: NOTATION.md symbol table generates data/symbol_references.json; symbol-hover.lua marks \symref symbols on opted-in pages with MathJax class hooks plus a native details symbol list; js/symbol-hover.js adds pointer tooltips; theory Part 1 opts in.; Related Articles sections on 11 article pages; link-gate related-coverage baseline 31 to 20 (#3896 batch 3) |
| 2026-10-06 | #4984 | Close technical-review publication acceptance and preserve final evidence |
| 2026-10-05 | #4980 | Vendor automerge_guard and requeue_stalled_merges (stalled-merge requeue tooling) from Repository_Management, byte-identical to RM#2029; the vendored scripts/automerge_guard.py gets an explicit 801-line module-size limit (owner decision) because trimming it locally would fork the fleet copy |
| 2026-10-05 | #4977 | Clarify evidence terminology and preserve the final technical-review handoff |
| 2026-10-05 | #4953 | Prepare bounded corrections for experimental measurement, filtering and timing; Correct biological coupling, stiffness, inverse dynamics and force allocation; Correct joint screw-axis conventions, constraint mobility and soft-tissue stiffness; Establish checked inference, flexible-beam and control-model arguments; Separate neural evidence from dimensional and controller assumptions; Separate prediction, passive mechanics and stochastic-control assumptions; Distinguish action effects, rhythmic generators and motor-learning processes; Correct golf capstone acceleration attribution and synthetic dynamics; Correct platform, engine comparison and model construction contracts; Correct simulation, local optimization and feedback guarantees; Correct identification, RL benchmark and motion-analysis claims; Correct workbench capability, intervention and energy-diagnostic claims; Correct putting contact, slope, calibration and pendulum mechanics; Correct tangent-space, optimization, contraction and hybrid application claims; Annotate technical errors in fifteen historical tangent and integral drafts; Consolidate reviewed mechanics, control and historical corrections for main delivery; Correct publication introductions and complete generated-content review; Repair inherited development-log metadata and archive completed records without losing evidence; Complete impact and inverse-dynamics source review with book reconciliation; Route book readers to the corrected reviewed manuscript editions |
| 2026-10-05 | #4971 | Rename critiques/DEFENSE_STRATEGY to the neutral adjudication-summary with a Quarto alias and redirect-ledger entry |
| 2026-10-05 | #4970 | Evidence ladder: six rungs in config/maturity.yml, measured-record rule enforced for every page, How to Read lists the rungs |
| 2026-10-05 | #4962 | ci(security): re-vendor fail-closed fork_pr_runner_guard.py and fork_pr_guard_analysis.py from Repository_Management #2000; any step that reads the PR head fails unless the job is same-repo gated. |
| 2026-10-05 | #4942 | Related Articles coverage batch 2: 14 article and model pages leave the link-gate baseline |
| 2026-10-05 | #4958 | anti-phantom-merge rule 3 lists PR files via paginated REST API and fails closed above the 3000-file API cap |
| 2026-10-05 | #4944 | use a synthetic issue in the change-fragment round-trip test so real collations cannot collide with it |
| 2026-10-05 | #4891 | Preserve verified and unverified publication-date presentation while integrating parent delivery repairs; Integrate parent CI repairs without changing the accepted implementation appendix; Correct the connected flight, accuracy and design chapters with explicit uncertainty and validation limits; Prepare the camera geometry and commercial survey corrections with primary-source evidence |
| 2026-10-05 | #4889 | Clarify dimension types and bind educational integration claims to qualified provider evidence |
| 2026-10-05 | #4918 | Vendor RM-5 Change Fragment Tooling |
| 2026-10-04 | #4883 | Un-nest See Also callout headings on 17 pages, add series-navigation links to five tangent-hyperplane parts, prune 25 related-coverage baseline entries and guard against stale baseline entries. |
| 2026-10-04 | #4907 | Record Board decision D3(d) as accepted ADR 0002 (interactive technology stack: OJS plus self-hosted Pyodide, per-widget budgets, parity fixtures) and add an ADR index contract test. |
| 2026-10-03 | #4836 | Bound passive/distributed-control attribution and stability claims; reconcile the standalone series-spring example with a tested massless junction, segmented force input and complete mechanical energy accounting. |
| 2026-10-03 | #4845 | Correct local task-null geometry, rank-dependent force feasibility and UCM inference; publish a tested reaching-variance example with explicit PDF dependency carry-forward. |
| 2026-10-02 | #4837 | Align deployment workflow PUBLIC_SITE_URL to canonical apex domain https://affinedrift.com matching CNAME and _quarto.yml (#4573). |
| 2026-10-02 | #4834 | Add a separate generic historical-player local research consumer with canonical transport, strict schema and exact byte/hash pins, atomic draft install/recall and deterministic QMD. Reject junction escapes, contradictory image counts and qualification promotion; preserve rejected status, unknown physical timing and unauthorized distribution. Verify actual Tiger V14/Hogan V12 sanitized provider admission and local Quarto/browser preview without media, optimization or public deployment. Focused42 cases reach95.35% module coverage; final unchanged offline coverage retry passes6685 tests with93.51% src coverage above75% floor, retaining runtime/packaging retry history and existing skip/marker limits. CI cycle 1 documents twelve owned helpers without changing behavior; inherited nonblocking reader-vocabulary warnings remain unchanged. Ready-for-review PR #4834 targets main; implementation b10ecec30ea75d0d447e0b0642378e8578da2eb0 passed normal hooks and remote verification. |
| 2026-10-02 | #4829 | Correct ideomotor prediction, precision and action arguments; replace the zero-action Euler example with a tested finite-horizon torque search and bind six scoped technical findings. |
| 2026-10-02 | #4824 | Distinguish complete-state counterfactual interventions, nonlinear finite effects, geometry controls, archived numerical evidence and human inference in Chapter 11; verify worked examples and publication. |
| 2026-10-02 | #4822 | Formulate content deprecation and archive policy in CONTRIBUTING.md (WEB-13.9), add CSS styling for deprecated status banners and pills, retrofit early tangent-space drafts with metadata and notices, and add automated verification suite. |
| 2026-10-02 | #4820 | Qualify constrained forward-model assumptions, state memory and work accounting in Chapter 18; connect wrench, energy, causal and evidence reasoning in Chapter 28 and correct both schematic figures. |
| 2026-10-02 | #4818 | Correct Lagrangian energy and force accounting, flexible inertia, input levels, constrained reactions, moving-boundary work and counterfactual signs; verify nine examples and repair article panel and mobile title presentation. |
| 2026-10-02 | #4814 | Correct Chapter 22 event-state definitions, actuator history, finite-study scope, phase-work accounting and prospective causal timing; verify manufactured examples and regenerate the schematic threshold figure. |
| 2026-10-02 | #4812 | Correct Chapter 13 conjugate power, energy boundaries, moment transport, two-hand reactions, study scope and causal tests; qualify human attribution and regenerate the power-sign figure. |
| 2026-10-02 | #4810 | Correct Chapter 8 velocity sums, vector-speed peaks, empirical and finite-model evidence, and intervention limits; verify signed speed/energy examples and label sequence curves as schematic. |
| 2026-10-02 | #4808 | Distinguish sensitivity from parameter recovery in Chapter 21; verify noise covariance, nuisance profiles and wrench nullspaces, qualify synthetic evidence, and correct the conceptual figure. |
| 2026-10-02 | #4801 | Correct two-link torque coordinates, moving-hand reactions, limiting cases, and conditional inference in Chapter 7. |
| 2026-10-02 | #4799 | Qualify model-family observables, port power, full state, implementation independence, and evidence scope in Chapter 19. |
| 2026-10-02 | #4798 | Correct experimental controls, filter consistency, causal mediation, participant inference and equivalence decisions in Chapter 26; preserve model/human evidence boundaries. |
| 2026-10-02 | #4794 | Clarify constraint feasibility, moving-support work, reaction identifiability, full hand wrenches and shared drift in Chapter 6; test manufactured limits and preserve primary-source scope. |
| 2026-10-02 | #4790 | Clarify biological load inference, bounded muscle allocation, geometric stiffness, tendon energy and matched club tasks in Chapter 25; verify manufactured mechanics and primary-source limits. |
| 2026-10-02 | #4788 | Distinguish artifact identity, computational reproduction and physical validation in Chapter 27; retain release-profile limits and immutable provider references. |
| 2026-10-02 | #4785 | Distinguish system boundaries, contact work, COM pseudowork, observer power and gravity accounting in Chapter 2; add manufactured counterexamples and an explicit interaction-classification figure (#4783). |
| 2026-10-01 | #4780 | Configure Quarto listing on article index and add category vocabulary contract enforcement (#4501). |
| 2026-10-01 | #4781 | Add runtime performance budget configuration for ten representative routes, Playwright E2E budget spec, and CI verification script (#4570). |
| 2026-10-01 | #4777 | Expand axe-core verification in CI to scan dark theme and mobile viewports with multi-cell deduplication (#4562). |
| 2026-10-01 | #4782 | Correct moving-base replay and inertia inferences, enforcing power and provider evidence limits; verify manufactured cart-pendulum balances and clarify the schematic (#4774). |
| 2026-10-01 | #4776 | Preserve statement-separating newlines during deploy asset JS minification to prevent breaking Automatic Semicolon Insertion (ASI) (#4775). |
| 2026-10-01 | #4772 | Correct measured-golfer study attribution, sensor/model inference, repeated-swing uncertainty and human-validation boundaries in Chapter 24; replace evidence pyramid (#4771). |
| 2026-10-01 | #4779 | Add devcontainer configuration for reader run environment, allow .devcontainer in root hygiene, and add verification tests. |
| 2026-10-01 | #4778 | Standardize equation numbering to Quarto syntax and add test suite coverage in test_equation_numbering.py (#4580). |
| 2026-10-01 | #4773 | Record controllability-drift-ratio redirect in redirects.yml to restore URL stability check in deploy workflow (#4688). |
| 2026-10-01 | #4769 | Clarify speed, body energy, joint/segment power and shaft storage boundaries; add manufactured counterexamples and normalize the companion figure. |
| 2026-10-01 | #4761 | Refresh content inventory and ownership map snapshot for 207 pages and replace governance vocabulary in companion Chapter 16 (#4602). |
| 2026-10-01 | #4766 | Audit all 168 catalog references plus Gazette entry; correct patent mechanisms, attribution, dates and inference limits; preserve source-hashed dispositions and render revised book. |
| 2026-10-01 | #4765 | Correct moment-arm geometry, wrench–power and Jacobian mappings, singularity/inertia interpretation and matched scalar allocation evidence in Chapter 4. |
| 2026-10-01 | #4762 | Correct robust-speed risk, finite Pareto, provider sampling and selection claims; reproduce eight-program archived evidence and replace mismatched tradeoff figure. |
| 2026-10-01 | #4758 | Correct complete-state prediction, velocity reversal, memory, intervention and measurement claims with independent counterexamples and scoped evidence. |
| 2026-10-01 | #4755 | Correct arm–wrist task/wrench equivalence, preload dynamics and causal interpretation; publish archived transmission traces and scoped scientific evidence. |
| 2026-10-01 | #4752 | Correct shaft-memory power/state accounting, model screens, matching counts and speed endpoint; replace illustrative curves with a closed energy ledger. |
| 2026-10-01 | #4601 | Align Node.js versions across Dockerfile, CI workflows, and documentation via single-source .nvmrc pin (#4601). |
| 2026-10-01 | #4754 | Run the unchanged blocking source link check after rendering and RSS generation so /feed.xml exists during deployment. |
| 2026-10-01 | #4750 | Clarify atlas evidence and mechanical comparisons with synthetic checks; withhold an unsupported qualified release and preserve its prior record. |
| 2026-10-01 | #4748 | Correct the internal tangent critique: transported residual bounds, pendulum scaling, algorithm/evidence scope, contraction metrics and hybrid event sensitivity; preserve publication exclusion. |
| 2026-10-01 | #4745 | Correct Volume III muscle constitutive curves, parameter attribution, equilibrium domains, tendon and joint power, activation timing and stiffness; add executable mathematical checks. |
| 2026-10-01 | #4744 | Correct companion Chapter 9 force reference points, shaft-axis labels, coupled acceleration, two-hand geometric controls and power/measurement scope; regenerate its moment-arm illustration. |
| 2026-10-01 | #4741 | Clarify companion Chapter 10 force/work/energy boundaries, rotational and wrench power, residual coordinate work, and archived grid scope; register immutable archive provenance. |
| 2026-10-01 | #4734 | Deliver ground-reaction Chapter 16 rigor alongside Volume IV Chapter 4 latency, neural-layer, network-budget and EMG-synergy arguments with executable examples and bounded primary evidence; align evidence with Git bytes and isolate CI test inputs. |
| 2026-10-01 | #4728 | Rebalance on-ramp 3-hour tier estimates to 180 minutes, add duration contract tests, and mark audit findings corrected (#4695, #4691, RM#1879). |
| 2026-10-01 | #4732 | Correct ground power and system boundaries, counterfactual reaction definitions, archived matching normalization and causal interpretation in companion Chapter 16. |
| 2026-10-01 | #4725 | Qualify reference-library evidence, historical specifications, patent disclosures and launch-weight sensitivity; preserve prior chapter reviews. |
| 2026-10-01 | #4724 | Clarify spatial wrench power, observer and contact restrictions, projection sensitivity, and archived closure and native-engine evidence in companion Chapter 20. |
| 2026-09-29 | #4602 | Add a generated content inventory (word count, status, last-reviewed date, canonical pointer, inbound links, outbound broken links) as JSON/CSV artifacts and a dashboard page, verified in CI. |
| 2026-09-29 | #4614 | Adopt unified Theory Series naming across navbar, sidebar, titles, Article Index, and home page, retitle affine-nature-golf-swing as Consolidated Edition, and enforce title patterns from series metadata (#4499). |
| 2026-10-01 | #4720 | Reconcile heavy-hit coupling and moving-support impedance, boundary work, acoustic evidence limits, and proposed experiments. |
| 2026-09-30 | #4717 | Reconcile radar screw-kinematics observability, frame conventions, waveform budgets, and evidence limits in the launch-monitor appendix. |
| 2026-09-30 | #4714 | Bound impact energy optimality, inertia equivalence, solver evidence and golfer inference; reconcile linked summaries with preserved review history. |
| 2026-09-30 | #4712 | Reconcile companion two-hand wrench geometry, identifiability, power and archived contact/sensor evidence; correct mutable instrumented-grip citations while preserving immutable source scope. |
| 2026-09-29 | #4611 | Standardize equation numbering on Quarto {#eq-} syntax across ch05, ch09, ch03b, volume2_content, and superposition with cross-reference test coverage (#4580). |
| 2026-09-29 | #4612 | Remove Crawl-delay and /site_libs/ disallow from robots.txt, register robots.txt in Quarto resources, and add crawler rendering test coverage (#4571). |
| 2026-09-30 | #4716 | Classify Quarto JavaScript action URLs outside filesystem link checks while retaining missing-file failures. |
| 2026-09-30 | #4706 | Reconcile paired IAA biomechanics chapter signs, state and input maps, constrained/output accounting and primary-study inference. |
| 2026-09-29 | #4613 | Configure PEP 621 packaging for src/ namespace, build release wheel, attach wheel to releases, and add external import smoke tests (#4532). |
| 2026-09-30 | #4682 | Add a Binder `environment.yml` installing from `requirements.txt` so it opens the notebook scaffolds in JupyterLab (Binder build unverified), a shared Binder-launch include on every book's Notebook Workflow section and the notebooks README, and `code-tools: true` scoped to `articles/_metadata.yml` for per-page source downloads (#4538). |
| 2026-09-29 | #4592 | Recategorise the Drifter Manifesto series index and single-file edition from `critique` to a new controlled `opinion` category; declare the series index the canonical entry point and label the single-file edition an explicit non-canonical companion. |
| 2026-09-29 | #4599 | Consolidate the 7 cross-page "Recent Models" inline history scripts into a shared `initCategoryHistory()` in `js/history.js`; remove the 8 single-page "Recent X" history widgets on resources pages that only ever recorded the page itself; add Jest coverage for `history.js` and `home.js`. |
| 2026-09-29 | #4646 | Emit per-page citation metadata, Google Scholar tags, and Cite This Page block with BibTeX download (#4544). |
| 2026-09-30 | #4675 | Add RSS 2.0 structural validation to `scripts/generate_feed.py`, failing the build on an invalid feed instead of publishing one; the "items link to revision history" criterion is blocked on the still-open #4545 (WEB-07.3) (#4606). |
| 2026-09-30 | #4492 | Add `resources/on-ramp-paths.qmd`: 5-minute, 30-minute, and 3-hour on-ramp reading sequences per persona, built from existing pages, each ending in a self-check question and answer (#4492). |
| 2026-09-30 | #4564 | Add a nightly Firefox/WebKit E2E job running a representative route set, with deduplicated-by-title issue filing on failure (#4564). |
| 2026-09-29 | #4608 | Add a website/UX problem GitHub issue template capturing page URL, viewport, theme, browser, and expected versus actual behaviour. |
| 2026-09-29 | #4548 | Render the 22 orphaned per-article companion bibliographies via a new `articles/*-bibliography.md` render rule, add front matter, fix their two broken links, and document the pattern. |
| 2026-09-29 | #4576 | Add a Privacy Policy page covering local storage, the service worker, third-party embeds, and analytics per D6; link it from the site footer. |
| 2026-09-29 | #4582 | Enforce uppercase G(x) for the control-affine input map across the home page, four textbook chapters and 12 critique files; add a baseline-gated pytest notation lint (scripts/check_notation.py). |
| 2026-09-29 | #4546 | Add a Lua filter emitting per-page ScholarlyArticle/Book/Chapter/Dataset/SoftwareSourceCode JSON-LD; delete the dead, broken `_includes/article-schema.html`. |
| 2026-09-29 | #4583 | Standardize DCR expansion to "Drift-Control Ratio" everywhere, rename the article slug to `drift-control-ratio` with a redirect alias, and add the wrong expansions to the terminology baseline. |
| 2026-09-29 | #4568 | Publish an accessibility statement page (WCAG 2.1 AA target, #4139 known issues, contact route for barriers) and link it from the site footer. |
| 2026-09-29 | #4640 | Enforce verified publication dates, zero date: today, date-source contract, and per-article revision history component (#4545). |
| 2026-09-30 | #4658 | Enforce unique titles and 70-160 character meta descriptions across all pages (#4575). |
| 2026-09-30 | #4563 | Remove nine of the ten `--grep-invert` E2E exclusions from `ci-standard.yml` whose defects were already fixed (#4200) but never actually re-run in CI; fix a touch-target test bug that miscounted CSS-hidden elements as non-compliant; leave the tenth (pixel-snapshot baselines) excluded pending a fleet-runner `--update-snapshots` pass. |
| 2026-09-29 | #4588 | Add warn-mode CI lint and plain-language glossary keeping internal governance vocabulary out of reader-facing prose; partial reduction on hub/entry pages pending #4587 (#4588). |
| 2026-09-29 | #4591 | Add `scripts/check_readability.py`, an advisory Flesch-Kincaid grade-level checker for lay blocks, `summary-plain`, and hub pages against the WEB-12.1 threshold. |
| 2026-09-29 | #4638 | Extend personas to include Curious Golfer/Coach and Student with structured routes and generated cards include (#4488). |
| 2026-09-29 | #4633 | Build Page Header Card component driven by front matter and styled in print stylesheet (#4507). |
| 2026-09-29 | #4631 | Implement Plain-Language Summary and Key Takeaways component driven by front matter and styled in print stylesheet (#4508). |
| 2026-09-29 | #4630 | Align Physics of Golf nomenclature with NOTATION.md autonomous drift and control channel definitions (#4529). |
| 2026-09-29 | #4524 | Extend critique annotations to ZTCF (zero-torque-counterfactual.qmd, theory-part2.qmd) and proximal-distal (proximal-distal-energy-transfer.qmd) pages, enforcing critique-to-claim page mappings and fail-closed contract (#4524). |
| 2026-09-29 | #4617 | Remove fragile third-party book cover media from resources-books and filter network ERR console noise (#4617). |
| 2026-09-24 | #4458 | Mark four stale development-log entries (DL-#4429, DL-#4253, DL-#4406, DL-#1595) as shipped after their PRs merged. |
| 2026-09-23 | #4445 | Enforce the published deferred catalog through the canonical validator bundle and hook; sync format-specific agent guidance. |
| 2026-09-23 | #4438 | Project charter/status expose DV-4253 as parked with pending resource decisions while theory issue #4253 remains active. |
| 2026-09-22 | #4431 | Rebuild nonlinear-control insights around physical coupling, energy accounting, declared interventions, finite-time authority and identifiable evidence. |
| 2026-09-22 | #4428 | Correct manifesto load/acceleration/state-rate units and align series cards with bounded numerical verification. |
| 2026-09-22 | #4427 | Reconcile zero-torque mechanics and intervention meaning across canonical article and paired chapter with independent energy, coupling and authority checks. |
| 2026-09-22 | #4426 | Reconcile paired induced-acceleration chapter mechanics, task projection, coupling, history and literature with worked checks and explicit evidence limits. |
| 2026-09-22 | #4424 | Review and correct putting launch, skid, rolling calibration, slope and capture derivations with independent checks and explicit evidence boundaries. |
| 2026-09-22 | #4423 | Added repo-owned future impact-evidence planning with preserved source, Board/resource prerequisites and active numerical/theory scope. No article or empirical qualification changes. |
| 2026-09-21 | #4407 | Filter third-party YouTube embed localStorage SecurityError pageerrors in the every-page public-site verifier (Fixes #4406). |
| 2026-09-13 | #4379 | Correct TOC highlighting for nested positioned article sections with document-relative offset calculations and Quarto scroll tracking compatibility (#4370). |
| 2026-09-13 | #4378 | Enable keyboard activation (Enter, Space) for collapsible Quarto callout headers with idempotent listener binding and click parity (closes #4374). |
| 2026-09-13 | #4377 | Correct the curious golfer chapter's acceleration, wrench power, forward counterfactual and evidence arguments; preserve independently checked examples; restore the companion chapter hierarchy, readable mobile equations and synchronized PDF under #4376. |
| 2026-09-12 | #4373 | Re-derive constraint null spaces, curvature-complete drift, force/velocity duality and finite-time control with checked examples and bounded golf inference. |
| 2026-09-12 | #4372 | Rebuild paired muscle-torque geometry, bounded feasibility, geometric stiffness and biarticular power; qualify anatomical and grip inference; preserve worked answers and bind complete rendered review evidence. |
| 2026-09-12 | #4368 | Complete strokes-gained joint-intervention and dispersion qualifications; repair accessible table headers, expanded explanations and dark-theme reading; bind the completed route review to reproducible evidence. |
| 2026-09-10 | #4356 | Extend impact acoustics with contact-force regularity, finite-jump versus impulse and spectral-tail derivation; qualify continuous-onset candidate laws under external forcing and link source-identified numerical evidence without promoting physical or sweetness claims. |
| 2026-09-10 | #4332 | Correct paired muscle-force models, activation, tendon energy and control inference with independently checked examples and figures. |
| 2026-09-10 | #4330 | Correct both motor-learning editions with distinct error models, bounded golf evidence, paired figures and worked answers. |
| 2026-09-08 | #4292 | Correct launch-monitor definitions, point and rotation kinematics, temporal uncertainty, vendor evidence, and validation-study interpretation. |
| 2026-09-08 | #4282 | Separate conservative Coriolis coupling from physical damping in the paired Physics of Golf chapter; make the state and energy mappings explicit and correct the two-joint inverse-mass example; verify publication output and integration with current main. |
| 2026-09-07 | #4254 | Replace universal heavy-hit claims with qualified contact/shaft/prestress/acoustic theory, primary-source review, cross-repository capability inventory and falsifiable research epics; add independent publication regressions. |
| 2026-09-07 | #4237 | Reconcile both stability–optimality editions: Riccati proofs and rates, shared checked numerical table, finite-horizon geometry, robustness, disturbance attenuation, estimation and golf evidence; rebuild Volume I and verify print/web. |
| 2026-09-07 | #4235 | Reconcile the complete paired variational chapter: exact remainders, ordered propagation, flow derivatives, adjoint boundary terms, checked pendulum examples, stability and numerical geometry; rebuild Volume I and verify print/web. |
| 2026-09-07 | #4233 | Reconcile all paired Physics of Golf glossary definitions across mechanics, impact, anatomy, tissue and evidence; add collision derivation and verified sources, repair aliases and reading layout, and rebuild the textbook PDF. |
| 2026-09-07 | #4231 | Correct the complete paired superposition chapter, replacing inconsistent mechanics and pendulum tables with independent verification and precise passivity, constraints, actuator and reachability conditions; rebuild Volume I. |
| 2026-09-07 | #4226 | Reconcile multibody motion, reactions, spatial conventions and segment energy through independent executable checks; repair excluded hybrid critique links under #4225 and main-health #4224. |
| 2026-09-07 | #4223 | Reconcile complete hybrid reference, critique and accessible companion through impact mechanics, event-time sensitivity, contact feasibility and executable verification; record full review and layout evidence. |
| 2026-09-07 | #4221 | Reconcile complete applications editions with kinetic-energy-consistent model, versioned rigid counterfactual, verified cross-domain derivations and evidence limits; rebuild affected PDFs and record review scope. |
| 2026-09-07 | #4219 | Correct the full contraction critique, mathematical counterexamples, noise and hybrid assumptions, unsupported evidence and mobile equations; record source and validation scope. |
| 2026-09-07 | #4217 | Complete paired linear-algebra mechanics, temporal control/observation, spectral and inverse-sensitivity derivations; rebuild Volume 0 PDF; improve mobile math and record full review evidence. |
| 2026-09-06 | #4211 | Remediate rotation converter formula and visualisation summary text color contrast for deploy axe accessibility gate (#4211). |
| 2026-09-06 | #4210 | Remediate deploy accessibility violations across remaining routes: exclude third-party iframes from axe scan, underline table cell and citation links, calibrate semantic success/error color tokens, and enforce high-contrast text in contact sidebar and brand card code (#4209). |
| 2026-09-06 | #4208 | Remediate deploy accessibility violations across routes: link underlines in bibliographies, callout/video ARIA roles, math scrollability, and token contrast (#4207). |
| 2026-09-05 | #4206 | Resolve serious and critical axe accessibility violations across 163 routes and default site verifier axe policy to fail (#4139). |
| 2026-09-06 | #4205 | Derive complete energy-transfer ledgers, correct sequencing and work-error interpretations, verify primary bibliography, and improve mobile equation and parameter-table readability. |
| 2026-09-05 | #4203 | Derive coupled air-relative ball flight, reproduce coefficient-domain examples, and correct aerodynamic evidence and conformance interpretation. |
| 2026-09-05 | #4201 | Derive coupled impact, distinguish rotation/reference experiments, and qualify closure evidence across three articles. |
| 2026-09-05 | #4199 | Rebuild tangent-reference control and mechanical cases; verify Hamiltonian/KKT signs, discrete derivatives, DDP curvature, exact orbital LQR, arm kinematics and quadrotor hover with 23 new checks and 4,029 full-suite passes. |
| 2026-09-05 | #4196 | Correct tangent-reference differentiation, moving-coordinate transport, functional sensitivity and finite swing interpretation; 20 new checks, 4,006 full-suite passes and verified web mathematics. |
| 2026-09-05 | #4195 | Correct counterfactual flow and sensitivity, input invariance, physiological inference and Koike citation across the theory series and long editions. |
| 2026-09-05 | #4193 | Derive loaded beam boundary conditions, modal normalization and reproducible flexible pendulum dynamics across three web editions. |
| 2026-09-05 | #4191 | Correct rigid–flexible golf foundations and posture-dependent coupling in three web editions |
| 2026-09-05 | #4188 | Correct concluding golf investigation protocol, shared glossary and reading lists; synchronize four case-study editions and rebuild five PDFs. |
| 2026-09-05 | #4186 | Derive learning-control convergence, transient growth, noise and filtering limits, identifiability, policy-search scope, and verified controller reuse in four editions; rebuild three PDFs and repair valid LaTeX group-ending detection under #4180. |
| 2026-09-05 | #4185 | Correct stochastic motor-control conventions, moment and task uncertainty, optimal-effort claims, original experimental scope, and first-contact risk; synchronize four editions, rebuild three PDFs, and add checked counterexamples under #4179. |
| 2026-09-05 | #4183 | Derive valid phase coordinates, virtual constraints, input authority, internal dynamics, active power, and hybrid contact conditions; synchronize four editions, rebuild three PDFs, and connect coordination to golf impact under #4177. |
| 2026-09-05 | #4182 | Derive nonlinear funnel invariance, progress and impact conditions, robust and SOS certificate limits, continuous-time verification, and output-sensitive geometry; synchronize four editions, rebuild three PDFs, and add independently checked examples under #4175. |
| 2026-09-05 | #4178 | Correct trajectory objectives, free-time scaling, PMP signs, numerical feasibility, and impact uncertainty in four editions; rebuild three PDFs and repair long-chapter visibility under #4173 and #4176; accept valid starred LaTeX operators without weakening corruption checks under #4181. |
| 2026-09-05 | #4174 | Correct orbital stability, transverse coordinates, Floquet limits, hybrid timing, transient growth, event outcomes, and LQR tube conditions; synchronize four editions, rebuild three PDFs, and add checked examples under #4171. |
| 2026-09-05 | #4172 | Correct configuration manifolds, force covectors, rotation singularities, kinetic geometry, passive energy, and attitude-control frames; synchronize four editions, rebuild three PDFs, and add reproducible checks under #4169. |
| 2026-09-05 | #4200 | Update stale E2E tests for single-column redesign and resolve touch target, contrast, and bibliography pane defects under #4140. |
| 2026-09-05 | #4170 | Derive curve geometry, physical force, constrained timing, moving frames, and transverse dynamics with reproducible counterexamples; synchronize four editions, rebuild three PDFs, and qualify golf inference under #4168. |
| 2026-09-05 | #4167 | Rebuild motion-control foundations around impact outcomes, feasible trajectories, timing, metrics, stability, and robust tubes; correct repeated input-rank claims, synchronize four editions, rebuild four PDFs, and add reproducible examples under #4166. |
| 2026-09-05 | #4165 | Correct aerodynamic force and inverse-dynamics signs, distributed shaft loads, air-relative power, reproducible forward counterfactuals, ball flight, and environmental sensitivity; synchronize print/web, regenerate the PDF, add numerical checks and a shared plot, and remove an unverified reference under #4164. |
| 2026-09-05 | #4163 | Rebuild the long inverse-dynamics chapter with complete spatial recursion, measurement rank, calibrated sensors, muscle-inference scope, uncertainty, and forward counterfactuals; synchronize print/web and correct incoming explanations under #4161. |
| 2026-09-05 | #4162 | Rebuild the Physics parallel-mechanisms chapter with correct closure rank, load identification, hand/ground wrench and energy balances; synchronize print/web, add a shared graph and numerical checks, and correct two repeated spine-loop statements under #4160. |
| 2026-09-05 | #4153 | Correct long-form mechanics, inverse dynamics, optimal control, passive stabilization, impact, underactuation, variational residuals, constrained geometry, and superposition; synchronize paired editions, regenerate five PDFs, and document the continuing corpus audit under epic #4009. |
| 2026-09-05 | #4159 | Correct the contraction reference's metric and Riccati certificates, optimization, muscle/task dynamics, noise, and hybrid-event treatment; regenerate paired LaTeX, add reproducible counterexamples, and preserve historical critique context under #4158. |
| 2026-09-05 | #4146 | chore(spec): re-vendor spec-changelog helpers and worktree-relative merge driver installer from Repository_Management (#4146) |
| 2026-09-03 | #4144 | fix(companion, #4142): resolve companion pin routes through Quarto includes so `scripts/check_companion_pins.py` maps underscore-prefixed partials to the rendered pages that transitively include them, unblocking the `Deploy Website` job and the generated freshness dashboard |
| 2026-09-03 | #1520 | Key SPEC.md change-log rows by pull request instead of the next free serial spec version; add `scripts/check_spec_changelog.py` and `shared_scripts/spec_changelog.py`; make `Spec Version` release-derived via `scripts/bump_spec_version.py`; register the `spec-rows` union merge driver |
| 2026-09-02 | #4128 | Governance and Root Hygiene Cleanup (spec 1.0.288) |
| 2026-09-01 | #4104 | Live-Only Observable Retry Closure (spec 1.0.278) |
Archived entry (spec 1.0.288): Governance and Root Hygiene Cleanup (#4128)

Removes root sprawl, stray and duplicate agent assets, and deprecated review files.
Enforces an explicit repository root allowlist via `scripts/check_root_hygiene.py`.
Relocates historical changelog entries to `CHANGELOG.md` and updates `CLAUDE.md` to
accurately describe the repository layout and the immutable companion consumer role.

Archived entry (spec 1.0.278): Live-Only Observable Retry Closure

Corrects the first #4104 implementation without changing the site or its
scientific content. Local and pre-deployment verification again default to one
attempt; only the revision-matched live gate opts into two retries.

| 2026-09-07 | #4240 | Rebuild the paired kinetic-chain chapter around verified mechanics, evidence, energy budgets, and reproducible counterexamples. |
| 2026-09-07 | #4243 | Correct paired Physics energy-work and hip-turn citation passages; derive explicit system budgets and preserve measurement and review scope. |
| 2026-09-07 | #4246 | Reconcile the complete nonlinearity article with independent mechanics, contact and memory examples, explicit muscle input conventions, and finite-horizon golf interpretation. |
| 2026-09-07 | #4247 | Reconcile complete machine-learning print/web lessons, policy-gradient and learned-mechanics derivations, reproducible backpropagation, evidence limits and exercises. |
| 2026-09-07 | #4249 | Reconcile paired robot-model chapters, constraint and task mobility, dynamic null-space control, physical URDF examples, anthropometry and experimental identifiability. |
| 2026-09-07 | #4251 | Reconcile finite screw displacement, instantaneous twists, dual wrench transformations, reciprocal constraints, grip power and independently checked linkage statics in both introductory editions. |

> For the complete historical change log (v1.0.173 – v1.0.278), see [CHANGELOG.md](CHANGELOG.md).

| 2026-09-07 | #4257 | Rebuild paired contraction proofs and metric/controller/noise hypotheses; replace unsupported golf robustness claims with checked mechanics and explicit experimental questions. |

| 2026-09-07 | #4259 | Rebuild paired articulated-body derivations, independently checked tree dynamics, contact and impact distinctions, and constrained golf-delivery interpretation. |
| 2026-09-07 | #4262 | Rebuild configuration-space charts, kinematic inverses, workspace and controllability distinctions; add checked examples and connect grip geometry to feasible golf delivery. |
| 2026-09-07 | #4263 | Reconcile Lagrangian inertia, force and energy conventions; correct conservation and integration claims with verified rod dynamics and golf power accounting. |
| 2026-09-07 | #4267 | Close cross-article cluster gaps from issue #3903: wire intentional-constraint-collapse and passive-distributed-control into the proximal-distal program, link both research reviews back into the article cluster, connect secondary-axis-stability and strokes-gained-limitations into the impact/putting cluster both ways, and give the technology articles the canonical Related Concepts component with fully-resolving links. |
| 2026-09-07 | #4264 | Reconcile counterfactual interventions, directional and event-conditioned control authority, energy balances and the paired double-pendulum example. |
| 2026-09-08 | #4271 | Add series navigation sidebars and wire the tangent-space hyperplanes cluster; refresh trust-surface and claim-audit digests for the wired sources. |
| 2026-09-07 | #4269 | Wire lateral markdown content links into all Build-section pages (models, repositories, tools) and three isolated articles; connect every model↔repository pair with the canonical Related Articles component. |
| 2026-09-08 | #4272 | Correct state completeness, acceleration geometry, stability, sensing and sampled-control claims with independently checked physical examples in both editions. |

| 2026-09-08 | #4275 | Correct exponential/logarithm branches, rigid-motion translation, coordinate-rate Jacobians, BCH and geodesic claims with independently verified examples and golf-delivery sensitivity. |
| 2026-09-08 | #4274 | Reconcile recursive dynamics frames, force propagation, spatial acceleration, inertia, contact feasibility and computational claims with independently checked golf-model examples. |

| 2026-09-08 | #4278 | Reconcile the complete-swing synthesis with constrained input gain, event-sensitive delivery, shaft dynamics, collision energy and explicit evidence limits. |
| 2026-09-08 | #4280 | Correct tangent-space foundations, dimensioned examples, residual bounds, moving-coordinate sensitivity, optimization and hybrid-event interpretations. |

| 2026-09-08 | #4283 | Reconcile paired spine anatomy, coordinate conventions, coupled dynamics, tissue-load inference and golf injury evidence with dimensioned checks. |
| 2026-09-08 | #4286 | Correct propagated residual bounds, adaptive-control and evidence claims across the advanced article and three companions; add independently checked flow, interval, norm, stability and statistical examples. |
| 2026-09-08 | #4289 | Reconcile rotation frames, Euler-rate maps, quaternion conversion and interpolation across both textbook editions; add golf-task sensitivity, independent checks and complete exercises. |

| 2026-09-08 | #4300 | Correct paired PoE chapter ordering, space/body and point Jacobians, task singularities, metric/force duality, null-space and humanoid closure examples; independently verify all exercises and rebuild Volume 0. |
| 2026-09-08 | #4296 | Reconcile paired biology chapters with explicit muscle-tendon state, HKB phase stability, synergy evidence limits, impedance and a proven coupling condition; rebuild Volume IV and correct reading-page theme contrast. |
| 2026-09-08 | #4293 | Reconcile inverse-dynamics manuscripts, original contact and aerodynamic examples, wrench transport, constrained input allocation, power and effort inference; regenerate PDF companions and replace stale HTML with a reading guide. |
| 2026-09-08 | #4302 | Add the C2 controlled category vocabulary (config/categories.yml) applied site-wide and the C3 site link gate (include-aware link resolution, related-coverage, orphan detection, path-style normalization, category validation) wired into link-checker --site-gate and CI, with a committed related-coverage baseline. |
| 2026-09-08 | #4298 | Qualify paired Chapter 29 grip, constraint, friction, stability and shaft-acoustic claims with independent numerical counterexamples and verified publication output. |
| 2026-09-08 | #4304 | Reconcile wrist constraint reactions, power, grip and face-angle sensitivity across article and print companions; correct Cardan transmission, dimensional plots and interactive input handling with independent mechanics checks. |
| 2026-09-09 | #4306 | Reconcile paired computational-brain chapters with delayed activation, output sensitivity, impedance energy, constrained synergies and qualified neural evidence; independently verify fourteen exercises and rebuild the print book. |
| 2026-09-09 | #4310 | Reconcile paired swing-plane geometry, contact impulse, launch optimization and uncertainty; independently verify eight exercises, preserve web mathematics and rebuild the print book. |
| 2026-09-09 | #4312 | Reconcile launch-monitor observability, spin reconstruction, point-referenced motion, ordered rotations and contact-model uncertainty; add independent counterexamples and accessible scientific figures. |
| 2026-09-09 | #4314 | Reconcile paired interdisciplinary chapters with explicit control, impedance, material, collision and evidence models; add verified derivations, shared figures and eight worked answers. |
| 2026-09-09 | #4317 | Correct paired soft-tissue, pressure, inertia and energy models with bounded primary evidence, two reproducible figures and seven independently checked worked exercises. |
| 2026-09-09 | #4319 | Correct paired spatial-algebra, physical-inertia and recursive-dynamics derivations; add independent energy checks, shared routines, two figures and fifteen worked answers. |
| 2026-09-09 | #4321 | Correct paired energy-transfer, segment/interface power, metric cancellation, moving-constraint, lag and collision ledgers with two reproducible figures and six independently verified worked answers. |
| 2026-09-09 | #4323 | Correct rotation conversion singularities, frame/quaternion conventions, input validity and golf interpretation with tested Python/browser implementations and complete responsive web review. |
| 2026-09-09 | #4325 | Correct motion-capture geometry, timing, anatomical inference, correlated uncertainty and scientific interpretation with verified primary claims and independently checked examples. |
| 2026-09-09 | #4329 | Repair nonlinear-control explanations with keyboard-native disclosure markup, theme-aware titles and qualified mechanical interpretation. |

| 2026-09-10 | #4335 | Correct paired shaft beam, modal, coupled-input and energy models; distinguish relative recoil from measured fitting outcomes with two reproducible figures and six worked answers. |

| 2026-09-10 | #4337 | Correct paired passive-control energy, drift and stability arguments; distinguish intrinsic mechanics from delayed feedback with a reproducible damping figure and 12 worked exercises. |
| 2026-09-10 | #4339 | Correct the complete DCR article with explicit scaling, coordinate and capacity assumptions, reproducible counterexamples and finite-time impact sensitivity. |
| 2026-09-10 | #4344 | Correct paired fascia mechanics and biological evidence; keep bound DCR reviews outside pruned deployment output (#4342). |

| 2026-09-10 | #4346 | Re-derive complete triple-pendulum dynamics, release and power accounting with verified examples and bounded wrist-control evidence. |

| 2026-09-10 | #4348 | Correct brain-control prediction, inverse feasibility, delayed response and neuroscience evidence with ten worked answers and complete paired reading. |

| 2026-09-10 | #4350 | Correct paired affine dynamics, drift capacity, energy and optimality with complete worked examples and verified vector fields. |
| 2026-09-10 | #4352 | Rebuild paired constraint dynamics, interface power, reaction loads and capture with verified examples and complete worked answers. |
| 2026-09-10 | #4354 | Re-derive paired double-pendulum inertia, gravity, task kinematics and sensitivity with six worked answers and bounded golf interpretation. |
| 2026-09-10 | #4357 | Rebuild paired forces and torques with independent body balances, moving-frame signs, complete grip wrench and power attribution, seven worked answers and bounded golf evidence. |

| 2026-09-10 | #4361 | Record merged force-regularity evidence and a source-identified impact-program takeover checkpoint; preserve open physical and acoustic requirements. |
| 2026-09-10 | #4360 | Save intermediate strokes-gained correction with exact accounting, category transfers, individual inference limits, verified counterexamples and an explicit unfinished-review handoff. |
| 2026-09-10 | #4362 | Adjudicate five DCR companion critiques with explicit mechanical boundaries, metric transport counterexamples and updated trust ledgers. |
| 2026-09-10 | #4363 | Adopt maintainable Mermaid C4 architecture-map contract (C4Context, C4Container, Feature Map, Change Log, validator and workflow) (#1595). |
| 2026-09-10 | #4364 | Wire reference cluster cross-article links (closes #3900). |
| 2026-09-10 | #3901 | Wire motor-control and neuroscience cluster cross-article links, book chapter bridges, and theoretical section references (closes #3901). |
| 2026-09-13 | #4061 | Audit and promote 21 resource, learning-path, and research-review routes with evidence digests, dimensioned review records, and strict inclusion mapping. |
| 2026-09-13 | #4060 | Audit and promote 14 model and repository capability routes with authority boundaries, exact source digests, and partitioned inventory tests. |
| 2026-09-13 | #4382 | Audit and promote 18 applied golf, measurement, and companion article routes with self-contained byte digests and inclusion mapping (#4059). |
| 2026-09-13 | #4383 | Audit and promote 29 core mechanics, geometry, and control article routes with self-contained byte digests and inclusion mapping (#4058). |
| 2026-09-13 | #4384 | Audit and promote 40 critique and defense surface routes with self-contained byte digests and inclusion mapping (#4057). |
| 2026-09-13 | #4385 | Audit and promote 16 tangent-space technical and lay series routes with self-contained byte digests and inclusion mapping (#4056). |
| 2026-09-13 | #4387 | Audit and promote 26 The Geometry of Motion corpus routes with self-contained byte digests and inclusion mapping (#4055). |
| 2026-09-13 | #4388 | Audit and promote 35 The Physics of Golf corpus routes achieving 100% reviewed coverage (#4054). |
| 2026-09-13 | #4129 | Remove placeholder media elements from researcher resource profiles and update review evidence digest (#4129). |
| 2026-09-21 | #4405 | Add Physics of Golf On This Site chapter bridges, reverse article links, and chapter-bridges site gate (#3905). |
| 2026-09-21 | #4410 | Burn down link-gate baseline from 115 entries to 0 by fixing all related-coverage and path-style violations. |
| 2026-09-22 | #4411 | Add persona start paths to learning-paths page with content cluster and workflow mappings (#4409). |
- 2026-09-14: Removed invalid pip cache from redundant issue closer workflow (#4396).

| 2026-09-22 | #4414 | Correct paired Chapter22 joint/anatomical models, work and clinical inference; add seven worked exercises, source evidence and numerical/print/mobile checks; reopen unsupported review acceptance. |

| 2026-09-22 | #4416 | Align print/web Physics prefaces on model-dependent drift, zero-input interventions, work, task authority and interconnected biomechanical inference. |

| 2026-09-22 | #4417 | Reconcile paired ground-reaction mechanics, contact work, input attribution and admissible counterfactuals; verify evidence, bibliography and worked solutions. |

| 2026-09-22 | #4419 | Complete the superposition reference review with feasible-input sets, constrained task authority, independent mechanics checks and equation-layout corrections. |

| 2026-09-22 | #4421 | Reconcile force-measurement geometry, instrument physics, uncertainty, standards and golf evidence with independently checked examples. |

| 2026-09-23 | #4436 | Correct force–mobility metrics, singular limits, constrained dynamics, compliance and biomechanical inference; verify the published SVD and independent examples with source/render evidence. |

| 2026-09-23 | #4441 | Correct the full contraction lay article: incremental stability, normalized Riccati rates, optimizer evidence, mechanical impedance and golf event sensitivity; verify numerical and accessible rendered examples. |

| 2026-09-23 | #4444 | Reconcile paired Language of Motion coordinates, state closure, constraints and directional kinematics; replace unsupported swing examples with checked trajectory and worked answers, and rebuild the print edition. |

| 2026-09-23 | #4450 | Correct paired opening-chapter force, energy, constraint and input-baseline arguments; add checked release trajectories and worked answers with explicit golf-evidence boundaries. |

| 2026-09-24 | #4429 | Reconcile historical provenance of site-surface audit evidence across 12 canonical routes, bind exact source bytes to committed checkpoint 63d98d19, and preserve render history. |

| 2026-09-27 | #4463 | Correct Volume III biological model selection, compliance, muscle power, constrained redundancy, inertial accounting and excitation-affine assumptions with independent numerical and print verification. |
| 2026-09-27 | #4465 | Correct the contraction development manuscript and eight companion chapters: finite-horizon Riccati bounds, coordinate metrics, sampled certification and golf-model assumptions; verify source math and excluded-route local previews. |
| 2026-09-27 | #4467 | Correct secondary-axis putter mechanics and both critiques: free/forced spin, inertia origins, gravity, impulse response and evidence-limited design comparisons with independent numerical checks. |

| 2026-09-27 | #4469 | Correct Volume I notation and reference appendices: controlled Jacobians, rotation branches, dual wrench maps, geometric versus flow transport, metric scaling and numerical solver hypotheses; verify printed examples and bounded publication evidence. |
| 2026-09-27 | #4471 | Correct markerless camera modes and registry evidence; distinguish payload capacity, clock/exposure timing, reconstruction uncertainty and downstream golf-swing inference with numerical checks. |

| 2026-09-28 | #4473 | Correct club-fitting twist shifts, equipment intervention and event semantics, flexible-shaft units/coupling, signed mesh moments and explicitly proposed reporting examples; bind independent numerical and publication evidence. |

| 2026-09-28 | #4475 | Correct green-simulation rolling inertia, signed slip, events, surface and uncertainty claims; distinguish the derived model from pinned provider implementations and bind independent numerical/browser evidence. |

| 2026-09-28 | #4477 | Correct companion opening and whole-swing ledger accounting, state, wrench transport and inference; preserve book scope and verify archived examples plus rebuilt HTML/PDF. |

| 2026-09-28 | #4483 | Sanitation pass: delete verified-merged stale branch drive/e-content-fixes and record findings in a sanitation report. |
| 2026-09-28 | #4484 | Night Watch pass: flip two stale in_review development-log entries (DL-#3903, DL-#3904) to shipped after confirming their PRs merged to main. |
| 2026-09-29 | #4557 | Constrain prose to a 60-75ch reading measure on standard article/book pages and self-host the Playfair Display heading font, removing the Google Fonts CDN request and its CSP allowances. |
| 2026-09-29 | #4520 | Add `scripts/generate_freshness_report.py`, generating an internal report of pages whose `last-reviewed` front matter is missing or 12+ months old without ever using a build date as a review date. |


| 2026-09-29 | #4542 | Fix the Programming Companion catalog generator reading a nonexistent `title` field (real field `name`) that made every program and engine row render its ID as its title; drop the Engines page's fabricated Maturity column; label the 16 unpinned repository UpstreamDrift links as navigation only. |
| 2026-09-29 | #4581 | Consolidate duplicate display-math overflow rules from custom.scss and two conflicting blocks in styles.css into one canonical rule set, preserving the previously-effective computed values. |
| 2026-09-29 | #4566 | Move the skip-to-content link into static HTML via a new include-before-body partial so it works without JavaScript and is never duplicated; the JS enhancer now only manages focus on the existing link. |
| 2026-09-29 | #4585 | Force the full-site E2E render lane on a `.quarto-version` bump so the existing single-MathJax-runtime assertion runs against upgraded Quarto output; document the `html-math-method`/`mathjax-loader.html` split in `docs/MATHJAX-MOBILE.md`. |
| 2026-09-29 | #4549 | Rebuild the Datasets resource page as a generated catalogue from `data/datasets.yml` with verified licence/access/schema/checksum fields for third-party datasets and an "AffineDrift Data Artefacts" section for `data/ztcf`, `data/research_protocols`, and `schemas`, dropping the `mini.s-shot.ru` thumbnail host. |
| 2026-09-29 | #4600 | Remove the stale content-hash cache-busting TODO in service-worker.js and re-enable the excluded offline E2E test with a deterministic service-worker-ready wait. |
| 2026-09-29 | #4634 | Correct learning-path difficulty contradictions, prerequisites, and chapter references (#4493). |
| 2026-09-29 | #4503 | Add URL stability and redirect policy: `config/redirects.yml` ledger, `src/tools/check_redirects.py`, and a deploy-workflow gate that fails when a previously published route disappears without a documented, rendered redirect (#4503). |
| 2026-09-29 | #4651 | Add deterministic, publication-grade SVG figures and accessible descriptions to core theory pages (DCR, ZTCF, Superposition) (#4536). |
| 2026-09-29 | #4511 | Adopt the `.callout-example` worked-example convention and add eight src/-backed worked examples across the theory parts, DCR, ZTCF, and superposition pages. |
| 2026-09-30 | #4578 | Generate per-book/series Open Graph social cards at build time instead of one site-wide card. |
| 2026-09-30 | #4567 | Wire `validate_accessibility.py`'s alt-text/heading/long-description checks into `quality-gate`, add a long-description check for complex SVG diagrams (E8/E9), and baseline pre-existing figures. |
| 2026-09-30 | #4595 | Cache the PR E2E Quarto render (`docs/` + `.quarto/`) on an exact source-hash match, skipping the render only when nothing render-relevant changed; deploy keeps its clean full render. |
| 2026-09-30 | #4596 | Report broken external links to a single weekly tracking issue, check DOI links through doi.org redirects, and suggest archive.org fallbacks for dead links. |
| 2026-09-30 | #4541 | Add the Fixture and Dataset Explorer: a browser page that validates ZTCF, population-generalization, and proximal-distal fixtures against their published schemas, lists every field in an accessible table, and offers a live SHA-256 download digest. |
| 2026-09-29 | #4547 | Restore the locked `proximal_distal_energy_transfer` article and audited book chapter untouched and fix `clark2013whatever`'s metadata; most of the mechanical bibliography merge was reverted on review, pre-existing CI citation-resolution checks already cover the regression risk, and 82 duplicate-DOI groups remain (see PR #4676). |
| 2026-09-29 | #4504 | Configure explicit Quarto search (overlay, limit, keyboard shortcut), remove the unverified SearchAction JSON-LD, and show the page-header-card maturity badge on matching search results. |
| 2026-09-30 | #4664 | Hide, mark, or retire stub hubs, add Planned badges, and enforce scaffolding styling policy (#4500, WEB-02.6). |
| 2026-09-30 | #4665 | Create canonical How to Read This Site guide and consolidate publication states (#4491, WEB-01.6). |
| 2026-09-30 | #4516 | Implement unified publication status badge component (WEB-04.2) with Quarto shortcode {{< status >}}, accessible SVG icons and text, WCAG AA contrast, and depth-aware links to publication states. |
| 2026-09-30 | #4495 | Unify the 404 page's contact address with About/Contact (WEB-01.10); Start Here and Library links deferred pending #4486 and the WEB-02.1 navbar restructure. |
| 2026-09-30 | #4565 | Verify MathJax's assistive-MathML layer is not blocked by the connect-src 'self' CSP (the SRE explorer component is never loaded) and add regression/E2E tests across three math-heavy pages (WEB-09.5); the NVDA/VoiceOver human trial is deferred with a recorded manual protocol. |
| 2026-09-30 | #4535 | Add an interactive DCR-through-phase widget (WEB-06.5) comparing an additive- and a state-dependent-drift system with equal instantaneous DCR but different reachable-interval widths, linking claim ad-dcr-001 on the DCR page. |
| 2026-09-30 | #4697 | Allowlist SHA-256 evidence digests keyed by repository paths in `.gitleaks.toml` so claim-audit ledgers stop tripping gitleaks generic-api-key. |
| 2026-09-30 | #4666 | Enforce 100% claim-audit route coverage for pages/glossary and pages/how-to-read, restoring green Deploy Website on main. |
| 2026-09-30 | #4577 | Switch the gated MathJax loader to the smaller tex-chtml.js component build (TeX input + CHTML output only, no unused MathML input jax) on every math-bearing page (WEB-10.9). |
| 2026-09-30 | #4678 | Implement standard Where Next footer component with 30 core pages mapping, no self-links, accessible nav card, and cross-cluster coordination (#4510). |
| 2026-09-30 | #4550 | Consolidate print CSS into one stylesheet, support Letter and A4 page sizes, and force MathJax typesetting before print (WEB-07.9). |
| 2026-09-30 | #4548 | Retire the 22 unaudited companion bibliographies from the render and audit the privacy and accessibility pages, restoring 100% claim-audit route coverage for Deploy Website. |
| 2026-09-30 | #4492 | Add a reviewed claim-audit record for /resources/on-ramp-paths.html, restoring Deploy Website route coverage after #4677. |
| 2026-09-29 | #4655 | Remove stub Colab buttons from textbook pages and fill priority notebooks with verified dynamics (#4537). |
| 2026-09-29 | #4656 | Make full-site axe scan fail on serious and critical violations and fix caption contrast (#4561). |
| 2026-09-29 | #4523 | Add a generated evidence/claims.qmd Claim Ledger page (one accessible card per claim: plain/formal statement, evidence rung, falsifiers, related critiques, pages making the claim) and link every claim-making page back to it. |
| 2026-09-29 | #4551 | Render PARAMETERS.md and add a one-page notation quick-reference card; remove pages/notation.qmd's duplicate heading and manual table of contents. |
| 2026-09-30 | #4607 | Add reader-facing Contributor and Reviewer Guide (`pages/contributor-guide.qmd`) covering corrections, critiques, dataset contributions, and chapter review; link it from Collaborate. |
| 2026-09-29 | #4519 | Park [WEB-04.5] maturity badges for the Article Index and Books Hub as blocked: its dependency WEB-02.7 (#4501) and the maturity vocabulary (WEB-04.1 #4515) are still open; WEB-04.2 (#4516) has since merged. |
| 2026-09-29 | #4513 | Record blocker: layered-page-template rollout deferred pending WEB-03.1/03.4 (#4506/#4509); WEB-03.5 (#4510) has since merged. |
| 2026-09-30 | #4705 | Regenerate stale evidence-presentation and research-release trust artifacts, make generator `--check` ignore `generated_on`, and add a committed-artifact freshness test. |
| 2026-09-30 | #4700 | Regenerate `requirements-docker.lock` as a universal uv lock with platform markers (Windows-only `pywinpty` no longer breaks the Linux Docker install) and guard it against `requirements.txt` drift. |
| 2026-09-30 | #4703 | Restore DEVELOPMENT_LOG.md entries and HANDOFF.md sections spliced by line-hunk union merges to each PR's own contiguous block (structural only) and add a pytest guarding against stacked or duplicated headings. |
| 2026-09-30 | #4713 | For governing issue #4688, add the reviewed `/models/dataset-explorer.html` route to the claim-audit inventory and cover it in the source-derived regression; preserve open finding #4695 and model/synthetic evidence boundaries. |
| 2026-09-30 | #4556 | Configure Quarto's native theme.dark alongside theme.light and hide the resulting duplicate native color-scheme toggle in favor of the site's existing tested custom toggle. |
| 2026-09-30 | #4559 | Add Home-page visual-regression coverage at 390/768/1440 px in light and dark themes (WEB-08.8), coordinated with the #4089 route/mask conventions; Start Here coverage is blocked on #4486/#4487. |
| 2026-10-01 | #4598 | Remove legacy cruft files and directories (legacy-pages/, _includes/home-sidebar-content.html, js/pdf.js, listings.json, preview-articles.sh, start-preview.sh, duplicate .Jules/) and update root hygiene checks. |
| 2026-10-01 | #4694 | Enforce scientific claim-audit coverage in PR CI e2e-tests when site-facing files are rendered, preventing un-audited routes from passing PR CI and breaking Deploy Website on main. |
| 2026-10-01 | #4502 | Align navigation labels with page titles and add contract test (WEB-02.8). |
| 2026-10-01 | #4515 | Consolidate maturity vocabulary into a single enum (WEB-04.1) in config/maturity.yml, with schema validation, legacy string mappings, and tests. |
| 2026-10-02 | #4495 | Enhance 404 page navigation with Start Here, Library, search trigger, and unified contact routing (WEB-01.10). |
| 2026-10-02 | #4498 | Resolve Volume II collision and unify volume numbering scheme (WEB-02.2) across _quarto.yml, books/*.qmd, and Geometry of Motion index; publish concordance table on Books hub and expand volume overview pages to >= 200 words. |
| 2026-10-02 | #4506 | Define and validate article front-matter schema (WEB-03.1) in schemas/article-front-matter-v1.schema.json, with core-page validation and allowlist burn-down. |
| 2026-10-02 | #4787 | Fix dark theme color contrast violations across axe matrix, adjust text tokens and component styles, update accessibility statement, and re-enable --axe fail in CI (#4787). |
| 2026-10-02 | #4587 | Write canonical Editorial Style Guide in docs/development/editorial-style-guide.md covering voice, scope, standardized caveat block, glossary tooltips, layer readability targets, analogy rules, banned vocabulary list, and author checklist (WEB-12.1). |
| 2026-10-02 | #4830 | Implement standard "What This Shows / What It Does Not Show" caveat block (WEB-03.4 #4509) with Lua filter, schema validation, print styles, and core-page rollout. |
| 2026-10-02 | #4816 | Restore WCAG AA contrast browser test in Playwright E2E suite, finish pending theme transitions, and enforce dark theme overrides (#4563). |
| 2026-10-02 | #4833 | Correct Chapter 4 radar phase/spin ambiguity, conditional axis inference, device modes and face-estimator dependencies; retain bibliography and rebuild the reviewed PDF (#4831). |
| 2026-10-02 | #4835 | Enforce 44px minimum touch targets across navigation and controls and enable Playwright element compliance check in CI (#4563, WEB-09.3). |
| 2026-10-02 | #4490 | Build site-wide glossary with data/glossary.yml (72 terms), pages/glossary.qmd generation, accessible WAI-ARIA tooltip shortcode/Lua filter {{< term >}}, styles, and book glossary cross-linking (WEB-01.5). |
| 2026-10-03 | #4832 | Correct screw reference pitch, frame/load duality, wrench inversion, constrained dynamics and counterfactual scope; add manufactured regression checks. |
| 2026-10-03 | #4839 | Correct 72-entry glossary mechanics and evidence scope; preserve anchors, enforce generated definitions and render alphabetical links correctly. |
| 2026-10-03 | #4843 | Verify the pinned passive-control SVG artifact; reconcile combined impact/amendment remote-main receipts and repair duplicate historical handoff headings. |
| 2026-10-03 | #4844 | Correct impact-chapter geometry, normal/tangential impulse and gear-effect limits; preserve prior publication evidence through explicit dependency carry-forward. |
| 2026-10-03 | #4849 | Correct launch-monitor validation preregistration, agreement/repeatability and sample-planning claims; preserve the accepted-pair gate and prior chapter evidence. |
| 2026-10-03 | #4854 | Reconcile historical corpus review and delivery statuses; preserve evidence and longer-source continuation priorities. |
| 2026-10-03 | #4851 | Reconcile musculoskeletal anatomical frames, ZXY chart extraction, spatial inertia and inference limits; publish the corrected Chapter 2 with independent checks and preserved prior evidence. |
| 2026-10-03 | #4853 | Correct DCR acceleration-set geometry, endpoint projections and manufactured speed figures; preserve historical proof with plotted-value and render checks. |
| 2026-10-03 | #4855 | Clarify drift/input force attribution, inertial-frame segment power and joint-motor work; add reproducible double-pendulum counterexamples and preserve prior review. |
| 2026-10-03 | #4858 | Clarify paired optimal-control chapter smoothness, line-search and control-unit regularization conventions; preserve valid Riccati/DDP mechanics and improve mobile equation layout. |
| 2026-10-03 | #4860 | Clarify loaded-loop restoring stiffness, muscle constitutive scope and sampled stiffness strategy in the three passive-stabilization chapter sources; retain prior mechanics and empirical limits. |
| 2026-10-03 | #4861 | Follow apex redirect in live deployment manifest verification and increase build job timeout to 90 min (#4809). |
| 2026-10-03 | #4863 | Clarify underactuation differential-decay assumptions, finite-interval metric bounds and nominal-versus-regional scope across four chapter copies; retain mechanics and improve scoped print/web presentation. |
| 2026-10-03 | #4864 | Review combined Volume II consistency, restore omitted web terminology, and align landing/preface claims with the reviewed task and biomechanics scope. Preserve finding evidence outside generated site output and check the boundary before delivery. |
| 2026-10-03 | #4865 | Qualify shared configuration, generalized velocity, force-power, mass-matrix and linearization conventions; repair nomenclature headers and DCR print overflow; regenerate all six dependent Geometry editions with bounded evidence. |
| 2026-10-04 | #4873 | Record shared-nomenclature remote-main delivery and retract the title-card missing-text finding after raw-pixel verification; preserve deployment provenance and bounded corpus scope. |

| 2026-10-04 | #4875 | Correct the complete tangent-framework lay summary: local sensitivity, remainder assumptions, coupled swing phases, bounded engineering examples and distinct control algorithms. |

| 2026-10-04 | #4879 | Correct hardware sampling, timing, integration and conditional inference claims (#4876); correct Bosch attribution, stability, control, intrinsic mechanics, power and transfer claims (#4877). Preserve both reviews and fixed-commit validation. |

| 2026-10-04 | #4886 | Correct launch-monitor timing, reference-point, spin and inference conventions; preserve primary-source and mathematical evidence with rebuilt book PDF. |
| 2026-10-04 | #4880 | Correct Control Is Motion landing page: orbital stability, transverse coordinates, and passivity (#4878). |
| 2026-10-04 | #4885 | Distinguish geometric, statistical and computational dimensions; bind the educational simulation guide to provider provenance and qualified engine documentation. |
| 2026-10-04 | #4888 | Preserve unverified publication dates as readable uncertainty in rendered title and metadata cards without inventing date metadata. |
| 2026-10-04 | #4890 | Connect launch-monitor implementation to identifiable sensor observations, timing uncertainty, conditional inversion and independently validated optical and radar budgets. |
| 2026-10-04 | #4894 | Prepare coordinated flight, accuracy and design review with primary-reading limits, mathematical contracts and bounded Flash inventories. |
| 2026-10-04 | #4882 | Emit page-relative route links in the companion freshness dashboard; drop 12 path-style baseline entries. |
| 2026-10-04 | #4558 | Add animated WebP fish derivative and serve it through a reduced-motion-aware picture element. |
| 2026-10-05 | #4902 | Correct experimental-methods filtering, force-plate wrench-frame, IMU specific-force and timing explanations with an executable marker-processing example (#4898). |
| 2026-10-04 | #4909 | Render "In Layman's Terms" blocks through one open-by-default Lua-filter component; migrate the 14 existing inline blocks with unchanged wording. |
| 2026-10-05 | #4913 | Benchmark workflow compares only against a baseline for the runner's platform (15% gate unchanged); otherwise saves one as an artifact and reports no baseline instead of failure. |
| 2026-10-05 | #4911 | Install pytest-timeout in the benchmark venv (requirements-benchmarks.txt) so the 45 benchmarks run instead of failing on the unknown timeout option (#4911). |
| 2026-10-05 | #4929 | Keep fork PRs off the self-hosted fleet: job-level fork guard and hosted fork route in workflows, vendored `scripts/fork_pr_runner_guard.py` with a self-scan test (RM#1989). |
| 2026-10-05 | #4925 | Public-site verifier prints each failed route, viewport/theme and reason plus a capped `::error` annotation after the summary, via `scripts/public-site-failures.js`, so red Deploy Website runs are diagnosable from the job log (#4924). |
| 2026-10-05 | #4904 | Correct biological multibody power, geometric stiffness, compliant-versus-kinematic coupling and inverse-dynamics load accounting across the multibody and inverse-problem chapters (#4900). |
| 2026-10-05 | #4906 | Define the spatial-twist convention for screw-axis extraction, handle degenerate axes, and correct constraint-rank and ligament-stiffness reasoning in the joint-kinematics chapter (#4901). |
| 2026-10-05 | #4910 | Verify covariance-dependent likelihood, beam boundary-condition and biological control claims in the inference, flexible-mechanics and control chapters with checked Gaussian MAP, Euler-Bernoulli tip-mass and control examples (#4905). |
