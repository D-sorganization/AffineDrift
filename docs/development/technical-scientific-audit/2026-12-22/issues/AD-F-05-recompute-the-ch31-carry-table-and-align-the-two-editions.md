# AD-F-05: Recompute the Ch31 Carry Table and Align the Two Editions

| Field                    | Value                                                                                                                                                                                                                                                |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-F-05`                                                                                                                                                                                                                                            |
| Severity                 | Low                                                                                                                                                                                                                                                  |
| Category                 | validation-gap                                                                                                                                                                                                                                       |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                                                                                                                 |
| Independent Verification | Not independently re-verified                                                                                                                                                                                                                        |
| Domain                   | [AD-F](../domains/AD-F.md) — "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles                                                                                                                                    |
| Suggested Issue Template | Bug report                                                                                                                                                                                                                                           |
| Suggested Labels         | `bug`                                                                                                                                                                                                                                                |
| Size                     | S                                                                                                                                                                                                                                                    |
| Suggested Assignee       | Low-level agent                                                                                                                                                                                                                                      |
| Wave                     | 3                                                                                                                                                                                                                                                    |
| Depends On               | None                                                                                                                                                                                                                                                 |
| Related                  | None                                                                                                                                                                                                                                                 |
| Shares Files With        | `AD-B-03`, `AD-F-01`, `AD-J-10`                                                                                                                                                                                                                      |
| Owner Decision Needed    | No                                                                                                                                                                                                                                                   |
| Prior Coverage           | POG-F01 and POG-F02 (both Low, `supplemental-pog-final.md:18, 36`) — still present. New here: the qmd and tex now disagree with each other, the radius typo, the dependent range at `:626`, the missing test coverage, and exact replacement values. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                                                                                                       |

## Locations

- `PARAMETERS.md` (lines 6)
- `articles/The_Physics_of_Golf/chapters/ch31_swing_plane_launch.tex` (lines 580)
- `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd` (lines 608, 612-615, 613)
- `tests/test_swing_plane_launch_rigor.py` (lines 145-157)

## Problem

Three numbers in the qmd comparison table do not follow from the chapter's own declared model, and the PDF edition states a different range for the same calculation.

## Evidence

`ch31_swing_plane_launch.qmd:608` declares: "$C_D=0.15$, **$C_L=0$** …, $\rho=1.2\ \mathrm{kg/m^3}$, ball mass $0.04593\ \mathrm{kg}$, ball radius $0.02135\ \mathrm m$, $140\ \mathrm{mph}$ ball speed".

`ch31_swing_plane_launch.qmd:612–615`:

```
| $13^\circ$ | 2,200 RPM | 228.8 yd | $\simeq143$ yd |
| $14^\circ$ | 2,200 RPM | 228.8 yd | $\simeq151$ yd |
| $14.5^\circ$ | 2,200 RPM | 229.7 yd | $\simeq154$ yd |
| $16^\circ$ | 2,200 RPM | 228.8 yd | $\simeq165$ yd |
```

`ch31_swing_plane_launch.tex:580`: "gives carries near $143$--$169\ \mathrm{yd}$ for $13^\circ$--$16^\circ$ launch".

`../evidence/AD-F/ch31_checks.py.txt` (surface $D=230-\tfrac12 a\,\delta\theta^2-b\,\delta\theta\,\delta\Omega-\tfrac12 c\,\delta\Omega^2$, a = 0.8, b = 0.002, c = 0.00002, centre 14°, 2,400 RPM):

```
quadratic carry theta= 13.0 spin=2200: 228.800 yd
quadratic carry theta= 14.5 spin=2200: 229.700 yd
quadratic carry theta= 14.0 spin=2200: 229.600 yd      <- printed 228.8
```

`../evidence/AD-F/dragonly2.py.txt` (independent RK integration, rtol 1e-10; vacuum check 205.0 yd at 14°):

```
declared C_D=0.15 rho=1.2 R=0.02135     13deg 146.21 yd  14deg 154.09 yd  14.5deg 157.88 yd  16deg 168.70 yd
declared but R=0.021335 (canonical)     13deg 146.25 yd  14deg 154.14 yd  14.5deg 157.93 yd  16deg 168.76 yd
fit C_D=0.165 rho=1.2 R=0.02135         13deg 143.04 yd  14deg 150.59 yd  14.5deg 154.22 yd  16deg 164.55 yd
```

So the qmd column corresponds to ρ·C_D about 10 % above the declared value; the tex range mixes the old low end (143) with the correct high end (169).

Other items on the same lines: `:608` gives the ball radius as `0.02135 m` (canonical 0.021335 m, `PARAMETERS.md:6`); `:617` says "not the column below" for a column that is above; `:626` reports "$228$–$230\ \mathrm{yd}$ at $140\ \mathrm{mph}$, $14^\circ$–$14.5^\circ$", whose lower bound comes from the wrong 228.8 cell.

Test gap: `tests/test_swing_plane_launch_rigor.py:145–157` checks only `[2, -200]`, `[-1, -200]` and the conditional optimum. It never evaluates `[0, -200]` and no test integrates the drag-only column.

## Why It Is Wrong

At 14° the launch offset is zero, so the only loss is ½·0.00002·200² = 0.4 yd: 229.6, not 228.8. The drag-only column is a deterministic integration of stated inputs and should reproduce to the printed precision; it is 3–4 yd low in every row.

## Impact

Small in absolute terms, and the table is labelled as a manufactured example. But the wrong cell makes 14° look as bad as 13° and 16° at 2,200 RPM, which weakens the point the table is making (the conditional optimum at 14.5° is only 0.1 yd better than 14°), and the site and PDF give different numbers for one calculation.

## Fix Specification

`ch31_swing_plane_launch.qmd`:

- `:608` change `ball radius $0.02135\ \mathrm m$` → `ball radius $0.021335\ \mathrm m$`.
- `:612–615` replace the rows with:

```
| $13^\circ$ | 2,200 RPM | 228.8 yd | $\simeq146$ yd |
| $14^\circ$ | 2,200 RPM | 229.6 yd | $\simeq154$ yd |
| $14.5^\circ$ | 2,200 RPM | 229.7 yd | $\simeq158$ yd |
| $16^\circ$ | 2,200 RPM | 228.8 yd | $\simeq169$ yd |
```

- `:617` change "not the column below" → "not the column above".
- `:626` change `$228$–$230\ \mathrm{yd}$ at $140\ \mathrm{mph}$, $14^\circ$–$14.5^\circ$` → `$229.6$–$230.0\ \mathrm{yd}$ at $140\ \mathrm{mph}$, $14^\circ$–$14.5^\circ$, 2,200–2,400 RPM` (values: 229.6, 229.7, 229.9, 230.0).

`ch31_swing_plane_launch.tex:580`: change `$143$--$169\ \mathrm{yd}$` → `$146$--$169\ \mathrm{yd}$`.

Move the integration into an importable function (for example `src/golf_simulation/…` or an existing ball-flight helper) so the table values are generated, not typed.

## Tests to Add

In `tests/test_swing_plane_launch_rigor.py`:

- `assert 230.0 - loss([0.0, -200.0]) == pytest.approx(229.6)`.
- A drag-only integration with the declared inputs asserting 146.2, 154.1, 157.9, 168.7 yd (abs 0.2).
- A parser test that reads the qmd table rows and the tex range and compares them with the computed values (abs 0.6 yd for the "≃" column, 0.05 yd for the quadratic column).

## Acceptance Criteria

- [ ] Every cell of the qmd table equals the value computed from the declared inputs to the printed precision.
- [ ] The tex range and the qmd column agree.
- [ ] The declared ball radius is 0.021335 m.
- [ ] The new tests fail on the current files and pass after the fix.

## Size and Dependencies

S. No dependencies. Closes prior POG-F01 and POG-F02.

---

## Merged Report AD-M-40: Correct the 14° Row of the Ch31 Carry Table

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-40)

The table prints 228.8 yd for 14° and 2,200 RPM. The chapter's own surface gives 229.6 yd.

### Evidence (AD-M-40)

`ch31_swing_plane_launch.qmd:613`: "| $14^\circ$ | 2,200 RPM | 228.8 yd | $\simeq151$ yd |".
The surface has a = 0.8 yd/deg², b = 0.002 yd/(deg·RPM), c = 0.00002 yd/RPM² about 14° and 2,400 RPM:

```text
13 deg 228.800   14 deg 229.600   14.5 deg 229.700   16 deg 228.800
```

### Fix Specification (AD-M-40)

1. Line 613: change 228.8 yd to 229.6 yd.
2. Line 626: the range "$228$–$230\ \mathrm{yd}$ … $14^\circ$–$14.5^\circ$" rests on the wrong cell; change it to "$229.6$–$230.0\ \mathrm{yd}$" and keep the angle range.
3. The LaTeX twin has no 14° row at 2,200 RPM; leave its table unchanged.

### Tests to Add (AD-M-40)

- `tests/test_swing_plane_launch_rigor.py::test_comparison_table_matches_declared_surface`: parse the four rows and compare each with the surface to 0.05 yd.

### Acceptance Criteria (AD-M-40)

- [ ] All four quadratic cells equal the surface to the printed digit.

## Merged Report AD-M-41: Recompute the Drag-Only Carry Column From Its Declared Inputs

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-41)

The page states every input of a point-mass drag integration, but the printed carries are 3 to 4 yd lower than
those inputs give.

### Evidence (AD-M-41)

Printed: ≃143, 151, 154, 165 yd. Re-run with C_D = 0.15, C_L = 0, ρ = 1.2 kg/m³, m = 0.04593 kg, r = 0.02135 m,
140 mph, landing at launch height: 146.208, 154.087, 157.880, 168.701 yd.
`ch31_swing_plane_launch.tex:580`: "gives carries near $143$--$169\ \mathrm{yd}$ for $13^\circ$--$16^\circ$ launch",
which mixes the old low end with the correct high end.

### Fix Specification (AD-M-41)

1. Replace the column with ≃146, 154, 158, 169 yd.
2. In the LaTeX twin change "$143$--$169$" to "$146$--$169$".
3. State "landing at launch elevation" in the caption sentence at line 608.
4. Add `drag_only_carry_yards(launch_deg)` to `src/tools/` using `solve_ivp` with a landing event and `rtol=1e-10`. Do not reuse the simulation's ball-flight class if its coefficients differ.

### Tests to Add (AD-M-41)

- `tests/test_swing_plane_launch_rigor.py::test_drag_only_column_reproduces`: each printed value is within 0.6 yd of the integration; a vacuum run at 14° matches v² sin 2θ / g to 1e-6.

### Acceptance Criteria (AD-M-41)

- [ ] Web and LaTeX editions agree and match the integration.

## Reproduction Scripts

- [`ch31_checks.py.txt`](../evidence/AD-F/ch31_checks.py.txt)
- [`dragonly2.py.txt`](../evidence/AD-F/dragonly2.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
