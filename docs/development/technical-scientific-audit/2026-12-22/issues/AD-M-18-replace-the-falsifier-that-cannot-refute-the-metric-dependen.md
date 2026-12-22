# AD-M-18: Replace the Falsifier That Cannot Refute the Metric-Dependence Claim

| Field                    | Value                                                                 |
| ------------------------ | --------------------------------------------------------------------- |
| Audit ID                 | `AD-M-18`                                                             |
| Severity                 | Medium                                                                |
| Category                 | validation-gap                                                        |
| Auditor Confidence       | Confirmed-Reproduced                                                  |
| Independent Verification | Not independently re-verified                                         |
| Domain                   | [AD-M](../domains/AD-M.md) — Findings Still Open From Earlier Reviews |
| Suggested Issue Template | Bug report                                                            |
| Suggested Labels         | `bug`                                                                 |
| Size                     | S                                                                     |
| Suggested Assignee       | Low-level agent                                                       |
| Wave                     | 2                                                                     |
| Depends On               | None                                                                  |
| Related                  | None                                                                  |
| Shares Files With        | `AD-A-10`, `AD-G-03`, `AD-L-02`, `AD-M-51`                            |
| Owner Decision Needed    | No                                                                    |
| Prior Coverage           | MI-01 (still present, unchanged)                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                        |

## Locations

- `_includes/generated/claims-ledger.qmd` (lines 49)
- `data/trust/claim_registry.json` (lines 220)
- `data/trust/generated/evidence_presentation_registry.json` (lines 39)

## Problem

Claim `ad-dcr-002` says DCR ordering _can_ change when the metric changes, supported by a counterexample. Its first
registered falsifier is the existence of some family for which the ordering does not change. Such families exist
trivially, so the claim as registered is "falsified" while being true.

## Evidence

`claim_registry.json:220`: "An admissible state family and input set for which every positive-definite weighting
matrix induces the identical scalar DCR ordering."
`../evidence/AD-M/repro_1202_batch.py.txt`: in one dimension every positive weight cancels, DCR = |d|/u_max, so the ordering is
invariant for every state family. The two-dimensional example still flips: diag(4, 1) gives ratios (1, 0.5),
diag(1, 4) gives (0.5, 1).

## Why It Is Wrong

"The ordering can depend on the metric" is an existential claim. It is refuted only by showing the exhibited
example does not flip, not by exhibiting another family that is insensitive.

## Impact

The public claims ledger prints a refutation test that a reader can satisfy immediately. The falsifiability
display, which is the ledger's purpose, is wrong for this claim.

## Fix Specification

1. Replace `falsifiers[0]` with: "Recomputing the registered counterexample in articles/drift-control-ratio.qmd under its declared weightings yields the same DCR ordering, or a derivation shows the example violates the stated DCR definition."
2. Replace `falsifiers[1]` ("A single scalar DCR threshold that yields invariant crossing orderings across all coordinate scalings and inertia-weighted metrics.") as well. It has the same flaw: DCR is non-negative, so a threshold of 0 is never crossed in any metric. Suggested text: "A proof that DCR ordering is invariant under every admissible change of weighting for systems with two or more acceleration coordinates."
3. Regenerate `_includes/generated/claims-ledger.qmd` and `data/trust/generated/*` with the repository generators; do not edit them by hand.
4. Do not change `critique_status`.

## Tests to Add

- `tests/test_claim_registry_falsifiers.py::test_metric_dependence_falsifier_is_not_satisfied_by_scalar_system`: assert the registered text does not contain "for which every positive-definite weighting", and recompute the declared example to show the ordering flips.

## Acceptance Criteria

- [ ] The registered falsifier is false today and would be true if the example were wrong.
- [ ] `python3 -m scripts.regenerate_claim_audit_evidence --check` passes.

## Size and Dependencies

S. Independent.

## Reproduction Scripts

- [`repro_1202_batch.py.txt`](../evidence/AD-M/repro_1202_batch.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
