# AD-E-01: Rebuild the Committed Physics of Golf PDF and Gate It on Source Freshness

| Field                    | Value                                                                       |
| ------------------------ | --------------------------------------------------------------------------- |
| Audit ID                 | `AD-E-01`                                                                   |
| Severity                 | Medium                                                                      |
| Category                 | docs-vs-code                                                                |
| Auditor Confidence       | Confirmed-Reproduced                                                        |
| Independent Verification | Confirmed by independent verifier                                           |
| Domain                   | [AD-E](../domains/AD-E.md) — "The Physics of Golf", Chapters 1–18           |
| Suggested Issue Template | Bug report                                                                  |
| Suggested Labels         | `bug`                                                                       |
| Size                     | M                                                                           |
| Suggested Assignee       | Low-level agent                                                             |
| Wave                     | 2                                                                           |
| Depends On               | `AD-E-02`, `AD-E-03`, `AD-E-04`                                             |
| Related                  | None                                                                        |
| Shares Files With        | `AD-B-01`, `AD-B-04`, `AD-B-05`, `AD-D-03`, `AD-L-07`, `AD-L-08`, `AD-M-07` |
| Owner Decision Needed    | No                                                                          |
| Prior Coverage           | overlaps GP02 and PBC-01 (both Partly fixed: sources corrected, PDF not)    |
| Baseline Commit          | `d3e1c0dd8822`                                                              |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

The committed PDF dates from 2026-10-05 and has 534 pages. Its text contains none of the newer names ZVCP, ZVBL or `zvcf/2`, which the current LaTeX uses. Its Eq. 6.8 still defines ZVCF as `−M⁻¹h(q,0,z,t)`, the retired meaning; the sources now define ZVCF as the control component. The asset check compares only hash and size, so it cannot notice a stale PDF, and the textbook workflow uploads a 14-day artifact without updating the committed file. I would defend Medium. I found no site page linking the PDF and it is not in the Quarto resources, although `PR_GUIDANCE.md` calls the LaTeX PDF the canonical format. One correction: the PDF is consistent with itself under the old definition, so the contradiction between prose and algebra fixed in the web chapter does not appear literally in the PDF.

## Locations

- `.github/workflows/compile-textbooks.yml` (lines 250-258)
- `_quarto.yml`
- `articles/The_Physics_of_Golf/chapters/ch06_zero_torque_counterfactual.tex`
- `articles/The_Physics_of_Golf/chapters/ch08_triple_pendulum.tex` (lines 25)
- `articles/The_Physics_of_Golf/chapters/ch15_ground_reaction_forces.tex` (lines 229-235)
- `articles/The_Physics_of_Golf/golf_physics.bib`
- `articles/The_Physics_of_Golf/main.pdf`
- `books/tangent-space-methods.qmd` (lines 133)
- `data/trust/generated/claim_audit_report.json` (lines 15013)
- `src/tools/check_publishing_assets.py` (lines 18-22, 21)

## Problem

`articles/The_Physics_of_Golf/main.pdf` is tracked in git, is named a "canonical deliverable" by `src/tools/check_publishing_assets.py`, and is cited as evidence by the trust ledger. It was compiled on 2026-10-05 and has not been rebuilt since the LaTeX sources were corrected. It therefore still contains the text that two prior-review findings identified as wrong, and the ZVCF definition that `NOTATION.md` retired. The gate that covers the file compares its bytes to a pinned SHA-256, which guarantees the file is _unchanged_ and cannot detect that it is _out of date_.

## Evidence

- `pdfinfo main.pdf`: `Producer: MiKTeX pdfTeX-1.40.28`, `CreationDate: Mon Oct 5 08:54:30 2026 UTC`, `Pages: 534`.
- `sha256sum main.pdf` = `fd579b122feebf3b9a41d3cb85b6d8f050abacecc9f6a6d6805b05820d547e4d`, identical to the pin at `src/tools/check_publishing_assets.py:21`.
- `pdftotext main.pdf` (output `work/AD-E/full.txt`), compared with the current sources:

