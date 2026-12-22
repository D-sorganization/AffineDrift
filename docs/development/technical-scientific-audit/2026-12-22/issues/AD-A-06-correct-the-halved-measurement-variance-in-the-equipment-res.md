# AD-A-06: Correct the Halved Measurement Variance in the Equipment-Response Interval (MOD-01)

| Field                    | Value                                                                   |
| ------------------------ | ----------------------------------------------------------------------- |
| Audit ID                 | `AD-A-06`                                                               |
| Severity                 | Medium                                                                  |
| Category                 | scientific-accuracy                                                     |
| Auditor Confidence       | Confirmed-Reproduced                                                    |
| Independent Verification | Not independently re-verified                                           |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel                   |
| Suggested Issue Template | correction                                                              |
| Suggested Labels         | `content-correction`, `needs-verification`                              |
| Size                     | S                                                                       |
| Suggested Assignee       | Low-level agent                                                         |
| Wave                     | 2                                                                       |
| Depends On               | None                                                                    |
| Related                  | None                                                                    |
| Shares Files With        | None                                                                    |
| Owner Decision Needed    | No                                                                      |
| Prior Coverage           | overlaps MOD-01 (2026-12-02), still present; AD-J left it to this slice |
| Baseline Commit          | `d3e1c0dd8822`                                                          |

## Locations

- `models/equipment-individual-response.qmd` (lines 133-141, 135, 135-148)
- `src/affine_control/equipment_response_analysis.py` (lines 259-272, 265-272, 271-272, 288-293)
- `src/affine_control/equipment_response_fixtures.py` (lines 136-166)
- `src/affine_control/equipment_response_protocol.py`

## Problem

The interval for a two-condition contrast uses `2u²/N`, where `N` counts trials of **both** conditions. For independent trial errors the variance is `u²/n_A + u²/n_B`, which is `4u²/N` for equal groups. The code returns half of that, and the published intervals are too narrow by a factor of √2 where the measurement term dominates.

## Evidence

`src/affine_control/equipment_response_analysis.py:271-272`:

```python
    trial_count = len(tuple(row for row in observations if row.participant_id == participant_id))
    return cycle_component + 2.0 * uncertainty**2 / trial_count
```

`../evidence/AD-A/mod01.py.txt`:

```text
P01 trials baseline/target: 15 15  u = 0.08
coded variance 4.266667e-04 exact independent 8.533333e-04 ratio 0.500
Monte Carlo variance 8.536677e-04 ; coverage of coded 95% interval = 0.834
```

## Why It Is Wrong

`Var(ȳ_B − ȳ_A) = Var(ȳ_B) + Var(ȳ_A)` for independent errors. A nominal 95 % interval that covers 83 % of the time is mislabelled. Averaging standard uncertainties before squaring is also wrong when they differ between trials.

## Impact

The published table prints "95% Conditional Interval" values of 1.360 to 1.440 for P01, and the same half-width for P03 and P05. The data are labelled synthetic, but the method is presented as the one a study would use. The error also enters the shrinkage weight at line 290.

## Fix Specification

1. Give `_sampling_variance` the protocol, so it knows the baseline and target conditions and the cycle count.
2. Compute the measurement term as `Σ a_j² u_j²`, where `a_j` is each trial's coefficient in the contrast: `±1/(C · n_{c,condition})` for `C` cycles.
3. State the error model in the docstring and on the page: independent trial errors with known standard uncertainty.
4. Decide and document whether cycle dispersion already contains trial error. Adding both is conservative; say so if it is kept.
5. Regenerate the page table and any trust-ledger evidence bound to these files with `python3 -m scripts.regenerate_claim_audit_evidence`.
6. Do **not** just change 2.0 to 4.0; that fails for unequal groups.

## Tests to Add

In `tests/test_equipment_response_protocol.py`:

- `test_measurement_variance_matches_contrast_propagation`: P01 → half-width 0.0572553 (abs 1e-6), interval 1.3427 to 1.4573 (abs 1e-4).
- `test_unequal_trial_uncertainties`: half of the P01 trials at 0.08 and half at 0.16 → equals `Σ a_j² u_j²` computed in the test.

