# AD-G-10: Add Glossary Entries for ZVCF (`zvcf/2`) and the Zero-Velocity Baseline (`zvbl/1`)

| Field                    | Value                                                                                                                        |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-G-10`                                                                                                                    |
| Severity                 | Low                                                                                                                          |
| Category                 | docs-vs-code                                                                                                                 |
| Auditor Confidence       | Confirmed-By-Reading                                                                                                         |
| Independent Verification | Not independently re-verified                                                                                                |
| Domain                   | [AD-G](../domains/AD-G.md) — Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space |
| Suggested Issue Template | Bug report                                                                                                                   |
| Suggested Labels         | `bug`                                                                                                                        |
| Size                     | S                                                                                                                            |
| Suggested Assignee       | Low-level agent                                                                                                              |
| Wave                     | 3                                                                                                                            |
| Depends On               | `AD-G-01`, `AD-G-02`                                                                                                         |
| Related                  | None                                                                                                                         |
| Shares Files With        | None                                                                                                                         |
| Owner Decision Needed    | No                                                                                                                           |
| Prior Coverage           | none                                                                                                                         |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                               |

## Locations

- `data/glossary.yml`
- `pages/glossary.qmd`

## Problem

The site glossary defines the ZTCF family, Drift, DCR and Null Space but has no entry for ZVCF or the zero-velocity baseline. It is the one place a lay reader would look up the acronym, and ZVCF is the term whose meaning was reversed twice.

## Evidence

`grep -c -i 'zvcf\|zero-velocity\|zero velocity\|zvbl' pages/glossary.qmd` → `0`. `data/glossary.yml` top-level keys matching `zero|zvcf|zvbl`: only `zero-torque-counterfactual` (line 750). All 101 rendered "Read in Context" links match their YAML `canonical_page` (checked by script), so the generator is healthy; the entries are simply absent.

## Why It Is Wrong

`NOTATION.md:96-137` and `pages/notation-quick-reference.qmd` list ZVCF beside ZTCF as canonical acronyms; the glossary is declared the plain-language bridge to them.

## Impact

Readers arriving from lay articles (which link `glossary.html#zero-torque-counterfactual`) have no plain-language ZVCF definition and fall back on the inconsistent article prose (AD-G-01, AD-G-02).

## Fix Specification

1. Add to `data/glossary.yml` (keep alphabetical placement; the generator sorts by `name`):

```yaml
zero-velocity-baseline:
  name: "Zero-Velocity Baseline (ZVBL)"
  plain: "What a model's acceleration would be at the same pose if every speed were reset to zero and the chosen control input were zero. It shows the pull of gravity, springs and other pose-dependent loads in the model."
  technical: "`zvbl/1` is $a(q,0,0)$ on the declared constraint branch. It is a static configuration-bias diagnostic and is not the ZVCF control component. `zvcf/1` is a read-only legacy alias."
  symbols:
    - "a_{\\mathrm{ZVBL}}"
  canonical_page: "pages/notation.qmd"

zero-velocity-counterfactual:
  name: "Zero-Velocity Counterfactual (ZVCF)"
  plain: "The part of a model's acceleration at one frozen instant that its chosen control input adds. It is not a measure of muscle effort, and it does not add up over a whole swing."
  technical: "Canonical `zvcf/2` is $a(q,v,\\tau)-a(q,v,0)=HB\\tau=M^{-1}P_cB\\tau$, reducing to $M^{-1}\\tau$ for an unconstrained rigid plant with $B=I$. At a fixed state $a_{\\mathrm{ZTCF}}+a_{\\mathrm{ZVCF}}=a_{\\mathrm{full}}$; integrated counterfactual trajectories do not add. Zeroing velocity and gravity does not isolate it when elastic, preload or constraint loads remain."
  symbols:
    - "a_{\\mathrm{ZVCF}}"
  canonical_page: "articles/theory-part2.qmd"
```

2. Regenerate with `python3 scripts/generate_site_glossary.py` (do not hand-edit `pages/glossary.qmd`).
3. Run `python3 scripts/check_readability.py` (it scores `plain` lay text against the grade-10 target; it writes `readability-report.json`, which must not be committed) and `python3 scripts/check_title_case.py`.

## Tests to Add

- `tests/test_site_glossary.py::test_glossary_defines_zvcf_and_zvbl` — YAML has both keys; the `zero-velocity-counterfactual` technical text contains `zvcf/2` and `HB\tau`; the `zero-velocity-baseline` text contains `a(q,0,0)`.

## Acceptance Criteria

- [ ] `pages/glossary.html#zero-velocity-counterfactual` and `#zero-velocity-baseline` exist after render.
- [ ] `tests/test_site_glossary.py` passes (`test_glossary_canonical_pages_resolve`, `test_pages_glossary_qmd_exists_and_covers_all_terms`).

## Size and Dependencies

S. After AD-G-01/02 so the linked article text is consistent.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
