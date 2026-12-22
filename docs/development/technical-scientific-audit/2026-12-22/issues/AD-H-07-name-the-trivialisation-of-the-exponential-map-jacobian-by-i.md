# AD-H-07: Name the Trivialisation of the Exponential-Map Jacobian by Its Multiplication Order

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-H-07`                                                                                                                |
| Severity                 | Low                                                                                                                      |
| Category                 | scientific-accuracy                                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-H](../domains/AD-H.md) — Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages |
| Suggested Issue Template | correction                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                               |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 3                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | None                                                                                                                     |
| Shares Files With        | `AD-C-07`, `AD-D-01`, `AD-D-04`, `AD-D-05`, `AD-H-01`, `AD-H-02`, `AD-J-04`, `AD-L-02`                                   |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | none                                                                                                                     |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch07_recursive_algorithms.tex` (lines 406-415)
- `articles/The_Geometry_of_Motion/Volume_II/chapters/ch03_configuration_manifolds.tex` (lines 185)
- `articles/The_Geometry_of_Motion/quarto/volume2_content.qmd` (lines 1167)
- `articles/motion-control/Control_Is_Motion_Complete.tex` (lines 1370, 1370-1375)
- `articles/motion-control/chapter3.tex` (lines 314)
- `articles/tangent-hyperplanes-series/part-1-geometry.qmd` (lines 113-123)
- `data/trust/claim_audit_inventory.json`

## Problem

The monograph calls `J_r(a) = I − (1−cos α)/α² â + (α − sin α)/α³ â²` "the right-trivialized
differential" of the exponential map. Under the repository's own definition of the two
trivialisations, the minus-sign matrix is the **left**-trivialised (body) one. Only the determinant is
used afterwards, and it is the same for both, so no result changes.

## Evidence

`articles/motion-control/Control_Is_Motion_Complete.tex:1370-1375`:

```latex
map. The right-trivialized differential is
\begin{equation}\label{eq:manifold_exp_jacobian}
 J_r(a)=I-\frac{1-\cos\alpha}{\alpha^2}\widehat a
       +\frac{\alpha-\sin\alpha}{\alpha^3}\widehat a^2,
 \qquad \det J_r=\left(\frac{2\sin(\alpha/2)}{\alpha}\right)^2.
\end{equation}
```

The repository's definition, `articles/The_Geometry_of_Motion/Volume_0/chapters/ch07_recursive_algorithms.tex:406-415`,
names `(δT T⁻¹)^∨` right-trivialised and `(T⁻¹δT)^∨` left-trivialised, and warns that "left and right
Jacobians" are named by perturbation convention. Part 1 of the series (`part-1-geometry.qmd:113-123`)
uses left = body, right = spatial.

`../evidence/AD-H/motion_control_checks.py.txt` (`a = (0.7, −1.1, 0.4)`, direction `η = (0.3, 0.2, −0.5)`, central difference
of `exp(â)`):

```text
(b) |J_minus eta - (R^-1 dR)^vee| = 1.1913379233559185e-10   |J_minus eta - (dR R^-1)^vee| = 0.6954525867158319
    |J_minus(a)^T eta - (dR R^-1)^vee| = 1.5464564265859245e-10
    det J = 0.8542973152836977  formula (2 sin(al/2)/al)^2 = 0.8542973152836976  at pi: 0.4052847345693511
```

## Why It Is Wrong

`(R⁻¹ dR)^∨ = J_r(a) da` with the minus sign; `(dR R⁻¹)^∨ = J_r(a)ᵀ da`, which has the plus sign. The
subscript `r` is the robotics "right Jacobian" (right perturbation `R exp(δ̂)`), which is the left
trivialisation. The label conflates the two naming schemes that Volume 0 explicitly separates.

## Impact

A reader who uses the formula for spatial angular velocity, as "right-trivialized" implies in this
corpus, gets the body angular velocity instead (difference `0.70` in the example above). The
monograph's own conclusions (determinant, half-turn regularity) are unaffected.

## Fix Specification

1. In `Control_Is_Motion_Complete.tex:1370` and `chapter3.tex:314`, replace
   `The right-trivialized differential is` with
   `Writing $(R^{-1}\,dR)^\vee=J_r(a)\,da$ for the body (left-trivialized) form, often called the right Jacobian,`
   and end the equation sentence as before. After the equation add:
   `The spatial form $(dR\,R^{-1})^\vee=J_r(a)^T\,da$ has the same determinant.`
2. Apply the identical edit to `Volume_II/chapters/ch03_configuration_manifolds.tex:185` and
   `quarto/volume2_content.qmd:1167`. These belong to the Geometry of Motion slice; coordinate so the
   four copies stay identical.
3. Do not rename the symbol `J_r` and do not change the formula or determinant.
4. `Control_Is_Motion_Complete.tex` and `volume2_content.qmd` are in
   `data/trust/claim_audit_inventory.json`; regenerate claim-audit evidence. The compiled PDFs under
   `articles/motion-control/` will then lag the source; rebuild them only if the LaTeX toolchain is
   available, otherwise note it in the PR handoff.

## Tests to Add

A new `tests/test_so3_exponential_jacobian_convention.py`:

- `test_minus_sign_jacobian_is_body_trivialised`: build `J(a)` from the printed formula; for three
  seeded `(a, η)` with `‖a‖ < π`, assert `J η ≈ vee(Rᵀ dR)` and `Jᵀ η ≈ vee(dR Rᵀ)` to `1e-8`, where
  `dR` is a central difference of `scipy.linalg.expm(hat(a))` with step `1e-6`; assert
  `‖J η − vee(dR Rᵀ)‖ > 1e-2` (non-vacuity).
- `test_monograph_labels_exponential_jacobian_by_multiplication_order`: assert
  `(R^{-1}\,dR)^\vee=J_r(a)\,da` appears in each of the four files and
  `The right-trivialized differential is` appears in none.

## Acceptance Criteria

- [ ] All four copies state the multiplication order and no longer call the minus-sign matrix right-trivialised.
- [ ] New tests pass.

## Size and Dependencies

S. Cross-slice: two of the four copies are owned by the Geometry of Motion volumes.

---

## Reproduction Scripts

- [`motion_control_checks.py.txt`](../evidence/AD-H/motion_control_checks.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
