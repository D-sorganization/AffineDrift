# Option A Eight-Trial Exploratory Report — 2026-12-22

Simulation only. One MuJoCo swing-and-recovery fixture, rad-space state. No participant data and no population claim; Assessment Board sign-off remains required before any public correction-authority claim.

- Study type: exploratory (not confirmatory)
- Trial count: n = 8
- Fixture payload SHA-256: `5cf24ee312282f292fcee47526fd14d96b491c463e701821d495686fef0b558c`
- True-positive rate: 1.000
- False-positive rate: 1.000
- Rad/metre outcome disagreement rate: 0.000
- Median lead-time advantage (correction authority minus baseline): -0.001 s
- Total indeterminate steps: 77

## Per-Trial Results

| Trial | Outcome | Baseline Flag (s) | Correction-Authority Flag (s) | Failure (s) | Baseline Lead (s) | Correction-Authority Lead (s) | Control Effort | Indeterminate Steps |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 0 | recovered | — | 0.213 | — | — | — | 57.048 | 9 |
| 1 | recovered | — | 0.266 | — | — | — | 2.143 | 10 |
| 2 | recovered | — | 0.271 | — | — | — | 3.742 | 10 |
| 3 | recovered | — | 0.269 | — | — | — | 2.470 | 10 |
| 4 | recovered | — | 0.267 | — | — | — | 3.699 | 10 |
| 5 | unrecoverable | 0.180 | 0.147 | 0.349 | 0.169 | 0.202 | 128.458 | 10 |
| 6 | recovered | — | 0.211 | — | — | — | 44.378 | 9 |
| 7 | unrecoverable | 0.095 | 0.129 | 0.349 | 0.254 | 0.220 | 180.899 | 9 |

## Scope

Exploratory only: this report records the eight vendored fixture trials as-is. It is not a confirmatory design, adds no trials, and does not change the separate 10-to-20 IC-family floor (`MIN_IC_COUNT = 10`).
Evidence: `data/humanoid_robotics/option_a/comparison_result_v1.json`, `src/affine_control/option_a_comparison.py`, `src/option_a/eight_trial_exploratory_report.py`.
