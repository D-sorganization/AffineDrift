# AD-A-10: Scale the Riccati Convergence Test and Report the Real Failure

| Field                    | Value                                                                                                                  |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-A-10`                                                                                                              |
| Severity                 | Medium                                                                                                                 |
| Category                 | numerical-method                                                                                                       |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                   |
| Independent Verification | Not independently re-verified                                                                                          |
| Domain                   | [AD-A](../domains/AD-A.md) — Python Scientific Kernel                                                                  |
| Suggested Issue Template | Bug report                                                                                                             |
| Suggested Labels         | `bug`                                                                                                                  |
| Size                     | S                                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                                        |
| Wave                     | 2                                                                                                                      |
| Depends On               | None                                                                                                                   |
| Related                  | None                                                                                                                   |
| Shares Files With        | `AD-G-03`, `AD-L-02`, `AD-M-18`, `AD-M-51`                                                                             |
| Owner Decision Needed    | No                                                                                                                     |
| Prior Coverage           | overlaps F-AD-035 (still present); the failure rate, the misleading message and the missing definiteness check are new |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                         |

## Locations

- `articles/_generated/trust/ad-tangent-space-contraction.qmd`
- `data/trust/claim_registry.json`
- `scripts/generate_worked_examples.py`
- `src/affine_control/lqr.py` (lines 125-170, 137-140, 150-163, 155, 28-34, 30-34, 31)
- `tests/test_affine_control/test_lqr.py` (lines 19-46)

## Problem

`discrete_lqr` stops only when successive iterates differ by less than an absolute 1e-14. For cost matrices of ordinary size, rounding noise in `S` is larger than that. The routine then runs all 10,000 iterations and raises an error that blames the plant.

## Evidence

`src/affine_control/lqr.py:155`:

```python
        if np.max(np.abs(s_next - s)) < _TOLERANCE:
```

Random problems with `A` near the identity, as in a discretised system (`../evidence/AD-A/lqr_check3.py.txt`): 153 of 300 were rejected.

```text
cost scale in [1,100): 26 raised of 79
cost scale in [100,10000): 41 raised of 66
cost scale in [10000,1e+06): 39 raised of 72
cost scale in [1e+06,1e+08): 47 raised of 83
 raised case scale=9.02e+02: update size after 2k/5k/10k iters = 1.31e-06/5.96e-08/1.52e-06; max|S|=1.32e+07; rel. error of iterate vs scipy=2.0e-10; eps*max|S|=2.9e-09
