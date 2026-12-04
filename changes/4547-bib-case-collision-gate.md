---
issue: 4547
summary: "Extend the bibliography cross-file gate to catch within-file duplicate keys and divergent case-folded key collisions, with the six verified existing collisions frozen as a shrink-only baseline."
branch: "chore/bib-duplicate-key-hygiene"
---

Expert Panel thread th_df9cc38016f4 mechanical bib-hygiene lane. Data audit found zero within-file duplicates and zero formatting defects across all 22 .bib files; no .bib content edited (case-collision renames need attribution judgement and touch locked publication sources). Guard-only PR: scripts/check_bibliography_cross_file.py + its tests. Validation: pytest tests/test_check_bibliography_cross_file.py (27 passed), script exits 0 on current repo, ruff/black/mypy clean.

Follow-up (human lane): resolve the four genuinely different-work case-collisions (Zajac1989, Sprigings2000, Tinmark2010, Miura2001) and shrink BASELINE_CASE_COLLISIONS. DL-#4547 is already shipped, so this fragment does not change its state.
