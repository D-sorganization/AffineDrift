---
issue: 6224
summary: "Pin every payload-bound validator with a non-vacuous table and refuse a cycle before charging the node budget, so cycle refusals stay distinguishable from width refusals."
title: "Validate Max Depth Overrides and Keep Cycle Refusals Distinguishable"
branch: "fix/ad-6224-depth-cycle"
paths: "src/tools/tgm_evidence_ledger_5923.py,tests/test_tgm_evidence_ledger_5923.py"
---
