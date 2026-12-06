# Math rendering cost on Theory Part 1 (#5253, idea 6 of #5248)

Status: **local measurement recorded.** Production math stays client MathJax.
The branch-local prototype is Pandoc MathML. See "Local Lighthouse and MathML Prototype".

## Baseline (client MathJax, current build)

Source: nightly `cross-browser-nightly` run 41985000660 (2026-11-05, `main`),
artifact `lighthouse-mobile`, report for `/articles/theory-part1.html`
(Lighthouse 12.6.1, mobile emulation, simulated throttling, **1 run**).
Reproduce the attribution from any Lighthouse JSON:

```bash
python3 scripts/lighthouse_math_cost.py REPORT.json
```

| Metric | Whole page | Math-related scripts |
| --- | --- | --- |
| Performance score | 0.37 | n/a |
| LCP | 9754 ms | LCP element is the intro `div.description`, not math |
| Total blocking time | 759 ms | n/a |
| Transfer size | 1,994,233 B | 207,575 B (10.4 %) |
| Script boot-up (total) | n/a | 1262 ms (`tex-chtml.js` 912 + `ui/lazy.js` 350) |
| Script boot-up (scripting only) | n/a | 875 ms |
| Render-blocking | 12 resources | 152 ms (the local `equation-runtime-gate.js`; MathJax itself is not render-blocking) |

## Reading

- MathJax is already lazy (`ui/lazy`) and loaded off the critical path. It is
  not the LCP element and not render-blocking.
- Its measurable cost is about 1.26 s of simulated boot-up, of which about
  0.88 s is scripting, plus about 0.2 MB (10 %) of transfer. That is the upper
  bound any build-time (SSR) math could recover from boot-up and blocking time;
  it does not address the 9.8 s LCP, which is dominated by render-blocking
  Bootstrap CSS/JS (largest wasted: `bootstrap.min.css` 6.6 s, `bootstrap.min.js`
  2.1 s, `bootstrap-icons.css` 2.9 s in the same report).
- Conclusion for #5248 idea 6: build-time math SSR would remove at most about
  1.3 s of boot-up on this page. Fixing the render-blocking assets first buys far
  more LCP. SSR is not justified on this evidence alone.

## Branch-local KaTeX profile (build-time delta, not production)

The compare script passes `-M html-math-method:katex` for a branch-local Pandoc
override (not production). Reproduce wall-clock build delta:

```bash
python3 scripts/theory_part1_math_build_compare.py
```

Dry-run schema (no Quarto required):

```bash
python3 scripts/theory_part1_math_build_compare.py --dry-run
```

This does **not** switch production math, add dependencies, or claim server-side
math SSR. Nightly `config/lighthouserc.json` still uses `numberOfRuns: 1` for the
full URL matrix; three-run Theory Part 1 mobile evidence lives under
`docs/development/math-rendering-cost-5253/`.

## Local Lighthouse and MathML Prototype

Measured on 2026-12-06 from a worktree of `origin/main` at `c25fce1a8`.
Quarto 1.8.26. Lighthouse 13.7.0, mobile, simulated throttling, 390 by 844,
device scale factor 3, performance category only, full-page screenshot disabled.
Three runs each against `http://127.0.0.1:8765/articles/theory-part1.html`.
Production `html-math-method` stays `mathjax`. The prototype passes
`-M html-math-method:mathml` and then removes the client MathJax loader from
that rendered HTML file only.

| Metric (median) | Current MathJax | MathML SSR |
| --- | ---: | ---: |
| Performance score | 0.50 | 0.57 |
| LCP (ms) | 8259 | 8408 |
| Total blocking time (ms) | 328 | 100 |
| Math transfer (bytes) | 207582 | 0 |
| Math script boot-up (ms) | 448 | 0 |
| Math render-blocking (ms) | 154 | 0 |

Current-run spread: performance 0.33 to 0.52, math boot-up 425 to 1720 ms.
SSR runs sit in a tight band (performance 0.56 to 0.57, math cost 0). LCP does
not improve. The client math cost that SSR removes is transfer, boot-up, the
equation-gate render block, and most of the blocking time above about 100 ms.

### Build-Time Delta

Wall clock for `quarto render articles/theory-part1.qmd --no-cache`, in order:

| Order | Variant | Seconds | Role |
| --- | --- | ---: | --- |
| 1 | Client MathJax | 91.025 | warmup |
| 2 | MathML SSR | 59.835 | Lighthouse page |
| 3 | Client MathJax | 57.704 | warm pair |
| 4 | MathML SSR | 57.448 | warm pair |

Warm-pair delta (run 4 minus run 3): **-0.255 seconds**. The first render is
warmup and is not the delta.

```bash
python scripts/theory_part1_ssr_prototype.py --variant current
python scripts/theory_part1_ssr_prototype.py --variant ssr
python scripts/lighthouse_math_cost.py current-1.json current-2.json current-3.json
```

JSON evidence lives in `docs/development/math-rendering-cost-5253/`.

## Result

The prototype is branch-local. `_quarto.yml` still selects client MathJax. SSR
removes the measured client math cost and does not move LCP. The warm build-time
delta is a fraction of a second on a one-minute render.
