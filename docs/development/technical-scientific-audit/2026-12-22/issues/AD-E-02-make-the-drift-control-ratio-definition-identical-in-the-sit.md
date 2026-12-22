# AD-E-02: Make the Drift-Control Ratio Definition Identical in the Site and PDF Twins

| Field                    | Value                                                             |
| ------------------------ | ----------------------------------------------------------------- |
| Audit ID                 | `AD-E-02`                                                         |
| Severity                 | Medium                                                            |
| Category                 | scientific-accuracy                                               |
| Auditor Confidence       | Confirmed-By-Reading                                              |
| Independent Verification | Not independently re-verified                                     |
| Domain                   | [AD-E](../domains/AD-E.md) — "The Physics of Golf", Chapters 1–18 |
| Suggested Issue Template | correction                                                        |
| Suggested Labels         | `content-correction`, `needs-verification`                        |
| Size                     | S                                                                 |
| Suggested Assignee       | Low-level agent                                                   |
| Wave                     | 2                                                                 |
| Depends On               | None                                                              |
| Related                  | `AD-E-01`, `AD-E-03`                                              |
| Shares Files With        | `AD-E-03`                                                         |
| Owner Decision Needed    | No                                                                |
| Prior Coverage           | none                                                              |
| Baseline Commit          | `d3e1c0dd8822`                                                    |

## Locations

- `articles/The_Physics_of_Golf/chapters/ch05_affine_structure.tex` (lines 183-196, 184-193, 187-188)
- `articles/The_Physics_of_Golf/chapters/ch06_zero_torque_counterfactual.tex` (lines 219-224)
- `articles/The_Physics_of_Golf/chapters/ch14_complete_swing.tex` (lines 64-65)
- `articles/The_Physics_of_Golf/quarto/ch05_affine_structure.qmd` (lines 287-310, 290)
- `articles/The_Physics_of_Golf/quarto/ch06_zero_torque_counterfactual.qmd` (lines 288-293)
- `articles/The_Physics_of_Golf/quarto/ch14_complete_swing.qmd` (lines 87-88)
- `scripts/check_tree_parity.py` (lines 17-25)

## Problem

The book's central diagnostic is defined four different ways inside this slice. The site Chapter 5 uses the site-wide `NOTATION.md` definition. The PDF Chapter 5 defines a differently named object on the full state-space vector fields and explicitly allows the weighting to cover all derivative components. Chapter 6 writes a third form, and Chapter 14 a fourth with a different norm convention under the same symbol `W`. The site Chapter 5 also uses a symbol `c_W` that it never defines.

## Evidence

- Site, `quarto/ch05_affine_structure.qmd:290`: `\mathrm{DCR}_{W,\mathcal U}(x)=\frac{\|W a_d(x)\|_2}{\sup_{u\in\mathcal U(x)}\|W B_a(x)u\|_2+\varepsilon}` with, at line 294, "A ratio using the realized input is a **realized drift-to-input ratio (DIR)**, not DCR."
- PDF twin, `chapters/ch05_affine_structure.tex:187–188,190`: `C_W(x)=\max_{u\in\mathcal U}\|WG(x)u\|_2,\qquad D_W(x)=\frac{\|Wf(x)\|_2}{C_W(x)},\quad C_W>0.` followed by "Here $W$ may select the acceleration block or normalize all derivative components using declared reference scales." No `ε`, no `DCR_{W,U}` symbol, no DIR name.
- Site, `ch05…qmd:300`: "For a centered Euclidean torque ball … and acceleration map $B_a$, $c_W=u_{\max}\sigma_{\max}(W B_a)$." `c_W` appears nowhere else in the file; the PDF twin (`tex:196`) writes `C_W=u_{\max}\sigma_{\max}(WG)`, which it did define.
- Both twins, "Reading the DCR" box (`qmd:310`): the example is written with `f=(1,0)^T`, `G=\mathrm{diag}(100,0.01)` and `\max_{u\in\mathcal U} d^TWGu`, i.e. in the PDF twin's symbols.
- Chapter 6: site `qmd:288–293` uses `‖W a_d‖₂ / (sup‖W B_a u‖₂+ε)`; PDF `tex:221` uses `\frac{\|Wa_0(x)\|}{\sup_{u\in\mathcal U(x)}\|WH(x)u\|+\varepsilon}` (unsubscripted norm, `H` as the input map — see AD-E-03).
- Chapter 14, both twins (`qmd:87–88`, `tex:64–65`): `c(x)=\sup_{\tau\in\mathcal U(x)}\|B_c(x)\tau\|_W,\qquad D_{\rm avail}(x)=\frac{\|a_0(x)\|_W}{c(x)}` with "a positive-definite weighting $W$".
- `../evidence/AD-E/mathdiff.py.txt`: across all 19 chapter pairs these Chapter 5 and Chapter 6 definitions are the only display equations that differ in substance.
- `scripts/check_tree_parity.py:17–25` states that the parity gate checks only chapter coverage and "a curated set of physical values", so a definition-level divergence cannot fail it.

## Why It Is Wrong

