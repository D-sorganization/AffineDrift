---
issue: 3125
summary: "Remove the net-new AGENTS.md size-test gate landed by PR 5925; the trim and the extracted owned docs stay"
title: "AGENTS.md Size-Test Gate Removed"
---

Panel th_2cfe81dcd4a8 (unanimous) ruled tests/test_agents_md_budget.py a net-new gate that outlived its purpose, so it is deleted again. The AGENTS.md trim from PR 5925 and the docs extracted alongside it stay; only the stale self-reference in the entry-point paragraph was reworded. No replacement check was added.
