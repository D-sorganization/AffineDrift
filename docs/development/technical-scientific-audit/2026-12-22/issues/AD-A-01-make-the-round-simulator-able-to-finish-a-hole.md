# AD-A-01: Make the Round Simulator Able to Finish a Hole

| Field                    | Value                                                 |
| ------------------------ | ----------------------------------------------------- |
| Audit ID                 | `AD-A-01`                                             |
| Severity                 | Medium                                                |
| Category                 | scientific-accuracy                                   |
| Auditor Confidence       | Confirmed-Reproduced                                  |
| Independent Verification | Confirmed by independent verifier                     |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel |
| Suggested Issue Template | correction                                            |
| Suggested Labels         | `content-correction`, `needs-verification`            |
| Size                     | M                                                     |
| Suggested Assignee       | Low-level agent                                       |
| Wave                     | 2                                                     |
| Depends On               | `AD-A-04`                                             |
| Related                  | None                                                  |
| Shares Files With        | `AD-A-04`                                             |
| Owner Decision Needed    | No                                                    |
| Prior Coverage           | none                                                  |
| Baseline Commit          | `d3e1c0dd8822`                                        |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

Re-run by the audit lead with a new script and three other seeds on the shipped championship course: scores 173, 180 and 173 against par 72, with 17, 18 and 17 of 18 holes stopped at the ten-stroke cap. **Severity lowered from High:** a search found no page, article or script that uses `RoundSimulator`; the callers are tests, the wheel smoke test and the API reference. It stays Medium because the class has no other purpose and every default result is wrong. The turf restitution formula in step 3 comes from memory; do not commit it without a source. Do AD-A-04 and AD-A-05 first, because both change the shot and putt distances that this fix is tuned against.

## Locations

- `src/golf_simulation/clubs.py` (lines 277-280)
- `src/golf_simulation/round_simulator.py` (lines 217-249, 251-269, 386, 418)
- `src/golf_simulation/terrain.py` (lines 116, 146-153, 65-74)
- `tests/test_golf_simulation/test_round_simulator.py` (lines 61-69)

## Problem

With the default ball flight and course, `RoundSimulator` abandons almost every hole at the ten-stroke cap. The score is then returned as if the hole had been completed. Four causes act together:

1. The bounce uses one constant restitution (0.50–0.60 on green and fairway) whatever the impact speed, and ignores backspin.
2. One coefficient serves as both impact friction and rolling resistance.
3. The club is chosen by matching distance to the pin with **carry**, with no allowance for run.
4. Every approach is a full swing, so the shortest possible shot carries about 67 yards.

## Evidence

`src/golf_simulation/terrain.py:146-153`:

```python
    post_v_normal = -terrain_props.coefficient_of_restitution * normal_velocity
    post_v_tangential = _apply_surface_friction(
        tangential_velocity,
        normal_magnitude,
        terrain_props.friction_coefficient,
    )
    post_velocity = post_v_normal + post_v_tangential
    post_spin = spin * terrain_props.spin_retention
```

`../evidence/AD-A/golf_round.py.txt`, six seeded championship rounds:

```text
total scores (par 72): [173, 172, 180, 172, 180, 180] mean 176.16666666666666
holes holed out: 3  holes abandoned at MAX_STROKES (ball not in hole): 105 of 108
  Driver          from  415.00 yd to pin ->   47.28 yd to pin (fairway) shot  368.3 yd
  Lob Wedge       from   47.28 yd to pin ->   47.84 yd to pin (deep_rough) shot   95.1 yd
  Lob Wedge       from   47.84 yd to pin ->   99.04 yd to pin (fairway) shot  146.8 yd
```

`../evidence/AD-A/golf_rollout.py.txt`, nominal launch, total distance on an all-fairway and an all-green surface:

```text
club             table   carry v_land_h v_land_z fairway total green total
Driver             230   204.9    16.54   -16.21         368.2       438.1
Pitching Wedge     120   115.2    14.22   -16.64         236.4       287.1
Lob Wedge           70    67.1    12.86   -13.78         166.3       207.9
```

`../evidence/AD-A/golf_round_proto.py.txt`, a prototype outside the repository, two rounds per row:

```text
shipped                                                        scores [173, 172]  holed 2/36
new bounce only                                                scores [161, 164]  holed 6/36
new bounce + club chosen on carry+run                          scores [100, 72]  holed 30/36
new bounce + carry+run + partial swings                        scores [70, 67]  holed 36/36
shipped bounce + carry+run + partial swings                    scores [109, 102]  holed 26/36
```

## Why It Is Wrong

