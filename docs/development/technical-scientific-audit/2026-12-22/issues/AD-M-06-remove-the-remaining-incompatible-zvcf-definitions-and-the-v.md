# AD-M-06: Remove the Remaining Incompatible ZVCF Definitions and the "Velocity and Gravity Off" Recipe

| Field                    | Value                                                                                                                                                                                                                                                                                         |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-M-06`                                                                                                                                                                                                                                                                                     |
| Severity                 | Medium                                                                                                                                                                                                                                                                                        |
| Category                 | docs-vs-code                                                                                                                                                                                                                                                                                  |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                                                                                                                                                                                          |
| Independent Verification | Not independently re-verified                                                                                                                                                                                                                                                                 |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews                                                                                                                                                                                                                         |
| Suggested Issue Template | Bug report                                                                                                                                                                                                                                                                                    |
| Suggested Labels         | `bug`                                                                                                                                                                                                                                                                                         |
| Size                     | M                                                                                                                                                                                                                                                                                             |
| Suggested Assignee       | Low-level agent                                                                                                                                                                                                                                                                               |
| Wave                     | 2                                                                                                                                                                                                                                                                                             |
| Depends On               | None                                                                                                                                                                                                                                                                                          |
| Related                  | `AD-M-07`                                                                                                                                                                                                                                                                                     |
| Shares Files With        | `AD-D-03`, `AD-E-03`, `AD-G-01`, `AD-G-02`, `AD-G-05`, `AD-G-07`, `AD-H-08`, `AD-I-02`, `AD-I-03`, `AD-I-05`, `AD-I-08`, `AD-J-13`                                                                                                                                                            |
| Owner Decision Needed    | No                                                                                                                                                                                                                                                                                            |
| Prior Coverage           | TH-03 and TH-04 (both partly fixed: every locus the review cited is repaired; these loci were not cited); also a residue of PD-02. Same defects: AD-G-01, AD-G-02 (articles), AD-I-08 (main proximal–distal article), AD-J-13 (on-ramp). The companion chapter 16 locus is reported only here |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                                                                                                                                                |

## Locations

- `NOTATION.md`
- `_quarto.yml` (lines 38)
- `articles/The_Physics_of_Golf/chapters/glossary.tex` (lines 984)
- `articles/The_Physics_of_Golf/nomenclature.tex` (lines 54)
- `articles/The_Physics_of_Golf/quarto/glossary.qmd` (lines 939)
- `articles/affine-nature-golf-swing.qmd` (lines 558, 705, 808)
- `articles/drifter-manifesto.qmd` (lines 725, 725-729)
- `articles/proximal-distal-a-journey-through-the-swing.pdf`
- `articles/proximal-distal-energy-transfer.qmd` (lines 1312-1317, 1317)
- `articles/proximal_distal_companion/chapters/ch16_ground_conversation.qmd` (lines 52-60, 55-56)
- `articles/proximal_distal_energy_transfer/chapters/_ch03c_ground_reaction_drift.qmd` (lines 131-134)
- `articles/theory-part2.qmd` (lines 221-225)
- `resources/on-ramp-paths.qmd` (lines 57)
- `src/tools/zvcf_notation_guard.py` (lines 8)

## Problem

The zvcf/2 alignment (PRs #5936–#5939, #5947) fixed the cited pages and added `NOTATION.md:130` "Evaluation rule
(TH-04)". Two rendered long-form articles and the Physics of Golf glossary still publish what that rule forbids:
(a) the recipe "torques on, velocity and gravity off" as the way to isolate the control component in a model
with a flexible shaft, and (b) a section headed "Zero Velocity Counterfactual (ZVCF)" that describes a velocity
reset evaluating configuration loads, next to an include that defines ZVCF as the control increment. The article
itself admits the two uses "are not interchangeable". (c) Chapter 16 of the companion book defines ZVCF as a reset of
both velocity and control and says ZTCF and ZVCF "are not additive parts of the total". It attributes this to "the
pinned technical study", whose current text says the opposite. The regression guard sees none of these.

## Evidence

`articles/drifter-manifesto.qmd:725`: "At a specified configuration, the **Zero Velocity Counterfactual (ZVCF)**
isolates the control component (torques on, velocity and gravity off, matching the original MATLAB
`SCRIPT_ZVCF_GENERATOR.m`):" and `:729`: "Evaluating with velocity and gravity turned off separates the
instantaneous effect of applied joint torques from autonomous drift".
`articles/affine-nature-golf-swing.qmd:705`: "At a specified configuration, reset the declared velocity
coordinates while retaining the other declared states. This evaluates configuration-dependent loads;" — followed
by `{{< include ../_includes/mechanics-zero-velocity.qmd >}}`, whose line 17 reads
`a_{\mathrm{ZVCF}} = a(q,v,\tau) - a(q,v,0) = H B \tau`.
`articles/affine-nature-golf-swing.qmd:808`: "In this section ZVCF is that declared-input wrench. @sec-zvcf uses the
same name for a velocity reset, which evaluates configuration loads after the declared velocities are set to
zero. The two uses are not interchangeable."
`articles/affine-nature-golf-swing.qmd:558` and `The_Physics_of_Golf/quarto/glossary.qmd:939` /
`chapters/glossary.tex:984`: "…control acceleration $M^{-1}\tau$ evaluated at $\dot q=0$ under the ZVCF protocol".
`ch16_ground_conversation.qmd:55-56`: "In the pinned technical study, ZVCF sets **both velocity and declared control to
zero**, retaining configuration and declared other loads." `:180-183`: "ZVCF retains $\lambda_0+\lambda_e$ … **ZTCF and
ZVCF overlap and are not additive parts of the total.**" The study itself,
`articles/proximal_distal_energy_transfer/chapters/_ch03c_ground_reaction_drift.qmd:131-134`, now defines
λ*ZVCF = λ(q, q̇, u) − λ(q, q̇, 0) = λ_u, "so $\lambda=\lambda*{\mathrm{ZTCF}}+\lambda\_{\mathrm{ZVCF}}$ closes".
`articles/proximal-distal-energy-transfer.qmd:1317` repeats "**ZTCF and ZVCF overlap**".
`resources/on-ramp-paths.qmd:57`: "ZVCF only re-evaluates the model once at a single velocity-reset state".
Guard scope: `src/tools/zvcf_notation_guard.py:8` `SEARCH_ROOTS = ("articles", "books", "content", "data/trust", "pages")`
with six literal patterns (lines 16-41); running it today returns `guard findings: 0`.

## Why It Is Wrong

`NOTATION.md:130-133`: "Zeroing velocity and turning off gravity does **not** isolate `zvcf/2` when elastic recoil
$k(q)$, preload $p$, or active constraints are present; evaluate canonical ZVCF via the direct operator $H B \tau$
or the same-branch difference $a(q,v,\tau) - a(q,v,0)$." Both articles model a flexible shaft, so elastic loads
survive the two switches (TH-04 counterexample: m·q̈ + k·q = u with m = 1, k = 10, q = 1, u = 3 returns −7 m/s²;
the control component is +3). A velocity reset that "evaluates configuration-dependent loads" is `zvbl/1` or
`zvcp/1`, not `zvcf/2`.

## Impact

Readers of the single-file manifesto and the consolidated theory edition (both in the site navigation,
`_quarto.yml:165,293`) get a definition that contradicts Parts 1–2 and the notation reference, and an
implementation recipe that mislabels elastic drift as control.

## Fix Specification

1. `articles/drifter-manifesto.qmd:725-729`: replace both sentences with the canonical statement used in `articles/theory-part2.qmd:221-225` (define `zvcf/2` as `a(q,v,τ) − a(q,v,0) = H B τ`; state that the velocity-and-gravity-off run recovers `M⁻¹τ` only for an unconstrained rigid model with no elastic or preload loads). Prefer replacing the whole subsection body with `{{< include ../_includes/mechanics-zero-velocity.qmd >}}` so the text cannot drift again.
2. `articles/affine-nature-golf-swing.qmd:705`: delete the velocity-reset sentence; introduce the include with one sentence naming ZVCF as the same-state control increment and `zvbl/1`/`zvcp/1` as the velocity-reset evaluations.
3. `articles/affine-nature-golf-swing.qmd:808`: change "@sec-zvcf uses the same name for a velocity reset…" to refer to the reset by its own identifiers (`zvbl/1`, `zvcp/1`) and delete "The two uses are not interchangeable."
4. `articles/affine-nature-golf-swing.qmd:558`, `The_Physics_of_Golf/quarto/glossary.qmd:939`, `chapters/glossary.tex:984`, `nomenclature.tex:54`: remove "evaluated at $\dot q=0$ under the ZVCF protocol"; write "at the achieved state $(q,\dot q)$; for an unconstrained rigid plant this is $M(q)^{-1}\tau$".
5. `ch16_ground_conversation.qmd:52-60`: state that ground-reaction ZVCF (`zvcf/2`) is the control increment λ(q, q̇, u) − λ(q, q̇, 0) = λ_u; that zeroing velocity and control is the zero-velocity baseline (`zvbl/1`), λ_0 + λ_e; and keep the control-preserved sentence with its name `zvcp/1`. `:180-183`: "ZTCF retains $\lambda_0+\lambda_v+\lambda_e$ and ZVCF is $\lambda_u$, so the two sum to the total at one state. ZTCF minus ZVBL isolates the velocity term." Delete the "overlap" sentence there and at `articles/proximal-distal-energy-transfer.qmd:1312-1317` (use AD-I-08's replacement).
6. `resources/on-ramp-paths.qmd:57`: "ZVCF is the control-induced part of the acceleration at one state, so it describes that one instant, not a continuation."
7. Extend `LEGACY_ZVCF_PATTERNS` in `src/tools/zvcf_notation_guard.py` with: `r"velocity and gravity (turned )?off"`, `r"under the ZVCF protocol"`, `r"uses the\s+same name for a velocity reset"`, `r"ZVCF sets \*\*both velocity"`, `r"ZTCF and ZVCF overlap"`, `r"ZVCF only re-evaluates"`, and a heading-proximity rule: a line matching `^#+ .*Zero Velocity Counterfactual` followed within three lines by `reset the declared velocity`.
8. Add `"_includes"`, `"resources"`, `"models"` and `"critiques"` to `SEARCH_ROOTS`; keep `GENERATED_PREFIXES` excluded. If preserved critique objections match, allow-list by exact file and line pattern, not by directory.
9. Do not edit `NOTATION.md` or the include; they are already correct. The published companion PDF (`articles/proximal-distal-a-journey-through-the-swing.pdf`, `_quarto.yml:38`) prints chapter 16's current text; rebuild it after this fix or add an erratum (AD-M-07).

