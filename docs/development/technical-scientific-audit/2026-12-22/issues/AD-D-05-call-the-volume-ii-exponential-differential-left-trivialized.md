# AD-D-05: Call the Volume II Exponential Differential Left-Trivialized

| Field                    | Value                                                                                                                                              |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-D-05`                                                                                                                                          |
| Severity                 | Low                                                                                                                                                |
| Category                 | scientific-accuracy                                                                                                                                |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                                      |
| Domain                   | [AD-D](../domains/AD-D.md) — "The Geometry of Motion", Volumes I to V                                                                              |
| Suggested Issue Template | correction                                                                                                                                         |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                         |
| Size                     | S                                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                                    |
| Wave                     | 3                                                                                                                                                  |
| Depends On               | None                                                                                                                                               |
| Related                  | `AD-H-07`                                                                                                                                          |
| Shares Files With        | `AD-D-04`, `AD-H-07`                                                                                                                               |
| Owner Decision Needed    | No                                                                                                                                                 |
| Prior Coverage           | AD-H-07 reports the same wording in the motion-control paper and lists these two files as mirrors. The edit for these files belongs to this slice. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                     |

## Locations

- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch01_foundations.tex` (lines 881)
- `articles/The_Geometry_of_Motion/Volume_II/chapters/ch03_configuration_manifolds.tex` (lines 184-190)
- `articles/The_Geometry_of_Motion/quarto/ch01_foundations.qmd` (lines 1067)
- `articles/The_Geometry_of_Motion/quarto/vol0_ch07_recursive_algorithms.qmd` (lines 474)
- `articles/The_Geometry_of_Motion/quarto/volume2_content.qmd` (lines 1166-1172)

## Problem

Volume II introduces `J_r(a) = I − (1−cos α)/α² â + (α−sin α)/α³ â²` with "The right-trivialized differential is". That matrix gives the **left**-trivialized (body) angular velocity. It is commonly called the _right Jacobian_, and the two uses of "right" appear to have been mixed.

## Evidence

W/repro_trivialization.py differentiates `R(a(t)) = exp(â(t))` numerically and compares:

| Formula               | Error against `(RᵀṘ)^∨` (left-trivialized) | Error against `(ṘRᵀ)^∨` (right-trivialized) |
| --------------------- | ------------------------------------------ | ------------------------------------------- |
| Volume II, minus sign | 2.0e-10                                    | 0.6749                                      |
| Same with plus sign   | 0.6749                                     | 1.8e-10                                     |

The rest of the series uses the terms the standard way. `articles/The_Geometry_of_Motion/quarto/ch01_foundations.qmd:1067` and `articles/The_Geometry_of_Motion/Volume_I/chapters/ch01_foundations.tex:881` speak of the "left-trivialized algebra element", and `articles/The_Geometry_of_Motion/quarto/vol0_ch07_recursive_algorithms.qmd:474` defines both increments explicitly.

## Why It Is Wrong

Left trivialization multiplies the tangent vector by `R⁻¹` on the left, which gives `RᵀṘ`. The chapter's own kinematics use `Ṙ = R ω̂`, so its angular velocity is the left-trivialized one and `ω = J_r(a) ȧ`.

## Impact

A reader who takes the words literally uses `J_r ȧ` as the spatial angular velocity, which is rotated by `R`. The determinant, the singular set and the exercise about them do not change.

## Fix Specification

1. In both files, replace "The right-trivialized differential is" with:

   ```latex
   The left-trivialized (body-frame) differential, also called the right Jacobian, satisfies $J_r(a)\dot a=(R^T\dot R)^\vee$ for $R=\exp(\widehat a)$ and is
   ```

2. After the displayed equation, before "Its determinant is", insert:

   ```latex
   The right-trivialized differential, which gives $(\dot RR^T)^\vee$, is $J_r(-a)=J_r(a)^T$.
   ```

   In the next sentence, change "Its determinant is" to "The determinant of either matrix is".

3. Use the same wording as the AD-H-07 fix.
4. Run `python3 -m scripts.regenerate_claim_audit_evidence`, and add a change fragment.

## Tests to Add

- `tests/test_gom_exponential_trivialization.py`: a central-difference check for a fixed `a` and `ȧ` that `J_r(a)ȧ` equals `(RᵀṘ)^∨` within 1e-7 and differs from `(ṘRᵀ)^∨`. It also checks that `J_r(−a) = J_r(a)ᵀ`, and that neither twin contains "The right-trivialized differential is".

## Acceptance Criteria

- [ ] Both twins call the minus-sign formula left-trivialized and state the relation to the other form.
- [ ] The numeric test passes.

## Size and Dependencies

S. Coordinate the wording with AD-H-07.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
