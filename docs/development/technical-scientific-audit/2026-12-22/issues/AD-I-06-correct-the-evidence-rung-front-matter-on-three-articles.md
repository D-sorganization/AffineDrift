# AD-I-06: Correct the `evidence-rung` Front Matter on Three Articles

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-I-06`                                                                                                                |
| Severity                 | Medium                                                                                                                   |
| Category                 | docs-vs-code                                                                                                             |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning |
| Suggested Issue Template | Bug report                                                                                                               |
| Suggested Labels         | `bug`                                                                                                                    |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 2                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | `AD-I-01`                                                                                                                |
| Shares Files With        | `AD-G-05`, `AD-I-01`, `AD-I-07`, `AD-I-09`, `AD-I-10`, `AD-J-11`, `AD-L-06`                                              |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | None.                                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/biological-credit-assignment-golf-swing-retraining.qmd` (lines 16)
- `articles/same-motion-different-muscles/same-motion-different-muscles.qmd` (lines 15)
- `articles/wrist-universal-joint.qmd` (lines 20)
- `config/maturity.yml` (lines 88-91, 88-99)
- `pages/how-to-read.qmd`
- `scripts/filters/caveats-block.lua`
- `scripts/filters/golfers-coaches.lua`
- `src/tools/caveats_block.py`
- `src/tools/utils/evidence_ladder.py`
- `src/tools/utils/frontmatter_schema.py`
- `tests/test_evidence_ladder.py`

## Problem

Three articles declare `evidence-rung: "mathematical-identity"`, defined as following from the equations "by algebra alone … with no data involved". None of them fits. The wrist article's own callout names a different rung.

## Evidence

`config/maturity.yml:88-91`:

> `- key: mathematical-identity` > `label: "Mathematical identity"` > `definition: "Follows from the stated equations of motion by algebra alone; checked for correctness and units, with no data involved."`

`articles/wrist-universal-joint.qmd:20`: `evidence-rung: "mathematical-identity"`; the same file at `:632`: "The evidence sits at the `manufactured-fixture` rung." The article also reports 60 s numerical integrations and a MuJoCo 3.3.4 forward comparison.

`same-motion-different-muscles.qmd:15` and `biological-credit-assignment-golf-swing-retraining.qmd:16` carry the same rung. The first reports benchmark statistics from an external preprint (r = 0.89, 0.76, 0.40; RMSE values); the second is a literature synthesis with practice recommendations.

The rung is consumed by `scripts/filters/golfers-coaches.lua`, `scripts/filters/caveats-block.lua`, `src/tools/caveats_block.py` and `src/tools/utils/evidence_ladder.py`, and validated only for membership by `src/tools/utils/frontmatter_schema.py`.

## Why It Is Wrong

The rung is a reader-facing statement of what kind of evidence backs the page. A literature synthesis about cerebellar learning and practice design is not an algebraic identity, and a numerical benchmark is by the repository's own definition `manufactured-fixture` at best (and only once it is reproducible; see AD-I-01). The MuJoCo section would be `qualified-simulation` only if it "passed numerical checks under declared parameters" in a committed run.

## Impact

Rendered caveat and audience boxes present the lowest-risk rung ("checked for correctness and units") for content that depends on unarchived simulations or on third-party empirical literature.

## Fix Specification

1. `articles/wrist-universal-joint.qmd:20`: set `evidence-rung: "manufactured-fixture"`. If the schema permits per-section rungs, mark the kinematic derivations `mathematical-identity` and the numerical companion `manufactured-fixture`.
2. For the two drafts, the ladder has no rung for literature synthesis. Either add a key to `config/maturity.yml` (for example `literature-synthesis`, definition "Summarizes published studies; no project computation or data; claims are only as strong as the cited sources", `requires_measured_data: false`) and use it, or remove the `evidence-rung` field from both drafts if the schema allows omission. Adding a rung requires updating `pages/how-to-read.qmd#evidence-ladder`, `src/tools/utils/evidence_ladder.py` and `tests/test_evidence_ladder.py`.
3. Add a schema rule: an article whose body contains the literal rung name in a "The evidence sits at the `…` rung" sentence must declare the same rung in front matter. Normalize whitespace first; in the wrist article the sentence wraps across lines 631–632.
4. Do **not** promote any of the three to `qualified-simulation`.

## Tests to Add

- `tests/test_article_front_matter_schema.py`: parametrized test that, for every article containing "evidence sits at the `X` rung", front-matter `evidence-rung == X`.
- If a new rung is added: ordering and rendering tests in `tests/test_evidence_ladder.py`.

## Acceptance Criteria

- [ ] The wrist article's front matter and callout name the same rung.
- [ ] Neither draft is labeled `mathematical-identity`.
- [ ] The consistency test fails on the current wrist article and passes after the fix.

## Size and Dependencies

S, or M if a new rung is added. Land with AD-I-01.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
