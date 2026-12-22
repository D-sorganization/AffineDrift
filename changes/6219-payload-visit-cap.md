---
issue: 6219
summary: "Pin that a shared-diamond evidence-ledger payload is charged linearly against MAX_PAYLOAD_NODES, so revisited nodes cannot multiply the walk's total visits."
next_step: "Independent exact-head review of the added regression test."
branch: "qwen/ad-6219-payload-visit-cap"
paths: "tests/test_tgm_evidence_ledger_5923.py"
---

The walk bound first proposed here (a separate MAX_PAYLOAD_VISITS=4096 cap) was superseded by #6217 and #6230, which stream children, memoise by identity and charge every occurrence against MAX_PAYLOAD_NODES=10000. The merge resolution keeps that implementation unchanged and adds only the shared-diamond regression test.
