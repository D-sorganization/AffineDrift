# AD-M-49: Tie the ZTCF Model Authority to the Model Source

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-49`                                                             |
| Severity                 | Low                                                                   |
| Category                 | validation-gap                                                        |
| Auditor Confidence       | Confirmed-By-Reading                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 3                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | `AD-M-24`, `AD-M-25`, `AD-M-48`, `AD-M-51`                            |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | F-AD-013 (still present, unchanged)                                   |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `data/ztcf/planar_golf_forward_fixture_v2.json` (lines 9)
- `src/affine_control/golf_model.py`
- `src/affine_control/ztcf_contract.py` (lines 14)
- `tests/fixtures/widgets/ztcf-explorer.parity.json`

## Problem

The contract claims to support one immutable source revision, but it checks a constant in the module against the
same constant in the fixture. Neither is compared with `golf_model.py`.

## Evidence

`ztcf_contract.py:14`: `SUPPORTED_MODEL_REVISION = "9a809cbe947d4d80be39bf31b6feaa59b53192f1"`, compared with
`authority.source_revision` in `_build_supported_model`. The only check on the model's bytes is
`tests/fixtures/widgets/ztcf-explorer.parity.json::dependency_sha256`.

## Why It Is Wrong

Someone can change `GolfModel.rigid_mass_matrix` and the contract still says it runs revision 9a809cbe.

## Impact

Provenance in ZTCF records is a label, not a check.

## Fix Specification

1. Add optional `source_sha256: str | None` to `ModelAuthority` (64 hex characters) and write the digest of `src/affine_control/golf_model.py` into the fixture, normalised to LF.
2. When the field is present, compute the digest of the imported module file and raise `UnsupportedZTCFEngineError` on a mismatch, with a message that names the regenerate command.
3. Keep `source_revision` as descriptive text. Do not make it load-bearing; a shallow clone cannot resolve it.

## Tests to Add

- `tests/test_ztcf_intervention_contract.py::test_model_source_digest_mismatch_fails` (altered digest) and `::test_live_fixture_digest_matches`.

## Acceptance Criteria

- [ ] Editing `golf_model.py` without regenerating the fixture fails with a clear message.

## Size and Dependencies

S. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