```

A small concrete case (`../evidence/AD-A/lqr_concrete.py.txt`):

```text
A=[[0.8, -0.8], [1.1, 0.3]] B=[0.2, 0.9] Q=1000I R=1000I: Riccati recursion did not converge in 10000 iteratio | scipy K=[0.80692246 0.31288117] max|S|=3191
```

## Why It Is Wrong

Multiplying `Q` and `R` by the same number does not change the optimal gain, so it must not decide whether the solver succeeds. In the rejected cases shown, the iterate already agreed with SciPy to between 3e-13 and 2e-10. The absolute divergence limit of 1e12 has the same dependence on scale.

Separately, a slightly negative `R` (−0.001) is accepted and returns a gain, although the control cost is then not convex.

## Impact

It fails loudly, not silently, but the message sends the user to check a stabilisable plant. The only production caller is `scripts/generate_worked_examples.py:522`, whose inputs converge.

## Fix Specification

1. Use `_REL_TOLERANCE · max(1, max|S|)` with `_REL_TOLERANCE = 1e-12`. On the same 300 problems this cuts rejections from 153 to 3 (`../evidence/AD-A/lqr_reltol.py.txt`). The three left are nearly uncontrollable, with `max|S|` more than 1e6 times the cost scale.
2. Scale the divergence limit in the same way, by `max(1, max|Q|, max|R|)`.
3. On entry, check symmetry of `Q` and `R`, `Q ⪰ 0` and `R ≻ 0`, and raise a `ValueError` that names the matrix.
4. After convergence, compute the Riccati residual, and raise if its relative size exceeds 1e-8. The threshold is a proposal; confirm it on the same sweep.
5. Reword the non-convergence message to include the last relative update. Mention stabilisability as one possible cause only.
6. Do **not** replace the recursion with SciPy: the docstring states that numpy-only is intended. SciPy may be used in tests.

## Tests to Add

In `tests/test_affine_control/test_lqr.py`:

- `test_common_cost_scale_does_not_change_gain`: the concrete case above at scales 1, 1e3 and 1e6 → gain `[0.80692246, 0.31288117]` (abs 1e-7).
- `test_indefinite_control_cost_is_rejected`: `R = [[-0.001]]` → `ValueError` whose message names `R`.

## Acceptance Criteria

- [ ] The 300-problem sweep rejects at most 3 problems, and the message for those reports the last relative update.
- [ ] The worked-example outputs are unchanged at printed precision.

## Size and Dependencies

S. None.

## Merged Report AD-D-07: Give the Discrete LQR Solver a Scale-Aware Stopping Rule

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-D-07)

`discrete_lqr` stops only when no entry of `S` changes by more than `1e-14` in absolute terms, with a cap of 10,000 value-iteration steps. For well-posed problems with a small time step it hits the cap. It then raises an error that tells the user to check stabilisability and detectability, although the pair satisfies both.

### Evidence (AD-D-07)

`src/affine_control/lqr.py:155`: `if np.max(np.abs(s_next - s)) < _TOLERANCE:`, with `_TOLERANCE = 1e-14` and `_MAX_ITERATIONS = 10_000`. The docstring says that non-convergence "for a stabilisable and detectable pair means the problem data is malformed".

W/check_lqr.py, compared with `scipy.linalg.solve_discrete_are`:

| Problem                                       | Result                                       | Relative error of the last iterate |
| --------------------------------------------- | -------------------------------------------- | ---------------------------------- |
| Double integrator, dt = 0.1, `Q = I`, `R = 1` | Converges                                    | 1.8e-15                            |
| Same, dt = 0.01                               | Converges                                    | 6e-14                              |
| Same, dt = 0.001                              | **Raises** "did not converge in 10000 iter…" | 1.2e-7                             |
| Scalar `a = 1`, `b = 1e-3`, `q = r = 1`       | **Raises**                                   | 4.1e-9                             |

In the two failing cases `eps·max|S|` is 3.8e-13 and 2.2e-13. The absolute threshold `1e-14` is therefore below the rounding level of `S`.

### Fix Specification (AD-D-07)

1. Replace value iteration by the structure-preserving doubling iteration, which is also numpy-only. With `G = B R⁻¹ Bᵀ`, `H = Q`, repeat:

   ```python
   w = np.linalg.solve(eye + g @ h, a_k)
   v = np.linalg.solve(eye + g @ h, g)
   h_next = h + a_k.T @ h @ w
   g_next = g + a_k @ v @ a_k.T
   a_next = a_k @ w
   ```

   Symmetrize `h_next` and `g_next`. `H` after `k` steps equals value iteration after `2^k` steps, so the converged `H` is `S`.

2. Stop when `max|h_next − h| <= 1e-13 * max|h_next|`. A cap of 60 doublings is ample.
3. Keep the existing finite-value and `_DIVERGENCE_LIMIT` checks and their message, which `test_non_stabilisable_pair_raises` matches.
4. After convergence, check the relative Riccati residual and raise if it exceeds `1e-10`.
5. Correct the docstring and the comment at lines 28-29: non-convergence can also mean a closed-loop spectral radius close to one.
6. `lqr.py` is named in `data/trust/claim_registry.json`, and `articles/_generated/trust/ad-tangent-space-contraction.qmd` shows its hash. Run `python3 -m scripts.regenerate_claim_audit_evidence`, and re-run `scripts/generate_worked_examples.py` to confirm that the Chapter 6 output is unchanged at its printed precision.

A prototype (W/fix_lqr_doubling.py) solves every case above. The double integrator needs 9, 12, 16 and 19 doublings for dt = 0.1, 0.01, 0.001 and 0.0001. The relative residual is at most 3e-16 and the relative error against scipy is at most 5.4e-12. It still diverges, as it should, for an unstabilisable pair.

### Tests to Add (AD-D-07)

- Add to `SYSTEMS` in `tests/test_affine_control/test_lqr.py`: the double integrator at dt = 0.001 and the scalar pair `(1, 1e-3)`.
- `test_residual_is_small_relative_to_the_solution`: relative residual below 1e-12 for every system. The existing test uses an absolute bound of 1e-8.
- `test_cost_scaling`: `discrete_lqr(a, b, c*q, c*r)` returns `c*S` and the same gain for `c` in `(1e-6, 1, 1e6)`.

### Acceptance Criteria (AD-D-07)

- [ ] Both failing cases converge and agree with an independent solver to a relative error of 1e-9.
- [ ] The generated Chapter 6 fragment does not change.
- [ ] The non-stabilisable test still passes with its current message.

## Merged Report AD-M-26: Make the Riccati Convergence Test Relative to the Solution Size

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-26)

`discrete_lqr` iterates until the largest change in S is below an absolute 1e-14. When the entries of S reach
about 50, floating-point rounding alone exceeds that, so the routine raises "did not converge" on well-posed problems
it has already solved.

### Evidence (AD-M-26)

`lqr.py:155`: `if np.max(np.abs(s_next - s)) < _TOLERANCE:` with `_TOLERANCE = 1e-14` at line 31.
`../evidence/AD-M/repro_fad035b.py.txt`, 40 random stabilisable 4-state, 2-input systems per row:

```text
Q=1*I: 1/40 raised ValueError   Q=1000*I: 35/40 raised   Q=1e+06*I: 34/40 raised
message: Riccati recursion did not converge in 10000 iterations; check that (A, B) is stabilisable ...
```

Proposed criterion, same systems (`../evidence/AD-M/check_lqr_reltol.py.txt`), compared with `scipy.linalg.solve_discrete_are`:

```text
rel=1e-12  Q=1*I 0/40 fail, worst rel err 2.40e-11   Q=1e3*I 0/40, 2.83e-11   Q=1e6*I 0/40, 9.08e-11   max 729 iterations
```

### Fix Specification (AD-M-26)

1. Rename `_TOLERANCE` to `_RELATIVE_TOLERANCE = 1e-12`.
2. Replace the test with `if np.max(np.abs(s_next - s)) <= _RELATIVE_TOLERANCE * max(1.0, float(np.max(np.abs(s_next)))):`.
3. In the `else` branch include the final relative change in the message so a real failure is distinguishable from a tolerance problem.
4. Keep the divergence check (`_DIVERGENCE_LIMIT`) and the iteration cap. Do not swap in a SciPy solver; the docstring explains why the module depends on NumPy alone. SciPy belongs in the test only.
5. Re-run the textbook listings that print LQR values; their printed digits must not change.

### Tests to Add (AD-M-26)

- `tests/test_affine_control/test_lqr.py::test_large_weights_converge_and_match_scipy`: seed 20261222, the 40-system recipe above, Q ∈ {1, 1e3, 1e6}·I; no exception and `max|S − S_dare| / max|S_dare| ≤ 1e-9`.
- `::test_unstabilisable_pair_still_raises`: A = diag(2, 0.5), B = [0, 1]ᵀ → `ValueError` mentioning stabilisable.

### Acceptance Criteria (AD-M-26)

- [ ] Zero false failures on the 120-case sample; relative error ≤ 1e-9.
- [ ] The unstabilisable case still raises.
- [ ] Existing LQR tests pass without changed expectations.

## Reproduction Scripts

- [`lqr_check3.py.txt`](../evidence/AD-A/lqr_check3.py.txt)
- [`lqr_concrete.py.txt`](../evidence/AD-A/lqr_concrete.py.txt)
- [`lqr_reltol.py.txt`](../evidence/AD-A/lqr_reltol.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