A pitching wedge landing at about 50° with 8500 rpm of backspin does not run 121 yards on a fairway or 172 yards on a green. Turf restitution falls as normal impact speed rises, and backspin gives the contact point a forward slip velocity, so friction opposes the horizontal motion. For a ball with `I = (2/5) m r²` the tangential impulse per unit mass is `min(μ(1+e)|v_n|, (2/7)|s|)`, where `s` is the slip velocity including the `ω × r` term. The shipped code has no spin term.

The score is also wrong as a record. `HoleResult` (`src/golf_simulation/round_simulator.py:77-92`) has no field that says whether the ball was holed.

## Impact

Every score and shot sequence from the default simulator is meaningless. The tests do not detect it: the round tests use an injected fast flight double and assert only that scores are positive and at most the cap.

## Fix Specification

1. In `terrain.py`, add two fields to `TerrainProperties`: `impact_friction: float` and `restitution_scale: float`. Keep `friction_coefficient` as **rolling** resistance only and correct its description at line 40.
2. Replace the body of `compute_bounce`. Let `n` be the surface normal, `v_n = v·n`, `v_t = v − v_n n`, `r = 0.02135` m (import the existing ball radius, do not add a literal).
   - `e = restitution_scale · e(|v_n|)`, with `e` decreasing in speed.
   - `s = v_t + ω × (−r n)`; if `|s| < 1e-12`, apply no tangential impulse.
   - `j = min(impact_friction·(1+e)·|v_n|, (2/7)·|s|)`; `Δv = −j s/|s|`.
   - `v' = v_t + Δv − e v_n n`; `ω' = ω + ((−r n) × Δv) / (0.4 r²)`.
3. For `e(v)`, the prototype used `0.510 − 0.0375 v + 0.000903 v²` for `v ≤ 20 m/s` and 0.120 above, recalled from A. R. Penner's paper on the run of a golf ball. **This source was not checked.** Look up and cite it, or another measured source, before committing the numbers.
4. Set `impact_friction` per terrain from a cited source. The prototype used 0.40 everywhere; that is a placeholder.
5. Remove `spin_retention` from the bounce, because spin now follows from the impulse.
6. In `_select_shot_type`, choose the club by expected **total** distance (carry plus run on the current terrain). Compute this once per simulator with the simulator's own flight and rollout, and cache it.
7. When the target is shorter than the chosen club's total distance, scale ball speed by `sqrt(target / total)`, with a floor on the target of 3 yards.
8. Add `holed: bool` to `HoleResult`, set only where line 239 currently detects a holed ball. In round output, count unfinished holes separately.
9. Do **not** raise `MAX_STROKES_PER_HOLE`, enlarge the hole, or add a rule that picks the ball up. Do not tune terrain numbers until scores look right.
10. Known limit: with the prototype the driver still runs 71.6 yards on fairway after a 204.9-yard carry, which looks long. Do rolling resistance and AD-A-04 against sourced run distances as part of step 4.

## Tests to Add

In `tests/test_golf_simulation/test_terrain.py`:

- `test_bounce_sticking_limit`: `v = (1, 0, −10)`, zero spin, `impact_friction = 1.0` → `v'_x = 5/7 = 0.7142857` (abs 1e-12). Source: `(2/7)` rule above.
- `test_bounce_without_friction_keeps_tangential_velocity`: `impact_friction = 0` → `v'_x` unchanged (abs 1e-12).
- `test_backspin_reduces_forward_speed`: same impact with `ω = (0, −890, 0)` rad/s and with zero spin → the spinning case has strictly smaller `v'_x`.
- `test_bounce_never_adds_energy`: 500 seeded random impacts → `½v² + ½(0.4r²)ω²` does not increase (abs 1e-9).

In `tests/test_golf_simulation/test_round_simulator.py`, with the **real** `BallFlightDynamics`, marked slow:

- `test_default_rounds_are_completed`: championship course, seeds 0 and 1 → every `HoleResult.holed` is true for at least 34 of 36 holes. Source: 36/36 in the prototype, with a margin of two.
- `test_unfinished_hole_is_flagged`: a simulator whose shots never move the ball → `holed is False`.

## Acceptance Criteria

- [ ] All six tests pass, with the real flight model in the round test.
- [ ] Re-running `../evidence/AD-A/golf_rollout.py.txt` shows wedge run on green far below the shipped +172 yards, and the PR quotes the sourced run distances it is compared with.
- [ ] Every new coefficient carries a checked citation or is labelled illustrative.
- [ ] `HoleResult.holed` exists and unfinished holes are reported.

## Size and Dependencies

M. Independent, but do AD-A-04 first or in the same series, because landing speed and angle depend on the flight model.

## Reproduction Scripts

- [`golf_rollout.py.txt`](../evidence/AD-A/golf_rollout.py.txt)
- [`golf_round.py.txt`](../evidence/AD-A/golf_round.py.txt)
- [`golf_round_proto.py.txt`](../evidence/AD-A/golf_round_proto.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
