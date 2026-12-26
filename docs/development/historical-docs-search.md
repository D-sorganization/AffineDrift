---
status: active
owner: Dieter (D-sorganization)
review_date: 2027-06-25
---

# Historical Documentation Search Guide

Reversible exclusions for verified superseded snapshots (#6395); files stay in place to preserve links.

- Excluded: `docs/development/adversarial-review/{2026-10-16,2026-12-02}/` → `docs/development/technical-scientific-audit/2026-12-22/prior-findings-status.md`; `docs/development/archive/gom-manuscript-audit-superseded/` → `articles/The_Geometry_of_Motion/geometry_of_motion.bib`.
- Never excluded: active ADRs, specs, guides, derivations, and `docs/development/motion-measurement/REFERENCES.md`.
- Tools: `rg` reads `.ignore`; Cursor reads `.cursorignore`; Antigravity reads `.agyignore`; `git grep` / GNU `grep` ignore `.ignore`.
- Explicit search: `rg --no-ignore "<pattern>" docs/development/adversarial-review/ docs/development/archive/` or `git grep -n "<pattern>" -- docs/development/adversarial-review/ docs/development/archive/`.
- Reversibility: remove entries from `.ignore`, `.cursorignore`, and `.agyignore`. Review-date expiry triggers review only—never auto-deletion.
