---
issue: 6219
summary: "Bound the evidence-ledger payload walk by total container visits, not depth alone: new MAX_PAYLOAD_VISITS=4096 module constant, keyword-only max_visits override validated like max_depth, and a distinct visits message on PayloadCycleOrDepthError so depth, cycle and work refusals stay diagnosable."
next_step: "Review the chosen 4096 cap; staff the remaining #6217 follow-ups."
branch: "qwen/ad-6219-payload-visit-cap"
paths: "tests/test_tgm_evidence_ledger_5923.py"
---

Worktree lane ad6219-visit-cap; failing-first tests added; ruff/black/mypy(CI flags)/pytest 49 passed and -O smoke 49 passed. No trust-ledger evidence binding for this file.
