---
issue: 6174
summary: "Adds the #6174 closes-link adoption baseline measurer: a script that recomputes every merged-PR verdict through the one shared parser on main and reports the adoption rate the owner-gated flip-to-required step is waiting on. Measured on the 296 most recently merged PRs: 25.43% adopted (44 of 173 enforced), against the 75% target, and 106 enforced PRs carry Refs without the closes-waiver label - so flipping to required today would block most lanes. Report-only stays untouched; the measurer only advises."
next_step: "Independent exact-head review of the measurer, then owner decides the flip."
branch: "feat/affinedrift-6174-live"
paths: "scripts/measure_closes_link_baseline.py,tests/test_measure_closes_link_baseline_6174.py"
---

Lane qwen-impl-affinedrift-6174-12260126; 71 tests green, ruff/black clean. Commit carries Model: qwen-cli/qwen3.8-flash.
