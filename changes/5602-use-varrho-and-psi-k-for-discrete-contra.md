---
issue: 5602
summary: "Use varrho and psi_k for discrete contraction symbols in Chapter 4"
owner: "d-sorgclaudeagent"
branch: "ogl-muse-ad5602-tdd"
paths: "articles/The_Geometry_of_Motion/quarto/ch04_contraction.qmd,articles/The_Geometry_of_Motion/Volume_I/chapters/ch04_contraction.tex"
---

Validation: pytest tests/test_gom_notation_5602_ch04_discrete.py (written first; RED on both editions), tests/test_gom_notation_harmonisation.py, tests/test_gom_notation_5602_residuals.py, ruff check and black --check --line-length 100 on the touched test. Next step: independent-provider exact-head review.

Model: muse/muse-ember-1.1
