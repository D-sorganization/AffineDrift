---
issue: 5587
summary: "Add citation parity checker mapping UpstreamDrift equations constants and SHA-40 anchors to canonical definitions"
---

Add `src/core/citation_parity_checker.py` with typed parity exit codes, a canonical
UpstreamDrift citation registry, and failing-first DbC tests. A registry must pin
`upstream_sha`, and a citation may assert a `value` only where the registry defines one,
so neither omission can certify an unverifiable claim; the checked-in registry is covered
by its own contract test. Every numeric contract check returns a typed exit code, so an
integer literal too large for `float()` fails closed as `NON_FINITE_OR_BOOL_NUMERIC`, and
the `upstream_sha` pin must fullmatch 40 hex characters rather than merely start with them.
