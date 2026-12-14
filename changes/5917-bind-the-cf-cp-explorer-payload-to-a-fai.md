---
issue: 5917
summary: "Bind the CF/CP explorer payload to a fail-closed DOM view and register the new JS module for deployment"
dl_state: "in_review"
next_step: "Wire the explorer into the held CF/CP article route once #5915 records the approved bundle and publication gate."
title: "Bind the CF/CP Explorer Payload to a Fail-Closed DOM View"
branch: "qwen/5915-morad-ojs-explorer"
paths: "js/cf-cp-explorer-ui.js,js/cf-cp-explorer.js,tests/cf-cp-explorer-ui.test.js,scripts/sync_frontend_assets.py"
---

Branch qwen/5915-morad-ojs-explorer adds the DOM binding for the verified CF/CP explorer payload; the explorer stays closed until an approved bundle exists.
