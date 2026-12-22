# AD-D-03: Rebuild the Volume I to V PDFs, Which Still Print the Retired ZVCF Definition

| Field                    | Value                                                                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-D-03`                                                                                                                                                                |
| Severity                 | Low                                                                                                                                                                      |
| Category                 | docs-vs-code                                                                                                                                                             |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                                                                            |
| Domain                   | [AD-D](../domains/AD-D.md) — "The Geometry of Motion", Volumes I to V                                                                                                    |
| Suggested Issue Template | Bug report                                                                                                                                                               |
| Suggested Labels         | `bug`                                                                                                                                                                    |
| Size                     | M                                                                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                                                                          |
| Wave                     | 3                                                                                                                                                                        |
| Depends On               | `AD-D-02`, `AD-D-06`, `AD-D-08`, `AD-E-01`                                                                                                                               |
| Related                  | None                                                                                                                                                                     |
| Shares Files With        | `AD-B-01`, `AD-B-04`, `AD-B-05`, `AD-C-03`, `AD-C-04`, `AD-C-07`, `AD-D-06`, `AD-E-01`, `AD-H-08`, `AD-K-02`, `AD-K-03`, `AD-L-08`                                       |
| Owner Decision Needed    | No                                                                                                                                                                       |
| Prior Coverage           | Extends GOM-02 and its PDF evidence in `docs/development/adversarial-review/2026-12-02/supplemental-publication.md`. AD-E-01 is the same defect for The Physics of Golf. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                           |

## Locations

- `.github/workflows/compile-textbooks.yml`
- `_quarto.yml` (lines 43)
- `articles/The_Geometry_of_Motion/Volume_I/chapters/ch07_counterfactuals.tex` (lines 133-146)
- `articles/The_Geometry_of_Motion/nomenclature.tex` (lines 83)
- `books/biomechanics-biology-to-systems.qmd` (lines 19)
- `books/human-motor-control.qmd` (lines 18)
- `books/index.qmd` (lines 112, 128)
- `books/roadmap.qmd` (lines 37)
- `books/tangent-space-methods.qmd` (lines 133, 40)
- `data/trust/book_publication_audit.json`
- `src/tools/check_publishing_assets.py` (lines 18-40)

## Problem

GOM-02 was fixed in the `.tex` sources, but the five committed `main.pdf` files were not rebuilt. They are byte-identical to the files the prior review hashed. All five still define ZVCF as the acceleration with "velocity and declared control set to zero". An erratum covers Volume I only, and it names the `.tex` snapshot rather than the PDF.

## Evidence

- Text extracted from the PDFs (W/pdf/vol\*.txt) contains `ZVBL` or `zvcf/2` zero times in all five volumes.
- Volume I PDF, section 8.3.2: "A pointwise zero-velocity counterfactual (ZVCF) replaces the velocity by zero … aZVCF = a0(q, 0) = −M(q)⁻¹g_q(q). (8.11)". The current source at `articles/The_Geometry_of_Motion/Volume_I/chapters/ch07_counterfactuals.tex:133-146` calls that quantity ZVBL.
- The Volume I and II PDF glossaries print `aZVCF(q, z) = −M(q)⁻¹h(q, 0, z0; p)`. The current sources (`glossary.tex:88-107` in both volumes) give `zvcf/2`.
- The nomenclature line in all five PDFs reads "Instantaneous Zero-Velocity Counterfactual acceleration with velocity and declared control set to zero."
- Creation dates are 4 October 2026 (Volumes I and III) and 5 October 2026 (II, IV and V).
- The erratum at `books/tangent-space-methods.qmd:133` says that the "pinned reviewed `.tex` snapshot" uses the legacy meaning. The PDF link is 93 lines earlier and carries no note. The pages that link the Volume III, IV and V PDFs carry no erratum.
- `check_publishing_assets.py:18-40` pins the bytes of Volumes 0 and I. A byte pin cannot detect that a PDF is older than its sources. Volumes II to V are not listed at all.

The staleness is narrow. A sentence-by-sentence comparison (W/pdf_sentence_presence.py) and a number comparison (W/pdf_vs_tex.py) found the ZVCF passages, the notation notes and one ch04 notation edit. They found no changed worked number.

## Why It Is Wrong

`zvbl/1` and `zvcf/2` are different accelerations (−9.81 and +2 rad/s² in the pendulum example of AD-D-01). The PDFs publish one under the name of the other.

## Impact

This is limited. For Volumes III to V the wrong text is one nomenclature line. For Volume I an erratum exists, but a reader who downloads the PDF does not see it.

## Fix Specification

1. After AD-D-02, AD-D-05, AD-D-06, AD-D-08, AD-C-03 and AD-C-04 have landed, rebuild all five PDFs. Use the toolchain of `.github/workflows/compile-textbooks.yml`, which already builds these directories. Do not pass `-f`.
2. Update the Volume I hash in `check_publishing_assets.py:38-39`, and add entries for Volumes II to V.
3. Reuse the source-freshness manifest specified in AD-E-01 (steps 3 and 4) for these five books. Do not write a second mechanism.
4. Move the commit pin `fbee4da9…` in the three book pages to the commit that contains the rebuilt PDFs. Then remove the Volume I erratum, or limit it to the historical snapshot.
5. Until the rebuild lands, copy the erratum next to each PDF link: `books/tangent-space-methods.qmd:40`, `books/human-motor-control.qmd:18`, `books/biomechanics-biology-to-systems.qmd:19`, `books/index.qmd:112`, `books/index.qmd:128` and `books/roadmap.qmd:37`.
6. Run `python3 -m scripts.regenerate_claim_audit_evidence`. `data/trust/book_publication_audit.json` pins the PDF hashes of Volumes I, III and IV. Its claims must be reviewed against the new files, not just re-hashed.

## Tests to Add

- The freshness tests from AD-E-01, extended to run over all six Geometry of Motion volumes.
- `tests/test_gom_pdf_terms.py::test_pdf_text_uses_canonical_zvcf` (skip when `pdftotext` is absent): the Volume I text contains "ZVBL", and no volume contains "with velocity and declared control set to zero" next to "Zero-Velocity Counterfactual".

## Acceptance Criteria

- [ ] `pdftotext articles/The_Geometry_of_Motion/Volume_I/main.pdf - | grep -c ZVBL` is greater than zero.
- [ ] The publishing check fails when an included `.tex` file changes without a rebuild, for every tracked volume.
- [ ] GOM-02 can be closed for sources and PDFs.

## Size and Dependencies

M. It needs a LaTeX toolchain and the manifest from AD-E-01. It should be the last change of this slice.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
