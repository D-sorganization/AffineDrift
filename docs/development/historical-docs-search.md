---
status: active
owner: Dieter (D-sorganization)
review_date: 2027-06-25
---

# Historical Documentation Search Guide

Reversible exclusions for verified superseded snapshots (#6395); files stay in place so inbound and cross-repo links remain valid.

## Excluded Superseded Paths

- `docs/development/adversarial-review/2026-10-16/` and `2026-12-02/` → `docs/development/technical-scientific-audit/2026-12-22/prior-findings-status.md`
- `docs/development/archive/gom-manuscript-audit-superseded/` → `articles/The_Geometry_of_Motion/geometry_of_motion.bib`
- Active ADRs, specs, guides, derivations, and `docs/development/motion-measurement/REFERENCES.md` are never excluded.

## Explicit Historical Search and Reversibility

- `rg` reads `.ignore`; Cursor reads `.cursorignore`; Antigravity reads `.agyignore`; `git grep` and GNU `grep` search all tracked files.
- Search history: `rg --no-ignore "<pattern>" docs/development/adversarial-review/ docs/development/archive/` or `git grep -n "<pattern>" -- docs/development/adversarial-review/ docs/development/archive/`.
- Revert by removing entries from `.ignore`, `.cursorignore`, and `.agyignore`. Review-date expiry triggers review only—never auto-deletion.
