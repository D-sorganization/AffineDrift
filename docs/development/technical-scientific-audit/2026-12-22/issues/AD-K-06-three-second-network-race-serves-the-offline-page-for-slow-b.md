# AD-K-06: Three-Second Network Race Serves the Offline Page for Slow but Successful Navigations and a Non-Response for Slow Data Requests

| Field                    | Value                                                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-06`                                                                                                                        |
| Severity                 | Low                                                                                                                              |
| Category                 | implementation-bug                                                                                                               |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                             |
| Independent Verification | Not independently re-verified                                                                                                    |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates |
| Suggested Issue Template | Bug report                                                                                                                       |
| Suggested Labels         | `bug`                                                                                                                            |
| Size                     | S                                                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                                                  |
| Wave                     | 3                                                                                                                                |
| Depends On               | None                                                                                                                             |
| Related                  | `AD-K-04`                                                                                                                        |
| Shares Files With        | `AD-K-04`, `AD-K-05`, `AD-M-46`                                                                                                  |
| Owner Decision Needed    | No                                                                                                                               |
| Prior Coverage           | None.                                                                                                                            |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                   |

## Locations

- `js/service-worker-utils.js` (lines 24, 51-57)
- `service-worker.js` (lines 26)

## Problem

`networkFirstWithTimeout` races `fetch` against a 3,000 ms timer. If the response headers take longer and
the requested page is not in the cache, the function returns `/offline.html` even though the network request
is still in flight and later succeeds; the late response is discarded and not cached. On the `data` route no
`offlineUrl` is passed, so the same situation returns `undefined` to `respondWith`.

## Evidence

`js/service-worker-utils.js:51-57, 72-73`:

```js
    let timeoutId;
    const timeout = new Promise((_resolve, reject) => {
      timeoutId = setTimeout(() => reject(new Error('network-timeout')), timeoutMs);
    });

    try {
      const response = await Promise.race([fetchImpl(request), timeout]);
...
    } catch (_err) {
      return fromCache();
```

Reproduction (`../evidence/AD-K/sw_slow_and_dcr.js.txt`, timeout scaled to 30 ms, fetch resolving with status 200
after 120 ms, cache containing only `/offline.html`):

```text
[sw] default navigation timeout (ms): 3000
[sw] response returned to the browser when the network needs 4x the timeout: OFFLINE PAGE
[sw] the real fetch later settled: true | was it cached for next time? false
```

## Why It Is Wrong

A timeout is a reason to prefer a cached copy _if one exists_. When none exists, the offline page tells a
connected reader they are offline, and reloading repeats the race. `fetch` resolves on response headers, so
this needs a time-to-first-byte above 3 s — uncommon on a CDN but routine on congested mobile links, which is
the audience an offline-capable site is built for.

## Impact

First visits to any page on a slow connection can show "Offline" instead of the page; the first load of the
search index or a dataset JSON on such a connection fails with a network error.

## Fix Specification

1. In `networkFirstWithTimeout`, keep the fetch promise: `const network = fetchImpl(request);`.
2. On timeout, look up `cachesImpl.match(request)` only (not the offline URL). If a cached copy exists,
   return it and let the network promise finish in the background, storing a 200 response via `persistFn`
   (attach `.then(store).catch(() => {})`; accept an optional `waitUntil` callback in `options` and pass
   `event.waitUntil.bind(event)` from `service-worker.js` so the worker is kept alive).
3. If no cached copy exists, `await network` (no second timer). Only when that promise rejects fall back to
   the offline URL, then to the 503 `Response` introduced in AD-K-04.
4. Keep the 3,000 ms constant; do not shorten it.

## Tests to Add

`tests/service-worker-strategies.test.js` (which already holds the network-first cases) with Jest fake timers:

- `"slow success with nothing cached returns the network response, not the offline page"`.
- `"slow success with a cached copy returns the cached copy and later stores the fresh one"`.
- `"rejection with nothing cached returns the offline page"` (existing behaviour preserved).
- `"data route: slow success with nothing cached returns the network response"`.

## Acceptance Criteria

- [ ] `../evidence/AD-K/sw_slow_and_dcr.js.txt` prints the real article body for case (1).
- [ ] No branch returns `undefined`.
- [ ] Existing network-first tests pass unchanged.

## Size and Dependencies

S. Same PR as AD-K-04.

## Reproduction Scripts

- [`sw_slow_and_dcr.js.txt`](../evidence/AD-K/sw_slow_and_dcr.js.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
