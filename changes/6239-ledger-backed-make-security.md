---
issue: 6239
summary: "make security now audits requirements.txt through the pip-audit exception ledger, and a guard test refuses any audit entry point that bypasses it"
dl_state: "in_review"
next_step: "drop config/pip-audit-exceptions.json and bump the Pillow pin once an upstream release carries an OSV fixed event"
branch: "feat/affinedrift-6239-slice-6439"
paths: "Makefile,tests/test_pip_audit_exceptions.py,docs/development/security-guidelines.md"
---