## Acceptance Criteria

- [ ] Both tests pass and the page table matches the code.
- [ ] The page states the error model.

## Size and Dependencies

S. None.

## Merged Report AD-M-03: Correct the Measurement Variance of the Equipment Contrast

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-03)

The within-person contrast is mean(B) − mean(A). Its measurement variance under independent trial errors is
σ²/n_A + σ²/n_B, but the code adds `2σ²/N_total`, which is half of that when n_A = n_B. Every published
"95% Conditional Interval" whose width is driven by measurement uncertainty is too narrow by √2.

### Evidence (AD-M-03)

`src/affine_control/equipment_response_analysis.py:265-272`:

```python
    cycle_component = variance(effects) / len(effects) if len(effects) > 1 else 0.0
    uncertainty = fmean(
        row.measurement_standard_uncertainty
        for row in observations
        if row.participant_id == participant_id
    )
    trial_count = len(tuple(row for row in observations if row.participant_id == participant_id))
    return cycle_component + 2.0 * uncertainty**2 / trial_count
```

Run today (`../evidence/AD-M/repro_mod01_th06.py.txt`, repository code, stock fixture):

```text
ParticipantResponse(participant_id='P01', status='positive', raw_effect=1.3999999999999986, ...,
                    interval=(1.3595144140876436, 1.4404855859123535), ...)
coded half-width  1.96*sqrt(2*.08^2/30) = 0.04048558591235486
indep half-width  1.96*sqrt(.08^2/15+.08^2/15) = 0.05725526467787336
```

P01 has zero cycle dispersion, so the whole half-width is the measurement term: 0.0405 m/s coded versus
0.0573 m/s correct.

### Fix Specification (AD-M-03)

1. In `_sampling_variance`, split the participant's observations by condition (use the same condition field the cycle-effect code at lines ~240-256 uses for `target` and `baseline`). Compute `n_a`, `n_b`, and per-condition mean-square uncertainties `ua2 = fmean(u**2 for baseline rows)`, `ub2 = fmean(u**2 for target rows)`.
2. Return `cycle_component + ua2 / n_a + ub2 / n_b`. Raise `ValueError` when either count is zero.
3. Add a field to the protocol (`src/affine_control/equipment_response_protocol.py`, near lines 198-209) named `measurement_error_model: Literal["independent-per-trial"] = "independent-per-trial"` and state it in the docstring; reject other values until a covariance model is implemented.
4. Regenerate the table on `models/equipment-individual-response.qmd:135-148` from the evaluator and change the sentence at lines 150-151 to state the independent-error assumption.
5. Update the manufactured fixture expectations in `src/affine_control/equipment_response_fixtures.py:136-166` and their tests. Do not widen any classification threshold to keep the old statuses.

### Tests to Add (AD-M-03)

- `tests/test_equipment_response_analysis.py::test_measurement_only_half_width_matches_independent_errors`: stock fixture, P01; expect `interval[1] - raw_effect == pytest.approx(1.96 * sqrt(0.08**2/15 + 0.08**2/15), rel=1e-12)` = 0.0572552647.
- `::test_unbalanced_design_uses_per_condition_counts`: 10 A and 20 B trials with σ = 0.1; expect measurement variance `0.01/10 + 0.01/20 = 0.0015`.
- `::test_monte_carlo_coverage`: 20,000 simulated participants with independent N(0, 0.08²) errors, 15+15 trials, true effect 1.4; empirical coverage of the 95 % interval within [0.94, 0.96] (seeded).

### Acceptance Criteria (AD-M-03)

- [ ] P01 interval on the stock fixture is `[1.3427447353, 1.4572552647]` to 1e-9.
- [ ] The Monte Carlo coverage test passes; it fails on the current formula (coverage ≈ 0.83).
- [ ] The page table and prose are regenerated and name the error model.
- [ ] No tolerance or threshold was changed to preserve a status.

## Reproduction Scripts

- [`mod01.py.txt`](../evidence/AD-A/mod01.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
