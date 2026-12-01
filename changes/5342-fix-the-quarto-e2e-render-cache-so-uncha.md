---
issue: 5342
summary: "Fix the Quarto E2E render cache so unchanged-head reruns hit: explicit actions/cache/save right after the render replaces the job-end post save, and the cross-browser nightly switches from its forked inline key to scripts/quarto_cache_key.py"
dl_state: "in_review"
next_step: "Independent review (non-author provider), then merge."
branch: "qwen/ad-quarto-cache-fix"
---

## Handoff

- Branch `qwen/ad-quarto-cache-fix`, one commit, targets `main`, left unarmed
  for independent review by a non-author provider.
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
- Validation: `tests/test_deployment_integrity.py` content-lint contract tests
  (RED then GREEN), full content_lint suite, `check_workflow_action_pins.py`,
  YAML parse, Black/ruff, claim-audit evidence regenerators report no drift.
- Blockers: none. Follow-up candidate (not in this PR): widen the seed
  workflow's `on.push.paths` filter to match the key's domain; the nightly
  now re-seeds that gap daily from `refs/heads/main`.
