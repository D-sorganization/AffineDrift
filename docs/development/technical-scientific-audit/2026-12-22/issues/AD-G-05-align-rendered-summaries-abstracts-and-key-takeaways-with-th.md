# AD-G-05: Align Rendered Summaries, Abstracts, and Key Takeaways With the Bodies' Attribution Limits

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-05`                                                                                                                    |
| Severity                 | Medium                                                                                                                       |
| Category                 | scientific-accuracy                                                                                                          |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | correction                                                                                                                   |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                                   |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 2                                                                                                                            |
| Depends On               | None                                                                                                                         |
| Related                  | None                                                                                                                         |
| Shares Files With        | `AD-G-01`, `AD-G-08`, `AD-I-06`, `AD-K-07`, `AD-K-09`, `AD-L-06`, `AD-M-06`, `AD-M-24`                                       |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | overlaps F-AD-001, F-AD-002, TH-05 (bodies fixed; front matter and lead paragraphs not)                                      |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `articles/drift-control-ratio.qmd` (lines 683)
- `articles/drift-is-the-past-control-is-the-present.qmd` (lines 14, 33)
- `articles/theory-part2.qmd` (lines 18)
- `articles/zero-torque-counterfactual.qmd` (lines 15-19)
- `config/maturity.yml` (lines 96-98)

## Problem

`scripts/filters/summary-takeaways.lua` renders `summary-plain` and `key-takeaways` at the top of each page, "visible without interaction". On the three central pages those fields still make the claims the bodies retract: that the counterfactuals show how much of a swing _path_ or clubhead _speed_ comes from muscle versus drift, that ZTCF zeroes "muscular torques" and "isolates passive momentum transfer", and that the split is "unique". One lead paragraph says the speed question "has an exact answer". An uncited "suggested by forward dynamic simulations" supports a skill-level hypothesis on a page whose rung is `mathematical-identity`.

## Evidence

`articles/zero-torque-counterfactual.qmd:15-19`:

```text
summary-plain: "This article explains the Zero-Torque test step by step. The method shows what the club does when muscle push stops, without guessing what the golfer intended."
abstract: "... causal attribution limits for isolating passive momentum transfer from active muscle torques in the golf swing."
key-takeaways:
  - "ZTCF computes the forward-dynamics trajectory that results when muscular torques are set to zero."
  - "The counterfactual isolates passive drift evolution under identical initial phase conditions."
