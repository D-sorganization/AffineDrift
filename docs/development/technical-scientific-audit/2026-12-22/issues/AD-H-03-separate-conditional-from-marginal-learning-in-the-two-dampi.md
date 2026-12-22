# AD-H-03: Separate Conditional From Marginal Learning in the Two-Damping Example

| Field                    | Value                                                                                                                    |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-H-03`                                                                                                                |
| Severity                 | Medium                                                                                                                   |
| Category                 | scientific-accuracy                                                                                                      |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                            |
| Domain                   | [AD-H](../domains/AD-H.md) — Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages |
| Suggested Issue Template | correction                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                               |
| Size                     | S                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                          |
| Wave                     | 2                                                                                                                        |
| Depends On               | None                                                                                                                     |
| Related                  | `AD-H-02`                                                                                                                |
| Shares Files With        | `AD-H-02`, `AD-H-04`, `AD-H-05`, `AD-H-08`                                                                               |
| Owner Decision Needed    | No                                                                                                                       |
| Prior Coverage           | overlaps BIO-05 (Still present). New here: current status, re-run, replacement text.                                     |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                           |

## Locations

- `articles/forward_dynamics_matching/14_bayesian.qmd` (lines 83)
- `articles/forward_dynamics_matching/source_manifest.json`

## Problem

The example concludes that data from regime 1 "say nothing" about the regime-2 damping coefficient
`b_2`. The displayed prior is `p(b_2 | b_1, η)`, which allows `b_2` to depend on `b_1`. Under such a
prior, learning `b_1` updates `b_2`.

## Evidence

`articles/forward_dynamics_matching/14_bayesian.qmd:83`:

> Its posterior remains its prior conditional on shared parameters, so the data say nothing about it.

`../evidence/AD-H/prior_recheck.py.txt`, `(b_1,b_2)` with unit variances and correlation 0.9, `y = b_1 + ε`, `ε ~ N(0,1)`:

```text
BIO-05 prior var(b2) = 1, posterior var(b2 | y) = 0.595  E[b2|y]/y = 0.45
        Monte Carlo, y in 1+-0.02: mean(b2) = 0.43491494197117936  var(b2) = 0.5842460077025401  n = 3543
```

## Why It Is Wrong

`p(b_2 | b_1, η, y) = p(b_2 | b_1, η)` is true. `p(b_2 | y) = p(b_2)` does not follow; it needs `b_2`
to be a priori independent of every parameter the likelihood informs. For jointly Gaussian variables
`Var(b_2 | y) = 1 − ρ²/2`. The evidence-factorisation result in the same paragraph is unaffected.

## Impact

A reader applying the rule to a hierarchical or correlated damping prior will report an updated
parameter as unidentified, or will miss that an apparent posterior on `b_2` came from the prior
coupling alone. Expository only.

## Fix Specification

1. Replace the quoted sentence with:

   ```markdown
   Conditional on the shared parameters, its posterior equals its conditional prior,
   $p(b_2\mid b_1,\eta,y)=p(b_2\mid b_1,\eta)$: the likelihood carries no direct information about
   $b_2$. Its marginal posterior equals its marginal prior only if $b_2$ is a priori independent of
   every likelihood-informed parameter. Under a correlated prior, such as a hierarchical damping
   prior, learning $b_1$ also moves $b_2$, through the prior alone.
   ```

2. Update the chapter digest in `source_manifest.json` and regenerate claim-audit evidence, as in
   AD-H-02 steps 3–4.

## Tests to Add

- `tests/test_fdm_worked_examples.py::test_correlated_prior_updates_unobserved_parameter`: Gaussian
  conditioning with `ρ = 0.9` gives `Var(b_2|y) == 1 − ρ²/2 = 0.595` and `E[b_2|y] = 0.45 y`
  (closed form, `atol=1e-12`); with `ρ = 0` the variance stays `1`.
- `tests/test_fdm_content_guards_5608.py::test_bayesian_example_distinguishes_conditional_posterior`:
  assert `so the data say nothing about it` is absent and `a priori independent` is present.

## Acceptance Criteria

- [ ] The sentence no longer claims the data say nothing about `b_2` without an independence condition.
- [ ] New tests pass; manifest test passes.

## Size and Dependencies

S. See AD-H-02 for ordering.

---

## Merged Report AD-M-15: Separate Conditional From Marginal Learning for the Unobserved Damping Coefficient

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-15)

In the two-damping example, b₂ does not appear in the likelihood. The page concludes that the data "say nothing
about it". The displayed prior is p(b₂ | b₁, η), which allows prior correlation, and then the data do inform b₂
through b₁.

### Evidence (AD-M-15)

`14_bayesian.qmd:83`: "Its posterior remains its prior conditional on shared parameters, so the data say nothing about it."
Counterexample (`../evidence/AD-M/repro_1202_batch.py.txt`): unit-variance normal priors with correlation ρ = 0.9 and y = b₁ + ε,
ε ~ N(0, 1): Var(b₂ | y) = 1 − ρ²/2 = 0.595 (prior 1) and E[b₂ | y] = ρy/2.

### Fix Specification (AD-M-15)

1. Replace the sentence with: "Its conditional posterior given the shared parameters equals its conditional prior, because regime-1 data contain no direct information about it. Its marginal posterior is also unchanged only if $b_2$ is a priori independent of the shared parameters that the data inform; under a correlated prior the data shift $b_2$ through $b_1$."
2. Add the ρ = 0.9 numbers as a one-line illustration.
3. Leave the evidence factorisation and the "no automatic Occam penalty" statement unchanged; both are correct.
4. Update the chapter digest in `articles/forward_dynamics_matching/source_manifest.json`.

### Tests to Add (AD-M-15)

- `tests/test_fdm_worked_examples.py::test_unobserved_correlated_parameter_learns_marginally`: 2×2 Gaussian conditioning gives 0.595 at ρ = 0.9 and exactly 1 at ρ = 0 (closed form 1 − ρ²/2).

### Acceptance Criteria (AD-M-15)

- [ ] The page distinguishes conditional from marginal statements and names the independence condition.
- [ ] The test passes.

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
