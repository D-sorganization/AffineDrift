---
issue: 6259
summary: "Declare all seventeen authors of the seth2018opensim OpenSim overview paper in references/affine-drift.bib, add Joy P. Ku between Michael A. Sherman and Scott L. Delp, and re-sign the neural-timing-feedback claim-audit review whose bib evidence moved"
next_step: "None outside this PR."
title: "Add Joy P. Ku to the OpenSim Overview Bib Entry"
paths: "references/affine-drift.bib,tests/test_bibliography_seth2018opensim_bib.py,tests/test_neural_timing_review_carry_forward.py,data/trust/claim_audit_inventory.json,data/trust/generated/claim_audit_report.json,data/research_protocols/library.json,data/research_protocols/public_summary.json,data/trust/proximal_distal_falsification_atlas.json,data/trust/generated/evidence_presentation_registry.json,reports/technical-review/neural-timing-digest-carry-forward.json,resources/resources-datasets.qmd"
---

The hand-curated `seth2018opensim` entry listed sixteen of the seventeen authors of
the OpenSim overview paper; `Joy P. Ku`, the fifteenth, was missing between
`Michael A. Sherman` and `Scott L. Delp`. AD-L-04 corrected the same list in
`data/bibliography.yaml` and `data/bibliography.json`, and its fix specification
names this bibliography as the third location. The name goes in inline, so the file
stays at 1510 lines and the `roberts2001contacttime` line pin is unmoved.

`references/affine-drift.bib` is bound evidence for the reviewed route
`/models/neural-timing-feedback.html` (audit `ad-route-8debf6763c2e`), so the digest
refresh expired that review. The page, its two includes, the three neural-timing
modules and `tests/test_neural_timing_protocol.py` were re-read against the #4037
`IntervalDecision` finding and are unchanged; the moved byte is an author field the
page does not cite. This is a digest-only carry-forward: the #4037 scientific review keeps its
`reviewed_on` 2026-08-29 (so the readiness history dates do not move),
`review_commit` names c4b65b14, and the pass is recorded in
`reports/technical-review/neural-timing-digest-carry-forward.json`.
