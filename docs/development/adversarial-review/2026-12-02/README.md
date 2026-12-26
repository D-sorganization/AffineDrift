# Adversarial Technical Review — December 2, 2026

> **Status: Superseded** (preserved in place for stable links; pilot #6395) · **Owner:** Dieter (D-sorganization) · **Review Date:** 2026-12-25
> **Superseded By:** [`docs/development/technical-scientific-audit/2026-12-22/README.md`](../../technical-scientific-audit/2026-12-22/README.md) ([`prior-findings-status.md`](../../technical-scientific-audit/2026-12-22/prior-findings-status.md)) · **Historical Search:** [`historical-docs-search.md`](../../historical-docs-search.md)

The completed source-review package indexes **56 numbered observations**, including **five high-priority findings**. Counts include related occurrences and terminology defects; they are not a count of independent failed models. Historical objections and provisional external-rule questions are excluded from the numbered index. All findings remain available for independent peer review.

The five priorities are TH-01/02 (flexible-pendulum inertia and energy), BIO-04 (muscle length-rate sign), TP-01 (floating-base frame/order contract), and GMB01 (printed fixed-base gravity initialization). See the domain reports for scope: several defects affect prose or a draft while the corresponding implementation is correct.

## Scope and Baseline

Requested deliverable: detailed adversarial review of AffineDrift website technical content, preserved in incremental commits and a draft pull request. Baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6` on `main`. Review artifacts do not change scientific content or certify its correctness.

Six parallel reviewers examine control theory, geometry and books, golf physics, biomechanics, scientific evidence, and integration documentation. Each report records concrete evidence, severity, confidence, proposed correction, and coverage limits. Source locations refer to the baseline checkout; subsequent edits may shift line numbers.

## Method and Interpretation

Challenge definitions, units, signs, limiting cases, identifiability, causal conclusions, numerical methods, data provenance, and implementation correspondence. Prefer algebraic counterexamples and local executable checks to unsupported criticism. Distinguish a false assertion from a missing assumption, an evidence gap, and a future experiment. Existing caveats matter. Numerical reproductions establish the stated example, not a universal theorem.

High severity means a central scientific inference or executable result can be wrong; medium means a locally consequential error or missing condition; low means a narrower ambiguity. These are scientific review priorities, not security ratings. Findings require independent review before source corrections.

## Coverage Ledger

`source-inventory.csv` enumerates Quarto source candidates with line counts and obvious render exclusions. It is an inventory, not a claim that every equation was verified. `_quarto.yml` controls website inclusion; nested project metadata, linked PDFs, JavaScript, Python, bibliography, and data require additional inspection. Domain reports identify actual review depth and unresolved scope. Local source review does not establish that the deployed website serves the same revision.

## Reports

| Report | Focus | Current Observations |
|---|---|---|
| [Core Theory](theory.md) | Dynamics, counterfactuals, flexible pendulum, control theory | TH-01–TH-06 |
| [Geometry and Books](geometry-books.md) | Geometric mechanics and linked manuscript definitions | GOM-01–GOM-02 |
| [Golf Physics](golf-physics.md) | Impact, gear effect, pendulum notation, ball flight | GP01–GP03 |
| [Biomechanics](biomechanics.md) | Muscle mechanics, matching, inference, contact validity | BIO-01–BIO-06 |
| [Evidence](evidence-audit.md) | Population inference, citations, provenance, trust ledgers | EVID-01–EVID-02 |
| [Technical Pages](technical-pages.md) | Companion contracts, reserve optimization, null-space metrics | TP-01–TP-03 |

These are 22 observations, not 22 unrelated root causes: conflicting ZVCF definitions recur across source routes. Read the severity, caveats and publication status in each report. Unpublished draft findings are useful author feedback and do not establish an unqualified claim on a public page.

## Priority for Independent Review

First reproduce TH-01 and TH-02: the declared placement Jacobian and computed velocity bias fail independent inertia/energy checks. Resolve BIO-04's muscle length-rate sign before using its draft derivation. Reconcile TP-01's velocity order and frame contract against the pinned upstream source. Next align the several ZVCF definitions, correct EVID-01/02's inference mechanics, and review the remaining bounded examples and missing hypotheses.

Final cross-review removed the muscle-count exercise candidate because the source already restricts its rank argument to moment equations before inequalities. The rejected candidate is documented in the forward completion report and excluded from the index.

One cross-review narrowed BIO-02: its posterior formula is valid in the restricted linear-Gaussian case with unpenalized nuisance parameters. The report now treats missing assumptions as medium severity rather than alleging that this restricted formula is always wrong. Independent checks also preserve the correctly scoped zero-depth impact toy in GP01 and the valid Euclidean theorem in TP-03.

## Further Coverage

The supplemental reports extend the main six domain reports. Start with [the coverage ledger](coverage-ledger.md), [the machine-readable finding index](findings-index.csv), and [validation evidence](validation.md).

- [Compact Tangent Series](supplemental-tangent-series.md) and [Advanced Theory](supplemental-advanced-theory.md)
- [Volume II Geometry](supplemental-geometry.md) and [Additional Mechanics](supplemental-mechanics.md)
- [Primary Proximal–Distal Monograph](supplemental-proximal-distal.md)
- [Forward Matching](supplemental-forward-matching.md)
- [Impact and Scoring](supplemental-impact.md), [Additional Physics Chapters](supplemental-pog-physics.md), and [Lay Physics Chapters](supplemental-lay-physics.md)
- [Model Protocols](supplemental-models.md), [Integration Provenance](supplemental-integration.md), and [Final Catalog Review](supplemental-final-catalogs.md)
- [Resources and Learning Paths](supplemental-resources.md)
- [Technology and Conventions](supplemental-technology.md), [Additional Pages](supplemental-final-pages.md), and [Shared Includes](supplemental-includes.md)
- [Published Critiques](supplemental-critiques.md)

Completed final source-reading passes:

- [Forward-Matching Completion](supplemental-forward-completion.md) and [Remaining Late Chapters](supplemental-forward-late-completion.md)
- [Technology Completion](supplemental-technology-completion.md)
- [Physics Theory Completion](supplemental-pog-theory.md) and [Remaining Physics Chapters](supplemental-pog-final.md)
- [Biomechanical Physics Chapters](supplemental-pog-coverage.md)
- [Lay Biomechanics Chapters](supplemental-lay-biomechanics.md)
- [Geometry Foundations](supplemental-gom-foundations.md), [Geometry Volume I](supplemental-gom-completion.md), and [Articulated-Body Gravity Check](supplemental-gom-biomechanics.md)
- [Linked Volume III](supplemental-linked-volume-iii.md), [Volume IV](supplemental-linked-volume-iv.md), and [Volume V](supplemental-linked-volume-v.md)
- [PDF Publication Check](supplemental-publication.md)
- [Launch-Monitor Manuscript](supplemental-launch-manuscript.md)

The ledger records completed source reading and genuine remaining verification limits. Full reads do not certify every theorem, figure, primary citation, runtime or real-world inference. No claim of exhaustive full-text literature verification, six-volume proof certification, live deployment parity, or human experimental validation is made. Inventory rows alone never count as completed reviews.
