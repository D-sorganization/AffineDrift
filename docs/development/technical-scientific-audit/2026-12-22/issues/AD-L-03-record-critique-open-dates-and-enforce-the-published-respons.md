# AD-L-03: Record Critique Open Dates and Enforce the Published Response Timelines

| Field                    | Value                                                                                             |
| ------------------------ | ------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-03`                                                                                         |
| Severity                 | Medium                                                                                            |
| Category                 | validation-gap                                                                                    |
| Auditor Confidence       | Confirmed-By-Reading                                                                              |
| Independent Verification | Confirmed by independent verifier                                                                 |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity     |
| Suggested Issue Template | Bug report                                                                                        |
| Suggested Labels         | `bug`                                                                                             |
| Size                     | M                                                                                                 |
| Suggested Assignee       | Low-level agent                                                                                   |
| Wave                     | 2                                                                                                 |
| Depends On               | None                                                                                              |
| Related                  | `AD-L-05`                                                                                         |
| Shares Files With        | `AD-L-02`, `AD-L-05`, `AD-L-11`                                                                   |
| Owner Decision Needed    | No                                                                                                |
| Prior Coverage           | overlaps F-AD-005 (2026-10-16, still open: "add `opened_on`, fail on SLA breach"). Counts updated |
| Baseline Commit          | `d3e1c0dd8822`                                                                                    |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

I recounted 35 critiques: 25 open (12 high, 13 medium), 9 responded, 1 resolved. No critique has an open date, and I found no script, test, schema or workflow that compares age with the published limits. The changelog's first baseline also had 35, with only two responses; the third came on 10 September, so the open ones are at least 102 days old (the finding's 114 assumes a 29 August baseline). Even counting from the 16 October review, which already cites the policy, 66 days exceeds both limits. Another correction: the timeline sentence appears on the public `critiques/adjudication-summary.md` page (25 rows), not in `critique-status.qmd`, which shows only "Open" and "Not verified". I would defend Medium: this is an unmeasured promise, not a wrong result or a broken gate, and the pages do show the items as open. No critical item is open now. It overlaps F-AD-005 from October.

## Locations

- `CHANGELOG.md` (lines 403-411)
- `data/trust/claim_critique_ledger.json` (lines 5)
- `schemas/claim-critique-ledger-v1.schema.json`
- `scripts/generate_claim_critique_ledger.py` (lines 26)

## Problem

The ledger publishes a response-timeline policy and every open critique repeats it, but a critique has no
open date and no code compares anything to the policy. Every currently open critique is older than its limit.

## Evidence

`data/trust/claim_critique_ledger.json:5`:

```json
"open_rationale": "No protected adjudication evidence is registered; the critique remains open under the response timeline policy (Critical <= 14 days, High <= 30 days, Medium <= 60 days, Low <= 90 days).",
```

Dispositions at HEAD (35 critiques): 25 `open` (12 high, 13 medium), 9 `responded` (1 critical, 7 high,
1 medium), 1 `resolved` (medium). `grep -n "sla\|SLA\|overdue\|opened_on" scripts/generate_claim_critique_ledger.py
tests/test_claim_critique_ledger*.py` returns nothing.

Age lower bound: `CHANGELOG.md:403-411` (release 1.0.245, between releases dated 2026-08-28 and 2026-08-29)
says "registers every public critique exactly once … The protected baseline records 33 open critiques, two
bounded responses, and zero resolutions." HEAD is dated 2026-12-21, so every still-open critique has been
open at least 114 days: 12 High items against a 30-day limit, 13 Medium against 60. (Git blame cannot date
them: the clone has 50 commits.)

## Why It Is Wrong

A published service-level statement that no process measures is a false assurance. The schema cannot even
express lateness, so the generated public status page (`critiques/_generated/critique-status.qmd`) shows
"open under the response timeline policy" for items that breached it months ago.

## Impact

Readers are told that scientific objections are answered within fixed windows. The 12 High critiques include
objections to central constructs (`crit-ztcf-identifiability`, `crit-effective-plant-fallacy`,
`crit-validation-dimensionality-gap`, `crit-neuromuscular-control`). The policy text makes the backlog look
managed.

## Fix Specification

1. Add required `opened_on` (ISO date) to each critique in `schemas/claim-critique-ledger-v1.schema.json` (bump to v2). Backfill from the first commit that added each `critiques/*.md` file on a full clone (`git log --diff-filter=A --format=%as -- <path>`); where unknown use `2026-08-28` and add `"opened_on_basis": "ledger baseline"`.
2. In `scripts/generate_claim_critique_ledger.py::validate_ledger`, compute `age_days = today - opened_on` for `disposition in {"open","unknown"}` and compare with a `SLA_DAYS = {"critical": 14, "high": 30, "medium": 60, "low": 90}` constant. Take `today` from an injectable argument so tests are deterministic.
3. Emit `overdue_days` into the generated status page and search JSON. Replace the default sentence with a computed one ("Open 114 days; limit 30").
4. Gate: fail when a critical item is overdue; for high/medium/low fail when the overdue count rises above a committed baseline file (`config/critique_sla_baseline.json`), so the backlog can only shrink. If the owner prefers not to gate, delete the timeline sentence from `defaults` instead — do not keep a policy that is not measured.
5. Do not close or mark critiques `responded` in bulk to satisfy the gate, and do not lengthen the limits without an issue recording why.

## Tests to Add

- Unit tests for the age computation at the boundary (limit, limit + 1 day) for each severity.
- A contract test that the generated status page contains `overdue` text for a fixture critique past its limit.
- A test that a ledger without `opened_on` fails schema validation.

## Acceptance Criteria

- [ ] Every critique has `opened_on`
- [ ] The status page shows age and overdue days
- [ ] CI fails on an overdue critical item and on growth of the overdue baseline
- [ ] The default rationale no longer claims a policy that is not checked

## Size and Dependencies

M. Needs a full-history clone for the backfill. Coordinate with AD-L-05 (same generator).

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
