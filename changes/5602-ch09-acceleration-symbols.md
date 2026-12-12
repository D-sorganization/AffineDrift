---
issue: 5602
summary: "Align Chapter 9 constrained acceleration symbols with Chapter 7 (a_0^c, B_a^c) in the web and print editions"
branch: "docs/5602-ch09-acceleration-symbols"
paths: "articles/The_Geometry_of_Motion/quarto/ch09_parallel_mechanisms_constrained_dynamics.qmd,articles/The_Geometry_of_Motion/Volume_I/chapters/ch09_parallel_mechanisms_constrained_dynamics.tex,tests/test_gom_notation_5602_residuals.py,data/trust/claim_audit_inventory.json,data/trust/generated/claim_audit_report.json"
---

Chapter 9 now names the constrained acceleration a_0^c and its input map B_a^c as Chapter 7 does. The print twin mirrors the web source, and the residual notation test pins both editions. Validation: pytest tests/test_gom_notation_5602_residuals.py (30 passed), ruff and black on the test file, scripts.check_notation reports no Chapter 9 violation. Next step: independent exact-head review.
