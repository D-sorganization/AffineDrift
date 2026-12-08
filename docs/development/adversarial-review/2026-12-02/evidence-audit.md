# Evidence, Citation, and Trust-Governance Review

Review date: 2026-12-02. This report concerns source content and supporting executable evidence, not a verified deployment of affinedrift.com. Findings are independent of publication authority: the pages repeatedly and correctly deny human, coaching, clinical, and population authority to manufactured fixtures. Those caveats do not make incorrect reporting mechanics correct.

## Confirmed Findings

### EVID-01: Population Outcome Labels Are Hardcoded Rather Than Evaluated

**Severity: Medium. Confidence: High; reproduced locally.**

The public protocol calls its example executable and deterministic (`models/population-generalization.qmd:99`, `models/population-generalization.qmd:156`, `models/population-generalization.qmd:192`). Its public ledger labels calibration negative and participant-level bias null (`models/population-generalization.qmd:161`). The implementation computes metrics from supplied observations but returns unconditional interpretation strings and statuses (`src/affine_control/population_generalization_evidence.py:127`, especially lines 134–136). The generator publishes these strings without checking their truth (`scripts/generate_population_generalization_report.py:49`).

The present stock example happens to have slope 0.5 and a participant-error range containing zero. However, the evaluator accepts changed manufactured observations and publishes incompatible findings. This undermines the page's claim to validate reporting mechanics, even though it cannot authorize human claims.

Reproduction from the repository root (read-only):

```python
from dataclasses import replace
from src.affine_control.population_generalization import evaluate_population_prediction
from src.affine_control.population_generalization_fixtures import (
    manufactured_observations, manufactured_split,
)

original = manufactured_observations()
for label, rows in (
    ("perfect", tuple(replace(r, observed=r.predicted) for r in original)),
    ("positive-bias", tuple(replace(r, observed=2*r.predicted+10) for r in original)),
):
    report = evaluate_population_prediction(rows, manufactured_split(), 2)
    print(label, report.calibration, report.participant_weighted_interval, report.outcomes)
```

Observed results:

| Case | Calibration Intercept / Slope | Reported Interval | Incompatible Finding |
|---|---|---|---|
| Perfect predictions | 0 / 1 | [0, 0] | Still says slope is below one and labels calibration negative |
| Positive bias | 10 / 2 | [20, 30] | Still says slope is below one and that interval includes zero |

**Correction:** Either explicitly restrict this function to the exact frozen fixture and reject every other observation set, or derive outcome labels and finding text from metrics and a declared decision rule. Retain the synthetic authority boundary. Add meaningful counterfactual checks for perfect, adversely calibrated, positive-only, negative-only, and zero-crossing errors. A regenerated stock report alone will not detect this defect.

### EVID-02: A Sample Range Is Presented as an Uncertainty Interval and Used to Classify Bias

**Severity: Medium. Confidence: High for the mathematical issue; interpretation bounded by explicit synthetic caveats.**

The uncertainty section says the report gives “participant-weighted error bounds” (`models/population-generalization.qmd:114`). The outcomes table calls participant-level mean bias null because its interval includes zero (`models/population-generalization.qmd:162`). In fact the implementation groups errors by participant, computes their means, and returns their minimum and maximum (`src/affine_control/population_generalization_evidence.py:122` through line 130). This is the observed range of participant means. There is no confidence level, sampling model, cluster bootstrap, posterior, or deterministic bound on unobserved errors. Nor is it an interval estimating the mean bias.

For example, participant errors [-1, 100, 100, 100] give range [-1, 100], which includes zero, but equal-participant mean bias is 74.75. Whether a statistically calibrated interval for that mean includes zero depends on a declared model and uncertainty procedure; sample-range inclusion cannot answer the question. The current fixture's [-5, 0] range is accurately computed but does not establish the scientific meaning attached to “Null.” This concern is distinct from EVID-01: making the label conditional on range inclusion would still use the wrong inferential quantity.

**Correction:** Rename the value `observed_participant_mean_error_range`, explicitly call it descriptive, and classify statistical mean-bias inference as unavailable for this fixture. Alternatively implement and document a justified hierarchical interval with its estimand, coverage or credibility level, cluster unit, and small-sample limitations. Distinguish the current row-weighted `mean_error` at line 128 from the equal-participant estimand whenever trial counts differ. Do not promote the example beyond synthetic reporting mechanics.

## Checks That Passed

The following were actually executed from `/workspace/AffineDrift`:

- `python3 -m scripts.check_qmd_citation_keys`: passed.
- `python3 -m scripts.check_citation_resolution`: passed for 379 QMD files.
- `python3 -m scripts.generate_claim_audit_inventory --check`: verified two generated reports.
- Supplemental use of `check_citation_resolution` with `QMD_PATHS=('models', 'evidence', 'repositories')`: 39 documents including the root; no violations. The ordinary checker omits these directory families, but the supplemental check found no current unresolved keys there.
- Recomputed all 32 SHA-256 entries in `resources/resources-datasets.qmd` against the matching checked-in schemas, ZTCF fixtures, and research-protocol files: no missing files or mismatches.
- Independently recomputed SHA-256 for every AffineDrift-local software-provenance path in `data/trust/claim_registry.json`: no mismatches.

The registry contains 13 claim records on 13 registered pages. It is explicitly a registry of registered claims; this is not evidence that every scientific assertion on every page has individual claim adjudication. Twelve records say `not_reviewed`; the DCR reachability record says `adjudicated`. The public claim ledger states its scope and scientific authority boundary. These are observed limits, not allegations of hidden validation.

## Coverage and Interpretation Limits

Examined the claim registry, critique-ledger structure and examples, route-audit inventory and generated public report, `evidence/claims.qmd`, dataset catalog, fixture explorer, population-generalization protocol and its evaluator/generator, active-impedance protocol, neural-timing protocol, model ladder, programming-companion authority and provenance sections, and representative central bibliography metadata. Citation checks cover key existence and configured bibliography resolution, not source truth or relevance. The inventory generator checks declared contracts and hashes, not independent scientific review.

The population, neural-timing, impedance, and model-ladder pages prominently mark evidence manufactured/synthetic and retain human/device/participant gates. No finding here asserts that these pages claim measured golfer validation. The model ladder explicitly states that its factor-of-four convergence is prescribed and that zero prefix-map residual does not prove physical fidelity; those statements were not treated as scientific overclaims.

The explorer's current fixtures contain fewer than its 500-leaf display cap (largest inspected snapshot: 410 leaves), so the source claim of showing every field was not shown false for current data. Its browser validator is intentionally a keyword subset; no unsupported keyword in the current ZTCF schema was established in this review. General future-schema risks are not reported as current defects.

Not completed in this lane: DOI resolution against publisher/Crossref metadata, full-text paper verification, external data-license adjudication, participant/device experiments, or exhaustive manual reading of all scientific prose. A resolved citation key proves that an entry exists, not that a paper supports a claim. Bibliographic records without DOI or full author lists require primary-source follow-up rather than an unsupported allegation that the works are fabricated. Other review lanes cover mathematical arguments, golf physics, and biomechanics.
