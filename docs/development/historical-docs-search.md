---
status: active
owner: Dieter (D-sorganization)
review_date: 2027-06-25
---

# Historical Documentation Search Guide

Reversible search exclusions for verified superseded snapshots (#6395). Excluded files stay committed in place so inbound and cross-repository links never break.

## Excluded Superseded Paths

- `docs/development/adversarial-review/2026-10-16/` → `docs/development/technical-scientific-audit/2026-12-22/prior-findings-status.md`
- `docs/development/adversarial-review/2026-12-02/` → `docs/development/technical-scientific-audit/2026-12-22/prior-findings-status.md`
- `docs/development/archive/gom-manuscript-audit-superseded/` → `articles/The_Geometry_of_Motion/geometry_of_motion.bib`

Active ADRs, specs, guides, derivations, and citation records (`docs/development/motion-measurement/REFERENCES.md`) are never excluded.

## Tool Behaviour and Explicit Historical Search

- **ripgrep (`rg`)** reads `.ignore`; **Cursor** reads `.cursorignore`; **Antigravity (`agy`)** reads `.agyignore`; **`git grep` / GNU `grep`** ignore `.ignore`.
- Search history explicitly: `rg --no-ignore "<pattern>" docs/development/adversarial-review/ docs/development/archive/` or `git grep -n "<pattern>" -- docs/development/adversarial-review/ docs/development/archive/`.
- Reversibility: remove a line from `.ignore`, `.cursorignore`, and `.agyignore`. Review-date expiry triggers human review only—never auto-deletion.
