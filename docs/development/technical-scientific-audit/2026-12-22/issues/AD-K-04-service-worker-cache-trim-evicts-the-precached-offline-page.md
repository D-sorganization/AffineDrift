# AD-K-04: Service-Worker Cache Trim Evicts the Precached Offline Page and App Shell

| Field                    | Value                                                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-K-04`                                                                                                                        |
| Severity                 | Medium                                                                                                                           |
| Category                 | implementation-bug                                                                                                               |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                             |
| Independent Verification | Not independently re-verified                                                                                                    |
| Domain                   | [AD-K](../domains/AD-K.md) — Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates |
| Suggested Issue Template | Bug report                                                                                                                       |
| Suggested Labels         | `bug`                                                                                                                            |
| Size                     | S                                                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                                                  |
| Wave                     | 2                                                                                                                                |
| Depends On               | `AD-K-05`                                                                                                                        |
| Related                  | `AD-K-06`                                                                                                                        |
| Shares Files With        | `AD-K-05`, `AD-K-06`, `AD-M-46`                                                                                                  |
| Owner Decision Needed    | No                                                                                                                               |
| Prior Coverage           | None (F-AD-010 concerns staleness, not eviction).                                                                                |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                   |

## Locations

- `js/service-worker-utils.js` (lines 10-22, 115-121, 120)
- `scripts/update_sw_cache_version.py` (lines 34-48, 45-48)
- `service-worker.js` (lines 149, 149-150, 149-152, 29, 44-58, 56-58)
- `tests/e2e/offline.spec.js`
- `tests/service-worker-utils.test.js`

## Problem

The install handler precaches nine app-shell URLs, including `/offline.html`, into the single cache
`CACHE_NAME`. Every later response is stored in the same cache and followed by
`trimCacheEntries(cache, 100)`, which deletes the oldest keys. `Cache.put` on an existing URL removes and
re-appends the entry, so assets that are re-fetched stay young, while `/offline.html` — which no page ever
requests — keeps its install-time position and is among the first entries deleted once more than 100 URLs
have been cached. After that, an offline navigation to a page that is not cached finds neither the page nor
the offline document; `networkFirstWithTimeout` returns `undefined` and `event.respondWith(undefined)`
produces a browser network error.

## Evidence

`js/service-worker-utils.js:10-22`:

```js
  const MAX_CACHE_ENTRIES = 100;

  async function trimCacheEntries(cache, maxEntries = MAX_CACHE_ENTRIES) {
    const keys = await cache.keys();
    if (keys.length <= maxEntries) {
      return 0;
    }

    const excess = keys.length - maxEntries;
    const removals = keys.slice(0, excess).map((request) => cache.delete(request));
```

`service-worker.js:56-58`:

```js
async function storeResponse(cache, request, response, shouldNotify = false) {
  await cache.put(request, response.clone());
  await trimCacheEntries(cache, MAX_CACHE_ENTRIES);
```

Reproduction (`../evidence/AD-K/sw_trim_repro.js.txt`; real `trimCacheEntries` and `networkFirstWithTimeout`; each
simulated article view stores three page-specific URLs and re-stores five shared shell assets):

```text
MAX_CACHE_ENTRIES = 100
offline.html evicted after viewing 32 articles ( 256 runtime puts )
still cached: "/" -> false  "/index.html" -> false  "/manifest.json" -> false  "/favicon.ico" -> false
offline navigation fallback response: undefined
```

Refutation attempts: looked for a second cache or a protected-key list (none: one `CACHE_NAME`,
`service-worker.js:29, 74, 102, 126, 141, 160, 170`); checked the E2E test — `tests/e2e/offline.spec.js` visits
only `/` before going offline, so it never exceeds 100 entries; checked `tests/service-worker-utils.test.js`
— it asserts the trim count, not which keys survive.

## Why It Is Wrong

A precache exists to guarantee the fallback. Mixing it into a size-bounded FIFO runtime cache makes the
guarantee hold only for visitors who have browsed little; the people most likely to rely on offline reading
(those who have read many pages) are the ones who lose the fallback. Returning a non-`Response` from
`respondWith` is a programming error surfaced to the user as a generic browser failure page.

## Impact

After roughly 100 distinct cached URLs (a few dozen article views in the simulation), offline or
flaky-network navigation to an uncached page shows the browser's error page instead of the site's offline
page; `/`, `/index.html` and the manifest can also be evicted if the visitor has not been to the home page
recently.

## Fix Specification

1. `service-worker.js`: keep `const CACHE_NAME = 'affinedrift-…'` exactly as is (the deploy script
   `scripts/update_sw_cache_version.py` rewrites it by regex) and add
   `const RUNTIME_CACHE = \`${CACHE_NAME}-runtime\`;`. Precache into `CACHE_NAME`; pass
`cacheName: RUNTIME_CACHE`to all three strategies and open`RUNTIME_CACHE`in the background-update
block.`caches.match()` searches every cache, so lookups need no change.
2. Activate handler: keep both names —
   `.filter((name) => name !== CACHE_NAME && name !== RUNTIME_CACHE)`.
3. `storeResponse` must only ever trim `RUNTIME_CACHE` (it now receives only that cache).
4. `js/service-worker-utils.js::networkFirstWithTimeout`: when `fromCache()` yields nothing in the `catch`
   branch, return
   `new Response('Offline', {status: 503, statusText: 'Offline', headers: {'Content-Type': 'text/plain; charset=utf-8'}})`
   instead of `undefined` (guard with `typeof Response !== 'undefined'` so the Jest environment still
   works). Apply the same guard to the data route.
5. Correct the comment at `service-worker.js:149` ("images/fonts are content-hashed by CACHE_NAME" is not
   true; see F-AD-010).
6. Do not raise `MAX_CACHE_ENTRIES` as the fix; the bound is fine for the runtime cache.

## Tests to Add

- `tests/service-worker-utils.test.js::"trim deletes oldest runtime entries and never touches the precache"`:
  two mock caches; fill the runtime cache to 150; assert the precache still holds `/offline.html`.
- `tests/service-worker-strategies.test.js::"network-first returns a 503 Response, never undefined, when offline with nothing cached"`
  (the existing case at line 87 covers only the path where `/offline.html` is still cached).
- `tests/service-worker-precache.test.js`: the activate handler keeps `CACHE_NAME` and `RUNTIME_CACHE` and
  deletes every other cache; the install handler writes only to `CACHE_NAME`.
- `tests/e2e/offline.spec.js::"offline page survives a full runtime cache"`: in the page, `caches.open` the
  runtime cache and `put` 150 synthetic same-origin entries through a `fetch` loop (or directly), go
  offline, navigate to an unknown URL, expect the offline heading.

## Acceptance Criteria

- [ ] `../evidence/AD-K/sw_trim_repro.js.txt` adapted to two caches keeps `/offline.html` after 1,000 runtime puts.
- [ ] No code path passes a non-`Response` to `event.respondWith`.
- [ ] `python3 scripts/update_sw_cache_version.py --dry-run` still finds and rewrites `CACHE_NAME`.
- [ ] Existing offline E2E tests pass.

## Size and Dependencies

S (≈80 lines with tests). AD-K-06 touches the same function; do them in one PR. Requires AD-K-05 so that a
`service-worker.js`-only PR actually runs `offline.spec.js` before the merge queue.

## Merged Report AD-M-29: Extend Cache Invalidation to Images and PDFs

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-29)

Images, fonts and PDFs are still served cache-first, justified by a comment that they are hashed into the cache
name. They are not: only `js/*.js`, `css/**/*.css` and six named files are hashed.

### Evidence (AD-M-29)

`service-worker.js:149-150`: "Static subresources (CSS/JS/images/fonts) are content-hashed by CACHE_NAME, so
cache-first is correct and fastest."
`scripts/update_sw_cache_version.py:45-48`: `HASH_GLOBS = ["js/*.js", "css/**/*.css"]`.
`js/service-worker-utils.js:120`: every non-navigation, non-data request returns `'static'`.

### Fix Specification (AD-M-29)

1. In `routeFor` return `'data'` for paths ending in `.pdf`, `.svg`, `.png`, `.jpg`, `.jpeg`, `.webp`, `.gif` under `/articles/`, `/books/`, `/models/`, `/pages/` and `/resources/`; keep fonts, icons, CSS and JS as `'static'`.
2. Correct the comment to say that only CSS and JS are hashed.
3. Do not add figures to `HASH_GLOBS`; that would invalidate the whole cache on every figure edit.
4. Check the interaction with AD-K-06 (three-second network race) before merging: a large PDF must not fall back to a stale copy only because it is slow. If AD-K-06 is not fixed first, exclude `.pdf` from the service worker (`'skip'`) instead.

### Tests to Add (AD-M-29)

- `tests/service-worker-strategies.test.js`: `routeFor` returns `'data'` for `/articles/x/figures/a.svg` and `/articles/x/y.pdf`, `'static'` for `/js/main.js` and `/css/a.css`.
- An offline test: a cached figure is still served when the network rejects.

### Acceptance Criteria (AD-M-29)

- [ ] A changed figure is shown on the first online load after a deploy.
- [ ] The comment and the routing agree.

## Reproduction Scripts

- [`sw_trim_repro.js.txt`](../evidence/AD-K/sw_trim_repro.js.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
