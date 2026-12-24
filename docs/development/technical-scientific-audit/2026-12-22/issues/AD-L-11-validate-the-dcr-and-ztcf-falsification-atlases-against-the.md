# AD-L-11: Validate the DCR and ZTCF Falsification Atlases Against the Ledger They Name as Authority

| Field                    | Value                                                                                                                                        |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-11`                                                                                                                                    |
| Severity                 | Medium                                                                                                                                       |
| Category                 | docs-vs-code                                                                                                                                 |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                                |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity                                                |
| Suggested Issue Template | Bug report                                                                                                                                   |
| Suggested Labels         | `bug`                                                                                                                                        |
| Size                     | S                                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                                              |
| Wave                     | 2                                                                                                                                            |
| Depends On               | None                                                                                                                                         |
| Related                  | `AD-L-03`, `AD-L-05`                                                                                                                         |
| Shares Files With        | `AD-J-04`, `AD-J-12`, `AD-L-02`, `AD-L-03`, `AD-L-05`                                                                                        |
| Owner Decision Needed    | No                                                                                                                                           |
| Prior Coverage           | overlaps F-AD-008 (declarative protocols, open) for the "no executed outcome" part; the dangling references and the "reviewed" label are new |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                               |

## Locations

- `data/trust/claim_critique_ledger.json`
- `data/trust/dcr_falsification_atlas.json`
- `data/trust/ztcf_falsification_atlas.json`
- `pages/validation-roadmap.qmd` (lines 13, 62-64)
- `src/affine_control/falsification_atlas/validation.py` (lines 164-169, 168-169)
- `tests/test_ztcf_dcr_falsification_atlases.py` (lines 125, 80)

## Problem

`pages/validation-roadmap.qmd` presents "three reviewed falsification atlases". Two of them (DCR, ZTCF) name
`data/trust/claim_critique_ledger.json` as their critique authority, yet three of their six records point to
critique ids that the ledger does not contain. The validator that would reject this is applied only to the
proximal-distal atlas; the DCR/ZTCF test asserts the dangling ids literally. No atlas record has an outcome,
status or review field.

## Evidence

```python
led = {c['critique_id']: c for c in json.load(open('data/trust/claim_critique_ledger.json'))['critiques']}
for n in ['dcr', 'ztcf', 'proximal_distal']:
    for r in json.load(open(f'data/trust/{n}_falsification_atlas.json'))['records']:
        c = led.get(r.get('critique_id'))
        print(n, r['atlas_id'], '->', r.get('critique_id'), '|', (c['severity'], c['disposition']) if c else 'NOT IN LEDGER')
```

```text
dcr dcr-atlas-coordinate-chart-invariance -> crit-dcr-coordinate-invariance | NOT IN LEDGER
ztcf ztcf-atlas-passive-element-torque-leakage -> crit-ztcf-passive-torque-definition | NOT IN LEDGER
ztcf ztcf-atlas-horizon-sensitivity -> crit-ztcf-horizon-divergence | NOT IN LEDGER
(the other nine records resolve)
```

`src/affine_control/falsification_atlas/validation.py:168-169`:
`if critique_id not in indexes.critiques: raise AtlasValidationError(f"unknown critique identifier: {critique_id}")`.
`tests/test_ztcf_dcr_falsification_atlases.py:125`: `assert "crit-dcr-coordinate-invariance" == chart_rec["critique_id"]`.
`pages/validation-roadmap.qmd:62-64`: heading "Reviewed Falsification Atlases" and "AffineDrift maintains three
reviewed falsification atlases."

## Why It Is Wrong

The atlas says each record answers a registered critique; for half of the DCR/ZTCF records there is no such
critique, so there is no adjudication state, severity or affected-page list behind them. "Reviewed" has no
record in the files. Each record states a numeric `falsification_threshold` (for example "differs by more than
0.10 across charts") but has no field in which a result could be stored, so the atlases are plans.

## Impact

The roadmap page tells readers that falsification tests exist and are reviewed for the two constructs the
site is built on (DCR, ZTCF).

## Fix Specification

1. Either register the three critiques in `data/trust/claim_critique_ledger.json` (with `critiques/*.md` sources, severity, affected pages) or re-point the records to existing ids. Do not invent a critique file whose only purpose is to satisfy the join.
2. Load the DCR and ZTCF atlases through `falsification_atlas.validation.load_atlas` (or the same join logic) in `tests/test_ztcf_dcr_falsification_atlases.py`; remove the literal-id assertions.
3. Add an `execution` object to the atlas schema: `status: planned | executed`, and when executed `test_node_id`, `observed_value`, `verdict: survived | falsified`. Default all 12 records to `planned`.
4. Change the page wording to "three planned falsification atlases (no test executed yet)" until a record is `executed`; drop "reviewed" unless a review record with reviewer and date is added.
5. For `dcr-atlas-coordinate-chart-invariance`, the stated measurement is computable today on the double pendulum; implementing it as a test is the natural first `executed` record (optional follow-up).

## Tests to Add

- A join test: every `critique_id` in all three atlases exists in the ledger.
- A schema test for the `execution` object; a page test that the roadmap does not say "reviewed" while all records are `planned`.

## Acceptance Criteria

- [ ] Zero atlas records with a critique id absent from the ledger
- [ ] All three atlases pass the same validator
- [ ] The roadmap page states execution status truthfully

## Size and Dependencies

S–M. Shares the ledger with AD-L-03/-05.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
