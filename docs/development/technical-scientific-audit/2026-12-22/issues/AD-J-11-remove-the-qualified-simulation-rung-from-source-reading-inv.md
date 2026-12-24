# AD-J-11: Remove the Qualified-Simulation Rung From Source-Reading Inventories

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-11`                                                                                                             |
| Severity                 | Low                                                                                                                   |
| Category                 | docs-vs-code                                                                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | Bug report                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                 |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 3                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | `AD-J-01`, `AD-J-02`, `AD-J-07`                                                                                       |
| Shares Files With        | `AD-C-02`, `AD-I-06`, `AD-J-01`, `AD-J-02`, `AD-J-05`, `AD-J-07`, `AD-L-06`, `AD-M-12`                                |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | none                                                                                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `articles/upstreamdrift-humanoid-balance.qmd` (lines 22)
- `articles/upstreamdrift-learning-analytics.qmd` (lines 22)
- `articles/upstreamdrift-physics-models.qmd` (lines 12)
- `articles/upstreamdrift-whole-body-control.qmd` (lines 22)
- `config/maturity.yml`
- `pages/how-to-read.qmd`
- `pages/upstreamdrift-conventions.qmd` (lines 10-18)
- `src/tools/caveats_block.py`
- `src/tools/utils/evidence_ladder.py` (lines 98-124)

## Problem

Four pages that report what source code says declare `evidence-rung: "qualified-simulation"`. The site defines that
rung as a multibody simulation that passed numerical checks. These pages run no simulation and report no such checks.

## Evidence

- Definition, `pages/how-to-read.qmd` (Qualified simulation): "a multibody simulation that passed numerical checks
  (energy accounting, convergence) under declared parameters". `config/maturity.yml` has the same meaning.
- The pages describe themselves differently: "It cites module paths only" (humanoid balance); "It is code
  documentation, not a walking controller certification" (whole-body control); "State: Implementation inventory"
  (physics models, line 31).
- `check_evidence_rung` returns `[]` for any rung that does not require measured data, so the lower three rungs are
  accepted without evidence. `test_no_page_claims_an_unsupported_rung` therefore cannot detect this.
- `src/tools/caveats_block.py` renders the key as "Simulation (Qualified Multi-Body)".

## Why It Is Wrong

The rung summarizes the evidence for the page's own claim. Here the claim is "the code contains this formula", and
the evidence is reading. AD-J-01 and AD-J-02 show that two of these pages contain statements that running the code would have refuted.

Refutation attempt: none of the four is in the `core_pages` list that must declare a rung, so the key can be removed.
CI checks some physics-page rows by substring, which is source matching, not simulation.

## Impact

Readers see a stronger evidence label than the pages support.

## Fix Specification

1. Delete the `evidence-rung` line from the four pages. Do not substitute `mathematical-identity` or
   `manufactured-fixture`; neither describes source reading.
2. Add a `caveats` block with `evidence-level: "Source inventory at a pinned UpstreamDrift commit; not executed"`,
   plus `establishes` and `does-not-establish` lists. Follow the form in `pages/upstreamdrift-conventions.qmd:10-18`.
   For the physics page, name the rows that CI matches (AD-J-02 step 3).
3. In `check_evidence_rung`, return an error when a page has both `upstream-pin` and `evidence-rung: qualified-simulation`
   without an `evidence-record`. The physics page has no `upstream-pin` key; add one.
4. Regenerate claim-audit evidence for the four pages.

## Tests to Add

- `tests/test_evidence_ladder.py::test_pinned_inventory_cannot_claim_simulation` — front matter
  `{"upstream-pin": "<40 hex>", "evidence-rung": "qualified-simulation"}` → one error; with the rung removed → `[]`.
- `tests/test_evidence_ladder.py::test_upstreamdrift_inventories_declare_no_rung` — the four pages have no `evidence-rung` key.

## Acceptance Criteria

- [ ] None of the four pages renders a simulation evidence label.
- [ ] A new pinned inventory with that rung fails validation.

## Size and Dependencies

S (about 60 lines). Combine with the page edits in AD-J-01, AD-J-02 and AD-J-07.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
