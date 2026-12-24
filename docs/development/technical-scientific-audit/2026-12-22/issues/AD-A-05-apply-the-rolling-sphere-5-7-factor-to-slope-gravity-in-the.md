# AD-A-05: Apply the Rolling-Sphere 5/7 Factor to Slope Gravity in the Putting Simulator

| Field                    | Value                                                                                               |
| ------------------------ | --------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-A-05`                                                                                           |
| Severity                 | Medium                                                                                              |
| Category                 | scientific-accuracy                                                                                 |
| Auditor Confidence       | Confirmed-Reproduced                                                                                |
| Independent Verification | Not independently re-verified                                                                       |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel                                               |
| Suggested Issue Template | correction                                                                                          |
| Suggested Labels         | `content-correction`, `needs-verification`                                                          |
| Size                     | S                                                                                                   |
| Suggested Assignee       | Low-level agent                                                                                     |
| Wave                     | 2                                                                                                   |
| Depends On               | None                                                                                                |
| Related                  | None                                                                                                |
| Shares Files With        | `AD-M-52`                                                                                           |
| Owner Decision Needed    | No                                                                                                  |
| Prior Coverage           | none in the prior reviews; AD-F-06 concerns the text about UpstreamDrift's simulator, not this code |
| Baseline Commit          | `d3e1c0dd8822`                                                                                      |

## Locations

- `src/golf_simulation/putting.py` (lines 324, 341-342)
- `tests/test_golf_simulation/test_putting.py` (lines 155-164)

## Problem

The simulator adds full `g` times slope to a deceleration calibrated from the Stimpmeter. A rolling ball accelerates down a slope at only 5/7 of that, because part of the work goes into rotation. Break and slope effects are 1.4 times too large. A test pins the wrong value.

## Evidence

`src/golf_simulation/putting.py:341-342`:

```python
        grav_ax = -GRAVITY_M_S2 * slope_x
        grav_ay = -GRAVITY_M_S2 * slope_y
```

`../evidence/AD-A/putting_slope.py.txt`:

```text
  coefficient of g*sin(theta): 5/7  (code uses 1)
 putt 4 m, 2% cross slope, stimp 11: code break -0.428 m | (5/7) law -0.306 m | full-g check -0.427 m | ratio code/(5/7)=1.40
 putt 8 m, 2% cross slope, stimp 11: code break -0.855 m | (5/7) law -0.611 m | full-g check -0.855 m | ratio code/(5/7)=1.40
ball-at-rest breakaway slope: code 0.0509 ; with (5/7) g 0.0713
```

## Why It Is Wrong

For a sphere with `I = (2/5) m r²` rolling without slip, `(1 + 2/5) a = g sin θ − τ/(m r)`, so `a = (5/7) g sin θ − (5/7) τ/(m r)`. The Stimpmeter measures the second term **including** its 5/7, so only the slope term still needs the factor. The site says so itself, at `articles/putting-roll-models.qmd:233`: "The factor $1/(1+\alpha)$ is $5/7$ for the ideal sphere."

## Impact

An 8 m putt across a 2 % slope breaks 24 cm too far, more than two hole diameters. `SPEC.md:135` lists the putting simulation as complete.

## Fix Specification

1. Add `ROLLING_SPHERE_SLOPE_FACTOR = 5.0 / 7.0` near the top of `putting.py`, with a one-line derivation in the comment.
2. Multiply both slope terms at lines 341–342 by it, and the comparison at line 324.
3. Correct the docstring at line 313 to `(5/7) * g * |grad z| <= deceleration`.
4. Do **not** scale the Stimpmeter deceleration; that would count the factor twice.
5. Update the comment and expected value in `test_ball_at_rest_on_steep_slope_rolls_downhill`.

## Tests to Add

In `tests/test_golf_simulation/test_putting.py`:

- Correct the existing test: slope 0.10, Stimpmeter 10, 1 s from rest → −0.0757 m (abs 0.005). Derivation: `(5/7)(9.81)(0.10) − 0.5494 = 0.1513 m/s²`, halved.
- `test_cross_slope_break_uses_rolling_factor`: 4 m putt, 2 % cross slope, Stimpmeter 11, set up as in `../evidence/AD-A/putting_slope.py.txt` → −0.306 m (abs 0.01).
- `test_ball_rests_below_breakaway_slope`: Stimpmeter 11, slope 0.06 → the ball stays at rest. The shipped code lets it roll.

## Acceptance Criteria

- [ ] The three tests pass.
- [ ] The uphill roll-back and gentle-slope tests pass unchanged.

## Size and Dependencies

S. None.

## Reproduction Scripts

- [`putting_slope.py.txt`](../evidence/AD-A/putting_slope.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