```

Same file, body: `:63` "ZTCF is a model intervention. It is not a limp body and it is not no muscle."; `:132` "deterministic software regression, not a human or cross-engine validation."; `:22` `evidence-level: "Simulation (Qualified Multi-Body)"` while `:31` `next-gate: "Simscape multi-body qualification against calibrated kinematic motion capture."`

`articles/theory-part2.qmd:18`: `summary-plain: "This article sets up two test baselines: zero torque and zero speed. These tests show how much of a swing path comes from natural drift versus muscle push."`; `:23`: "Counterfactual trajectories reveal control attribution while remaining bounded by model authority."

`articles/drift-is-the-past-control-is-the-present.qmd:33`: "Every golfer wonders how much clubhead speed comes from muscle power versus "letting the club swing." In control theory and multibody mechanics, that question has an exact answer, but only if you ask it in a stated model at a single frozen instant." `:16`: "Instantaneous acceleration decomposes uniquely, for a given model, …". `:17`: "ZTCF and ZVCF isolate different counterfactual baselines to clarify muscle vs. momentum contributions." `:167`: "a compelling testable hypothesis—suggested by forward dynamic simulations, though awaiting cohort-wide … validation". `:170`: "the swing is propelled by massive passive drift (ZTCF)."

`articles/drift-control-ratio.qmd:683`: "— the counterfactual operation that separates drift from control".

## Why It Is Wrong

- The identity `a = a_d + HBτ` splits _acceleration_ at a fixed state. Clubhead _speed_ and swing _path_ are integrals of the whole history; `NOTATION.md:120-122` and every body say integrated counterfactuals do not add, and `drifter-manifesto.qmd:582` says neither operation "partitions clubhead speed into percentages supplied by 'physics' and 'the player.'" So the speed question does not have an exact answer at a frozen instant; only the acceleration question does.
- The pointwise family member does not compute a trajectory, and the declared input is a net generalized torque, not muscle (`pages/glossary.qmd` ZTCF entry: "zero declared input does not mean absent muscle activation").
- "Zero speed" is `zvbl/1`, not the `zvcf/2` the same article defines four lines later (`theory-part2.qmd:22`).
- "Uniquely" holds only after the input channel, constraint set and retained states are declared; the consolidated edition states "A different operator can move ZTCF and ZVCF while Total stays fixed" (`affine-nature-golf-swing.qmd:808`).
- "Qualified Multi-Body" is asserted while the next gate is multi-body qualification; the body's evidence is one 10 ms, 10-step RK4 regression fixture on a planar three-link model.
- No simulation comparing skill groups exists in the cited material; the hypothesis has no stated source. Refutation attempt: the bodies are carefully bounded and I found no place where the _body_ derivations depend on these sentences — the defect is confined to the framing text, but that is the text most readers (and search snippets, via `abstract`) see.

## Impact

The most visible sentences on the site's three core pages promise the attribution the project's own evidence policy forbids, and present a regression fixture as a qualified multibody simulation. This is the same class of overclaim the two prior reviews were commissioned to remove.

## Fix Specification

Edit only the listed lines; keep every other field.

1. `zero-torque-counterfactual.qmd:15` → `summary-plain: "This article explains the Zero-Torque test step by step. It shows what a stated model predicts when its declared torque input is set to zero. That is not the same as a golfer relaxing, and it does not say what the golfer intended."`
2. `:16` abstract tail → "… boundary intervention conventions, and the limits on reading a zero-declared-input model comparison as a statement about muscles or passive momentum transfer."
3. `:18` → `"The ZTCF family sets the declared torque input to zero: a pointwise sample, a stitched trace, a forward integration, or a branched integration."`; `:19` → `"A forward or branched ZTCF shows the model's zero-input evolution from a stated state; it is a model comparison, not a measurement of passive tissue."`
4. `:12` and `:22`: either (a, preferred) set `evidence-rung: "manufactured-fixture"` with `evidence-level: "Manufactured fixture (pinned planar three-link regression)"`, or (b) keep `qualified-simulation` and add to the repo the numerical checks the ladder requires (`config/maturity.yml:96-98`): a step-halving convergence test and an independent-engine cross-check (the Pinocchio comparison in `../evidence/AD-G/pin_check.py.txt` shows one is feasible), then cite them under `establishes`. Do not leave label and `next-gate` contradicting each other.
5. `theory-part2.qmd:18` → `summary-plain: "This article sets up two model tests: zero torque, and the acceleration added by the torque at one instant. They split the model's acceleration at a frozen instant. They do not split a whole swing path or clubhead speed."`; `:19` replace "it attributes acceleration outcomes to drift versus control without biological overclaims" with "it splits instantaneous model acceleration into drift and control terms without biological attribution"; `:21` → "The ZTCF family evaluates or integrates the model with the declared actuator inputs set to zero."; `:23` → "Counterfactual trajectories are finite model comparisons; they do not add and do not assign causal shares."
6. `drift-is-the-past…qmd:14` and `:33`: replace the first two sentences with "Golfers often ask how much clubhead speed comes from muscle power versus 'letting the club swing.' Mechanics cannot answer that question as posed: speed is built over the whole swing. What a stated model can answer exactly is narrower — how the clubhead's _acceleration_ at one frozen instant splits into drift and control." `:16` replace "decomposes uniquely, for a given model," with "decomposes exactly, once the model, input channel and constraints are declared,". `:17` → "Pointwise ZTCF and ZVCF are the drift and control terms of that instantaneous split; they are model terms, not muscle and momentum shares." `:58` replace "this zero-muscle-torque baseline" with "this zero-declared-torque baseline". `:167` delete "suggested by forward dynamic simulations, though" (or add a citation to a specific study and its result). `:170` replace "the swing is propelled by massive passive drift (ZTCF)" with "the hypothesis is that the model's drift term is then large relative to its control term". `:178` → "— Technical derivation and integration algorithms for the zero-declared-input comparisons."
7. `drift-control-ratio.qmd:683` → "— the zero-declared-input evaluations used as the drift term".
8. Re-run `python3 scripts/check_readability.py` (`summary-plain` is scored against the grade-10 lay-block target; the report file it writes must not be committed) and `python3 -m scripts.regenerate_claim_audit_evidence`.

## Tests to Add

- `tests/test_core_theory_front_matter_claims.py::test_no_attribution_overclaims_in_rendered_summaries` — parse the YAML front matter of the four files; assert `summary-plain`, `abstract` and each `key-takeaways` item contain none of: "muscle push", "muscular torques", "isolating passive momentum", "how much of a swing path", "muscle vs. momentum", "decomposes uniquely".
- `…::test_ztcf_evidence_label_not_ahead_of_next_gate` — if `caveats.next-gate` contains "qualification", `caveats.evidence-level` must not contain "Qualified".

## Acceptance Criteria

- [ ] No rendered summary/takeaway on the four pages claims a path-, speed- or muscle-level attribution.
- [ ] The ZTCF article's evidence label and next gate no longer contradict each other.
- [ ] The skill-level hypothesis either cites a source or carries no evidentiary clause.
- [ ] Readability and trust-ledger gates pass.

## Size and Dependencies

S (≈25 changed lines across four files). Independent.

## Merged Report AD-M-65: Bring the Lay Guide's Abstract and Key Takeaway Into Line With Its Body

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-65)

The body now says that drift and control are a model-level accounting split, not a separation of muscle effort. The
abstract, the opening paragraph and a key takeaway still present the split as an answer to how much speed comes
from muscle.

### Evidence (AD-M-65)

`:17`: "ZTCF and ZVCF isolate different counterfactual baselines to clarify muscle vs. momentum contributions."
`:33`: "Every golfer wonders how much clubhead speed comes from muscle power versus \"letting the club swing.\" In
control theory and multibody mechanics, that question has an exact answer".
Corrected body, `:90`: "This is a model-level accounting boundary, not a physiological separation of active versus
passive muscle effort."

### Fix Specification (AD-M-65)

1. `:17`: "ZTCF and ZVCF separate a model's unforced acceleration from the part added by declared joint torques; they do not separate muscle from momentum."
2. `:33`: "Every golfer wonders how much clubhead speed comes from muscle power versus \"letting the club swing.\" Mechanics cannot answer that directly. It can answer a narrower question exactly: in a stated model at a single frozen instant, how much of the acceleration is **drift** and how much is **control**." Keep the parenthetical definitions that follow.
3. `:14` (abstract): apply the same change to its first two sentences.
4. Leave Table 1 and the co-contraction caveat unchanged.

### Tests to Add (AD-M-65)

- Extend `tests/test_tcr_zvcf_counterfactual_fixes.py::test_th05_and_th04_drift_is_the_past_contract` with the banned strings "muscle vs. momentum contributions" and "that question has an exact answer".

### Acceptance Criteria (AD-M-65)

- [ ] No rendered sentence on the page equates drift or control with muscle or momentum share.
- [ ] The extended test passes and fails on the current text.

## Reproduction Scripts

- [`pin_check.py.txt`](../evidence/AD-G/pin_check.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
