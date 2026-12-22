# AD-C-04: Shared Nomenclature Still Defines ZVCF With the Legacy Zero-Velocity Signature

| Field                    | Value                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-C-04`                                                                                              |
| Severity                 | Low                                                                                                    |
| Category                 | docs-vs-code                                                                                           |
| Auditor Confidence       | Confirmed-By-Reading                                                                                   |
| Independent Verification | Not independently re-verified                                                                          |
| Domain                   | [AD-C](../domains/AD-C.md) — The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations |
| Suggested Issue Template | Bug report                                                                                             |
| Suggested Labels         | `bug`                                                                                                  |
| Size                     | S                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                        |
| Wave                     | 3                                                                                                      |
| Depends On               | None                                                                                                   |
| Related                  | `AD-C-03`                                                                                              |
| Shares Files With        | `AD-C-03`, `AD-D-03`, `AD-D-06`                                                                        |
| Owner Decision Needed    | No                                                                                                     |
| Prior Coverage           | Related to GOM-02 (extends: a location GOM-02 did not list)                                            |
| Baseline Commit          | `d3e1c0dd8822`                                                                                         |

## Locations

- `NOTATION.md` (lines 106, 134-135, 136-137)
- `articles/The_Geometry_of_Motion/nomenclature.tex` (lines 83)

## Problem

GOM-02 was fixed in the Volume 0 glossary, which now defines canonical ZVCF as `zvcf/2`. The nomenclature printed
in the same book still gives the older form: evaluated at zero velocity, with no input map and no constraint
operator. Two smaller inconsistencies remain inside the corrected glossary.

## Evidence

`nomenclature.tex:83`:

```latex
    \item[$\mathbf{a}_{\mathrm{ZVCF}}(\mathbf{q}, \mathbf{z}; \boldsymbol{\tau})$] Pointwise ZVCF control acceleration $M(\mathbf{q})^{-1}\boldsymbol{\tau}$ at $\dot{\mathbf{q}}=\mathbf{0}$ (see \texttt{NOTATION.md}).
```

`NOTATION.md:106` and `:111`:

> | `zvcf/2` | $a(q,v,\tau) - a(q,v,0)$ (canonical control) | $H B \tau = M^{-1} P_c B \tau$ |
>
> **Canonical ZVCF is `zvcf/2`.** At a fixed achieved state, the exact pointwise affine identity holds

`NOTATION.md:136-137`: "do not abbreviate that diagnostic (or legacy `zvcf/1`) as canonical ZVCF."

`glossary.tex:98` writes `a_{\mathrm{ZVCF}}(q,z,u)`; `glossary.tex:105` writes `a_{\mathrm{ZVCF}}(q,v,u)`.
`glossary.tex:91` gives `a(q,0,0)=-M(q)^{-1}h(q,0,z_0;p)` and then asks the reader to specify the contact mode,
although that closed form is the unconstrained one (`NOTATION.md:134-135`: "formerly … in unconstrained
notation").

## Why It Is Wrong

Canonical ZVCF is evaluated at the achieved state `(q, v)` and equals `H B τ`. The nomenclature form is equal to
it only when there are no constraints and `B = I`. Tying the definition to `q̇ = 0` is the legacy reading the
notation file retires.

## Impact

The same PDF gives two definitions of one named quantity, eight pages of front matter apart from the back-matter
glossary. The effect is confined to constrained or non-identity-input models.

## Fix Specification

1. Replace `nomenclature.tex:83` with:

   ```latex
       \item[$\mathbf{a}_{\mathrm{ZVCF}}(\mathbf{q},\mathbf{v},\boldsymbol{\tau})$] Canonical pointwise control acceleration (\texttt{zvcf/2}): $\mathbf{a}(\mathbf{q},\mathbf{v},\boldsymbol{\tau})-\mathbf{a}(\mathbf{q},\mathbf{v},\mathbf{0})=HB\boldsymbol{\tau}$, reducing to $M(\mathbf{q})^{-1}B\boldsymbol{\tau}$ without constraints (see \texttt{NOTATION.md}).
   ```

2. `glossary.tex:98`: change `a_{\mathrm{ZVCF}}(q,z,u)` to `a_{\mathrm{ZVCF}}(q,0,u)` so the argument list matches
   line 105 with `v = 0`.
3. `glossary.tex:91`: change `=-M(q)^{-1}h(q,0,z_0;p)` to
   `=-M(q)^{-1}h(q,0,z_0;p)\ \text{(unconstrained)}`.
4. The Volume I and II glossaries were fixed with the same text (GOM-02); apply steps 2–3 there if they carry the
   same lines. They are outside this slice and I did not open them.
5. Add a change fragment.

## Tests to Add

- Extend the test file from AD-C-03: assert `nomenclature.tex` contains `zvcf/2` and does not contain
  `at $\dot{\mathbf{q}}=\mathbf{0}$` in the ZVCF item.

## Acceptance Criteria

- [ ] `nomenclature.tex` and `Volume_0/chapters/glossary.tex` give the same ZVCF definition and argument list.
- [ ] The ZVBL closed form is marked unconstrained.

## Size and Dependencies

S. Same file as AD-C-03.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
