# AD-A-09: Stop Presenting Filter Edge Effects as a Property of the Couple in Alpha War Figure 4

| Field                    | Value                                                 |
| ------------------------ | ----------------------------------------------------- |
| Audit ID                 | `AD-A-09`                                             |
| Severity                 | Medium                                                |
| Category                 | numerical-method                                      |
| Auditor Confidence       | Confirmed-Reproduced                                  |
| Independent Verification | Not independently re-verified                         |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel |
| Suggested Issue Template | Bug report                                            |
| Suggested Labels         | `bug`                                                 |
| Size                     | S                                                     |
| Suggested Assignee       | Low-level agent                                       |
| Wave                     | 2                                                     |
| Depends On               | None                                                  |
| Related                  | None                                                  |
| Shares Files With        | None                                                  |
| Owner Decision Needed    | No                                                    |
| Prior Coverage           | none                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                        |

## Locations

- `src/alpha_war/figures.py` (lines 253-265)
- `src/alpha_war/filter_sweep.py` (lines 118-122, 120-122, 139, 61-64)
- `tests/test_alpha_war_fig2_fig4.py` (lines 82-108)

## Problem

Panel (a) plots the couple recovered at the **last sample** of a truncated record, after zero-lag filtering and two numerical derivatives. At that sample the result is dominated by end effects of `filtfilt` and `np.gradient`. The figure presents it as the effect of cutoff frequency on pre-impact truncation. Its callout also compares that sample, at −21 ms, with the full record at 0 ms, which is a different instant.

## Evidence

`src/alpha_war/filter_sweep.py:120-122`:

```python
    filtered = butterworth_zero_lag(theta, cutoff_hz, SAMPLE_RATE_HZ)
    alpha = np.gradient(np.gradient(filtered, dt), dt)
    return np.asarray(INERTIA_KG_M2 * alpha, dtype=float)
```

`../evidence/AD-A/filter_sweep_check2.py.txt` (first two result columns):

```text
boundary sample t=-0.021 s, true couple there = +5.883 N m
cutoff | truncated record @boundary | same sample, full clean record (no edge)
      8 |   -35.736 |    +7.508
     10 |   -52.247 |    +3.403
     30 |  -153.586 |    +2.842
    100 |   +26.066 |    +4.409
```

`../evidence/AD-A/filter_sweep_check.py.txt`:

```text
pure quadratic (true 2nd derivative 3.0): gradient(gradient()) last 4 samples = [3.0, 3.0, 2.25, 1.5] | with edge_order=2 = [3.0, 3.0, 3.0, 3.0]
nominal cutoff 10 Hz: two-pass (filtfilt) -3 dB frequency = 8.022 Hz (ratio 0.8022; Winter factor (2**0.5-1)**0.25 = 0.8022)
```

## Why It Is Wrong

The same filter at the same sample, with data on both sides, gives a value near the truth. The error comes from the record's end, not from the cutoff. Two passes of a second-order Butterworth also move the −3 dB point to 0.802 of the design value, so each frequency on the axis is about 20 % too high as an effective cutoff.

## Impact

A reader would conclude that truncating before impact turns a +5.9 N·m couple into −154 N·m. The figure code is called only from tests today and I found no published page using it. Fix it before it is published.

## Fix Specification

1. In `_cutoff_row`, add `full_record_at_boundary_nm = tau_clean[ctx.end]` and `true_couple_at_boundary_nm = true_tau[ctx.end]`.
2. In panel (a), plot the truncated value and the full-record value at the **same** sample, and draw the true value as a reference line.
3. Title panel (a) as an end-effect demonstration, for example "Same Sample, With and Without Later Data".
4. Rewrite the callout at lines 262–264 so both numbers refer to the boundary sample.
5. Use `edge_order=2` in both `np.gradient` calls. This fixes the derivative edge only; it does not remove the filter edge effect.
6. Divide the design cutoff by `(√2 − 1)^(1/4) = 0.8022` so the labelled value is the effective one, or label the axis "Per-Pass Design Cutoff".
7. Do **not** hide the effect by dropping the last samples without saying so.

## Tests to Add

In `tests/test_alpha_war_fig2_fig4.py`:

- `test_double_gradient_is_exact_for_a_quadratic`: second derivative 3.0 → last four values 3.0 (abs 1e-9). Shipped: 3.0, 3.0, 2.25, 1.5.
- `test_full_record_boundary_value_is_near_truth`: at 30 Hz the full-record value at the boundary is within 5 N·m of 5.883; the truncated value is not.
- `test_effective_cutoff_is_labelled`: the two-pass response at the labelled frequency is −3.01 dB (abs 0.05).

## Acceptance Criteria

- [ ] Both numbers in each callout refer to the same time.
- [ ] The figure names the end effect as the cause.

## Size and Dependencies

S. None.

## Reproduction Scripts

- [`filter_sweep_check.py.txt`](../evidence/AD-A/filter_sweep_check.py.txt)
- [`filter_sweep_check2.py.txt`](../evidence/AD-A/filter_sweep_check2.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
