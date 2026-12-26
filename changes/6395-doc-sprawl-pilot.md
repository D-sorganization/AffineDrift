---
issue: 6395
summary: "Add live ignore-safety guard and Design-by-Contract validation to scripts/check_doc_sprawl.py"
---

Extended `scripts/check_doc_sprawl.py` (the single documentation-sprawl audit) with a live
ignore-safety guard (`check_ignore_lines` / `ignore_safety_warnings`) that prevents glob,
basename, or file-level rules in agent exclusion files from hiding protected active documentation
(`docs/adr/`, `SPEC.md`, `NOTATION.md`, `PARAMETERS.md`, `REFERENCES.md`, policy/audit records),
added Design-by-Contract input validation (`DocSprawlContractError`), and updated
`docs/development/doc-sprawl-policy.md` and `tests/test_check_doc_sprawl.py`.
