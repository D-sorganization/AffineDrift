# AD-I-05: Show the Hand-Path Drift Share Across Programs and Remove the "Drift-Dominated" Label

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-I-05`                                                                                                                |
| Severity                 | Medium                                                                                                                   |
| Category                 | scientific-accuracy                                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning |
| Suggested Issue Template | correction                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                               |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 2                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | `AD-I-02`, `AD-I-03`                                                                                                     |
| Shares Files With        | `AD-I-02`, `AD-I-03`, `AD-I-08`, `AD-M-06`                                                                               |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | None.                                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/proximal-distal-energy-transfer.qmd` (lines 1190-1199)
- `articles/proximal_distal_companion/chapters/ch10_force_work_motion.qmd` (lines 59-61)
- `articles/proximal_distal_energy_transfer/chapters/_ch03b_hand_path_attribution.qmd` (lines 278-280, 278-287, 335)

## Problem

The hand-path force-work attribution (drift 101.2 %, control −1.2 %) is computed for one trajectory, the grid-selected restrain-then-drive program. The text calls it "the central interpretive point" and says the rows "answer the central inference question directly". For the article's other representative programs on the same model, the control share is positive and large.

## Evidence

`_ch03b_hand_path_attribution.qmd:278-280`:

> `The first two rows answer the central inference question directly. In the` > `double pendulum, the drift contribution is 101.2% of signed force work and the` > `control increment is -1.2%;`

`proximal-distal-energy-transfer.qmd:1441`:

> `- [Passive Distributed Control: Frans Bosch Framework](passive-distributed-control.html) — the motor-control reading of the same drift-dominated dynamics`

against `_ch03b_hand_path_attribution.qmd:335`:

> `The atlas rejects a system-wide label such as “drift dominated.”`

Reproduction (`../evidence/AD-I/dp_energy.py.txt`, same model and estimand, integrating to first valid impact):

| Program                                               | Path (m) | Total (J) | Drift (J) | Control (J) | Control share |
| ----------------------------------------------------- | -------: | --------: | --------: | ----------: | ------------: |
| Restrain 10 then drive 15 at 0.100 s (article's case) |    2.224 |    130.98 |    132.43 |       −1.46 |        −1.1 % |
| Passive wrist (shoulder 60 N·m only)                  |    2.527 |    146.48 |    123.61 |      +22.87 |       +15.6 % |
| Early wrist drive (15 N·m from t = 0)                 |    1.383 |     51.99 |     32.53 |      +19.46 |       +37.4 % |

## Why It Is Wrong

"Control" in this estimand is the same-state contribution of all applied torques, shoulder included. Its sign and size depend on the program: the near-zero net in the selected program comes from an early negative and a later positive contribution that nearly cancel, not from control being mechanically irrelevant to the hand-path force. The text is hedged ("can coexist", "within the declared trajectories") and the atlas rejects a general label, so the claim is not false; a single tuned case is nonetheless given the weight of a result, and the "See Also" line reintroduces the label the monograph rejects.

## Impact

A reader takes away "about 99 % drift" as the model's answer to MacKenzie's hand-path question. On the same model with the simplest program, 16 % of hand-path force-work is same-state control, and with early wrist drive 37 %.

## Fix Specification

1. Add the table above (regenerated upstream with the governed quadrature) below `#tbl-hand-path-attribution` in `proximal-distal-energy-transfer.qmd:1188` and below `#tbl-hand-path-primary-results` in `_ch03b`, including the drive-only@0.200 program.
2. Replace "The first two rows answer the central inference question directly." with "The first two rows show that a large positive hand-path force-work can coexist with a near-zero or negative same-state control contribution. The split is program-specific: on the same double pendulum the control share is +16 % with a passive wrist and +37 % with early wrist drive (cross-reference the table label `tbl-hand-path-program-sensitivity` with Quarto `@` syntax)."
3. In `proximal-distal-energy-transfer.qmd:1190`, replace "demonstrate the central interpretive point" with "illustrate the interpretive point for the selected programs".
4. Replace `:1441` "the same drift-dominated dynamics" with "the same drift and control decomposition".
5. Add one clause to `ch10_force_work_motion.qmd:59-61`: "in the two selected forward cases".
6. Upstream: extend the hand-path attribution snapshot (pinned at `69eb7e9d…`) to all four E1 representative programs.
7. Do **not** average shares across programs into a single figure.

## Tests to Add

- UpstreamDrift: regression test that the hand-path attribution for the passive and early-drive programs satisfies `total = drift + control` within `1e-6 J` and reports a positive control share.

## Acceptance Criteria

- [ ] A program-sensitivity table is present in both files.
- [ ] No text in the slice describes the dynamics as "drift-dominated" without a program qualifier.
- [ ] Companion `ch10` qualifies the statement.

## Size and Dependencies

S (text) plus M upstream for the snapshot. Shares the upstream re-pin with AD-I-02 and AD-I-03.

## Reproduction Scripts

- [`dp_energy.py.txt`](../evidence/AD-I/dp_energy.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
