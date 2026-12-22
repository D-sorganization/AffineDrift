---
issue: 6243
summary: "A claim-audit digest refresh no longer launders the review it invalidated: a signed review whose evidence bytes moved is marked review_state=stale, the inventory gate fails while it is, and refreshing again cannot clear it."
dl_state: "in_review"
next_step: "The schema digest moved resources-datasets.qmd once, staling three reviews; each was re-signed in this branch at 2f89e60e with a digest-re-pin-only scope that extends none of the earlier reviews. Fix-spec steps 1, 2 and 4 of AD-L-02 (pinned-vs-reviewed split, executed-evidence runner, non-scientific routes) remain open."
branch: "qwen/ad-6243-review-staleness"
paths: "scripts/claim_audit_evidence.py,scripts/generate_claim_audit_inventory.py,scripts/regenerate_claim_audit_evidence.py,schemas/claim-audit-inventory-v1.schema.json,tests/test_claim_audit_review_staleness.py,data/trust/claim_audit_inventory.json,data/trust/generated/claim_audit_report.json"
---
