# #5371 Unowned Obligations Audit

Refs #5371

Pure offline DbC verifier at `src/alpha_war/unowned_obligations_audit.py`
for the five unowned `#5371 -> #5395` obligation gaps. It enforces the
exact origin bijection, authorized `rehomed_5395` / `v0_hold` routing,
the four owner-clearance items, strict numeric hygiene, and the locked
publication gate with zero held-path overlap. The recomputed report
always reports `epic_5371_closeable is False`.
