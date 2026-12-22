# AD-A-04: Move the Golf-Ball Drag Crisis to a Supported Reynolds Number and Refit Drag With Lift

| Field                    | Value                                                 |
| ------------------------ | ----------------------------------------------------- |
| Audit ID                 | `AD-A-04`                                             |
| Severity                 | Medium                                                |
| Category                 | scientific-accuracy                                   |
| Auditor Confidence       | Confirmed-Reproduced                                  |
| Independent Verification | Not independently re-verified                         |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel |
| Suggested Issue Template | correction                                            |
| Suggested Labels         | `content-correction`, `needs-verification`            |
| Size                     | M                                                     |
| Suggested Assignee       | Low-level agent                                       |
| Wave                     | 2                                                     |
| Depends On               | None                                                  |
| Related                  | `AD-A-01`                                             |
| Shares Files With        | `AD-A-01`                                             |
| Owner Decision Needed    | No                                                    |
| Prior Coverage           | none                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                        |

## Locations

- `src/golf_simulation/ball_flight.py` (lines 152-183, 36-38, 36-39)
- `src/golf_simulation/clubs.py` (lines 189-207)
- `tests/test_golf_simulation/test_ball_flight.py` (lines 85-97)
- `tests/test_golf_simulation/test_clubs.py` (lines 125-145)

## Problem

The drag law puts the transition from sphere-like to golf-ball drag at Reynolds number 1.6e5 with a width of 2.5e4. That is inside the flight range of a real shot. A driver spends much of its flight with a drag coefficient of 0.35–0.45 instead of about 0.25.

## Evidence

`src/golf_simulation/ball_flight.py:36-38`:

```python
GOLF_BALL_ZERO_LIFT_DRAG = 0.47
GOLF_BALL_DRAG_TRANSITION_RE = 1.6e5
GOLF_BALL_DRAG_TRANSITION_WIDTH = 2.5e4
```

`../evidence/AD-A/golf_trackman.py.txt`:

```text
== as shipped Re0=1.6e5 w=2.5e4
  Cd at Re=5e4,7.5e4,1e5,1.5e5,2e5: [0.467, 0.462, 0.45, 0.374, 0.27]
  Driver  published carry  275 yd  model  211.1 yd (-23.2%)  apex pub 32 model  30.7 yd  land pub 38 model 45.9 deg
  7-iron  published carry  172 yd  model  152.6 yd (-11.3%)  apex pub 32 model  36.1 yd  land pub 50 model 50.1 deg
```

The driver and 7-iron rows are the older TrackMan PGA Tour averages, confirmed by web search for ball speed, launch, spin and carry. The driver's reference apex and landing angle were not separately confirmed. The other rows in the script are from memory and are not used as evidence. The model also misses its own club table by 3–12 % (`../evidence/AD-A/golf_carry.py.txt`: driver 204.9 against 230 yards).

## Why It Is Wrong

The repository's own research notes contradict the constant. `content-development/technology-research/aerodynamics-models-gap-register.md:22-26` states that a golf ball "spends its entire flight in **Re ≈ 0.7–2.6 × 10⁵**", above the dimpled-ball drag crisis and "always supercritical". `content-development/technology-research/modern-aerodynamics-dossier.md:88` gives a fall in drag coefficient from 0.5 to 0.2 between Re 5e4 and 7.5e4.

Moving the transition alone is not enough. With the crisis at 6e4 and the rest unchanged, the driver carries +7.3 % and the 7-iron +16.4 %. The late crisis was hiding excess lift.

## Impact

Default carry is short by 11–23 % for the two confirmed reference shots. The existing tests accept a driver carry anywhere from 100 to 350 m, so they cannot detect it.

## Fix Specification

1. Replace the drag law with `Cd = cd0 + cd1·S` above the crisis, where `S = r|ω|/v`, and `Cl = min(a·S^n, cl_max)`.
2. A tested starting point is UpstreamDrift's set, from `src/shared/python/physics/ball_properties.py`: `cd0 = 0.21`, `cd1 = 0.25`, `a = 0.70`, `n = 0.645`. My run used `cl_max = 0.30` and omitted UpstreamDrift's small `S²` drag term. Result: driver 267.2 yards (−2.9 %), 7-iron 175.5 yards (+2.1 %).
3. If a low-speed rise is kept, centre it between Re 5e4 and 7.5e4 and cite the source in the constant's comment.
4. Record source and fitted range for each constant. Refresh the reference carries from a primary source before using them as test values.
5. Recheck `STANDARD_CLUBS` after the change. The column is described as a calibrated carry table, so either the launch rows must reproduce it or the comment must say that they do not.
6. Do **not** move the crisis alone, and do not fit each club separately.

## Tests to Add

In `tests/test_golf_simulation/test_ball_flight.py`:

- `test_drag_is_supercritical_in_flight_range`: zero-spin drag coefficient at Re 1.0e5, 1.5e5 and 2.0e5 → between 0.18 and 0.30. Shipped: 0.450, 0.374, 0.270.
- `test_driver_carry_matches_reference`: 167 mph, 10.9°, 2686 rpm → 275 yards ± 5 %.
- `test_seven_iron_carry_matches_reference`: 120 mph, 16.3°, 7097 rpm → 172 yards ± 5 %.

Replace the 100–350 m assertion at line 97; do not keep it beside the new ones.

## Acceptance Criteria

- [ ] Both carries fall within 5 % with one parameter set.
- [ ] Each constant has a citation and a stated range.
- [ ] The wide carry assertions are gone.

## Size and Dependencies

M. Do before the calibration part of AD-A-01.

## Reproduction Scripts

- [`golf_carry.py.txt`](../evidence/AD-A/golf_carry.py.txt)
- [`golf_trackman.py.txt`](../evidence/AD-A/golf_trackman.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
