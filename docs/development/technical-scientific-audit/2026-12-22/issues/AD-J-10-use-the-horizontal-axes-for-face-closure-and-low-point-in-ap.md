# AD-J-10: Use the Horizontal Axes for Face Closure and Low Point in Appendix E

| Field                    | Value                                                                                                                 |
| ------------------------ | --------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-J-10`                                                                                                             |
| Severity                 | Medium                                                                                                                |
| Category                 | scientific-accuracy                                                                                                   |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                         |
| Domain                   | [AD-J](../domains/AD-J.md) — Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency |
| Suggested Issue Template | correction                                                                                                            |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                            |
| Size                     | S                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                       |
| Wave                     | 2                                                                                                                     |
| Depends On               | None                                                                                                                  |
| Related                  | None                                                                                                                  |
| Shares Files With        | `AD-B-03`, `AD-F-01`, `AD-F-05`                                                                                       |
| Owner Decision Needed    | No                                                                                                                    |
| Prior Coverage           | overlaps LMM01 (still present, unchanged)                                                                             |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                        |

## Locations

- `articles/Launch_Monitor_Technology_Review/CONVENTIONS.md`
- `articles/Launch_Monitor_Technology_Review/build.ps1`
- `articles/Launch_Monitor_Technology_Review/main.pdf`
- `articles/Launch_Monitor_Technology_Review/sections/02-parameters.tex`
- `articles/Launch_Monitor_Technology_Review/sections/appendix-e-screw-kinematics.tex` (lines 271-272, 278-285)
- `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd` (lines 233)
- `tests/test_radar_screw_appendix_review.py` (lines 51-63)

## Problem

Appendix E declares x down the target line, **y up**, z to the golfer's right. Its path and attack formulas use that
frame correctly. The next paragraph defines the horizontal face azimuth with the vertical axis,
`γ = atan2(n_y, n_x)`, and the low-point condition uses the lateral velocity, `v_z = 0`. Both are z-up formulas.

## Evidence

```latex
% :265-266 frame: $x$ down the target line, $y$ up, and $z$ to the golfer's right when looking downrange
% :278     Its mathematical horizontal azimuth $\gamma=\operatorname{atan2}(n_y,n_x)$ satisfies
% :281     \dot\gamma=\frac{n_x\dot n_y-n_y\dot n_x}{n_x^2+n_y^2},
% :285     A right-positive face-angle convention reverses this azimuth sign; ...
% :290     A low point requires an observed or modeled trajectory with $v_z=0$ and a local height minimum; ...
```

`../evidence/AD-J/lmm01_check.py.txt`: face normal 3° to the right, rotating about the vertical axis at 30 rad/s (pure face closure):

```text
manuscript gamma = atan2(n_y,n_x): 0.0 deg ; gamma_dot: 0.0 rad/s
y-up horizontal azimuth atan2(n_z,n_x): 3.0 deg ; rate: -30.0 rad/s (|omega_y| = 30)
```

`test_face_azimuth_rate_is_not_a_shaft_axis_component` checks that the printed quotient is the derivative of
`atan2(n_y, n_x)`. It never checks that this angle is horizontal in the declared frame, so it passes.

## Why It Is Wrong

In a y-up frame the horizontal plane is (x, z). `atan2(n_y, n_x)` is the elevation (loft-like) angle in the vertical
target plane. Height is y, so its stationary point is `v_y = 0`; `v_z = 0` is where the lateral velocity vanishes.

Refutation attempt: checked whether the paragraph switches to the site's z-up frame. It does not; line 267 warns
against mixing the two, and `01-introduction.tex` declares y-up "throughout".

## Impact

An implementer following Step 7 reports zero closure rate for a closing face and reports loft change as closure. The
low-point test would select the wrong instant. Closure rate and low point are delivery quantities this appendix exists to define.

## Fix Specification

1. Line 278: `Its horizontal azimuth, positive to the right, $\gamma=\operatorname{atan2}(n_z,n_x)$ satisfies`.
2. Lines 281-282: `\dot\gamma=\frac{n_x\dot n_z-n_z\dot n_x}{n_x^2+n_z^2}, \qquad n_x^2+n_z^2>0.` Keep the label `eq:screw-closure`.
3. Line 285: replace the first clause with "This definition is already right-positive, so $\dot\gamma<0$ is a face
   turning to the left; a label such as closing also needs the handedness and stated convention."
4. Line 290: replace `$v_z=0$` with `$v_y=0$`. Leave the rest of the sentence.
5. Rebuild `main.pdf` with `build.ps1` and check the page. If the LaTeX toolchain is unavailable, say so in the pull request.

## Tests to Add

Change `test_face_azimuth_rate_is_not_a_shaft_axis_component` to use components 0 and 2 (keep the finite-difference
and "not the shaft component" assertions; recompute the expected value), and add:

- `test_vertical_rotation_gives_full_closure_rate`: `n = (cos 3°, 0, sin 3°)`, `ω = (0, 30, 0)` → rate `-30.0` (1e-9).
- `test_loft_rotation_gives_no_closure`: `n = (cos 15°, sin 15°, 0)`, `ω = (0, 0, 1)` → rate `0.0` (1e-12).
- `test_appendix_e_uses_horizontal_axes`: the `.tex` contains `atan2}(n_z,n_x)` and `$v_y=0$`, and does not contain `atan2}(n_y,n_x)`.

## Acceptance Criteria

- [ ] Azimuth, its rate and the low-point condition use the declared y-up frame.
- [ ] The three new tests pass and the PDF matches the source.

## Size and Dependencies

S (< 10 lines of LaTeX, about 40 of tests, one PDF rebuild). Independent.

## Merged Report AD-M-09: Use the Horizontal Plane for the Face-Normal Azimuth in Appendix E

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-09)

Step 7 of the appendix declares the frame x downrange, y up, z right and uses it correctly for club path
(`atan2(v_z, v_x)`). The next paragraph defines the face normal's "horizontal azimuth" as `atan2(n_y, n_x)`, which
in that frame is the elevation in the forward/up plane, differentiates it, and then says a right-positive
convention "reverses this azimuth sign". The low-point condition in the same section uses the lateral velocity v_z
instead of the vertical velocity v_y.

### Evidence (AD-M-09)

`appendix-e-screw-kinematics.tex:271-272`: "$\operatorname{atan2}(v_z,v_x)$, and attack angle positive upward is
$\operatorname{atan2}(v_y,\sqrt{v_x^2+v_z^2})$."
`:290`: "A low point requires an observed or modeled trajectory with $v_z=0$ and a local height minimum". In this frame
height is y, so a low point needs v_y = 0. Counterexample: p(t) = (t, t², t) has its lowest point at t = 0, where
v_y = 0 and v_z = 1.
`:278-285`: "Its mathematical horizontal azimuth $\gamma=\operatorname{atan2}(n_y,n_x)$ satisfies …
$\dot\gamma=\frac{n_x\dot n_y-n_y\dot n_x}{n_x^2+n_y^2},\qquad n_x^2+n_y^2>0.$ … A right-positive face-angle
convention reverses this azimuth sign;".
Check (`../evidence/AD-M/repro_1202_batch.py.txt`), n = (cos 15°, sin 15°, 0), ṅ = ω × n:

```text
omega [0, -1, 0]   printed 0.0   right-positive horizontal 1.0
omega [0, 0, 1]    printed 1.0   right-positive horizontal 0.0
```

### Fix Specification (AD-M-09)

1. Line 278: replace with "Its right-positive horizontal face angle $f=\operatorname{atan2}(n_z,n_x)$ satisfies".
2. Lines 281-282: replace with `\dot f=\frac{n_x\dot n_z-n_z\dot n_x}{n_x^2+n_z^2},\qquad n_x^2+n_z^2>0,\qquad \dot n=\omega\times n.`
3. Line 285: replace "A right-positive face-angle convention reverses this azimuth sign;" with "A left-positive convention is the negative of $f$ and must be named as such;" and keep the remainder of the sentence about handedness.
4. Line 290: change "$v_z=0$" to "$v_y=0$".
5. Check `articles/Launch_Monitor_Technology_Review/CONVENTIONS.md` and `sections/02-parameters.tex` for the same expression and align them. Leave `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd:233` alone unless its declared frame is also y-up (verify the frame first; that chapter is outside this finding).
6. Rebuild `articles/Launch_Monitor_Technology_Review/main.pdf` if the toolchain is available; otherwise note the stale PDF in the PR's `Blocked:` section.

### Tests to Add (AD-M-09)

- `tests/test_launch_monitor_appendix_e_face_angle.py::test_source_uses_horizontal_plane` (`content_lint`): the section contains `\operatorname{atan2}(n_z,n_x)` and does not contain `\operatorname{atan2}(n_y,n_x)`.
- `::test_face_angle_rate_reference_values`: NumPy evaluation of the corrected formula for the two rotations above gives 1.0 and 0.0 (closed form).

### Acceptance Criteria (AD-M-09)

- [ ] The appendix defines the face angle in the (x, z) plane of its declared frame and its derivative accordingly.
- [ ] No sentence claims a sign reversal for a right-positive definition.
- [ ] The two reference rotations give 1 and 0 rad/s in the test.
- [ ] The low-point condition uses the vertical velocity.

## Reproduction Scripts

- [`lmm01_check.py.txt`](../evidence/AD-J/lmm01_check.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
