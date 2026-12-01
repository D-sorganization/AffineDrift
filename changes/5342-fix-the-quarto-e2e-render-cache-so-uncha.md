---
issue: 5342
summary: "Fix the Quarto E2E render cache so unchanged-head reruns hit: explicit actions/cache/save right after the render replaces the job-end post save, the cross-browser nightly joins scripts/quarto_cache_key.py, and the PR axe lane reloads evidence after transient local-server connection drops"
dl_state: "shipped"
branch: "qwen/ad-quarto-cache-fix"
---

## Handoff

- Branch `qwen/ad-quarto-cache-fix`, targets `main`, left unarmed for
  independent review by a non-author provider.
- Diagnosis (Day-3 audit follow-up, panel th_2cfe81dcd4a8): 0/104 Quarto cache
  hits came from (a) `actions/cache` post-step saves that never run for a job
  that fails or times out after the ~41-minute render, and (b) the
  cross-browser nightly still inlining the legacy v2 key, so it never shared
  entries with the v3 producers.
- Fix: `actions/cache/restore` + explicit `actions/cache/save` immediately
  after each render in ci-standard e2e-tests, seed-quarto-e2e-cache, and
  cross-browser-nightly; nightly now calls
  `scripts/quarto_cache_key.py` like the other two. Exact-key-only semantics
  are preserved (no `restore-keys`), the seed's dead post-save sync step is
  removed, and axe-core coverage is untouched.
- Follow-up (run 46688743757 proved the early save — the PR-scoped v3 save
  landed in 3 s before the axe step — but the axe lane then still died on
  three transient `net::ERR_CONNECTION_CLOSED` MathJax woff requests): the
  every-route axe lane now passes `--document-retries 2` with
  `--document-retry-delay-ms 500`, and
  `public-site-browser-noise.js` classifies dropped local subresource
  connections as the transient noise they are, reusing the #5544 bounded
  reload. The fail mode and full route×viewport×theme coverage are unchanged.
- DL state: `DL-#5342` is terminal-shipped (PR #5382), so this follow-up is
  recorded against that shipped entry with `dl_state: "shipped"` instead of a
  pre-merge `in_review` state the collator refuses to regress; the pre-merge
  live-state text is retired here (same pattern as the #5894 fragment fix on
  main).
- Validation: `tests/test_deployment_integrity.py` content-lint contract tests
  (RED then GREEN, including the new axe-lane retry pin),
  `tests/public-site-verifier.test.js` transient-connection-drops cases, full
  content_lint suite, `check_workflow_action_pins.py`, YAML parse, Black/ruff,
  claim-audit evidence regenerators report no drift.
- Blockers: none. Follow-up candidate (not in this PR): widen the seed
  workflow's `on.push.paths` filter to the key's full domain; the nightly
  now re-seeds that gap daily from `refs/heads/main`.
