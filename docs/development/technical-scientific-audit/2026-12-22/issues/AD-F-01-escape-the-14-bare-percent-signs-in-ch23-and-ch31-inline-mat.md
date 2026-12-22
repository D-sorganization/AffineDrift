# AD-F-01: Escape the 14 Bare Percent Signs in Ch23 and Ch31 Inline Math

| Field                    | Value                                                                                                                                                                            |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-F-01`                                                                                                                                                                        |
| Severity                 | Medium                                                                                                                                                                           |
| Category                 | docs-vs-code                                                                                                                                                                     |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                                             |
| Independent Verification | Not independently re-verified                                                                                                                                                    |
| Domain                   | [AD-F](../domains/AD-F.md) — "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles                                                                |
| Suggested Issue Template | Bug report                                                                                                                                                                       |
| Suggested Labels         | `bug`                                                                                                                                                                            |
| Size                     | S                                                                                                                                                                                |
| Suggested Assignee       | Low-level agent                                                                                                                                                                  |
| Wave                     | 2                                                                                                                                                                                |
| Depends On               | None                                                                                                                                                                             |
| Related                  | None                                                                                                                                                                             |
| Shares Files With        | `AD-B-03`, `AD-F-05`, `AD-J-10`                                                                                                                                                  |
| Owner Decision Needed    | No                                                                                                                                                                               |
| Prior Coverage           | None for these lines. The same defect class was fixed once for ch13 (`tests/test_pog_content_corrections_5598.py:29–41`, pattern `\$43\.33%`), but only as a single-string test. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                                   |

## Locations

- `_quarto.yml` (lines 426-427)
- `articles/The_Physics_of_Golf/chapters/ch23_dof_urdf_models.tex` (lines 439)
- `articles/The_Physics_of_Golf/chapters/ch31_swing_plane_launch.tex` (lines 365)
- `articles/The_Physics_of_Golf/quarto/ch23_dof_urdf_models.qmd` (lines 592)
- `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd` (lines 380, 380-385)
- `scripts/check_latex_structure.py` (lines 451, 97)
- `scripts/filters/symbol-hover.lua`

## Problem

Fourteen inline-math spans in the `.qmd` sources contain an unescaped `%`. MathJax (the configured HTML math method) treats `%` as a TeX comment and discards it and everything after it in the span. The website therefore prints different content from the source and from the PDF.

## Evidence

`ch31_swing_plane_launch.qmd:380–385`:

```
Wood and colleagues reported horizontal face weights of $76%\pm8%$ for
drivers, $69%\pm3%$ for 7-irons and $61%\pm7%$ for wedges, with the
table identifying these intervals as 95% confidence intervals. …
filters; a separate 15-shot robot test gave $63%\pm4%$. …
```

`ch23_dof_urdf_models.qmd:592`, `:594`, `:720`, `:737` (excerpts):

```
upper arm $2.71%$, forearm $1.62%$, hand $0.61%$, thigh $14.16%$, shank $4.33%$ and foot $1.37%$ of body mass … The whole-trunk value is $43.46%$.
… radius of gyration as $12.1%$ of the specified segment length.
… At 45 m/s this is about $0.0222%$ of the nominal speed.
… A successful arbitrary $\pm20%$ sweep …
```

The `.tex` twins are correct (`chapters/ch31_swing_plane_launch.tex:365` `$76\%\pm8\%$`; `chapters/ch23_dof_urdf_models.tex:439`, `:441`, `:541`).

Reproduction. Pandoc passes the span through unchanged, and MathJax drops the tail:

```
$ pandoc -f markdown -t html --mathjax pct_in.md
<span class="math inline">\(76%\pm8%\)</span> …

