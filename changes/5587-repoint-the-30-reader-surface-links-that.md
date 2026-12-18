---
issue: 5587
summary: "Repoint the 30 reader-surface links that still target the raw NOTATION.md source at the rendered notation page, fix the one ../ count that escaped the repo root, remap the DCR fragment to the id Quarto actually publishes, and add a dead-anchor gate so a repointed link cannot silently 404. Lowers the raw-link ratchet from 32 to 2 (the two survivors are absolute GitHub permalinks that resolve)."
branch: "qwen/ad-5587-raw-notation-links"
paths: "src/tools/ztcf_fixture_notation_gate.py,tests/test_ztcf_fixture_notation_gate_5587.py,articles,books,pages,data/trust"
---