| Topic                                | Committed PDF                                                                                                                                               | Current source                                                                                                                     |
| ------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Identifiers `ZVCP`, `ZVBL`, `zvcf/2` | 0 occurrences                                                                                                                                               | 5 lines in `chapters/ch06_zero_torque_counterfactual.tex`, 8 lines in `chapters/ch15_ground_reaction_forces.tex`                   |
| ZVCF definition (ch06)               | Eq. (6.8): `a_ZVCF(q,z,t) = −M(q)⁻¹ h(q,0,z,t)`; "evaluates acceleration at the same configuration with specified velocities reset and declared input zero" | `ch06…tex:117`: `a_ZVCF(q,v,τ)=a(q,v,τ)−a(q,v,0)=H(q)B(q)τ=M(q)⁻¹P_c(q)B(q)τ`                                                      |
| Ground-reaction reset (PBC-01)       | §12.6.3 "Pointwise Ground-Reaction ZVCF … `λ_ZVCF = λ0 + λu + λe`"; exercise "why ZTCF plus ZVCF double-counts"                                             | `ch15…tex:227–235`: "Pointwise Zero-Velocity Reaction Evaluation (ZVCP, Not Site ZVCF)", `λ_ZVCP = λ0+λu+λe`, `λ_ZVBL = λ0+λe`     |
| Triple-pendulum notation (GP02)      | Definition 8.1: "COM distance c_i from its proximal joint"                                                                                                  | `ch08_triple_pendulum.tex:25`: "COM distance $\ell_{c,i}$ from its proximal joint"                                                 |
| Nomenclature entry                   | "a_ZVCF(q, z) Instantaneous Zero-Velocity Counterfactual acceleration with velocity and declared control set to zero."                                      | `nomenclature.tex:54`: "Pointwise ZVCF control acceleration $M(\bm q)^{-1}\bm\tau$ …"                                              |
| Glossary entry "ZVCF"                | "…evaluated at the current configuration and declared internal state with both velocity and declared control set to zero."                                  | `chapters/glossary.tex:984`: "The instantaneous pointwise control acceleration … Not the zero-velocity bias $-M^{-1}h(q,0,\cdot)$" |

- The gate: `verify_canonical_manifest` (`check_publishing_assets.py:79–105`) checks existence, minimum size and `actual_sha == expected_sha`. Nothing relates the PDF to `main.tex`, `chapters/*.tex`, `nomenclature.tex` or `golf_physics.bib`.
- `compile-textbooks.yml` compiles the book and uploads `main.pdf` as a workflow artifact with `retention-days: 14` (lines 250–258); it neither commits the result nor compares it with the tracked file.
- `../evidence/AD-E/trust.py.txt`: 17 trust-ledger findings on the routes `ch01_why_physics.html`, `ch02_language_of_motion.html` and `ch09b_passive_stabilization.html` have `disposition: "corrected"` and list `articles/The_Physics_of_Golf/main.pdf` with the hash above among their `evidence_paths`.

## Why It Is Wrong

`NOTATION.md:106–111` makes `zvcf/2` (`a(q,v,τ) − a(q,v,0) = H B τ`) the canonical ZVCF and states at line 109 that `zvcf/1` is a "Read-only legacy alias of `zvbl/1`" that is "Never written by new code". The PDF publishes the legacy meaning under the name ZVCF: its Eq. (6.8) is the zero-velocity, zero-control baseline (now ZVBL), the opposite role from the canonical control component. A reader of the PDF and a reader of the site are given contradictory definitions of one of the project's three central named quantities, and the PDF still asserts the two statements the 2026-12-02 review reported and the sources have since fixed. Pinning the hash of a stale build turns the gate into a guarantee that the stale build stays in place.

## Impact

Anyone who obtains the book from the repository gets superseded physics definitions with no warning. Prior findings GP02 and PBC-01 look closed when the sources are inspected but are still open in the deliverable. The trust ledger's "corrected" dispositions are bound to a PDF hash that says nothing about whether the correction is in that PDF. The PDF is not listed under `resources:` in the root `_quarto.yml` and no `.qmd` links to it, so the public site does not serve it; exposure is through the repository itself.

## Fix Specification

1. Rebuild `articles/The_Physics_of_Golf/main.pdf` from the current `main.tex` with the toolchain used by `.github/workflows/compile-textbooks.yml` (no `-f`; undefined references must fail). Commit the new PDF.
2. Update the pin at `src/tools/check_publishing_assets.py:21` to the new SHA-256, then run `python3 -m scripts.regenerate_claim_audit_evidence` (required by the AGENTS.md trust-ledger invariant) and commit the regenerated ledger.
3. Add a source-freshness manifest so the pin can no longer outlive the sources. Create `articles/The_Physics_of_Golf/main.pdf.sources.json` containing the SHA-256 (LF-normalized) of `main.tex`, `nomenclature.tex`, `golf_physics.bib`, every `chapters/*.tex` that `main.tex` includes, and the PDF's own SHA-256. Generate it with a new script `scripts/build_pdf_source_manifest.py --book articles/The_Physics_of_Golf` (with a `--check` mode).
4. Add `verify_source_freshness(repo_root, book_dir)` to `src/tools/check_publishing_assets.py`: recompute the source hashes, compare with the manifest, and return an error naming each source that changed after the PDF was built. Call it from `check_all_publishing_assets` for every entry of `CANONICAL_DELIVERABLES` that has a manifest.
5. If the project decides the tracked PDF should not be rebuilt on every source edit, the alternative is to stop tracking it and publish the CI artifact; in that case remove it from `CANONICAL_DELIVERABLES` and from the ledger's evidence paths. One of the two must be chosen; the current state (tracked, pinned, never rebuilt) is the defect.

