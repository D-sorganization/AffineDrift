---
issue: 6243
summary: "A claim-audit digest refresh no longer launders the review it invalidated: a signed review whose evidence bytes moved is marked review_state=stale, the inventory gate fails while it is, and refreshing again cannot clear it."
dl_state: "in_review"
next_step: "Re-review each page that goes stale in the same commit that edits its bound evidence; fix-spec steps 1, 2 and 4 of AD-L-02 (pinned-vs-reviewed split, executed-evidence runner, non-scientific routes) remain open."
branch: "qwen/ad-6243-review-staleness"
paths: "scripts/claim_audit_evidence.py,scripts/generate_claim_audit_inventory.py,scripts/regenerate_claim_audit_evidence.py,schemas/claim-audit-inventory-v1.schema.json,tests/test_claim_audit_review_staleness.py"
---
