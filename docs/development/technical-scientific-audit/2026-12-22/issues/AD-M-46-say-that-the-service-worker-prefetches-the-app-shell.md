# AD-M-46: Say That the Service Worker Prefetches the App Shell

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-46`                                                             |
| Severity                 | Low                                                                   |
| Category                 | docs-vs-code                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | `AD-K-04`, `AD-K-05`, `AD-K-06`                                       |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | FP-03 (still present, unchanged)                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `pages/privacy-policy.qmd` (lines 43-45, 44-45)
- `service-worker.js` (lines 44-54)

## Problem

The privacy page says the service worker stores only content the browser already requested. On install it downloads
a fixed list of files, whether or not they were requested.

## Evidence

`pages/privacy-policy.qmd:43-45`: "The service worker only fetches and stores public site content that your browser
already requested". `service-worker.js:44-54` lists `/`, `/index.html`, startup assets, styles, scripts, icon,
manifest and the offline page; `:78-79` calls `cache.add(asset)` for each on `install`.

## Why It Is Wrong

Prefetching is a request the visitor did not make. The files are public and same-origin, so this is a wording
error, not a data leak.

## Impact

An inaccurate statement on a policy page.

## Fix Specification

1. Replace the clause with: "On first visit the service worker also downloads a small fixed set of public site files (the home page, styles, scripts, icon and offline page) so the site can open offline. After that it stores public pages and files your browser requests."
2. Keep the statement that no personal or usage data is collected.

## Tests to Add

- `tests/test_privacy_policy_service_worker.py` (`content_lint`): when `PRECACHE_ASSETS` is non-empty, the page contains "also downloads" and not "only fetches".

## Acceptance Criteria

- [ ] The page describes the install-time download.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
