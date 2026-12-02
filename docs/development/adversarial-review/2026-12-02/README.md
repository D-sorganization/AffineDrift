# Adversarial Technical Review — December 2, 2026

## Scope and Baseline

Requested deliverable: detailed adversarial review of AffineDrift website technical content, preserved in incremental commits and a draft pull request. Baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6` on `main`. Review artifacts do not change scientific content or certify its correctness.

Six parallel reviewers examine control theory, geometry and books, golf physics, biomechanics, scientific evidence, and integration documentation. Each report records concrete evidence, severity, confidence, proposed correction, and coverage limits. Source locations refer to the baseline checkout; subsequent edits may shift line numbers.

## Method and Interpretation

Challenge definitions, units, signs, limiting cases, identifiability, causal conclusions, numerical methods, data provenance, and implementation correspondence. Prefer algebraic counterexamples and local executable checks to unsupported criticism. Distinguish a false assertion from a missing assumption, an evidence gap, and a future experiment. Existing caveats matter. Numerical reproductions establish the stated example, not a universal theorem.

High severity means a central scientific inference or executable result can be wrong; medium means a locally consequential error or missing condition; low means a narrower ambiguity. These are scientific review priorities, not security ratings. Findings require independent review before source corrections.

## Coverage Ledger

`source-inventory.csv` enumerates Quarto source candidates with line counts and obvious render exclusions. It is an inventory, not a claim that every equation was verified. `_quarto.yml` controls website inclusion; nested project metadata, linked PDFs, JavaScript, Python, bibliography, and data require additional inspection. Domain reports identify actual review depth and unresolved scope. Local source review does not establish that the deployed website serves the same revision.

## Reports

Reports are being assembled incrementally. The final checkpoint will index completed domain reports and validation results here.
