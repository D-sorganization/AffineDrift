# AD-J-13: Correct Five Small Statements on the Learning, Software, Model and Engine Pages

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-13`                                                                                                                          |
| Severity                 | Medium                                                                                                                             |
| Category                 | docs-vs-code                                                                                                                       |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                      |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency              |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | S                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                    |
| Wave                     | 2                                                                                                                                  |
| Depends On               | None                                                                                                                               |
| Related                  | None                                                                                                                               |
| Shares Files With        | `AD-M-06`                                                                                                                          |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | overlaps CAT-01 and CAT-02 (still present); the on-ramp ZVCF wording was noted as an additional locus; the engine-page item is new |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Locations

- `NOTATION.md`
- `data/companion/acquisition.json` (lines 17)
- `models/models.qmd` (lines 161)
- `models/programming/programs.qmd` (lines 12-16)
- `pages/upstreamdrift-engine-protocol.qmd` (lines 38-39)
- `pyproject.toml` (lines 33)
- `resources/on-ramp-paths.qmd` (lines 143-144, 57)
- `resources/resources-software.qmd` (lines 223)

## Problem

Five independent one-line statements are wrong or incomplete. Each is too small for its own pull request.

## Evidence

1. `on-ramp-paths.qmd:57`: "ZVCF only re-evaluates the model once at a single velocity-reset state". `NOTATION.md`
   defines canonical ZVCF (`zvcf/2`) as the control increment at the same achieved state; the zero-velocity evaluation is `zvbl/1`.
2. `on-ramp-paths.qmd:143-144`: the question asks which column shows "whether its output is more than exploratory";
   the answer is "The Maturity column (`stable` / `beta` / `experimental`)". The directory's Authority Boundary
   (`models/programming/programs.qmd:12-16`) says the inventory does not establish experimental validation.
3. `resources-software.qmd:223`: SwingNet "detects eight key events in golf swings at an average rate of 76.1%, with
   six out of eight events detected at 91.8%". No metric is named. The prior review found that the authors' code uses
   percentage of correct events within a tolerance, and that their published checkpoint scores 71.5 %. I did not re-fetch that repository.
4. `models/models.qmd:161`: "(installed 2026-11-11)". `data/companion/acquisition.json:17` has `"fetched_on": "2026-11-12"`, as does the freshness page.
5. `upstreamdrift-engine-protocol.qmd:38-39`: the examples "ran with MuJoCo 3.3.4". At the page's pin,
   `pyproject.toml:33` requires `mujoco>=3.6.0,<4.0.0`, and the page's own dependency table says so.

## Why It Is Wrong

1. A velocity reset with gravity retained gives the baseline, not the control component. 2. Software maturity describes
   interface stability, not scientific support. 3. A percentage without its criterion is not a reproducible result.
2. The date disagrees with the acquisition record. 5. The recorded environment does not satisfy the package's declared
   requirement. The numbers themselves are sound: this audit reproduced them with MuJoCo 4.2.0 (also outside the range).

## Impact

Low individually. Items 1 and 2 are self-check answers, so learners are taught the wrong rule.

## Fix Specification

1. `on-ramp-paths.qmd:57`, last sentence: "ZVCF evaluates the control contribution `M(q)⁻¹τ` at that same state, so it
   describes one instant, not a continuation." Reword the question if Theory Part 2 uses different text.
2. `:143`: ask "which column tells you how mature the software interface is, and what does the Authority Boundary note
   say the inventory does not establish?" Append to the answer: "Maturity says nothing about scientific validation."
3. `resources-software.qmd:223`: "In the GolfDB paper SwingNet reports 76.1% average PCE (percentage of correct
   events: predicted frame within a tolerance scaled to the swing's address-to-impact length) over eight events, and
   91.8% over six of them." Add that the authors' downloadable checkpoint reports 71.5 %. Confirm both numbers against
   the paper and the repository README first, and change "making it suitable for" to "intended for" mobile use.
4. `models.qmd:161`: change the date to 2026-11-12.
5. `upstreamdrift-engine-protocol.qmd:38-39`: re-run the three examples with a MuJoCo version in `>=3.6.0,<4.0.0` at
   the pinned commit and record the version and date. Do not edit the version number without a run.

## Tests to Add

- `tests/test_on_ramp_paths.py::test_zvcf_answer_is_not_velocity_reset` — the page does not contain `velocity-reset`.
- `tests/test_on_ramp_paths.py::test_maturity_answer_disclaims_validation` — the answer that contains
  `Maturity column` also contains `scientific validation`.
- `tests/test_programming_companion_consumer.py::test_models_page_install_date` — the date after `installed` in
  `models/models.qmd` equals `fetched_on` in `acquisition.json`. Fails today.

## Acceptance Criteria

- [ ] All five statements are corrected; item 5 is backed by a recorded run.
- [ ] The three tests pass.

## Size and Dependencies

S (< 40 page lines, about 30 of tests). Items are independent.

## Merged Report AD-M-22: Stop Teaching That Software Maturity Shows Scientific Status

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-22)

The self-check asks which column tells the reader whether a program's output is more than exploratory and answers
"The Maturity column". Maturity describes software stability; every record is scientifically unqualified.

### Evidence (AD-M-22)

`resources/on-ramp-paths.qmd:143-144`: "which column tells you whether its output is more than exploratory … **Answer:**
The Maturity column (`stable` / `beta` / `experimental`)".
`models/programming/programs.qmd:12-16` (Authority Boundary): "**This does not establish** experimental validation
or clinical applicability." The upstream manifest records `scientific_qualification: unqualified`.

### Fix Specification (AD-M-22)

1. Change the question to: "does any column tell you that a program's output is scientifically validated, and what does the Authority Boundary note say?"
2. Change the answer to: "No. The Maturity column (`stable` / `beta` / `experimental`) describes software stability only. The Authority Boundary note says the inventory does not establish experimental validation or clinical applicability."

### Tests to Add (AD-M-22)

- `tests/test_on_ramp_self_checks.py::test_maturity_is_not_scientific_status`: the answer block contains "software stability only" and starts with "No."

### Acceptance Criteria (AD-M-22)

- [ ] No self-check answer equates maturity with evidence status.

## Merged Report AD-M-23: Name the Metric and Conditions Behind the SwingNet Percentages

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-23)

The entry reports "an average rate of 76.1%" and "91.8%" without naming the metric, tolerance or data, and then
calls the model suitable for in-the-field use.

### Evidence (AD-M-23)

`resources/resources-software.qmd:223`: "SwingNet detects eight key events in golf swings at an average rate of
76.1%, with six out of eight events detected at 91.8%. The model is computationally efficient, making it suitable
for deployment on mobile devices for in-the-field analysis."
Per the prior review, the figures are Percentage of Correct Events (PCE) on GolfDB cross-validation, where an
event counts as correct within a tolerance that scales with swing duration at 30 frames per second.

### Fix Specification (AD-M-23)

1. Rewrite the sentence to say: "On the GolfDB test splits the authors report 76.1% Percentage of Correct Events (PCE) averaged over eight events, and 91.8% over six of them; an event counts as correct when the predicted frame is within a tolerance that scales with swing duration."
2. Replace "suitable for deployment on mobile devices for in-the-field analysis" with "small enough to run on a mobile device; field reliability was not evaluated".
3. Verify the tolerance wording against the paper (arXiv 1903.06528) when editing; do not add the author-repository checkpoint number without its own citation.

### Tests to Add (AD-M-23)

- None beyond the existing page checks; a wording test would only restate the edit.

### Acceptance Criteria (AD-M-23)

- [ ] The entry names the metric, the dataset and the tolerance rule, and makes no field-reliability claim.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
