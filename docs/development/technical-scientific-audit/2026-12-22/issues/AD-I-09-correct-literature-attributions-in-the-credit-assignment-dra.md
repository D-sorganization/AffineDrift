# AD-I-09: Correct Literature Attributions in the Credit-Assignment Draft Before It Leaves Draft

| Field                    | Value                                                                                                                                                    |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-I-09`                                                                                                                                                |
| Severity                 | Low                                                                                                                                                      |
| Category                 | scientific-accuracy                                                                                                                                      |
| Auditor Confidence       | Plausible                                                                                                                                                |
| Independent Verification | Not independently re-verified                                                                                                                            |
| Domain                   | [AD-I](../domains/AD-I.md) — Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning                                 |
| Suggested Issue Template | correction                                                                                                                                               |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                                               |
| Size                     | S                                                                                                                                                        |
| Suggested Assignee       | Senior agent or interactive session                                                                                                                      |
| Wave                     | 3                                                                                                                                                        |
| Depends On               | None                                                                                                                                                     |
| Related                  | None                                                                                                                                                     |
| Shares Files With        | `AD-I-06`                                                                                                                                                |
| Owner Decision Needed    | No                                                                                                                                                       |
| Prior Coverage           | None. The file is `draft: true`, `draft-mode: unlinked` (`:14-15`); reported because these are specific, cheap corrections that should gate publication. |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                           |

## Locations

- `articles/biological-credit-assignment-golf-swing-retraining.qmd` (lines 193)

## Problem

The draft's equations are consistent, but several sentences state more than the cited sources support, or attribute a result to the wrong source.

## Evidence

- `:193` "This rule is mathematically equivalent to policy-gradient reinforcement learning (e.g., REINFORCE / actor–critic)". A three-factor rule equals a REINFORCE estimator only when the eligibility trace is the score function of a stochastic unit and the modulator is reward minus a baseline; in general it is an approximation.
- `:232` "Gabriele Wulf [-@wulf2013] established the **Constrained Action Hypothesis**". The hypothesis was proposed by Wulf, McNevin and Shea (2001); the 2013 item is a review. "Established" overstates a hypothesis whose effect sizes later bias-corrected syntheses have questioned (verify the current meta-analytic status before publication).
- `:238` "exhibit **savings**—rapid re-emergence upon re-exposure to familiar cues or stress." Savings is faster relearning on re-exposure to the perturbation. Re-emergence of the earlier behavior without re-exposure is spontaneous recovery.
- `:240` the two-state model is cited to `@shadmehr2010` (a review). The model is Smith, Ghazizadeh and Shadmehr (2006). The text also maps the fast state to "explicit strategy" and later treats the golfer's legacy swing as the slow state, which is an extrapolation from short-term adaptation paradigms.
- `:252` "@shea1979 proved that …" with a 7-iron example. Shea and Morgan (1979) was a laboratory barrier-knockdown task; one experiment does not prove a principle, and applied-sport contextual-interference effects are smaller and less consistent.
- `:253` "@schollhorn2016 formalized _Differential Learning_". Check the bibliography entry; differential learning was introduced by Schöllhorn around 1999–2000.
- `:260` sleep-spindle replay findings (`@ramanathan2015`, `@lemke2021`) are rodent reach-to-grasp studies; the species is not stated.
- `:262` "marathon 200-ball range sessions violate both principles … depriving the brain of the offline sleep-spindle replay windows". A long waking session does not remove subsequent sleep. The sentence ends with the honest qualifier "that comparison is not a measured result of this article", but "30–60 purposeful reps" has no source.

## Why It Is Wrong

Each item is a mismatch between the strength or attribution of the claim and the cited work, as described per bullet. None affects the article's equations.

## Impact

The article's audience is coaches and golfers; "proved", "established" and a specific rep count will be read as settled science and as a prescription.

## Fix Specification

1. `:193`: "Under specific choices (a score-function eligibility trace and a reward-minus-baseline modulator) this rule is a REINFORCE-type policy-gradient estimator; more generally it approximates one."
2. `:232`: "Wulf, McNevin and Shea proposed the **Constrained Action Hypothesis** [cite the 2001 paper]; Wulf's review [-@wulf2013] summarizes supporting studies. Later syntheses report smaller, bias-sensitive effects, so the hypothesis is treated here as a working model." Add the 2001 reference and, after verifying it, the relevant meta-analysis to the `.bib`.
3. `:238`: "…persist and exhibit **savings** (faster relearning on re-exposure) and **spontaneous recovery** (partial return of the earlier behavior after washout)."
4. `:240`: cite Smith, Ghazizadeh and Shadmehr (2006) for the model and add "Mapping a consolidated legacy swing onto the slow state is an analogy; the model was fit to within-session adaptation."
5. `:252`: replace "proved" with "reported, in a laboratory barrier-knockdown task,"; add "Field studies in sport show smaller and less consistent effects."
6. `:253`: replace "formalized" with "describes", or cite the original source after checking the `.bib` entry.
7. `:260`: insert "in rodents" after "Electrophysiological recordings".
8. `:262`: delete "while depriving the brain of the offline sleep-spindle replay windows required to consolidate synaptic changes"; replace "(30–60 purposeful reps)" with "(a few dozen deliberate repetitions; the number is illustrative)".
9. Do not remove the "not a measured result of this article" qualifier.

## Tests to Add

- None beyond the existing bibliography check; add the new `.bib` keys so `[@key]` resolution passes.

## Acceptance Criteria

- [ ] No sentence uses "proved" or "established" for an empirical motor-learning effect.
- [ ] Savings and spontaneous recovery are defined correctly.
- [ ] Original sources are cited for the Constrained Action Hypothesis and the two-state model.
- [ ] Species is stated for the replay studies.

## Size and Dependencies

S. Needs a person or agent with literature access to verify items 2 and 6 (see Open Questions).

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
