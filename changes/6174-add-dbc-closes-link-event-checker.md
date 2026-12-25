---
issue: 6174
summary: "Add the bounded DbC closes-link event adapter delegating to the shared checker on main, report-only (#6174 slice 3074); preparatory, not yet wired into pr-body-lint"
next_step: "Measure the Closes-link baseline in report-only mode, then wire or retire this adapter and flip to required in a separate owner-gated step."
branch: "ci/adopt-closes-link-check-6174"
paths: "src/tools/pr_closes_link_check.py,scripts/check_pr_closes_link.py,tests/test_pr_closes_link_6174.py"
---
