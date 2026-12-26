---
issue: 6395
summary: "Pilot reversible doc-sprawl exclusions, in-place superseded markers, and warning-only CI check"
---

Added in-place superseded status banners on verified historical adversarial-review snapshots, reversible `.ignore`/`.cursorignore`/`.agyignore` rules with explicit historical search documentation (`docs/development/historical-docs-search.md`), and warning-only CI anti-sprawl checks (`src/tools/doc_sprawl_check.py`, `scripts/check_doc_sprawl.py`, `config/doc_sprawl_policy.json`, `.github/workflows/doc-sprawl-check.yml`).
