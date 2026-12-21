---
issue: 5371
summary: "Add pure DbC verifier for the five unowned #5371 -> #5395 obligation gaps"
---

Refs #5371. Pure offline verifier at `src/alpha_war/unowned_obligations_audit.py`:
exact origin bijection, authorized rehomed/v0_hold routing, four owner-clearance
items, strict numeric hygiene, locked publication gate. Report recomputes counts
and always reports `epic_5371_closeable is False`.
