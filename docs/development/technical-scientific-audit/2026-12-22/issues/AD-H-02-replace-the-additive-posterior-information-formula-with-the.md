# AD-H-02: Replace the Additive Posterior-Information Formula With the Schur Complement

| Field                    | Value                                                                                                                                                              |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-H-02`                                                                                                                                                          |
| Severity                 | Medium                                                                                                                                                             |
| Category                 | scientific-accuracy                                                                                                                                                |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                                                      |
| Domain                   | [AD-H](../domains/AD-H.md) — Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages                                           |
| Suggested Issue Template | correction                                                                                                                                                         |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                                         |
| Size                     | S                                                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                                                    |
| Wave                     | 2                                                                                                                                                                  |
| Depends On               | None                                                                                                                                                               |
| Related                  | `AD-H-03`, `AD-H-04`, `AD-H-05`, `AD-H-08`                                                                                                                         |
| Shares Files With        | `AD-C-07`, `AD-D-01`, `AD-H-01`, `AD-H-03`, `AD-H-04`, `AD-H-05`, `AD-H-07`, `AD-H-08`, `AD-J-04`, `AD-L-02`                                                       |
| Owner Decision Needed    | No                                                                                                                                                                 |
| Prior Coverage           | overlaps BIO-02 (Still present). New here: status at the current checkout, a re-run of the counterexample, the direction of the error, and exact replacement text. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                                     |

## Locations

- `articles/forward_dynamics_matching/18_adaptive_design.qmd` (lines 115-118, 115-119, 115-121)
- `articles/forward_dynamics_matching/source_manifest.json`
- `data/trust/claim_audit_inventory.json`
- `tests/test_forward_dynamics_matching_book.py` (lines 121-150)

## Problem

The chapter removes the nuisance column space from the dimension Jacobian using the _unregularised_
nuisance Jacobian, then adds the prior precision afterwards. That is only correct when nuisance
variables have no prior. The same chapter gives nuisance variables priors (translation priors at
line 55; controls, camera parameters and initial states are regularised throughout the book).

## Evidence

`articles/forward_dynamics_matching/18_adaptive_design.qmd:115-119`:

> Prior precision contributes separately:
>
> $$
> \mathcal I_{\mathrm{posterior}}=\mathcal I_{\mathrm{data}}+\Lambda_{\mathrm{prior}}.
> $$

`../evidence/AD-H/prior_recheck.py.txt`, one whitened residual `r = θ + ζ − y` with unit Gaussian priors on both:

```text
BIO-02 displayed recipe I_data + Lambda_prior = 1.0  correct marginal posterior precision (Schur) = 1.5  posterior variance: 1.0 vs 0.6666666666666666
```

## Why It Is Wrong

With Gauss–Newton blocks `H_θθ = J_θᵀJ_θ + Λ_θ`, `H_θζ = J_θᵀJ_ζ`, `H_ζζ = J_ζᵀJ_ζ + Λ_ζ`, the marginal
posterior precision of `θ` is the Schur complement `H_θθ − H_θζ H_ζζ⁻¹ H_ζθ`. Setting `Λ_ζ = 0` gives
`J_θᵀ(I − P_ζ)J_θ + Λ_θ`, which is the displayed formula. For `Λ_ζ ≻ 0` the subtracted term is
smaller, so the displayed formula **understates** posterior precision (here variance 1 instead of 2/3)
and can label a parameter "prior-dominated" when the data, through a constrained nuisance variable,
do inform it.

## Impact

Readers implementing the chapter's "crucial test" get a wrong identifiability verdict whenever nuisance
variables are regularised, which is the normal case in this book. The chapter is a design proposal, so
no shipped code is affected.

## Fix Specification

1. Replace lines 115–119 (the sentence and the display) with:

   ```markdown
   Prior precision enters through the joint local precision, not by adding it to the profiled data
   information. With independent Gaussian priors of precision $\Lambda_\theta$ and $\Lambda_\zeta$, the
   Gauss–Newton blocks are $H_{\theta\theta}=J_\theta^TJ_\theta+\Lambda_\theta$,
   $H_{\theta\zeta}=J_\theta^TJ_\zeta$ and $H_{\zeta\zeta}=J_\zeta^TJ_\zeta+\Lambda_\zeta$, and

   $$
   \mathcal I_{\mathrm{posterior}}
   =H_{\theta\theta}-H_{\theta\zeta}H_{\zeta\zeta}^{-1}H_{\zeta\theta}.
   $$

   Only when the nuisance variables carry no prior ($\Lambda_\zeta=0$, with a pseudoinverse if
   $J_\zeta$ is rank deficient) does this reduce to $\mathcal I_{\mathrm{data}}+\Lambda_\theta$. A
   nuisance prior limits compensation and so raises the posterior precision above that sum: for one
   residual $r=\theta+\zeta-y$ with unit priors on both, $\mathcal I_{\mathrm{data}}=0$ and the sum is
   $1$, but the marginal posterior precision is $2-\tfrac12=1.5$. This is a Gauss–Newton
   approximation; a full Hessian adds residual-curvature terms.
   ```

2. In the paragraph at line 121, change `supported only by $\Lambda_{\mathrm{prior}}$` to
   `supported only by $\Lambda_\theta$`.
3. Recompute the chapter's digest in `articles/forward_dynamics_matching/source_manifest.json`
   (SHA-256 of the front-matter-stripped body after `lstrip()`, UTF-8 — the rule in
   `tests/test_forward_dynamics_matching_book.py:121-150`), or that test fails.
4. Run `python3 -m scripts.regenerate_claim_audit_evidence` (the chapter is in
   `data/trust/claim_audit_inventory.json`). Do not regenerate the PDF preview in this PR unless the
   Pandoc/XeLaTeX toolchain is available; state in the PR handoff that the preview predates the fix.

## Tests to Add

- `src/tools/fdm_worked_examples.py`: add `profiled_posterior_precision(j_theta, j_zeta, lam_theta, lam_zeta)`
  returning the Schur complement, and `additive_posterior_precision(...)` returning
  `J_θᵀ(I−P_ζ)J_θ + Λ_θ`.
- `tests/test_fdm_worked_examples.py::test_nuisance_prior_raises_profiled_precision`: with
  `J_θ=J_ζ=[[1.0]]`, `Λ_θ=Λ_ζ=[[1.0]]` assert Schur `== 1.5` and additive `== 1.0` (closed form);
  with `Λ_ζ=0` and a random full-column-rank `J_ζ` assert the two agree to `1e-12`.
- `tests/test_fdm_content_guards_5608.py::test_adaptive_design_uses_schur_posterior_information`:
  assert `H_{\zeta\zeta}^{-1}` is in chapter 18 and
  `\mathcal I_{\mathrm{posterior}}=\mathcal I_{\mathrm{data}}+\Lambda_{\mathrm{prior}}` is not.

## Acceptance Criteria

- [ ] Chapter 18 displays the Schur-complement formula and states when it reduces to the sum.
- [ ] New tests pass; `tests/test_forward_dynamics_matching_book.py` passes with the updated digest.
- [ ] `scripts/reproduce_fdm_worked_examples.py --check` still exits 0.

## Size and Dependencies

S. Shares `source_manifest.json` with AD-H-03, AD-H-04, AD-H-05 and AD-H-08; do the four chapter fixes
first and AD-H-08 last, or all in one PR.

---

## Merged Report AD-M-14: Replace the Additive Posterior-Information Formula With the Schur Complement

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-14)

The chapter defines the data information after projecting out nuisance variables, then says the posterior
information is that quantity plus the prior precision. This is only true when the nuisance variables carry no
prior and the two priors are independent. Neither condition is stated.

### Evidence (AD-M-14)

`18_adaptive_design.qmd:115-118`: "Prior precision contributes separately: … `\mathcal I_{\mathrm{posterior}}=\mathcal I_{\mathrm{data}}+\Lambda_{\mathrm{prior}}.`"
Counterexample (`../evidence/AD-M/check_part3.py.txt`): one residual r = θ + ζ − y with unit prior precision on both variables.

```text
joint precision [[2, 1], [1, 2]] -> marginal precision of theta = 2 - 1/2 = 1.5, variance 0.6667
chapter formula: I_data = 0 (theta is fully compensated by zeta) + 1 = 1.0, variance 1.0
```

### Fix Specification (AD-M-14)

1. Replace the sentence and display with the joint blocks H*θθ = J*θᵀJ*θ + Λ*θ, H*θζ = J*θᵀJ*ζ, H*ζζ = J*ζᵀJ*ζ + Λ*ζ and I_posterior = H*θθ − H*θζ H*ζζ⁻¹ H_ζθ.
2. State that it reduces to I*data + Λ*θ only when Λ*ζ = 0 (with a pseudoinverse if J*ζ is rank deficient), and that it is a Gauss–Newton approximation.
3. Include the one-residual example (1.5 versus 1.0) in one sentence.
4. Keep the following paragraph's data-only versus prior-supported distinction; change its symbol to Λ_θ.
5. Update the chapter digest in `articles/forward_dynamics_matching/source_manifest.json`.

### Tests to Add (AD-M-14)

- `tests/test_fdm_worked_examples.py::test_nuisance_prior_raises_profiled_precision`: J*θ = J*ζ = 1, unit priors → Schur 1.5, additive 1.0; with Λ*ζ = 0 and a random full-column-rank J*ζ the two agree to 1e-12.

### Acceptance Criteria (AD-M-14)

- [ ] The unconditional additive formula is gone and the reduction condition is stated.
- [ ] The test passes against a helper in `src/tools/fdm_worked_examples.py`.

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
