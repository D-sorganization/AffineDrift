# AD-L-06: Require a Simulation Record Before a Page May Declare "Qualified Simulation"

| Field                    | Value                                                                                             |
| ------------------------ | ------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-06`                                                                                         |
| Severity                 | Medium                                                                                            |
| Category                 | docs-vs-code                                                                                      |
| Auditor Confidence       | Confirmed-By-Reading                                                                              |
| Independent Verification | Not independently re-verified                                                                     |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity     |
| Suggested Issue Template | Bug report                                                                                        |
| Suggested Labels         | `bug`                                                                                             |
| Size                     | S                                                                                                 |
| Suggested Assignee       | Low-level agent                                                                                   |
| Wave                     | 2                                                                                                 |
| Depends On               | None                                                                                              |
| Related                  | None                                                                                              |
| Shares Files With        | `AD-C-02`, `AD-G-03`, `AD-G-05`, `AD-I-06`, `AD-J-01`, `AD-J-02`, `AD-J-07`, `AD-J-11`, `AD-M-12` |
| Owner Decision Needed    | No                                                                                                |
| Prior Coverage           | none                                                                                              |
| Baseline Commit          | `d3e1c0dd8822`                                                                                    |

## Locations

- `articles/core-theses-registry.qmd` (lines 18)
- `articles/upstreamdrift-humanoid-balance.qmd`
- `articles/upstreamdrift-learning-analytics.qmd` (lines 22)
- `articles/upstreamdrift-physics-models.qmd` (lines 3)
- `articles/upstreamdrift-whole-body-control.qmd` (lines 22)
- `config/maturity.yml`
- `src/tools/utils/evidence_ladder.py` (lines 108-130, 115-117)

## Problem

The evidence ladder defines `qualified-simulation` as "A multibody simulation that passed numerical checks
under declared parameters". The validator checks only rungs that need measured data, so any page can declare
this rung with nothing behind it. Eight pages do; five of them are code inventories or registries that contain
no simulation, and one documents a known defect in the code it describes.

## Evidence

`src/tools/utils/evidence_ladder.py:115-117`:

```python
raw = fm.get("evidence-rung")
if raw is None or not load_evidence_ladder().requires_measured_data(str(raw)):
    return []
```

Pages declaring `evidence-rung: "qualified-simulation"`: `core-theses-registry`, `shot-pattern-analysis`,
`theory-part5`, `upstreamdrift-humanoid-balance`, `upstreamdrift-learning-analytics`,
`upstreamdrift-physics-models`, `upstreamdrift-whole-body-control`, `zero-torque-counterfactual`. None has an
executable cell (`grep -c '^```{python'` = 0 for all eight).

`articles/upstreamdrift-whole-body-control.qmd:22` declares the rung; `:29` opens a warning titled "Pending
Fix for Contact Torques and Hierarchy" that says hierarchical levels on current `main` are visited in an order
that disagrees with the documentation. `articles/upstreamdrift-physics-models.qmd:3` describes itself as
"Pinned UpstreamDrift physics defaults … with site–code mismatch flags."

## Why It Is Wrong

The rung label is rendered to readers by `scripts/filters/caveats-block.lua:117`. A page that inventories
defaults of another repository, or lists claims, has not "passed numerical checks under declared parameters".
The label is the site's own definition of evidence strength, applied where the definition is not met.

## Impact

Readers see a higher evidence rung than a reference page warrants; for the whole-body-control page the label
sits above a statement that the described controller is currently wrong.

## Fix Specification

1. In `config/maturity.yml` add `requires_simulation_record: true` to `qualified-simulation`. Add a front-matter key `simulation-record` whose value is a repository path to a test node id or a results file with a recorded command and commit.
2. Extend `check_evidence_rung` to return an error when the rung requires a simulation record and the key is missing, the path does not exist, or (for a test node id) the id is not found by `pytest --collect-only`.
3. Re-label: the four `upstreamdrift-*` pages and `core-theses-registry` have no simulation; give them no `evidence-rung` (the key is optional) or add a new rung `implementation-reference` defined as "describes code at a pinned commit; no result is asserted". For `shot-pattern-analysis`, `theory-part5`, `zero-torque-counterfactual`, point `simulation-record` at the test that produces their numbers, or downgrade to `manufactured-fixture`/`mathematical-identity`.
4. Do not satisfy the new check by pointing at a test that does not compute the page's results.

## Tests to Add

- `tests/test_evidence_ladder.py`: `qualified-simulation` without `simulation-record` fails; with a non-existent path fails; with a valid node id passes.
- A repository scan test that every page with this rung has a resolving record.

## Acceptance Criteria

- [ ] No page declares `qualified-simulation` without a resolving `simulation-record`
- [ ] The five inventory/registry pages no longer render a simulation rung
- [ ] `pages/how-to-read.qmd` ladder text matches the new rule

## Size and Dependencies

S–M. Independent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