## Tests to Add

- `tests/tools/test_zvcf_notation_guard.py::test_detects_velocity_and_gravity_off_recipe` and `::test_detects_velocity_reset_under_zvcf_heading`: feed the two current passages as temporary files; expect one finding each.
- `tests/test_zvcf_notation_wave12.py::test_repo_has_no_legacy_zvcf_definitions_in_guarded_corpus` must pass after the edits and fail before them.
- `tests/test_tcr_zvcf_counterfactual_fixes.py::test_th04_consolidated_articles_do_not_publish_two_switch_recipe`: assert neither article contains "velocity and gravity off".

## Acceptance Criteria

- [ ] `grep -rn "velocity and gravity" articles/drifter-manifesto.qmd` returns only the caveated statement.
- [ ] No rendered source has a ZVCF heading followed by a velocity-reset description.
- [ ] Companion chapter 16 and the technical study give the same definition, and no page says ZTCF and ZVCF overlap.
- [ ] The guard scans `_includes/`, `resources/`, `models/`, `critiques/` and reports zero findings.
- [ ] `python3 -m scripts.regenerate_claim_audit_evidence` has been run if either article is bound by a trust ledger.

## Size and Dependencies

M (about 200 lines). Do before AD-M-07 so the rebuilt PDFs pick up consistent text.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
