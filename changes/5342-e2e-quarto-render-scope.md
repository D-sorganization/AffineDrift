---
issue: 5342
summary: "Scope the e2e Quarto render cache so a content edit reuses the exact base render."
dl_state: "in_review"
next_step: "Merge the pull request."
branch: "grok-ad/5342-e2e-quarto-cache"
paths: ".github/workflows/ci-standard.yml, .github/workflows/seed-quarto-e2e-cache.yml, scripts/quarto_render_scope.py, scripts/quarto_render_git.py"
---

A content miss restores the exact base-commit render and re-renders only documents whose output can change. Shared inputs still full-render. No prefix restore. Validated with the new scope tests, cache-key tests, deployment-integrity workflow contracts, ruff, and black. Not armed.
