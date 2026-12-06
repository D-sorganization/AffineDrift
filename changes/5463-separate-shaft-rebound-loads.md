---
issue: 5463
summary: "Keep the 465 N, +10 N m, and 11 degree shaft-rebound loads out of Study 6 model results."
dl_state: "in_review"
next_step: "independent exact-head review"
title: "Separate Assumed Shaft-Rebound Loads From Model Results"
branch: "cursor-ad/5463-separate-shaft-rebound-loads"
paths: "research/alpha-war/calcs/alpha_war_sensitivity_suite.py"
---

Study 6 reports the uncited 465 N, +10 N m, and 11 degree loads only as a hypothetical example. pytest, ruff check, black --check, and mypy passed for the new module and tests.
