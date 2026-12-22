# AD-J-08: Replace the Superseded Python Bound on the Overview Page

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-08`                                                                                                             |
| Severity                 | Low                                                                                                                   |
| Category                 | docs-vs-code                                                                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | Bug report                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                 |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 3                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | `AD-J-06`                                                                                                             |
| Shares Files With        | `AD-J-01`, `AD-J-06`                                                                                                  |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | none                                                                                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `data/companion/pins.json`
- `pages/overview.qmd` (lines 88-92)
- `tests/test_editorial_and_consistency.py` (lines 22)
- `tests/test_site_trust_surface_audit.py` (lines 194, 236, 236-241)

## Problem

The overview quotes `requires-python = ">=3.11"` and describes Python 3.13 as merely untested. UpstreamDrift now
declares `>=3.11,<3.13`, so the installer refuses 3.13. The site's own getting-started page already says this.

## Evidence

```text
pages/overview.qmd:88                     The pinned package metadata declares `requires-python = ">=3.11"`. That is the
pages/overview.qmd:91-92                  ... does not establish support for untested interpreter minors such as Python 3.13.
pages/upstreamdrift-getting-started.qmd:22  UpstreamDrift declares `requires-python = ">=3.11,<3.13"` in ...
UpstreamDrift HEAD pyproject.toml:8       requires-python = ">=3.11,<3.13"
UpstreamDrift 8cc236c6 pyproject.toml:8   requires-python = ">=3.11"        (the overview's pin)
```

`tests/test_site_trust_surface_audit.py:236` asserts the old string, so the test suite holds the stale text in place.

## Why It Is Wrong

The statement is correct at pin `8cc236c6`, but it sits under "Quick Start", which readers follow today. That pin is
one of the two overdue ones (AD-J-06). Two pages of the same site give different supported ranges.

## Impact

A Python 3.13 user may try to install after reading "not a promise", and gets a refusal from `pip`.

## Fix Specification

1. Re-pin the overview from `8cc236c6` to the commit used by the getting-started page, re-checking the engine tiers
   and the other statements bound to the pin.
2. Replace lines 88-92 with: "The pinned package metadata declares `requires-python = ">=3.11,<3.13"`. Use Python
   3.11 or 3.12; the installer refuses 3.13 and later."
3. Update `tests/test_site_trust_surface_audit.py:194` and `:236-241`, and the pin assertion in
   `tests/test_editorial_and_consistency.py:22` if the development-roadmap page is re-pinned as well.
4. Refresh `pins.json` and the freshness page as described in AD-J-01 step 8.

## Tests to Add

- `tests/test_site_trust_surface_audit.py::test_python_bound_agrees_across_pages` — extract every
  `requires-python = "…"` string from `pages/*.qmd` and assert the set has one element. Fails today with two.

## Acceptance Criteria

- [ ] Every page quotes the same `requires-python` value.
- [ ] The overview does not suggest that Python 3.13 may work.

## Size and Dependencies

S. Satisfies half of AD-J-06 step 5.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