$ node mj/render.js          # mathjax@3.2.2, MathJax.tex2mml
"76%\\pm8%"       => <mn>76</mn>
"76\\%\\pm8\\%"   => <mn>76</mn> <mi mathvariant="normal">%</mi> <mo>±</mo> <mn>8</mn> <mi mathvariant="normal">%</mi>
"1.62%"           => <mn>1.62</mn>
"0.0222%"         => <mn>0.0222</mn>
"\\pm20%"         => <mo>±</mo> <mn>20</mn>
"12.1%"           => <mn>12.1</mn>
```

`../evidence/AD-F/pctmath.py.txt` finds exactly these 14 spans; a repo-wide scan of 445 `.qmd` files under `articles/`, `pages/`, `books/`, `models/`, `resources/` finds no others (inline or display).

Attempt to refute: no Lua filter rewrites math text for `%` (`scripts/filters/*.lua`; only `symbol-hover.lua` touches `Math`, for a marker). `_quarto.yml:426–427` sets `html-math-method: mathjax`. The repo's `unescaped-percent` rule (`scripts/check_latex_structure.py:97, 332–348`) iterates `root.rglob("*.tex")` only (line 451).

## Why It Is Wrong

In TeX, and in MathJax's TeX input (`'%': 'Comment'` in its special-character map), `%` starts a comment to end of line. Inside `$…$` the whole remainder of the span is lost.

## Impact

On the site: the Wood 2018 confidence intervals vanish ("76 for drivers, 69 for 7-irons and 61 for wedges … these intervals"), so the sentence refers to intervals that are not shown; the ch23 sensitivity reads "about 0.0222 of the nominal speed" (a factor of 100 larger than the stated 0.0222 %); the radius of gyration reads "12.1 of the specified segment length"; the de Leva mass fractions lose their unit. The PDF is unaffected, so the two editions publish different statements.

## Fix Specification

1. In `ch31_swing_plane_launch.qmd` replace `$76%\pm8%$` → `$76\%\pm8\%$`, `$69%\pm3%$` → `$69\%\pm3\%$`, `$61%\pm7%$` → `$61\%\pm7\%$`, `$63%\pm4%$` → `$63\%\pm4\%$`.
2. In `ch23_dof_urdf_models.qmd` replace `%$` with `\%$` in the ten spans on lines 592, 594, 720, 737 (`$2.71\%$`, `$1.62\%$`, `$0.61\%$`, `$14.16\%$`, `$4.33\%$`, `$1.37\%$`, `$43.46\%$`, `$12.1\%$`, `$0.0222\%$`, `$\pm20\%$`).
3. No `.tex` change is needed.
4. Add a general guard: a new check (for example `scripts/check_qmd_math_percent.py`, wired into the same CI lane as `check_latex_structure.py`) that, for every tracked `.qmd`, skips fenced code blocks and reports any match of `(?<=[0-9])(?<!\\)%` inside `$…$`, `$$…$$` or `\(…\)` spans.

## Tests to Add

- `tests/test_check_qmd_math_percent.py`: fixture strings `"$76%\\pm8%$"` (flagged), `"$76\\%\\pm8\\%$"` (clean), `"95% confidence"` outside math (clean), a fenced code block containing `"%d"` (clean).
- A repository-level test asserting the checker reports zero findings over `articles/`, `pages/`, `books/`, `models/`, `resources/`.

## Acceptance Criteria

- [ ] `grep -nE '\$[^$]*[0-9]%' articles/The_Physics_of_Golf/quarto/ch23_dof_urdf_models.qmd articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd` returns nothing outside code fences.
- [ ] The new checker exits non-zero on the pre-fix files and zero after the fix.
- [ ] Rendered ch31 HTML shows "76% ± 8%", "69% ± 3%", "61% ± 7%", "63% ± 4%".
- [ ] Rendered ch23 HTML shows "0.0222%" and "12.1%".

## Size and Dependencies

S. No dependencies. Touches two `.qmd` files, one new script and one new test.

---

## Reproduction Scripts

- [`pctmath.py.txt`](../evidence/AD-F/pctmath.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
