# AD-E-03: Give the Constrained Inverse Inertia and the Input Map Different Symbols in Chapter 6

| Field                    | Value                                                             |
| ------------------------ | ----------------------------------------------------------------- |
| Audit ID                 | `AD-E-03`                                                         |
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
| Related                  | `AD-E-01`, `AD-E-02`                                              |
| Shares Files With        | `AD-E-02`, `AD-M-06`                                              |
| Owner Decision Needed    | No                                                                |
| Prior Coverage           | none                                                              |
| Baseline Commit          | `d3e1c0dd8822`                                                    |

## Locations

- `articles/The_Physics_of_Golf/chapters/ch06_zero_torque_counterfactual.tex` (lines 62-66)
- `articles/The_Physics_of_Golf/quarto/ch06_zero_torque_counterfactual.qmd` (lines 79-83)
- `articles/The_Physics_of_Golf/quarto/ch07_constraint_forces.qmd` (lines 193)
- `articles/The_Physics_of_Golf/quarto/ch09_parallel_mechanisms.qmd` (lines 229)
- `articles/The_Physics_of_Golf/quarto/ch14_complete_swing.qmd` (lines 51-52)
- `articles/The_Physics_of_Golf/quarto/ch15_ground_reaction_forces.qmd` (lines 372)
- `articles/The_Physics_of_Golf/quarto/glossary.qmd` (lines 939)

## Problem

Chapter 6 defines `H` twice with different meanings. In the torque-decomposition equation `H` is the map from input to acceleration (`H = M⁻¹B` unconstrained). Sixty lines later, in the canonical ZVCF equation, `H` is the constrained inverse inertia (`H = M⁻¹` unconstrained) and the input map is `H B`. The chapter's DCR paragraph then uses the first meaning again. Related entries elsewhere quote the `B = I`, unconstrained special case of ZVCF as if it were the definition, and Chapters 7 and 9 use `a_0` for an acceleration that includes the input, while Chapters 5, 6 and 14 use `a_0` for the zero-input drift.

## Evidence

- `ch06…qmd:79–83` (tex 62–66): `a(x,u,t)=a_0(x,t)+H(x,t)u, \qquad a(x,u,t)-a(x,0,t)=H(x,t)u.` and "For the unconstrained model, $a_0=-M^{-1}h$ and $H=M^{-1}B$."
- `ch06…qmd:147–150` (tex 117–120): `a_{\mathrm{ZVCF}}(q,v,\tau)=a(q,v,\tau)-a(q,v,0)=H(q)B(q)\tau=M(q)^{-1}P_c(q)B(q)\tau` and "the constrained inverse inertia is $H=M^{-1}-M^{-1}J^TW^+JM^{-1}=M^{-1}P_c$ ($H=M^{-1}$ when unconstrained)".
- `ch06…qmd:293`: "In this chapter $a_d=a_0$ is the modeled drift acceleration and $B_a=H=M^{-1}B$ for generalized torques $u$."
- `ch06…qmd:104` (tex 83): "giving $\Delta\ddot y=JHu$" (first meaning).
- `ch15…qmd:372`: "$a_{\mathrm{ZVCF}}=a(x, u)-a(x, 0)=H B \tau$ (unconstrained $M^{-1}\tau$)".
- `glossary.qmd:939` and `glossary.tex:984`: "**ZVCF**: The instantaneous pointwise control acceleration $a_{\mathrm{ZVCF}}=M(q)^{-1}\tau$ under the ZVCF protocol ($\dot q=0$, gravity excluded from the control operand)." `nomenclature.tex:54`: "Pointwise ZVCF control acceleration $M(\bm{q})^{-1}\bm{\tau}$ at $\dot{\bm{q}}=\bm{0}$".
- `ch07…qmd:193`: `\bm a_0=\bm M^{-1}\bm r` with `r` the full right-hand side including applied input; `ch09…qmd:229`: "Set $a_0=M^{-1}(Bu+p-h)$". Compare `ch05…qmd:69` (`a_0=-M^{-1}(c+g)`), `ch06…qmd:83`, `ch14_complete_swing.qmd:51–52` (`\dot v=a_0+B_c\tau`).

## Why It Is Wrong

With `m` inputs and `n` coordinates, the first `H` is `n×m` and the second is `n×n`; they coincide only when `B = I`. Under the first definition the ZVCF formula at line 147 reads `M⁻¹B·B·τ`, which is wrong for any `B ≠ I` and not even conformable when `m ≠ n`; under the second, the statements `Δa = H u` (lines 80, 87), `Δÿ = JHu` (line 104) and `B_a = H = M⁻¹B` (line 293) are wrong for the same models. `NOTATION.md:106` and `:119` are unambiguous: `zvcf/2` is `H B τ = M⁻¹P_cBτ`, and "$a_{\mathrm{ZVCF}} = M(q)^{-1} B(q)\tau$ (or $M(q)^{-1}\tau$ when $B=I$)" in the unconstrained case. The glossary and nomenclature drop both the `B` and the constraint projector and attach a `q̇ = 0` condition, although the chapter's own equation shows the control acceleration `H B τ` does not depend on velocity; that makes the entry describe a narrower quantity than the one the chapters define. The `a_0` reuse matters because the DCR numerator is `‖W a_0‖`: a reader who takes Chapter 7's or Chapter 9's `a_0` puts the input-driven acceleration into the "drift" term.

