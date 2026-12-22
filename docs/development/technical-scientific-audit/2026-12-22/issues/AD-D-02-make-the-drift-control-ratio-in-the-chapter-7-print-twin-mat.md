# AD-D-02: Make the Drift-Control Ratio in the Chapter 7 Print Twin Match the Web Twin

| Field                    | Value                                                                               |
| ------------------------ | ----------------------------------------------------------------------------------- |
| Audit ID                 | `AD-D-02`                                                                           |
| Severity                 | Medium                                                                              |
| Category                 | scientific-accuracy                                                                 |
| Auditor Confidence       | Confirmed-Reproduced                                                                |
| Independent Verification | Not independently re-verified                                                       |
| Domain                   | [AD-D](../domains/AD-D.md) — "The Geometry of Motion", Volumes I to V               |
| Suggested Issue Template | correction                                                                          |
| Suggested Labels         | `content-correction`, `needs-verification`                                          |
| Size                     | S                                                                                   |
| Suggested Assignee       | Low-level agent                                                                     |
| Wave                     | 2                                                                                   |
| Depends On               | None                                                                                |
| Related                  | `AD-D-03`, `AD-E-02`                                                                |
| Shares Files With        | `AD-D-01`, `AD-D-06`                                                                |
| Owner Decision Needed    | No                                                                                  |
| Prior Coverage           | New for this book. AD-E-02 reports the same class of defect in The Physics of Golf. |
| Baseline Commit          | `d3e1c0dd8822`                                                                      |

## Locations

- `NOTATION.md` (lines 139-160)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch07_counterfactuals.tex` (lines 173-187, 175-183, 175-184, 460, 549)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch08_applications.tex` (lines 163)
- `articles/The_Geometry_of_Motion/Volume_I/main.tex` (lines 330)
- `articles/The_Geometry_of_Motion/quarto/ch07_counterfactuals.qmd` (lines 227-242, 228-237, 620, 719)

## Problem

The web and print editions of Chapter 7 define the drift-control ratio with different norms under the same symbol `W`. The same declared `W` therefore gives different numbers. The print edition also never uses the names DCR and DIR, although its next chapter sends readers there for the DCR definition.

## Evidence

Web, `ch07_counterfactuals.qmd:228-237`:

```latex
c_W(x)&=\sup_{u\in\mathcal U(x)}\|W B_a(x)u\|_2,\\
\mathrm{DCR}_{W,\mathcal U}(x)&=\frac{\|W a_0(x)\|_2}{c_W(x)+\varepsilon}.
```

Print, `ch07_counterfactuals.tex:175-183`:

```latex
c_W(x)&=\max_{u\in\mathcal U(x)}\|B_a(x)u\|_W,\\
\rho_W(x)&=\frac{\|a_0(x)\|_W}{c_W(x)},\qquad
\|z\|_W=(z^TWz)^{1/2}.
```

`NOTATION.md:139-160` sets the left weight `‖W z‖₂` as "the site-wide convention". The shared nomenclature (`nomenclature.tex:84-88`) and the Volume I glossary (`glossary.tex:23-30`) follow it. Print Chapter 8 (`ch08_applications.tex:163`) says "the site-wide **DCR**, which uses $\sup_{u\in\mathcal U}\|W_a M_r^{-1}u\|_2$ (see Chapter~7 definition …)". The print edition therefore disagrees with its own front matter, glossary and next chapter.

W/repro_dcr.py evaluates both definitions for the chapter's own double pendulum at the first table row, with `|τ₁| ≤ 5 N m`:

| Declared `W`    | Web definition | Print definition |
| --------------- | -------------- | ---------------- |
| `I`             | 1.7201         | 1.7201           |
| `diag(4, 1)`    | 2.0411         | 1.9462           |
| `diag(1, 0.25)` | 2.0411         | 1.9462           |

The two agree only when the print edition is given `WᵀW`.

The "Notation Reference" chapter of the print edition (`articles/The_Geometry_of_Motion/Volume_I/main.tex:330`) uses a third symbol, `ρ(t)`, for the "Drift--control ratio with declared partition and norm".

