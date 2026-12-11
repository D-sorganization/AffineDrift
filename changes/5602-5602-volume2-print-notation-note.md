---
issue: 5602
summary: "Add the Volume II control-affine notation note to the print intro and pin it with a parity test"
owner: "d-sorgcodexagent"
branch: "qwen/5602-notation-residuals"
paths: "articles/The_Geometry_of_Motion/Volume_II/chapters/ch01_throwing_away_the_target.tex,tests/test_gom_notation_print_edition_5602.py"
---

Validation: pytest test_gom_notation_print_edition_5602.py -m content_lint (including the declared h(q,v)=c(q,v)+g(q) Christoffel split) and test_gom_notation_5602_residuals.py pass; scripts.check_notation --baseline config/notation-baseline.json and check_latex_quotes.py pass. Next step: independent-provider exact-head review.
