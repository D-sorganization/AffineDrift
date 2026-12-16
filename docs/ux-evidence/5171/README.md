# AD #5171 UX Overhaul Close-Out Record

Measurement-only record requested on #5171 on 2026-11-11: final Lighthouse, axe-core and screenshots against the 2026-10-24 baseline, with each slice target marked met or not met. No site code changed.

Captured 2026-12-16 (UTC) from the live public site in headless Chromium 156 (Playwright build 1248). Lighthouse 12.8.2, simulated throttling, default mobile preset and `--preset=desktop`.

## Method

- Lighthouse: three runs per page and preset; the table shows the per-metric median from `python3 -m scripts.lighthouse_median_summary <reports> lighthouse-median.jsonl`. Raw reports are not committed (about 1 MB each).
- axe-core, geometry and screenshots: `node scripts/ux-evidence/5171/capture_closeout.js <outDir> > axe-geometry.jsonl` with `CHROME_PATH` pointing at a Chromium binary. Results are in [`axe-geometry.jsonl`](axe-geometry.jsonl) (one JSON object per line).
- Host noise: the Lighthouse CPU benchmark index varied from 557 to 2674 across runs because other jobs shared the machine. TBT depends on that index, so the TBT values (and the Perf scores that weight it) are less reliable than FCP, LCP, CLS, transfer size and request count.

## Lighthouse: Baseline Versus Final (Median of 3)

