---
issue: 6219
summary: "Bound the evidence-ledger payload walk by pulled node occurrences, not depth alone: MAX_PAYLOAD_VISITS=4096 charges the root, every entered container and every streamed key, value or leaf, so a single node's fan-out fails closed without materialising its members. Keyword-only max_visits is validated like max_depth and refusals carry a distinct visits message."
next_step: "Independent exact-head review of the streaming occurrence budget; #6217's shared container predicate and snapshot consumption remain its own contract."
branch: "qwen/ad-6219-payload-visit-cap"
paths: "tests/test_tgm_evidence_ledger_5923.py"
---

Drain round 3 (2026-12-21): replaced the eager entered-containers-only walk with a lazy frame stack that charges each pulled occurrence before descending, closing the wide-scalar and single-node fan-out escapes named in review 6442380860. Failing-first: the new fan-out and wide-scalar tests failed DID NOT RAISE at 2afd8396a; at the new head the module suite is 51 passed. Residual named limitation: one leaf's byte size is one occurrence, and build_evidence_ledger still walks a shallow copy before re-reading live rows (#6217 snapshot contract).
