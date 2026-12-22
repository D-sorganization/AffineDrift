# AD-H-04: State Which Hermite–Simpson Layout Resolves the Sine Excursion

| Field                    | Value                                                                                                                                 |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-H-04`                                                                                                                             |
| Severity                 | Medium                                                                                                                                |
| Category                 | numerical-method                                                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                  |
| Independent Verification | Not independently re-verified                                                                                                         |
| Domain                   | [AD-H](../domains/AD-H.md) — Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages              |
| Suggested Issue Template | Bug report                                                                                                                            |
| Suggested Labels         | `bug`                                                                                                                                 |
| Size                     | S                                                                                                                                     |
| Suggested Assignee       | Low-level agent                                                                                                                       |
| Wave                     | 2                                                                                                                                     |
| Depends On               | None                                                                                                                                  |
| Related                  | `AD-H-02`                                                                                                                             |
| Shares Files With        | `AD-B-09`, `AD-H-02`, `AD-H-03`, `AD-H-05`, `AD-H-08`                                                                                 |
| Owner Decision Needed    | No                                                                                                                                    |
| Prior Coverage           | overlaps BIO-01 (Still present). New here: current status, the reading under which the sentence is right, and the missing reproducer. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                        |

## Locations

- `articles/forward_dynamics_matching/07_collocation.qmd` (lines 81)
- `articles/forward_dynamics_matching/source_manifest.json`
- `scripts/reproduce_fdm_worked_examples.py`
- `src/tools/fdm_worked_examples.py` (lines 75)
- `tests/test_forward_dynamics_matching_book.py`

## Problem

The worked example says Hermite–Simpson "at the period midpoint samples ±1 between nodes". At the
period midpoint `t = π/ω` the derivative `sin(ωt)` is zero, not ±1. The statement is true only for two
half-period intervals, whose interior collocation points are at `π/(2ω)` and `3π/(2ω)`. A single
Hermite–Simpson interval over the whole period fails exactly like the trapezoid. The chapter directs
readers to a reproducer "for the trapezoid numbers"; nothing executes the Hermite–Simpson claim.

## Evidence

`articles/forward_dynamics_matching/07_collocation.qmd:81`:

> Hermite–Simpson collocation at the period midpoint samples $\pm 1$ between nodes and tracks the increment more closely.

`../evidence/AD-H/prior_recheck.py.txt` (`ω = 1`):

```text
BIO-01 whole-period single HS interval: f at (0, mid, end) = [ 0.e+00  1.e-16 -2.e-16]  increment = 2.5648942582957195e-16
BIO-01 two half-period HS intervals: midpoint f = 1.0 -1.0  increments = 2.0943951023931953 -2.0943951023931953  exact = +- 2.0  rel.err = 0.04719755119659763
BIO-01 whole-period collocation state x_c = 1.9236706937217898e-16  exact x(pi/w) = 2.0
```

`grep -n "Simpson" src/tools/fdm_worked_examples.py` returns nothing.

## Why It Is Wrong

Using the chapter's own relations (lines 27–33): on `[0, 2π/ω]` with `f_k = f_c = f_{k+1} = 0`, the
states `x_k = x_c = x_{k+1} = 0` satisfy both equations, while the true midpoint state is `2/ω`. On two
half-period intervals each increment is `(h/6)(0 + 4(±1) + 0) = ±2π/(3ω)`, 4.72 % above the exact
`±2/ω`.

## Impact

The paragraph teaches that changing the rule, rather than the mesh, removes the alias. A reader who
switches to Hermite–Simpson on a one-period interval still gets zero defects and a missed excursion.

## Fix Specification

1. Replace the quoted sentence with:

   ```markdown
   Hermite–Simpson collocation on the same two half-period intervals evaluates the derivative at the
   interval midpoints $t=\pi/(2\omega)$ and $3\pi/(2\omega)$, where $\sin(\omega t)=\pm1$, and gives
   increments $\pm2\pi/(3\omega)\approx\pm2.094/\omega$, about 4.7 percent above the exact
   $\pm2/\omega$. A single Hermite–Simpson interval spanning the whole period does not help: its
   derivative samples at $t=0,\pi/\omega,2\pi/\omega$ are all zero, so endpoint and collocation states
   equal to zero satisfy both relations while the exact midpoint state is $2/\omega$.
   ```

2. At the end of the same paragraph change `for the trapezoid numbers at $\omega=1$` to
   `for the trapezoid and Hermite–Simpson numbers at $\omega=1$`.
3. In `src/tools/fdm_worked_examples.py` add `_hermite_simpson_collocation_states(omega, times)`
   (increment `h/6·(f_k + 4 f_mid + f_{k+1})`, `x(0)=0`), `whole_period_hermite_simpson(omega=1.0)` and
   `half_period_hermite_simpson(omega=1.0)`, each returning a `SinCollocationSummary`. Print both in
   `scripts/reproduce_fdm_worked_examples.py` and include them in its `--check` branch.
4. Update the chapter digest in `source_manifest.json`; regenerate claim-audit evidence.

## Tests to Add

`tests/test_fdm_worked_examples.py`:

- `test_sin_whole_period_hermite_simpson_misses_excursion`: all states `== 0` to `1e-12`;
  `exact_mid == 2/ω`.
- `test_sin_half_period_hermite_simpson_resolves_increments`: state at `π/ω` equals `2π/(3ω)` to
  `1e-12`; relative error against `2/ω` equals `π/3 − 1 ≈ 0.04720` to `1e-10`; final state `0`.
- Parametrise both over `ω ∈ {0.5, 1.0, 3.0}`.

## Acceptance Criteria

- [ ] The chapter names the half-period layout and the whole-period failure, with the numbers above.
- [ ] `python3 scripts/reproduce_fdm_worked_examples.py --check` exits 0 and prints both Hermite–Simpson cases.
- [ ] New tests pass; manifest test passes.

## Size and Dependencies

S (about 60 lines including tests). See AD-H-02 for ordering.

---

## Merged Report AD-M-13: State Which Hermite–Simpson Layout Resolves the Sine Excursion

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-13)

The chapter's example is ẋ = sin(ωt) over one period. After showing that trapezoidal defects miss the excursion,
it recommends "Hermite–Simpson collocation at the period midpoint". One Simpson interval over the whole period
misses the excursion in exactly the same way.

### Evidence (AD-M-13)

`07_collocation.qmd:81`: "Hermite–Simpson collocation at the period midpoint samples $\pm 1$ between nodes and
tracks the increment more closely."
`../evidence/AD-M/repro_1202_batch.py.txt` and `../evidence/AD-M/check_part3.py.txt`, ω = 1:

```text
one Simpson interval on [0, 2pi]:   increment 2.56e-16   (exact state at pi is 2)
Simpson interval on [0, pi]:        increment 2.0943951  (exact 2, error +4.72 %)
```

### Fix Specification (AD-M-13)

1. Replace the quoted sentence with: "Hermite–Simpson needs the same care. One Simpson interval over the whole period samples $\dot x$ only at $0$, $\pi/\omega$ and $2\pi/\omega$, where it is zero, so its increment and defect also vanish. Two half-period Simpson intervals sample $\pm1$ at their midpoints and give increments $\pm2\pi/(3\omega)\approx\pm2.094/\omega$, within five percent of the exact $\pm2/\omega$."
2. Add `simpson_collocation_increments(omega, nodes)` to `src/tools/fdm_worked_examples.py` (one Simpson interval between each pair of consecutive nodes) and export it next to `quarter_period_trapezoid_collocation`.
3. Update the chapter digest in `articles/forward_dynamics_matching/source_manifest.json` (checked by `tests/test_forward_dynamics_matching_book.py`).
4. Do not change the trapezoidal numbers in the same paragraph; they are correct.

### Tests to Add (AD-M-13)

- `tests/test_fdm_worked_examples.py::test_whole_period_simpson_misses_excursion`: nodes `(0, 2π)` → increment 0 within 1e-14.
- `::test_half_period_simpson_increments`: nodes `(0, π, 2π)` → `(+2π/3, −2π/3)` within 1e-14 (closed form).

### Acceptance Criteria (AD-M-13)

- [ ] The chapter says a whole-period Simpson interval also misses the excursion.
- [ ] Both tests pass and the FDM manifest test passes with the new digest.

## Reproduction Scripts

- [`prior_recheck.py.txt`](../evidence/AD-H/prior_recheck.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
