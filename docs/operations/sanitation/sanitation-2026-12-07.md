# Sanitation Report — 2026-12-07

Scheduled Sanitation Engineer pass on `D-sorganization/AffineDrift`, base
`dc0a8bc94`.

## What Was Cleaned

- **Docs IA:** two orphaned, out-of-date April 2026 session reports were moved
  from the top level of `docs/` to `docs/archive/docs-ia-2026-12-07/`, with a
  `PROVENANCE.md` listing their original paths and the reason for each move:
  - `docs/STRATEGIC-WORK-SUMMARY.md` (issues #2969 and #2726, both closed
    2026-04-30)
  - `docs/ISSUE-2726-DEEP-DIVE-REVIEW-SUMMARY.md` (issue #2726, closed
    2026-04-30)

  The only inbound references were between these two files. Both state findings
  that are no longer true, such as "No Docker containerization" and "CI/CD
  completely broken". Agents browsing `docs/` were reading them as current
  state. Nothing was deleted, and the `git mv` keeps their history.

## What Was Left Alone, and Why

- **`.benchmarks/`** is tracked pytest-benchmark storage that
  `ci-benchmarks.yml` and `scripts/ci/benchmark_compare_args.py` read. It is on
  the root-hygiene allowlist and stays.
- **`.staff/`** is the runner's own git-ignored transcript directory. It
  makes `scripts/check_root_hygiene.py --check` fail locally in staff worktrees
  only, not in CI, and is not a repository defect.
- **Other top-level `docs/*.md`** files with few inbound links
  (`css-phase2-roadmap.md`, `responsive-test-plan-2953.md`,
  `CSS-PHASE3-MIGRATION-SAMPLES.md`, `css-audit-2953.md`) are design or plan
  documents, not session logs. Their governing work has not been verified as
  finished, so they stay until a later pass checks it.
- **Tracked junk:** none found (`*.log`, `*.tmp`, `*.bak`, `*.orig`, `*.rej`,
  `__pycache__`, `.DS_Store`).
- **Worktrees and branches:** not touched. Seven PRs are open, including drafts
  marked do-not-merge. This pass ran in an isolated staff worktree, which cannot
  verify that sibling worktrees on this host are inactive.

## Follow-Up

- Check whether the CSS Phase 2 and Phase 3 plan documents (#2953, #2969) are
  finished. If they are, archive them the same way.
