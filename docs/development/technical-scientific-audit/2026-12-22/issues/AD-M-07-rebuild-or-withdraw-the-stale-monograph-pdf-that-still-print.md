# AD-M-07: Rebuild or Withdraw the Stale Monograph PDF That Still Prints the Legacy ZVCF Definition

| Field                    | Value                                                                                                                   |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-M-07`                                                                                                               |
| Severity                 | Medium                                                                                                                  |
| Category                 | docs-vs-code                                                                                                            |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                    |
| Independent Verification | Not independently re-verified                                                                                           |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews                                                   |
| Suggested Issue Template | Bug report                                                                                                              |
| Suggested Labels         | `bug`                                                                                                                   |
| Size                     | M                                                                                                                       |
| Suggested Assignee       | Low-level agent                                                                                                         |
| Wave                     | 2                                                                                                                       |
| Depends On               | `AD-M-06`                                                                                                               |
| Related                  | None                                                                                                                    |
| Shares Files With        | `AD-B-01`, `AD-B-04`, `AD-B-05`, `AD-D-03`, `AD-E-01`, `AD-H-08`, `AD-K-02`, `AD-K-03`, `AD-L-08`, `AD-L-12`, `AD-M-06` |
| Owner Decision Needed    | No                                                                                                                      |
| Prior Coverage           | PD-02 (partly fixed: both `.qmd` chapters are repaired; the published PDF is not)                                       |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                          |

## Locations

- `SPEC.md`
- `_quarto.yml` (lines 39)
- `articles/The_Physics_of_Golf/main.pdf`
- `articles/proximal-distal-a-journey-through-the-swing.pdf`
- `articles/proximal_distal_energy_transfer/chapters/_ch03b_hand_path_attribution.qmd` (lines 84-90)
- `articles/proximal_distal_energy_transfer/chapters/_ch03c_ground_reaction_drift.qmd` (lines 117)
- `articles/proximal_distal_energy_transfer/index.qmd` (lines 92)
- `articles/proximal_distal_energy_transfer/proximal_distal_energy_transfer.pdf`
- `articles/proximal_distal_energy_transfer/source_manifest.json`
- `books/index.qmd` (lines 51)
- `books/tangent-space-methods.qmd` (lines 133)

## Problem

PR #5938 aligned `_ch03b_hand_path_attribution.qmd` and `_ch03c_ground_reaction_drift.qmd` to zvcf/2, but the
"exact" PDF that the site publishes as a resource and links from two pages was built before the fix and still
carries the text PD-02 objected to. There is no erratum on the download links and no gate that compares the PDF
build date with the sources.

## Evidence

`source_manifest.json`: `"pdf_creation_date": "D:20261013083730-07'00'"` (2026-10-13; the fix is dated 2026-12-04
in `SPEC.md`). `pdftotext -layout` of the tracked PDF (work directory `pdftext/`), lines 1865-1867:

```text
The ZVCF is a different counterfactual: velocities are set to zero while the configuration and the declared
commands are retained. Velocity-dependent terms disappear, but gravity, configuration-dependent stiffness,
and the direct command generally remain. ZVCF is therefore not another name for the control increment.
```

Current source, `chapters/_ch03b_hand_path_attribution.qmd:84-90`: "The **ZVCP** (`zvcp/1`, zero-velocity
control-preserved evaluation) is a … ZVCP is therefore not another name for canonical ZVCF (`zvcf/2`, the control
increment)." The PDF table of contents still reads "6.3 Ground-Reaction ZTCF and ZVCF"; the source heading is
"Pointwise Ground-Reaction ZTCF, ZVCF, and ZVBL" (`_ch03c_ground_reaction_drift.qmd:117`).
`books/index.qmd:51`: a "Download the Exact 252-Page PDF" link to `articles/proximal_distal_energy_transfer/proximal_distal_energy_transfer.pdf`.

## Why It Is Wrong

The site states one canonical definition (`NOTATION.md`, ADR-0062) and serves a download labelled "exact" that
says ZVCF "is … not another name for the control increment", the opposite of the canonical definition. The
same kind of stale copy exists, unpublished, at `articles/The_Physics_of_Golf/main.pdf` (section 6.5 still
defines `a_ZVCF(q,z,t) = −M(q)⁻¹h(q,0,z,t)`).

## Impact

Anyone who downloads the monograph gets the pre-fix definitions with no warning; PD-02 is closed in the HTML
edition only.

## Fix Specification

1. Rebuild `proximal_distal_energy_transfer.pdf` from the current chapters with the repository's documented monograph build and commit it together with an updated `source_manifest.json` (new `pdf_creation_date` and digests).
2. If the build toolchain is not available in the lane, do not fake it: add an erratum callout directly above the two download links (`books/index.qmd:51`, `articles/proximal_distal_energy_transfer/index.qmd:92`) stating the PDF predates the 2026-12-04 zvcf/2 alignment and listing the affected sections, mirroring the existing erratum at `books/tangent-space-methods.qmd:133`; change "Exact" to "2026-10-13 build".
3. Add `scripts/check_published_pdf_freshness.py`: for each PDF listed under `project.resources` in `_quarto.yml` that has a sibling `source_manifest.json`, fail when any chapter file named in the manifest has a different SHA-256 than recorded, unless the manifest carries `"stale_acknowledged": {"since": ..., "erratum_path": ...}` and that erratum file contains the PDF's file name.
4. Apply the same check to `articles/proximal-distal-a-journey-through-the-swing.pdf` once AD-M-06 has corrected its chapter 16, and to the pinned `articles/The_Physics_of_Golf/main.pdf` (AD-M-64).
5. Run `python3 -m scripts.regenerate_claim_audit_evidence` afterwards (the PDF is bound by trust ledgers).

## Tests to Add

- `tests/test_check_published_pdf_freshness.py::test_changed_chapter_without_acknowledgement_fails` (temporary manifest with one wrong digest → exit 1) and `::test_acknowledged_stale_pdf_with_erratum_passes`.
- Extend `tests/test_grf_drift_figure_labels_5938.py` style with `tests/test_pd_monograph_pdf_zvcf_wording.py`: `pypdf` text of the tracked PDF must not contain "ZVCF is therefore not another name for the control increment" (skip with a clear reason only when the acknowledged-stale flag is set).

## Acceptance Criteria

- [ ] Either the PDF's text matches the sources for sections 5–6, or both download links carry a dated erratum.
- [ ] `python3 scripts/check_published_pdf_freshness.py` exits 0 and is called from `ci-standard.yml`.
- [ ] No link text calls a stale build "exact".

## Size and Dependencies

M (script and tests about 200 lines; the PDF is a binary). After AD-M-06.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
