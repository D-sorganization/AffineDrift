# Codemap — AffineDrift

This is the local navigation guide `AGENTS.md`'s fleet-managed "Repo Context
& Codemap Freshness" section points agents to. It does not replace the
architecture map; it tells you where things live and where the map itself is
kept current.

## Where the Architecture Map Lives

AffineDrift's structural map is
[`docs/architecture/C4.md`](architecture/C4.md): a Mermaid C4 System Context
view, a Container view, a Feature Map (capability → component → test
evidence), and an Architecture Change Log. It is not a static artifact —
`scripts/architecture_map_contract.py` validates its structure and
`.github/workflows/architecture-map-contract.yml` runs that validator plus
`tests/test_architecture_map_contract.py` on every PR that touches the map,
the validator, or its tests. Start there for "what talks to what" and for the
capability-to-code table.

## Directory Map

Every tracked top-level directory appears in exactly one row below;
`tests/test_codemap_directory_coverage.py` fails when a new one is added
without a row, or a row names a directory that no longer exists.

### Reader-Facing Content

| Path | What's there |
| --- | --- |
| `articles/`, `books/` | Quarto (`.qmd`) and LaTeX sources for textbooks, monographs, and articles |
| `content/`, `pages/`, `models/` | Presentation assets, standalone Quarto pages, and model pages (`models/programming/` holds generated companion catalogs) |
| `repositories/` | Reader pages describing the companion model repositories (2D/3D, Drake, Pinocchio, tools) |
| `evidence/` | Public claim-evidence page (`evidence/claims.qmd`) rendered from the trust ledgers |
| `critiques/`, `reports/` | Falsification ledgers, scientific critiques, and claim audit reports |
| `resources/` | Interactive simulations, bibliography viewer, learning paths |
| `notebooks/` | Executable Jupyter companions (`notebooks/geometry_of_motion/`, one per chapter, with a manifest) |
| `research/`, `content-development/` | Research workstreams (citation inventories, motion-measurement panel critiques), and the content review protocol, rigor guide, and findings index |

### Site Build Inputs

| Path | What's there |
| --- | --- |
| `_includes/` | Shared Quarto/HTML fragments (site head, MathJax loader, reusable mechanics boundaries) — the DRY home for prose reused across chapters |
| `_extensions/`, `_templates/` | Local Quarto extensions (`status`, `provenance`, `vis-video`) and page templates |
| `css/`, `js/` | Canonical stylesheets and browser scripts; both are mirrored into `_site/` and checked by `make check` — edit here, never in `_site/` |
| `podcast/` | Public source allowlist plus the episode manifest (`episodes.yaml`) and the generated RSS 2.0 feed (`feed.xml`, built by `scripts/podcast/build_feed.py` over `src/tools/podcast/feed.py`); the allowlist is enforced by `src/tools/podcast/allowlist.py`, the daily release queue by `src/tools/podcast/release_queue.py`, and the two-host review script by `src/tools/podcast/episode_script.py`, whose claims `src/tools/podcast/source_passages.py` binds to verbatim article passages, and whose candidates `src/tools/podcast/claim_extraction.py` quotes from the allowlisted articles through `scripts/podcast/extract_claims.py`, with `scripts/podcast/generate_episode.py` gating the review |
| `assets/`, `logo/`, `pics/`, `fonts/`, `static/` | Branding and social previews, logos, images, self-hosted fonts, and `static/` explainer videos (with captions) and article images |
| `data/` | Site data: canonical parameters, glossary, bibliography, search maturity, and `data/trust/*.json` claim ledgers (editing a bound path requires `python3 -m scripts.regenerate_claim_audit_evidence`) |
| `references/` | BibTeX bibliography databases |

### Code, Tooling, and Governance

| Path | What's there |
| --- | --- |
| `src/` | Python packages: `affine_control` (iLQR/DDP, dynamics, drift-control ratio, falsification atlas, programming companion consumer), `golf_simulation`, `tangent_models`, `core`, `tools` |
| `scripts/` | Content gates, validators, code generators, CI maintenance scripts |
| `shared_scripts/` | Fleet-shared helpers: change fragments, spec changelog, development log and handoff validators, `agent_check` |
| `tools/` | Developer tooling and MATLAB quality utilities |
| `tests/` | pytest, Jest, and Playwright suites (`tests/test_architecture_map_contract.py` covers C4, `tests/test_codemap_directory_coverage.py` covers this file) |
| `benchmarks/` | pytest-benchmark suites for the optimizer, simulation, and cost functions |
| `schemas/` | JSON schemas for companion manifests, falsification atlases, and research readiness |
| `config/` | Quality budgets (CSS, module size, tech debt, UI/UX), terminology and notation baselines, learning paths, redirects |
| `changes/` | Per-PR change fragments (`shared_scripts/changes_fragment.py new`), collated into `SPEC.md`/handoff after merge |
| `assessments/` | Dated repository assessments (A–O categories) with JSON evidence |
| `fleet-hooks/` | Fleet hook manifest and sample `pre-push` hook |
| `docs/` | Internal documentation: ADRs, architecture (`docs/architecture/C4.md`), development guides and handoffs, operations runbooks, this codemap. It is **source**, not build output — Quarto renders to `_site/` (`output-dir` in `_quarto.yml`), which is git-ignored |

For CI requirements and toolchain facts, see `AGENTS.md` and `CLAUDE.md` at
the repo root — this file does not duplicate them.

## Refresh Mechanism

- `docs/architecture/C4.md` is enforced by CI on every touching PR (see
  above); it cannot silently go stale on the paths it watches.
- This file (`docs/codemap.md`) is hand-written, but its directory tables are
  checked by `tests/test_codemap_directory_coverage.py` against the tracked
  top-level directories (`git ls-files`). Add or remove a row in the same PR
  that adds or removes a top-level directory; update the description when a
  directory is repurposed.
- `.codemap/` (a generated local index cache, if a tool creates one) is
  git-ignored and must never be committed; treat it as disposable.

## Agent Discovery Path

1. Read `AGENTS.md` (or `CLAUDE.md`) at the repo root first.
2. Read `docs/architecture/C4.md` for system structure and the
   capability → component → test map.
3. Read this file (`docs/codemap.md`) for directory-level navigation.
4. If `.codemap/` exists locally, treat it as a cache — verify important
   claims against source before relying on it.
5. Fall back to `rg`/`grep` and direct file reads for anything not covered
   above, and report the gap rather than guessing.