The web twin has a leftover from the same edit. Lines 620 and 719 still use `ρ_W`, which the web chapter no longer defines.

## Why It Is Wrong

`‖Wz‖₂ = (zᵀWᵀWz)^{1/2}`, which is not `(zᵀWz)^{1/2}` unless `WᵀW = W`. The two conventions also restrict `W` differently. The left weight may be a row selector or a task Jacobian. The print form needs a square positive-definite matrix, so it cannot express the projected ratios that Chapter 8 uses.

## Impact

DCR is the book's main diagnostic. A reader who computes it from the print edition and compares it with the site gets a different value for the same declared weights. No table in the chapter is wrong, because the tabulated `ρ₁` is a single-component ratio.

## Fix Specification

1. Replace `ch07_counterfactuals.tex:175-184` with:

   ```latex
   Choose a weight $W$ applied on the left to acceleration vectors ($\lVert W z\rVert_2$; see the Notation reference) and a compact feasible input set $\mathcal U(x)$ containing zero. Define
   \begin{equation}
   \begin{aligned}
   c_W(x)&=\sup_{u\in\mathcal U(x)}\|W B_a(x)u\|_2,\\
   \mathrm{DCR}_{W,\mathcal U}(x)&=\frac{\|W a_0(x)\|_2}{c_W(x)+\varepsilon}.
   \end{aligned}
   \label{eq:ch7:DCR}
   \end{equation}
   If some sources write $\lVert z\rVert_M=\sqrt{z^{\mathsf T}M z}$, declare $M$ and the $W$ with $\lVert W z\rVert_2=\lVert z\rVert_M$.
   ```

   This is the web text.

2. In the paragraph that follows, replace "A numerical regularizer can help plotting but changes the statistic and must carry a declared scale. Do not hide zero authority behind an arbitrary dimensionless epsilon." with the web sentence: "Report any plotting regularizer $\varepsilon$ with the denominator's units; do not hide zero authority behind an arbitrary dimensionless offset."
3. In the next paragraph, replace "A realized-input ratio uses $\|B_a u_{\mathrm{actual}}\|_W$ instead." with "A \textbf{realized drift-to-input ratio (DIR)} uses $\|W B_a u_{\mathrm{actual}}\|_2$ in the denominator instead of $c_W$."
4. In **both** twins (`.tex:460` and `.qmd:620`), replace "It is not the full-vector $\rho_W$." with "It is not the full-vector $\mathrm{DCR}_{W,\mathcal U}$."
5. In **both** twins (`.tex:549` and `.qmd:719`), replace "$\rho_W/s^2$ has a positive finite limit" with "$\mathrm{DCR}_{W,\mathcal U}/s^2$ (with $\varepsilon=0$) has a positive finite limit".
6. In `Volume_I/main.tex:330`, replace the row by `$\mathrm{DCR}_{W,\mathcal U}(\x)$ & Drift--control ratio for a declared left weight $W$ and input set $\mathcal U$ \\`.
7. Run `python3 -m scripts.regenerate_claim_audit_evidence`, because the `.qmd` and `main.tex` are bound evidence paths. Add a change fragment.

## Tests to Add

- `tests/test_gom_dcr_twin_parity.py::test_ch07_twins_use_the_left_weight`: both files contain `\|W a_0(x)\|_2`, `\|W B_a(x)u\|_2` and "drift-to-input ratio (DIR)". Neither contains `\rho_W` or `z^TWz`.
- `test_left_weight_and_quadratic_weight_differ`: for the chapter's `a_0`, `M^{-1}` and limit, `W = diag(4, 1)` gives 2.0411 with the left weight. The quadratic form gives 1.9462, and gives 2.0411 when it is passed `WᵀW`.

## Acceptance Criteria

- [ ] The DCR display is the same in both twins and matches `NOTATION.md`.
- [ ] `ρ_W` occurs in neither twin, and the print Notation Reference uses the DCR symbol.
- [ ] The print Chapter 8 reference lands on a definition that uses the name DCR.
- [ ] The new tests and the existing `tests/test_gom_notation_*` files pass.

## Size and Dependencies

S. Use the same wording as AD-E-02 so that both books agree. Land it before the PDF rebuild in AD-D-03.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