## Tests to Add

- `tests/test_check_publishing_assets.py::test_source_freshness_detects_modified_tex` — build a temp book directory with a manifest, modify one `.tex` byte, assert `verify_source_freshness` reports that file.
- `tests/test_check_publishing_assets.py::test_source_freshness_passes_when_manifest_matches`.
- `tests/test_check_publishing_assets.py::test_source_freshness_detects_missing_included_chapter` — a chapter included by `main.tex` but absent from the manifest is an error.
- `tests/test_pog_pdf_manifest.py::test_committed_manifest_is_current` — runs the `--check` mode against the real tree.

## Acceptance Criteria

- [ ] `pdftotext articles/The_Physics_of_Golf/main.pdf - | grep -c "ZVCP"` is greater than zero, and the text contains no heading "Pointwise Ground-Reaction ZVCF".
- [ ] The rebuilt PDF's Chapter 6 shows `a_ZVCF = H B τ = M⁻¹ P_c B τ`, and Definition 8.1 uses `ℓ_{c,i}` for the COM distance.
- [ ] `python3 -m src.tools.check_publishing_assets --check` fails when any included `.tex` file is edited without regenerating the PDF and manifest, and passes on the committed tree.
- [ ] `data/trust/generated/claim_audit_report.json` carries the new PDF hash.
- [ ] GP02 and PBC-01 can be marked Fixed for the PDF as well as the sources.

## Size and Dependencies

M (about 150 lines of Python plus tests, and a regenerated binary). Should land after AD-E-02, AD-E-03 and AD-E-04 so the PDF is rebuilt once with all text corrections. Needs a LaTeX toolchain (CI has one).

## Merged Report AD-M-64: Rebuild or Mark as Superseded the Pinned Physics of Golf PDF

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-64)

The repository treats `main.pdf` as the canonical deliverable of the book and pins its SHA-256. It was built on
2026-10-05, before both fixes, and still prints the text the two findings objected to.

### Evidence (AD-M-64)

`check_publishing_assets.py:19-22` pins `fd579b122fee…547e4d` under `CANONICAL_DELIVERABLES`.
`pdftotext -layout` of the tracked file (`work/AD-M/pdftext/`):

```text
Definition 8.1:  "COM distance ci from its proximal joint"      (source today: COM distance l_{c,i})
Section 12.6.3:  "Pointwise Ground-Reaction ZVCF", lambda_ZVCF = lambda_0 + lambda_u + lambda_e
Section 6.5:     a_ZVCF(q,z,t) = -M(q)^-1 h(q,0,z,t)
occurrences of "ZVBL" or "ZVCP": 0
```

The site does not list this PDF under `resources` in `_quarto.yml` and no page links it.

### Fix Specification (AD-M-64)

1. Rebuild `main.pdf` from the current LaTeX sources with the documented toolchain, and update the pinned digest and minimum size in the same commit.
2. If the toolchain is not available, do not update the pin. Create `articles/The_Physics_of_Golf/README.md` with an erratum listing the affected sections (6.5, 8.1, 12.6.3) and the build date.
3. Extend the freshness check from AD-M-07 to every file in `CANONICAL_DELIVERABLES`: record the digest of the LaTeX source tree at build time and fail when it differs without an acknowledged erratum.
4. Run `python3 -m scripts.regenerate_claim_audit_evidence`; the PDF is ledger-bound.
5. Check the Geometry of Motion volumes with the same gate. They print the legacy glossary too, but their public route already carries an erratum (`books/tangent-space-methods.qmd:133`).

### Tests to Add (AD-M-64)

- `tests/test_check_published_pdf_freshness.py::test_canonical_deliverable_with_changed_sources_fails`.
- `tests/test_pog_pdf_definitions.py`: text extracted from `main.pdf` contains "ZVBL" and not "Pointwise Ground-Reaction ZVCF"; skip only when the acknowledged-stale flag is set.

### Acceptance Criteria (AD-M-64)

- [ ] The PDF matches the sources for the three sections, or a dated erratum exists beside it.
- [ ] CI fails when a canonical deliverable is older than its sources without an erratum.

## Reproduction Scripts

- [`trust.py.txt`](../evidence/AD-E/trust.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