The numbers in Chapter 6 are unaffected: its worked example is fully actuated (`B = I`), where both meanings of `H` agree. The error appears as soon as the formulas are applied to the under-actuated or constrained models the following chapters introduce (Chapter 8's selectively actuated triple pendulum, Chapter 9's closed loop, Chapter 15's ground contact).

## Impact

The chapter that states the canonical ZVCF identity gives a formula that depends on which of two definitions on the same page the reader uses. An implementer following the glossary computes `M⁻¹τ` for a constrained or under-actuated model and obtains a control acceleration that violates the constraints or has the wrong dimension.

## Fix Specification

Apply in both twins.

1. `ch06` torque-decomposition equation (`qmd:79–80`, `tex:62–63`):
   `a(x,u,t)=a_0(x,t)+B_a(x,t)u,\qquad a(x,u,t)-a(x,0,t)=B_a(x,t)u.`
   Following sentence (`qmd:83`, `tex:66`): "For the unconstrained model, $a_0=-M^{-1}h$ and $B_a=M^{-1}B$; with active bilateral constraints $B_a=HB$, where $H=M^{-1}P_c$ is defined below."
2. `qmd:87` / `tex:69`: `…+B_a(x^r,t)u`. `qmd:104` / `tex:83`: `\Delta\ddot y=JB_au`.
3. `qmd:293`: "In this chapter $a_d=a_0$ is the modeled drift acceleration and $B_a=HB$ (which is $M^{-1}B$ without constraints) for generalized torques $u$." Add the same sentence after the DCR equation in `tex:221`, and change `\|WH(x)u\|` to `\|WB_a(x)u\|_2`; in the next sentence (`tex:224` and its qmd twin) change "operator $JH$" to "operator $JB_a$".
4. `ch15…qmd:372`: "(unconstrained $M^{-1}B\tau$)".
5. `glossary.qmd:939` and `glossary.tex:984`: "**ZVCF**: The instantaneous pointwise control acceleration at the achieved state, $a_{\mathrm{ZVCF}}=a(q,v,\tau)-a(q,v,0)=HB\tau=M^{-1}P_cB\tau$; it reduces to $M(q)^{-1}\tau$ only without constraints and with $B=I$, and it does not depend on $v$. Not the zero-velocity bias $-M^{-1}h(q,0,\cdot)$ and not a forward trajectory." If the historical `q̇ = 0` script protocol should be mentioned, say that it returns the same value because the quantity is velocity-independent.
6. `nomenclature.tex:54`: "Pointwise ZVCF control acceleration $\bm H\bm B\bm\tau=\bm M^{-1}\bm P_c\bm B\bm\tau$ at the achieved state ($\bm M^{-1}\bm\tau$ when unconstrained and $\bm B=\bm I$)."
7. `ch07…qmd:193` / `tex:113` and every later use in that chapter (for example `qmd:266`), and `ch09…qmd:229` / `tex:247` and its later uses: rename the unconstrained acceleration that includes input to `\bm a_{\mathrm{free}}` (ch07: `\bm a_{\mathrm{free}}=\bm M^{-1}\bm r`; ch09: `a_{\mathrm{free}}=M^{-1}(Bu+p-h)`), leaving `a_0` for the zero-input drift used in ch05, ch06 and ch14.

## Tests to Add

- `tests/test_zero_torque_rigor.py::test_zvcf_identity_underactuated` — two-link model with `B=[[0],[1]]` (wrist-only input): assert `a(q,v,τ) − a(q,v,0)` equals `M⁻¹Bτ` and differs from `M⁻¹τ_padded` being interpreted through a square `H=M⁻¹B`; i.e. compute both candidate readings and assert only `H B τ` with `H=M⁻¹` matches a finite-difference of the forward dynamics.
- `tests/test_zero_torque_rigor.py::test_zvcf_identity_constrained` — add one bilateral constraint row `J`; assert `a(q,v,τ) − a(q,v,0) = M⁻¹P_cBτ`, that `J·a_ZVCF = 0`, and that the value is unchanged when `v` is replaced by zero.
- `tests/test_pog_definition_parity.py::test_ch06_h_symbol_single_definition` — assert the string `H=M^{-1}B` does not occur in either Chapter 6 twin.
- `tests/test_pog_definition_parity.py::test_glossary_zvcf_matches_notation` — the glossary ZVCF entry in both twins contains `P_c` and `B`.

## Acceptance Criteria

- [ ] In both Chapter 6 twins `H` has exactly one definition (`M⁻¹P_c`) and the input map is written `B_a`.
- [ ] The glossary, nomenclature and Chapter 15 give ZVCF as `H B τ`, with `M⁻¹τ` stated only as the unconstrained, `B = I` case.
- [ ] `a_0` denotes zero-input drift everywhere in ch05–ch09 and ch14; Chapters 7 and 9 use a distinct symbol for the free acceleration with input.
- [ ] The Chapter 6 worked values (`a_0 = (11.699484, −119.253631)`, DCR 1.914208 and 10.693292) are unchanged.
- [ ] The two new numerical tests pass.

## Size and Dependencies

S–M (symbol edits at about 25 places across ten files, two numerical tests of about 60 lines). Do with AD-E-02; must precede the PDF rebuild in AD-E-01.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
