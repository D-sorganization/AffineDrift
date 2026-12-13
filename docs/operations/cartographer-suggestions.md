# Cartographer Suggestion Log — AffineDrift

Improvement suggestions from the Silent Cartographer role. Logged here per
`docs/fleet-cartographer.md`; suggestions become GitHub issues only when
high priority, not fixable in one small PR, and cross-repo.

## Suggestion Log

### 2026-09-27 — AffineDrift — Missing `docs/codemap.md` and ungitignored `.codemap/`

**Current state**: The fleet-managed section of `AGENTS.md` ("Repo Context &
Codemap Freshness") told agents to check `docs/codemap.md` and to keep
`.codemap/` out of version control, but neither existed: there was no local
navigation guide and no `.codemap/` entry in `.gitignore`. The repo did
already have a real, CI-enforced architecture map at
`docs/architecture/C4.md` (`architecture-map-contract.yml`), so the gap was
navigation, not structure.

**Suggested improvement**: Added `docs/codemap.md` (points to `C4.md`, gives
a directory table, states the refresh mechanism) and added `.codemap/` to
`.gitignore`. Done in this pass's PR.

**Rationale**: Closes the "AGENTS.md references a file that doesn't exist"
gap so agents following the documented discovery path don't hit a dead end.

**Priority**: Medium

**Status**: Implemented

---

### 2026-09-27 — AffineDrift — No staleness signal for `docs/codemap.md` itself

**Current state**: `docs/architecture/C4.md` has a structural CI contract
(`architecture-map-contract.yml`) that fails a PR if the map's shape breaks,
but nothing checks whether `docs/codemap.md`'s directory table still matches
`CLAUDE.md`'s "Key Directories" list, or whether new top-level directories
have been added since the codemap was last touched.

**Suggested improvement**: A lightweight CI check (or a `codemap-refresh`
workflow per the fleet template) that diffs the top-level directory listing
against `docs/codemap.md`'s table and fails/warns on drift. This mirrors what
`architecture_map_contract.py` already does for `C4.md`, so it should reuse
that pattern rather than invent a new one.

**Rationale**: Prevents the same drift class this pass just fixed from
recurring silently; matches the freshness-runbook pattern used elsewhere in
the fleet.

**Priority**: Low

**Status**: Implemented 2026-12-13 as a pytest contract
(`tests/test_codemap_directory_coverage.py`) rather than a new workflow: it
compares the codemap's table rows against `git ls-files` top-level
directories, runs in the existing pytest lane, and needs no workflow edit.
Adopting the shared `codemap-refresh-workflow.yml` template remains open if
the fleet standardises on it.

---

### 2026-12-13 — AffineDrift — Codemap misdescribed `docs/` and omitted 22 directories

**Current state**: `docs/codemap.md` (last touched 2026-09-29) said `docs/`
was Quarto-rendered HTML output. It is not: `_quarto.yml` sets
`output-dir: _site`, and `docs/` holds 1,600+ tracked source files (ADRs,
architecture, development guides, operations runbooks). The table also
omitted 22 tracked top-level directories, including `_includes/`, `js/`,
`data/` (with the `data/trust/` ledgers), `config/`, `shared_scripts/`,
`changes/`, `notebooks/`, and `tools/`.

**Suggested improvement**: Rewrote the directory tables to cover every
tracked top-level directory in three groups (content, site build inputs,
code and governance), corrected the `docs/` description, and added the
coverage test above.

**Rationale**: An agent trusting the old map would treat `docs/` as
disposable output and could not find the fragment, trust-ledger, or shared
include directories that `AGENTS.md` rules depend on.

**Priority**: Medium

**Status**: Implemented

---

### 2026-12-13 — AffineDrift — `AGENT_HANDOFF.md` does not point at the codemap

**Current state**: The playbook asks for `AGENT_HANDOFF.md` to mention the
map location. It does not; it is a curated current-state handoff edited
through governed lanes.

**Suggested improvement**: When the handoff is next rewritten by its owning
lane, add one line under "Other Current Boundaries" pointing to
`docs/codemap.md` and `docs/architecture/C4.md`.

**Rationale**: `AGENTS.md` already links both, so this is low value and not
worth editing a governed handoff out of lane.

**Priority**: Low

**Status**: Logged
