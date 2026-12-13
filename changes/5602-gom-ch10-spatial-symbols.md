---
issue: 5602
summary: "Normalize Chapter 10 ABA spatial twist, wrench, inertia and parent-index symbols to NOTATION.md canonical set in the web and print editions"
branch: "fix/5602-ch10-spatial-symbols"
paths: "articles/The_Geometry_of_Motion/quarto/vol0_ch10_articulated_body_algorithm.qmd,articles/The_Geometry_of_Motion/Volume_0/chapters/ch10_articulated_body_algorithm.tex,data/trust/claim_audit_inventory.json,data/trust/generated/claim_audit_report.json"
---

Chapter 10 now uses canonical twist \mathcal V_i, wrench \mathcal F_i, spatial inertia \mathcal I_i and parent index \lambda(i), matching NOTATION.md and Chapters 7-8; the print twin mirrors the web source. Validation: pytest tests/test_gom_notation_5602_residuals.py tests/test_gom_notation_harmonisation.py tests/test_gom_notation_print_edition_5602.py (67 passed); scripts.check_notation, check_display_math and scan_quarto_syntax clean; claim-audit evidence regenerated and --check current. Next step: independent exact-head review.
