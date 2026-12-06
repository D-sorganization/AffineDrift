---
issue: 5969
summary: "Verify GRF plate nullspace counts, loop direct-sum decoupling, and one-foot residual leak."
dl_state: "in_review"
next_step: "CI on this head. Do not arm."
title: "GRF Observability Verification"
owner: "cursor-agent"
branch: "cursor/5969-grf-observability-verification"
paths: "scripts/grf_observability/, tests/test_grf_observability_verification.py, docs/development/grf-observability/"
---

Branch cursor/5969-grf-observability-verification. Validation: pytest tests/test_grf_observability_verification.py, ruff check, black --check. The article qmd is untouched. Blockers: none. Next step: CI on this head. Do not arm.
