---
issue: 5602
summary: "Split the Chapter 7 joint-space bias into h_v and h_g in both editions"
owner: "d-sorgcodexagent"
branch: "fix/5602-vol0-ch07-bias-symbols"
paths: "articles/The_Geometry_of_Motion/quarto/vol0_ch07_recursive_algorithms.qmd,articles/The_Geometry_of_Motion/Volume_0/chapters/ch07_recursive_algorithms.tex"
---

Validation: pytest tests/test_gom_notation_5602_ch07_bias.py (written first; RED on both editions), tests/test_gom_notation_5602_residuals.py, ruff check and black --check --line-length 100 on the touched test. Next step: independent-provider exact-head review.
