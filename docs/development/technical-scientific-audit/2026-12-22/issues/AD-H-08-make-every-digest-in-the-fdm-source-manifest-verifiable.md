# AD-H-08: Make Every Digest in the FDM Source Manifest Verifiable

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-H-08`                                                                                                                          |
| Severity                 | Low                                                                                                                                |
| Category                 | validation-gap                                                                                                                     |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                      |
| Domain                   | [AD-H](../domains/AD-H.md) — Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages           |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | S                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                    |
| Wave                     | 3                                                                                                                                  |
| Depends On               | None                                                                                                                               |
| Related                  | `AD-H-02`, `AD-H-05`                                                                                                               |
| Shares Files With        | `AD-C-07`, `AD-D-03`, `AD-E-04`, `AD-H-02`, `AD-H-03`, `AD-H-04`, `AD-H-05`, `AD-K-02`, `AD-K-03`, `AD-L-08`, `AD-L-12`, `AD-M-06` |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | none                                                                                                                               |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Locations

- `_quarto.yml` (lines 42)
- `articles/forward_dynamics_matching/link_validation.json`
- `articles/forward_dynamics_matching/source_manifest.json` (lines 116-117)
- `data/trust/book_publication_audit.json`
- `index.qmd`
- `tests/test_forward_dynamics_matching_book.py` (lines 121-150, 127)

## Problem

`source_manifest.json` is published with the book as its provenance record. Two of its 33 digests do
not match the files they name, under either hashing rule in use. The test that guards the manifest
iterates only over the 27 chapters, so the mismatch is invisible to CI.

## Evidence

`../evidence/AD-H/fdm_manifest_check2.py.txt` (body rule = SHA-256 of the front-matter-stripped body after `lstrip()`, the
rule in the test; raw rule = SHA-256 of file bytes):

```text
non-qmd articles/forward_dynamics_matching/_quarto.yml exists True raw-hash-match True
non-qmd articles/forward_dynamics_matching/_metadata.yml exists True raw-hash-match True
non-qmd references/forward-dynamics-matching.bib exists True raw-hash-match True
non-qmd articles/forward_dynamics_matching/matching-forward-dynamics-draft.pdf exists True raw-hash-match True
non-qmd articles/forward_dynamics_matching/link_validation.json exists True raw-hash-match False
qmd entries: 28 body-hash mismatches: ['articles/forward_dynamics_matching/index.qmd']
```

Manifest values: `index.qmd` → `04f59806…121f90`; `link_validation.json` → `40fdae88…d1ee04`. Current
raw digests (`sha256sum`): `dc2888fb…cd7317` and `5d47ac46…a09069`. The `index.qmd` body digest also
differs from the manifest value.

`tests/test_forward_dynamics_matching_book.py:127`: `for stem in EXPECTED_CHAPTER_STEMS:` — the loop
never visits `index.qmd` or the non-QMD entries.

## Why It Is Wrong

A digest manifest that is published as provenance must verify for every entry it lists, and the
repository's own standard elsewhere is fail-closed digest checking
(`tests/test_forward_dynamics_matching_claims.py::test_vendored_snapshots_match_recorded_digests`).
`link_validation.json` matters most: chapters 02 and 03 tell the reader that each cited upstream
artefact "has a SHA-256 in `link_validation.json`", and the manifest is what pins that ledger.

## Impact

No scientific content is wrong. A reader or downstream tool verifying the published manifest gets two
failures and cannot tell an edited ledger from a stale digest.

## Fix Specification

1. Recompute and replace the two digests in `source_manifest.json`: `index.qmd` with the body rule (as
   for chapters), `link_validation.json` with the raw rule (as for the other non-QMD entries).
2. Extend `test_structural_integrity_all_27_chapters_and_manifest_hashes`, or add
   `test_manifest_digests_verify_for_every_entry`, to loop over **all** `manifest["files"]`: `.qmd`
   entries use the body rule, all others the raw rule; assert the file exists and the digest matches.
3. If AD-H-02 to AD-H-05 land in the same PR, recompute those four chapter digests as well.
4. Do not delete the two entries to make the test pass. Do not change the `date` or `upstream_commit`
   fields. `source_manifest.json` is referenced by `data/trust/book_publication_audit.json`; run
   `python3 -m scripts.regenerate_claim_audit_evidence`.

## Tests to Add

`tests/test_forward_dynamics_matching_book.py::test_manifest_digests_verify_for_every_entry` as in
step 2. It must fail on the current checkout for exactly the two entries above and pass after step 1.

## Acceptance Criteria

- [ ] Every entry in `source_manifest.json` verifies under its rule.
- [ ] The new test fails before the digest update and passes after it.

## Size and Dependencies

S. Land after, or together with, AD-H-02 to AD-H-05, because each of those changes a chapter digest.

## Reproduction Scripts

- [`fdm_manifest_check2.py.txt`](../evidence/AD-H/fdm_manifest_check2.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
