# AD-J-06: Make the Companion Pin Tooling Report Overdue Reviews

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-06`                                                                                                                          |
| Severity                 | Medium                                                                                                                             |
| Category                 | validation-gap                                                                                                                     |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                      |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency              |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | M                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                    |
| Wave                     | 2                                                                                                                                  |
| Depends On               | None                                                                                                                               |
| Related                  | `AD-J-01`, `AD-J-07`, `AD-J-08`                                                                                                    |
| Shares Files With        | `AD-J-01`, `AD-J-08`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-02`, `AD-L-04`, `AD-L-09`, `AD-L-10`, `AD-M-28`, `AD-M-30`, `AD-M-56` |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | overlaps an observation in `supplemental-integration.md:101` (past-due dates noted, not raised as a finding)                       |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Locations

- `.github/workflows/ci-standard.yml` (lines 140-144)
- `.github/workflows/link-checker.yml`
- `data/companion/pins.json` (lines 178-204)
- `models/models-myosuite.qmd`
- `models/models.qmd`
- `models/programming/freshness.qmd` (lines 59-60)
- `pages/development-roadmap.qmd`
- `pages/overview.qmd`
- `pages/upstreamdrift-capture-to-model-pipeline.qmd` (lines 25)
- `pages/upstreamdrift-conventions.qmd` (lines 25)
- `resources/resources-software.qmd`
- `scripts/check_companion_pins.py` (lines 296-335)
- `scripts/generate_companion_freshness.py` (lines 32-36)
- `tests/test_companion_pins.py`

## Problem

Each reviewed pin carries a `review_due` date, but nothing compares it with the current date. A pin can pass its
due date and the validator, the CI step and the public freshness page continue to treat it as reviewed. Two pins
are in that state now.

## Evidence

```python
# scripts/check_companion_pins.py:324-329 — the only checks made on the dates
if state != "review-required" and (reviewed is None or due is None):
    findings.append(f"{label}: {state} pins need last_reviewed and review_due")
if reviewed and due and due < reviewed:
    findings.append(f"{label}: review_due {due} precedes last_reviewed {reviewed}")
# scripts/generate_companion_freshness.py:34
"pinned": "Pinned (reviewed)",
```

Output of `../evidence/AD-J/pins_due.py.txt` (evaluated for 2026-12-21; add one day for the audit date):

```text
OVERDUE 85cce4d3307b pinned 2026-11-30 days 21
OVERDUE 8cc236c6879e pinned 2026-11-29 days 22
Counter({'review-required': 23, 'pinned': 7, 'active': 1})
```

`models/programming/freshness.qmd:59-60` shows both as "Pinned (reviewed)". They back `pages/overview.qmd`,
`pages/development-roadmap.qmd`, `models/models-myosuite.qmd`, `models/models.qmd`, `resources/resources-software.qmd`
and three articles. `tests/test_companion_pins.py` has no overdue case.

Records also disagree with pages in the other direction. `pages/upstreamdrift-conventions.qmd:25` says "re-checked
2026-11-10" (pin `c8814a1b`) and `pages/upstreamdrift-capture-to-model-pipeline.qmd:25` says "re-checked 2026-11-16"
(pin `ca9d8887`), but `pins.json` lists both pins as `review-required` with null dates.

## Why It Is Wrong

A due date that no tool evaluates is not a control. The freshness page exists to tell readers which pins can be relied on.

Refutation attempt: the validator's docstring and the CI comment promise only reconciliation, so the script does what
it says. `generate_companion_freshness.py` does not read the clock, so its output is reproducible;
the fix below keeps that property. The page does print the due date, so a careful reader can work it out.

## Impact

Stale snapshots are not noticed. AD-J-08 is a direct example: the overdue overview pin quotes a Python bound that
UpstreamDrift has since tightened. AD-J-01 and AD-J-07 concern a pin with no review date at all.

## Fix Specification

1. In `scripts/check_companion_pins.py` add
   `def overdue_pins(document: Mapping[str, object], today: dt.date) -> list[str]` returning
   `"<sha12>: review was due <date> (<n> days ago)"` for every pin whose state is not `review-required` and whose
   `review_due < today`. Equality is not overdue.
2. Add CLI options `--as-of YYYY-MM-DD` (default `dt.date.today()`) and `--fail-overdue`. Without `--fail-overdue`,
   print each overdue pin as a GitHub warning (`::warning file=data/companion/pins.json::…`) and leave the exit code
   unchanged, so unrelated pull requests do not start failing on a calendar date. With it, exit 1.
3. Call the script with `--fail-overdue` from an existing scheduled workflow. `.github/workflows/link-checker.yml`
   (weekly, Monday) is suitable; it also runs on pull requests, so guard the step with
   `if: github.event_name == 'schedule'`. Do not add it to the pull-request lane.
4. In `scripts/generate_companion_freshness.py` change the label to `"Pinned (reviewed on the listed date)"` and add
   a fixed sentence above the table: "A pin whose Review Due date has passed must be treated as Review Required."
   Do not read the clock in the generator. Regenerate the page.
5. Re-review the two overdue pins: re-pin the pages to a current commit (preferred for `8cc236c6`, see AD-J-08), or
   set the state to `review-required` with null dates. Do not only move the date.
6. For `c8814a1b` and `ca9d8887`, either record the review dates that the pages claim, with a 90-day `review_due`, or
   remove the "re-checked" wording from the pages.

## Tests to Add

In `tests/test_companion_pins.py`, all with fixed dates:

- `test_overdue_pins_reports_past_due`: due 2026-11-30, today 2026-12-22 → one message containing `22 days`.
- `test_overdue_pins_boundary`: due equal to today → `[]`; today one day later → one message.
- `test_overdue_ignores_review_required`: null dates → `[]`.
- `test_cli_fail_overdue_exit_codes`: `--as-of 2026-12-22` on a fixture with one overdue pin → exit 0 with a warning;
  adding `--fail-overdue` → exit 1.

## Acceptance Criteria

- [ ] `python3 scripts/check_companion_pins.py --as-of 2026-12-22 --fail-overdue` exits 1 on today's `pins.json` and 0 after step 5.
- [ ] The pull-request lane prints warnings but does not fail because of dates.
- [ ] A scheduled job fails when a pin is overdue.
- [ ] The freshness page no longer labels an overdue pin simply "reviewed", and its generator stays deterministic.

## Size and Dependencies

M (about 60 lines of script, 60 of tests, one workflow line, page re-reviews). Step 5 overlaps AD-J-08; do the
`3afe09c1` re-pin under AD-J-01 and AD-J-07.

## Reproduction Scripts

- [`pins_due.py.txt`](../evidence/AD-J/pins_due.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
