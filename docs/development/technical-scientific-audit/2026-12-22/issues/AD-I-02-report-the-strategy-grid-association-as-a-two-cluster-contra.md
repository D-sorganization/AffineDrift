# AD-I-02: Report the Strategy-Grid Association as a Two-Cluster Contrast and Correct the Duplicate-Row Explanation

| Field                    | Value                                                                                                                                                                                                                   |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-I-02`                                                                                                                                                                                                               |
| Severity                 | Medium                                                                                                                                                                                                                  |
| Category                 | scientific-accuracy                                                                                                                                                                                                     |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                                                                                    |
| Independent Verification | Not independently re-verified                                                                                                                                                                                           |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning                                                                                                |
| Suggested Issue Template | correction                                                                                                                                                                                                              |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                                                                                              |
| Size                     | S                                                                                                                                                                                                                       |
| Suggested Assignee       | Low-level agent                                                                                                                                                                                                         |
| Wave                     | 2                                                                                                                                                                                                                       |
| Depends On               | None                                                                                                                                                                                                                    |
| Related                  | None                                                                                                                                                                                                                    |
| Shares Files With        | `AD-I-03`, `AD-I-05`, `AD-I-08`, `AD-M-06`                                                                                                                                                                              |
| Owner Decision Needed    | No                                                                                                                                                                                                                      |
| Prior Coverage           | None. The chapter's own caveat ("release velocity and timing are mechanically coupled, the grid is small, and conditioning on valid impact creates selection") is noted; the specific structure below is not disclosed. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                                                                          |

## Locations

- `articles/proximal-distal-energy-transfer.qmd` (lines 452-461, 454-459, 454-461, 469-471)
- `articles/proximal_distal_energy_transfer/chapters/_ch03d_shoulder_velocity_transfer.qmd` (lines 186-199)
- `articles/proximal_distal_energy_transfer/data/claim_adjudication_summary.csv` (lines 245)

## Problem

The article reports a correlation between release-state proximal rate and impact speed (r = −0.692) and says a standardized regression "retains" a negative coefficient (β = −0.514) after including release time, cut time and post-cut torque. In the 26 valid rows the predictor takes only six distinct values, and 22 of the 26 rows sit at two values that are fixed by release time alone. Inside the only release-time stratum with comparable impact times and any predictor variation, the association is positive. Separately, the text says duplicate programs arise because "their proximal-drive cuts occur after impact"; no valid program has a cut after impact.

## Evidence

`articles/proximal-distal-energy-transfer.qmd:454-459`:

> `Among those valid trials, greater` > `proximal-link velocity at release correlates with **lower** impact speed` > `($r=-0.692$) and greater negative grip work ($r=+0.943$). A descriptive` > `standardized regression that includes release time, proximal-drive cut time,` > `and post-cut torque retains a negative release-velocity coefficient` > `($\beta=-0.514$).`

`articles/proximal-distal-energy-transfer.qmd:469-471`:

> `Several nominal programs are identical` > `because their proximal-drive cuts occur after impact; they remain visible for` > `auditability.`

Reproduction: `cd <audit-workdir>/AD-I && ../../../../venv/bin/python strategy_grid_robust.py` (imports `../evidence/AD-I/strategy_grid.py.txt`, which first reproduces every printed statistic). Output:

```
all 26 valid rows (article)                 n=26 distinct release-rate values=6 r(w,speed)=-0.692 beta_w=-0.514 rank=5 cond=3.5
deduplicated distinct trajectories          n=20 distinct release-rate values=6 r(w,speed)=-0.701 beta_w=-0.569 rank=5 cond=3.6
excluding the two t_imp>0.8 s rows          n=24 distinct release-rate values=4 r(w,speed)=-0.627 beta_w=-0.229 rank=5 cond=14.5
release=0.10: n=12 release-rate values=[6.126] speed range 26.21-38.85 (release rate constant -> no within-release-time variation)
release=0.14: n=12 release-rate values=[7.772, 8.228, 8.685] speed range 23.84-31.87 r(w,speed)=+0.592
release-rate value counts: [(6.126, 12), (7.772, 1), (8.228, 1), (8.685, 10), (9.09, 1), (9.349, 1)]
valid rows by release time: [(0.1, 12), (0.14, 12), (0.22, 1), (0.26, 1)]
max cut time = 0.30 s; min valid impact time = 0.3493 s
rows with post-cut torque == 60 (cut is a no-op): 8
```

## Why It Is Wrong

Every program is identical before the earliest cut (0.12 s), so all twelve rows released at 0.10 s share one release rate (6.126 rad/s) while their impact speeds span 26.2–38.9 m/s. The release rate is therefore not an independent variable in this design; the pooled r compares the 0.10 s cluster with the 0.14 s cluster. With release time in the regression, release rate is separated from release time only by two rows at release 0.14 s whose rate differs because the cut preceded release (cut 0.12 s, post-cut 0 and 30 N·m), and by the nonlinearity of rate against release time across clusters, which rests on two slow rows that reach club vertical only at 0.816 s and 0.834 s with speeds of 19–21 m/s. Dropping those two rows moves β from −0.514 to −0.229 and the condition number from 3.5 to 14.5. Within the 0.14 s stratum the sign is positive (+0.592), because a higher post-cut torque raises both the release rate and the impact speed. The duplicate rows exist because a post-cut torque of 60 N·m equals the pre-cut torque (`build_controls` in UpstreamDrift `shoulder_velocity_strategy_search.py:106-110`), making the cut a no-op: 8 rows collapse to 2 trajectories. The largest cut time (0.30 s) is earlier than the earliest valid impact (0.3493 s).

The article's conclusion survives: a single pair suffices as a counterexample to "a higher proximal rate at release is sufficient" (release 0.10 s, 6.13 rad/s, 38.9 m/s against release 0.14 s, 8.69 rad/s, 31.9 m/s, same shoulder program). The statistics do not add to that pair what the wording implies.

## Impact

Readers are given a partial-regression result as if release rate had been separated from release time. It has not; the only within-stratum evidence points the other way. PD-CLAIM-086 ("adverse descriptive speed and braking associations after a declared regression") inherits the overstatement. The incorrect duplicate explanation misdescribes the design.

## Fix Specification

1. In `articles/proximal-distal-energy-transfer.qmd:454-461`, replace the passage from "Among those valid trials" through "is sufficient." with:
   "Among those valid trials the release-state proximal rate takes only six distinct values, and 22 of the 26 rows sit at two of them (6.13 rad/s for every program released at 0.10 s, 8.69 rad/s for most released at 0.14 s), because all programs are identical before the first cut. The pooled association with impact speed ($r=-0.692$) is therefore a contrast between release times, not an independent effect of release rate; within the 0.14 s release stratum the association is positive ($r=+0.59$, three distinct rates). The grid supplies a counterexample, not an estimate: releasing at 0.14 s with a proximal rate of 8.69 rad/s gives 31.9 m/s, while releasing the same shoulder program at 0.10 s with 6.13 rad/s gives 38.9 m/s. Waiting for a higher proximal-link rate is not sufficient in this model."
2. Make the equivalent edit in `_ch03d_shoulder_velocity_transfer.qmd:186-199`; delete "the release-velocity coefficient remains negative ($\beta=-0.514$)" or keep it with the added sentence "the coefficient depends on two high-leverage programs that reach club vertical only after 0.8 s; it falls to −0.23 when they are excluded."
3. Replace "because their proximal-drive cuts occur after impact" (`proximal-distal-energy-transfer.qmd:470` and `_ch03d:281`) with "because a post-cut torque of 60 N m equals the pre-cut torque, so the cut is a no-op (8 nominal rows are 2 distinct trajectories)."
4. Update PD-CLAIM-086 in the UpstreamDrift claim ledger (source of `claim_adjudication_summary.csv:245`) to "counterexample pair plus pooled descriptive contrast; release rate not separable from release time in this grid", then re-project. Because the monograph chapters are imported from UpstreamDrift (`source_manifest.json`), make the text change upstream first and re-pin.
5. Optional design repair upstream: add release times that fall after the earliest cut (for example cut at 0.06 s) so release rate varies within each release-time stratum, and report the within-stratum associations.
6. Do **not** remove the 26-row table or the valid/invalid accounting, and do not relabel the grid as a sample with confidence intervals.

## Tests to Add

- In UpstreamDrift, a unit test for the strategy-search summary asserting that the number of distinct release-rate values and the per-release-time counts are emitted alongside r and β, and that a design in which the predictor is constant within the modal stratum sets a `predictor_confounded_with_release_time: true` flag.
- In AffineDrift, extend the numeric-claims check (`scripts/pde_monograph_numerical_claims.py`) so that the prose cannot cite β without the accompanying identifiability note.

## Acceptance Criteria

- [ ] Neither file says the regression "retains" or "remains" negative without the leverage qualification.
- [ ] The duplicate-row explanation names the 60 N·m no-op, not a cut after impact.
- [ ] The counterexample pair is stated with both release rates and both speeds.
- [ ] PD-CLAIM-086 wording matches.

## Size and Dependencies

S (text), M if the optional grid redesign is done. Upstream text change must precede the AffineDrift re-projection.

## Reproduction Scripts

- [`strategy_grid.py.txt`](../evidence/AD-I/strategy_grid.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