The baseline is a single run per page (2026-10-24, from the #5171 issue body).

| Page | View | When | Perf | A11y | BP | SEO | FCP | LCP | TBT | CLS | Speed Index | Transfer | Requests | DOM |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Home | Mobile | Baseline | 60 | 99 | 100 | 100 | 2.7 s | 5.7 s | 470 ms | 0 | 4.7 s | 683 KiB | 48 | 568 |
| Home | Mobile | Final | 95 | 100 | 100 | 100 | 1.8 s | 2.3 s | 145 ms | 0.020 | 2.4 s | 326 KiB | 44 | 566 |
| Home | Desktop | Baseline | 100 | 100 | 100 | 100 | 0.5 s | 0.5 s | 20 ms | 0.045 | | | | |
| Home | Desktop | Final | 100 | 100 | 100 | 100 | 0.4 s | 0.5 s | 0 ms | 0.039 | 0.7 s | 326 KiB | 43 | 566 |
| Theory Part 1 | Mobile | Baseline | 41 | 100 | 100 | 100 | 5.0 s | 8.2 s | 920 ms | 0 | 5.7 s | 1012 KiB | 67 | 4,469 |
| Theory Part 1 | Mobile | Final | 57 | 100 | 100 | 100 | 2.7 s | 3.4 s | 2491 ms | 0.075 | 3.9 s | 778 KiB | 65 | 4,498 |
| Theory Part 1 | Desktop | Baseline | 99 | | | | | 0.8 s | 0 ms | 0.02 | | | | |
| Theory Part 1 | Desktop | Final | 77 | 100 | 100 | 100 | 0.6 s | 0.7 s | 548 ms | 0.025 | 1.1 s | 778 KiB | 64 | 4,498 |
| Physics of Golf ch03 | Mobile | Baseline | 53 | 100 | 100 | 100 | 3.7 s | 7.0 s | 510 ms | 0 | 5.2 s | 914 KiB | 55 | 3,333 |
| Physics of Golf ch03 | Mobile | Final | 56 | 100 | 100 | 100 | 2.9 s | 3.8 s | 2287 ms | 0.003 | 3.5 s | 734 KiB | 53 | 3,441 |
| Physics of Golf ch03 | Desktop | Baseline | 99 | | | | | 0.6 s | 70 ms | 0.032 | | | | |
| Physics of Golf ch03 | Desktop | Final | 80 | 100 | 100 | 100 | 0.6 s | 0.8 s | 428 ms | 0.044 | 1.0 s | 735 KiB | 52 | 3,441 |
| About | Mobile | Baseline | 85 | | | | 3.1 s | 3.5 s | 70 ms | | | 503 KiB | 45 | |
| About | Mobile | Final | 89 | 100 | 100 | 100 | 1.7 s | 2.5 s | 337 ms | 0.000 | 2.2 s | 318 KiB | 43 | 329 |
| About | Desktop | Baseline | 100 | | | | | 0.6 s | | | | | | |
| About | Desktop | Final | 100 | 100 | 100 | 100 | 0.4 s | 0.6 s | 11 ms | 0.022 | 0.7 s | 318 KiB | 42 | 329 |

Blank cells were not captured in the baseline. FCP, LCP, Speed Index and transfer size improved on every mobile page. The article TBT rise was high in every run, so it may be real, but host load inflates TBT; re-measure on an idle runner before acting on it.

## axe-core WCAG A/AA

Tags `wcag2a`, `wcag2aa`, `wcag21a`, `wcag21aa`, `wcag22aa`, after `document.fonts.ready`, reduced motion. No page had horizontal overflow at any viewport.

| Page | 375×812 | 768×1024 | 1440×900 |
| --- | ---: | ---: | ---: |
| Home | 28 passes, 0 violations | 28 / 0 | 28 / 0 |
| Theory Part 1 | 43 / 0 | 43 / 0 | 42 / 0 |
| Physics of Golf ch03 | 30 / 0 | 30 / 0 | 30 / 0 |
| About | 28 / 0 | 28 / 0 | 28 / 0 |

## Screenshots

Full-page JPEGs, downscaled to at most 720 px wide to keep the record small.

| Page | 375×812 | 768×1024 | 1440×900 |
| --- | --- | --- | --- |
| Home | [375](home-375x812.jpg) | [768](home-768x1024.jpg) | [1440](home-1440x900.jpg) |
| Theory Part 1 | [375](theory-375x812.jpg) | [768](theory-768x1024.jpg) | [1440](theory-1440x900.jpg) |
| Physics of Golf ch03 | [375](ch03-375x812.jpg) | [768](ch03-768x1024.jpg) | [1440](ch03-1440x900.jpg) |

## Slice Targets

Payload figures come from `curl` of the live pages on the same date.

| Slice | Target | Final | Status |
| --- | --- | --- | --- |
| #5164 | Article column ≥ 327 px at 375 | 322 px on both articles (baseline 254) | Not met: 5 px short; the 68 px recovery landed |
| #5164 | Prose 60–75ch at 1440 | ch03 61ch; Theory Part 1 55ch | Partly met: #5166 deliberately set a 55ch measure |
| #5164 | Mobile CLS ≤ 0.05 | 0.020 / 0.075 / 0.003 / 0.000 | Not met on Theory Part 1 (0.075) |
| #5165 | Theory Part 1 HTML ≤ 150 KB raw | 288 KiB | Not met |
| #5165 | Citation tags only for the page's own references | 10 on Theory Part 1, 5 on ch03 (baseline 1,013) | Met |
| #5165 | One render-blocking Bootstrap theme | Two `bootstrap-*.min.css` links, the second is Quarto's `quarto-color-scheme-extra` light/dark swap | Met in intent; the extra link is Quarto's scheme toggle |
| #5165 | Mobile Perf ≥ 80 home, ≥ 70 articles | 95; 57 and 56 | Home met; articles not met (TBT; see method note and #5253) |
| #5165 | Mobile LCP ≤ 3.5 s home, ≤ 4.0 s articles | 2.3 s; 3.4 s and 3.8 s | Met |
| #5165 | TBT ≤ 300 ms | Home 145 ms; articles 2.3–2.5 s | Home met; articles not met (host noise, re-measure) |
| #5166 | Body ≥ 16 px at 375 | 17–18.7 px | Met |
| #5166 | Axe 0 contrast violations | 0 on all pages | Met |
| #5167 | Phone header ≤ 64 px home, ≤ 112 px with article bar | 63 px; 105 px on Theory Part 1 | Met |
| #5168 | Title block ≤ ~40% of first screen | ch03 58% at 375, 44% at 1440; Theory Part 1 above 75% | Not met. The measure uses `#title-block-header`, which on Theory Part 1 includes the long description block |
| #5169 | Hub paragraphs ≤ ~75ch at 1440 | Home first paragraph 79ch | Not met by 4ch |
| #5169 / #5192 | Home mobile CLS ≤ 0.05 / < 0.1 | 0.020 | Met |
| #5170 | `search.json` ≤ ~1 MB gzipped | 924 KiB (baseline 2.41 MB) | Met |
| #5170 | First results ≤ ~1 s on cold desktop load | Not measured here | Not measured |

Theory Part 1 mobile performance points to `docs/MATH-RENDERING-COST-5253.md` (render-blocking CSS and JS rather than math). The misses above are recorded for follow-up issues, not as reasons to reopen closed slices.
