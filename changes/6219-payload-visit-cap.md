---
issue: 6219
summary: "Bound the evidence-ledger payload walk by entered containers, not depth alone: MAX_PAYLOAD_VISITS=4096, keyword-only max_visits validated like max_depth, and a distinct visits message. The guarantee is container-count only -- a node's fan-out and all leaves are materialised uncharged -- and the cap is redundant beside #6217's incremental 10,000-node budget for ordinary ledger shapes."
next_step: "Owner decision: #6217's 10,000-node incremental walk subsumes this 4,096-container cap for ordinary ledger shapes; this slice is parked, not merged or closed."
branch: "qwen/ad-6219-payload-visit-cap"
paths: "tests/test_tgm_evidence_ledger_5923.py"
---

Worktree lane ad6220-reconcile; narrowed the guarantee to what the walk enforces, pinned the fan-out limitation with an instrumented test written failing-first, and compared the two budgets. ruff/black/mypy(CI flags)/pytest 50 passed and -O smoke 50 passed. No trust-ledger evidence binding for this file.
