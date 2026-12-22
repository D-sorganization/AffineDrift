# AD-J-12: Derive the Roadmap's Measurement Status Catalog From the Protocol Library

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-12`                                                                                                             |
| Severity                 | Low                                                                                                                   |
| Category                 | docs-vs-code                                                                                                          |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | Bug report                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                 |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 3                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | None                                                                                                                  |
| Shares Files With        | `AD-J-04`, `AD-L-11`                                                                                                  |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | none                                                                                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `config/maturity.yml`
- `data/research_protocols/library.json` (lines 215)
- `data/research_protocols/public_summary.json`
- `pages/validation-roadmap.qmd` (lines 116-122)
- `src/affine_control/research_readiness/states.py` (lines 25)

## Problem

The page sorts protocols into "Planned" (with "active simulation or bench execution pipelines") and "Deferred"
(awaiting hardware or participants), and cites `library.json`. The library makes no such distinction.

## Evidence

- Page `:120` lists `ad-protocol-model-ladder-001` and `ad-protocol-dcr-perturbation-001` as Planned; `:121` lists
  `ad-protocol-bilateral-hand-wrench-001` and `ad-protocol-active-impedance-001` as Deferred.
- All eight library records have `"state": "simulation-ready"`, the same `unavailable_boundaries` list, and a pilot
  promotion attempt with outcome `rejected`. The only relevant difference among the four examples is
  `evidence_origin` (`modeled`, `analytical`, `manufactured-synthetic`).
- `simulation-ready` requires a schema validation and a synthetic dry run (`src/affine_control/research_readiness/states.py:25`). It does
  not mean that a bench pipeline is running. `public_summary.json` sets `authorizes_data_collection` to `false`.
- "Planned" on this site already means "a formal specification or tracking issue exists, but the deliverable is not
  yet completed" (`config/maturity.yml`).

## Why It Is Wrong

The page attributes to a governed file a status that the file does not hold. "Active … bench execution pipelines" has
no support in the library, where measured evidence and instrumentation are listed as unavailable for every protocol.

Refutation attempt: checked for a second status source. `manufactured_dry_runs.json` and `public_summary.json` treat
all protocols alike, and no test binds the page's lists to data.

## Impact

Readers may believe that bench work is under way for the model-ladder and DCR-perturbation protocols.

## Fix Specification

1. Replace the "Planned" and "Deferred" bullets with: "**Simulation-Ready**: all eight protocols in
   `data/research_protocols/library.json` have a reviewed specification and a synthetic dry run. None is authorized to
   collect data; each still lacks measured participant evidence, qualified instrumentation, ethics and consent
   approval, and independent validation."
2. Follow it with a table of protocol, evidence origin and next gate, taken from `public_summary.json`. A static table
   is acceptable because the test below checks it.
3. Keep the "Unavailable" bullet. Hardware needs (split-grip handle, robotic perturbation rig) may stay as a sentence
   that is explicitly the page's own assessment.
4. Regenerate claim-audit evidence.

## Tests to Add

- `tests/test_ztcf_dcr_falsification_atlases.py::test_status_catalog_matches_protocol_library` — for each record
  in `public_summary.json` assert its `protocol_id`, `evidence_origin` and `next_gate` occur in the same table row on the page, and that
  the page does not contain `bench execution pipelines`.

## Acceptance Criteria

- [ ] Every status on the page can be found in the protocol library or its public summary.
- [ ] All eight protocols are listed.

## Size and Dependencies

S (< 60 lines). Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