`NOTATION.md:141–160` fixes the definition: drift and control "in one acceleration or task-projected space", weighting applied on the left as `‖W z‖₂`, a reported `ε`, and "A full-state norm that mixes position and velocity units is not a DCR." With `f=(v, a_d)` and `G=(0, B_a)`, the PDF's `D_W` equals the site DCR only when `W` selects the acceleration block; the PDF text expressly permits the other choice, in which the numerator contains the velocity components of `f` and the result is a quantity the notation standard says is not a DCR. In Chapter 14 the symbol `W` is the metric of the norm (`‖z‖_W=\sqrt{z^TWz}`), whereas site-wide `W` is a left multiplier (`‖Wz‖₂=\sqrt{z^TW^TWz}`); for a diagonal, non-scalar `W` the two give different ratios, and `NOTATION.md:153–156` requires a page using the metric form to declare the equivalence, which Chapter 14 does not. The worked numbers in Chapter 5 (0, 0.04158, 0.02723, 0.07705) are the same in both twins and correspond to the acceleration-block definition, so no published number is wrong; the defect is that the PDF's definition does not pin down the quantity those numbers illustrate.

## Impact

A PDF reader can compute a "drift-control ratio" that mixes velocity and acceleration components and believe it is the book's DCR. A reader moving from Chapter 5 to Chapter 14 applies the same `W` under two norm conventions. The site reader meets an undefined symbol in the sentence that gives the closed form for the capacity.

## Fix Specification

1. `chapters/ch05_affine_structure.tex:184–193` — replace the definition body with the site text (mirror of `qmd:287–296`):

```latex
In the acceleration block, write $a_d$ for drift acceleration and $B_a$ for the input map in the
same space (for example $B_a=M^{-1}B$ when $u$ are generalized torques). With admissible set
$\mathcal U$, scaling $W$ on accelerations, and reported regularizer $\varepsilon$, the site-wide
definition is
\begin{equation}
\mathrm{DCR}_{W,\mathcal U}(x)=\frac{\|W a_d(x)\|_2}{c_W(x)+\varepsilon},\qquad
c_W(x)=\sup_{u\in\mathcal U(x)}\|W B_a(x)u\|_2 .
\label{eq:ch05_dcr_def}
\end{equation}
Canonical examples below take $W$ on the acceleration components only, with $\varepsilon=0$ when
capacity is strictly positive. A ratio using the realized input is a \textbf{realized
drift-to-input ratio (DIR)}, not DCR. Position rates and angular accelerations are not combined:
a full-state norm that mixes position-rate and acceleration components is not a DCR.
```

Keep the existing second paragraph ("not a work fraction…", zero-capacity cases). 2. `quarto/ch05_affine_structure.qmd:290` — write the same equation with the explicit capacity `c_W(x)=\sup_{u\in\mathcal U(x)}\|W B_a(x)u\|_2`, so the symbol used at line 300 is defined. `tex:196` becomes `$c_W=u_{\max}\sigma_{\max}(W B_a)$`. 3. "Reading the DCR" box, both twins (`qmd:310` and the tex box): replace `f=(1,0)^T`, `G=\mathrm{diag}(100,0.01)` by `a_d=(1,0)^T`, `B_a=\mathrm{diag}(100,0.01)`, and `\max_{u\in\mathcal U} d^TWGu` by `\max_{u\in\mathcal U} d^TWB_au`. The numbers (0.01) are unchanged. 4. `chapters/ch06_zero_torque_counterfactual.tex:219–224` — use `\frac{\|Wa_d(x)\|_2}{\sup_{u\in\mathcal U(x)}\|WB_a(x)u\|_2+\varepsilon}` and add the site sentence identifying `a_d=a_0` and `B_a` (wording per AD-E-03). 5. Chapter 14, both twins: either write `c(x)=\sup_{\tau\in\mathcal U(x)}\|W B_c(x)\tau\|_2`, `\mathrm{DCR}_{W,\mathcal U}(x)=\|W a_0(x)\|_2/c(x)` and say "weighting $W$ applied on the left", or keep `\|\cdot\|_Q` with a different letter and add "equivalently $\|Wz\|_2$ with $Q=W^TW$". Replace `D_{\rm avail}` by `\mathrm{DCR}_{W,\mathcal U}`. 6. `nomenclature.tex:55` — write `\bm a_d` instead of `\bm a_{\mathrm{drift}}` and add the subscript 2 on both norms so the entry matches the chapters.

## Tests to Add

- `tests/test_pog_definition_parity.py::test_dcr_definition_identical_in_ch05_twins` — extract the display equation labelled `eq-ch05_dcr_def` / `eq:ch05_dcr_def` from both files, normalize whitespace and label syntax, assert equality.
- `tests/test_pog_definition_parity.py::test_dcr_definition_identical_in_ch06_twins` — same for `eq:dcr_definition`.
- `tests/test_pog_definition_parity.py::test_no_statespace_dcr_in_pog` — assert that no file under `articles/The_Physics_of_Golf/{quarto,chapters}` contains `\|Wf(x)\|` or the phrase "normalize all derivative components".
- `tests/test_pog_definition_parity.py::test_ch05_capacity_symbol_defined` — every `c_W` in `ch05_affine_structure.qmd` is preceded by its definition.

## Acceptance Criteria

- [ ] The DCR display equation is character-identical (after normalization) in the Chapter 5 and Chapter 6 twins and matches `NOTATION.md:144–148`.
- [ ] No Physics of Golf source permits a DCR weighting over position-rate components.
- [ ] `c_W` is defined before use in the site Chapter 5.
- [ ] Chapter 14 states its norm convention in the site-wide form or declares the equivalence.
- [ ] The worked values 0, 0.04158, 0.02723, 0.07705 and capacity 651.113 rad/s² are unchanged and `tests/test_affine_structure_rigor.py` still passes.

## Size and Dependencies

S (text edits in six files plus one small test module). Do together with AD-E-03 (same passages in Chapter 6). Must precede the PDF rebuild in AD-E-01.

## Reproduction Scripts

- [`mathdiff.py.txt`](../evidence/AD-E/mathdiff.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
