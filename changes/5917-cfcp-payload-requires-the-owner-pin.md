---
issue: 5917
summary: "CF/CP WP-6: derive the explorer payload only from the owner-pinned bundle and add the CLI that emits it"
dl_state: "in_review"
next_step: "Write the Quarto article route and embed the emitted payload once #5915 records the approved bundle and publication gate."
title: "Require the Owner Pin Before Any CF/CP Explorer Payload Exists"
branch: "qwen/5917-cfcp-payload-pin-gate"
paths: "src/tools/build_cf_cp_explorer_payload.py,scripts/build_cf_cp_explorer_payload.py,tests/test_cf_cp_explorer_payload.py"
---

Branch qwen/5917-cfcp-payload-pin-gate routes the WP-6 explorer payload through the #5915
ingestion gate, so a verifier-clean bundle that is not the owner-approved one can no longer be
projected into article or explorer numbers, and adds the command-line entry point that emits the
payload file the article embeds.
