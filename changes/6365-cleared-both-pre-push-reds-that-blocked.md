---
issue: 6365
summary: "Cleared both pre-push reds that blocked every origin/main sync: the MORAD ingest CLI now reports through logging (no-print-in-src green on shipped content, pinned by a config-driven scan test), and .gitattributes pins *.xml eol=lf plus *.npz binary so bound claim-audit digests are host-stable (pinned by a ledger-driven EOL test)."
next_step: "Independent exact-head review, then arm via automerge_guard from a non-authoring lane."
branch: "feat/affinedrift-6365-slice-12250313"
---

Worktree lane qwen-impl-affinedrift-6365-12250313; commit carries Model: qwen-cli/qwen3.8-flash; tests/unit fully green locally; no trust-ledger regeneration needed (no bound file changed bytes).
