# AD-C-03: Shared Nomenclature Labels the Inverse Operational-Space Inertia as the Inertia

| Field                    | Value                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-C-03`                                                                                              |
| Severity                 | Medium                                                                                                 |
| Category                 | scientific-accuracy                                                                                    |
| Auditor Confidence       | Confirmed-By-Reading                                                                                   |
| Independent Verification | Not independently re-verified                                                                          |
| Domain                   | [AD-C](../domains/AD-C.md) — The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations |
| Suggested Issue Template | correction                                                                                             |
| Suggested Labels         | `content-correction`, `needs-verification`                                                             |
| Size                     | S                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                        |
| Wave                     | 2                                                                                                      |
| Depends On               | None                                                                                                   |
| Related                  | `AD-C-04`                                                                                              |
| Shares Files With        | `AD-C-04`, `AD-D-03`, `AD-D-06`                                                                        |
| Owner Decision Needed    | No                                                                                                     |
| Prior Coverage           | New                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                         |

## Locations

- `NOTATION.md` (lines 746-747, 754-756)
- `articles/The_Geometry_of_Motion/Volume_0/main.tex` (lines 281)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch03_superposition.tex` (lines 226)
- `articles/The_Geometry_of_Motion/Volume_I/main.tex` (lines 272)
- `articles/The_Geometry_of_Motion/Volume_II/main.tex` (lines 250)
- `articles/The_Geometry_of_Motion/Volume_III/main.tex` (lines 242)
- `articles/The_Geometry_of_Motion/Volume_IV/main.tex` (lines 228)
- `articles/The_Geometry_of_Motion/Volume_V/main.tex` (lines 192)
- `articles/The_Geometry_of_Motion/nomenclature.tex` (lines 111-117)

## Problem

The front-matter nomenclature defines `K_c = J_c M⁻¹ J_cᵀ` as the "Operational-space inertia". That matrix is the
reciprocal object. The file is `\input` by all six volumes, so the error is in every volume's PDF. The section
header also cites chapter numbers without saying which volume they belong to.

## Evidence

`nomenclature.tex:111-116`:

```latex
\section*{Constrained Dynamics (Chapters 3, 7, 9)}
\begin{description}
    \item[$J_c$] Constraint Jacobian; independent rows impose $J_c\dot{\mathbf{v}}=-\boldsymbol{\gamma}$.
    \item[$\boldsymbol{\gamma}$] Constraint curvature term $\dot{J}_c\mathbf{v}$ in a fixed regular mode.
    \item[$K_c$] Operational-space inertia $J_c\mathbf{M}^{-1}J_c^{\mathsf T}$.
    \item[$\Pi_M$ or $P_v$] Mass-orthogonal velocity projector $I-\mathbf{M}^{-1}J_c^{\mathsf T}K_c^{-1}J_c$.
```

`NOTATION.md:746-747`:

> | $K_c$ | $J_c M^{-1} J_c^\top$ | Constraint inverse inertia |
> | $\Lambda_c$ | $K_c^{-1}$ | Operational-space inertia for independent constraint rows |

`NOTATION.md:754-756`:

> the constraint matrix is $K_c=0.75$ kg$^{-1}$ and $\Lambda_c=4/3$ kg. The reciprocal units distinguish the two
> operators.

`Volume_I/chapters/ch03_superposition.tex:226`: "Let $K_c=J_cM^{-1}J_c^T$ be the constraint inverse inertia".

Included by `Volume_0/main.tex:281`, `Volume_I/main.tex:272`, `Volume_II/main.tex:250`, `Volume_III/main.tex:242`,
`Volume_IV/main.tex:228`, `Volume_V/main.tex:192`.

## Why It Is Wrong

Operational-space inertia is `Λ = (J M⁻¹ Jᵀ)⁻¹` (Khatib 1987, cited in `Volume_0/chapters/further_reading.tex`).
`J M⁻¹ Jᵀ` has units of inverse mass. The repository's normative notation file and the Volume I chapter both say
so.

The header "Chapters 3, 7, 9" refers to Volume I (`NOTATION.md:760`: "Volume I Chapters 3, 3b, 7 and 9 all use the
symbols in this table"). In Volume 0 those numbers are configuration space, recursive algorithms and product of
exponentials. Volume 0 itself writes the same matrix as `W` (`vol0_ch07_recursive_algorithms.qmd:304`) and the
projector as `P_M` (`vol0_ch10_articulated_body_algorithm.qmd:804`), neither of which the nomenclature lists.

## Impact

A reader who takes `K_c` as an inertia inverts the relation between constraint force and acceleration. The
mislabel appears before Chapter 1 in six books. The header sends Volume 0, II, III, IV and V readers to unrelated
chapters.

## Fix Specification

1. `nomenclature.tex:111`: change the header to
   `\section*{Constrained Dynamics (Volume I, Chapters 3, 3b, 7, 9)}`.
2. `nomenclature.tex:115`: replace with two items:

   ```latex
       \item[$K_c$] Constraint inverse inertia $J_c\mathbf{M}^{-1}J_c^{\mathsf T}$ (units of inverse inertia);
           written $W$ in Volume 0.
       \item[$\Lambda_c$] Operational-space inertia $K_c^{-1}$ for independent constraint rows.
   ```

3. `nomenclature.tex:116`: change the label to `[$\Pi_M$, $P_v$ or $P_M$]` so the Volume 0 name is listed.
4. Rebuild one volume PDF to confirm the description list still typesets; do not edit any generated PDF by hand.
5. Add a change fragment.

## Tests to Add

- `tests/test_gom_nomenclature_constraint_symbols.py`: read `nomenclature.tex`; assert it contains
  "Constraint inverse inertia" and `\Lambda_c`, and does not contain
  `Operational-space inertia $J_c\mathbf{M}^{-1}J_c^{\mathsf T}$`. Also assert the header names a volume.
- A numeric guard in the same file: for `M = diag(2, 4)` and `J_c = [1, 1]`, `K_c == 0.75` and `1 / K_c == 4/3`,
  matching the `NOTATION.md` example.

## Acceptance Criteria

- [ ] `K_c` is described as an inverse inertia and `Λ_c` as the operational-space inertia.
- [ ] The section header names Volume I.
- [ ] The new test passes; `python3 scripts/check_latex_structure.py` (or the repository's LaTeX gate) passes.

## Size and Dependencies

S. Touches the same file as AD-C-04; do both in one pull request.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
