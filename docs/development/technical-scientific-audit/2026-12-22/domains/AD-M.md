# AD-M: Findings Still Open From Earlier Reviews

Findings in this domain: 29 (9 Medium, 20 Low).

## Auditor Summary

_Written before independent verification. Where a count or severity here differs from the findings table, the table governs._

Two earlier reviews (2026-10-16 and 2026-12-02) recorded 91 findings. Checked again on the current source, 23 are fixed, 13 are partly fixed
and 55 are still present. The one Critical finding, four flagship figures that were hand-drawn curves, is fixed: the figures are now computed.
All four High findings of the 2026-12-02 review are fixed and guarded by tests.

Findings that another domain also reported are merged into that domain's issue. The findings on this page are the ones no other domain covers.
The complete table, with evidence and the draft issue for each earlier finding, is in
[prior-findings-status.md](../prior-findings-status.md).

## Coverage Ledger

- The current source was opened for all 91 findings. Of the open ones, 20 were reproduced numerically.
- Two test files were not run because their dependencies (matplotlib, Hypothesis) were missing in that environment. The full test suite, the Jest
  and Playwright lanes and a Quarto render were not run.
- Fixing pull requests come from the `SPEC.md` change log. The clone holds 50 commits, so the merges themselves were not inspected.
- Text in the tracked PDFs was compared with the sources for the proximal–distal, companion and Physics of Golf PDFs only.

## Findings

| ID                                                                                             | Severity | Category            | Confidence           | Size | Title                                                                                        |
| ---------------------------------------------------------------------------------------------- | -------- | ------------------- | -------------------- | ---- | -------------------------------------------------------------------------------------------- |
| [`AD-M-06`](../issues/AD-M-06-remove-the-remaining-incompatible-zvcf-definitions-and-the-v.md) | Medium   | docs-vs-code        | Confirmed-By-Reading | M    | Remove the Remaining Incompatible ZVCF Definitions and the "Velocity and Gravity Off" Recipe |
| [`AD-M-07`](../issues/AD-M-07-rebuild-or-withdraw-the-stale-monograph-pdf-that-still-print.md) | Medium   | docs-vs-code        | Confirmed-Reproduced | M    | Rebuild or Withdraw the Stale Monograph PDF That Still Prints the Legacy ZVCF Definition     |
| [`AD-M-11`](../issues/AD-M-11-separate-face-normal-depth-from-heel-toe-offset-in-the-canon.md) | Medium   | scientific-accuracy | Confirmed-By-Reading | S    | Separate Face-Normal Depth From Heel–Toe Offset in the Canonical CG Parameter                |
| [`AD-M-12`](../issues/AD-M-12-state-that-an-in-polygon-zmp-flag-is-not-a-contact-feasibili.md) | Medium   | docs-vs-code        | Confirmed-By-Reading | S    | State That an In-Polygon ZMP Flag Is Not a Contact-Feasibility Certificate                   |
| [`AD-M-17`](../issues/AD-M-17-correct-the-claim-that-axial-couple-bounds-move-the-force-sq.md) | Low      | scientific-accuracy | Confirmed-Reproduced | S    | Correct the Claim That Axial-Couple Bounds Move the Force-Square Minimiser                   |
| [`AD-M-18`](../issues/AD-M-18-replace-the-falsifier-that-cannot-refute-the-metric-dependen.md) | Medium   | validation-gap      | Confirmed-Reproduced | S    | Replace the Falsifier That Cannot Refute the Metric-Dependence Claim                         |
| [`AD-M-19`](../issues/AD-M-19-correct-the-defence-that-applied-loads-cannot-influence-the.md)  | Medium   | scientific-accuracy | Confirmed-By-Reading | S    | Correct the Defence That Applied Loads Cannot Influence the Ball During Impact               |
| [`AD-M-20`](../issues/AD-M-20-stop-endorsing-high-passive-drift-is-necessary-for-ball-spee.md) | Low      | scientific-accuracy | Confirmed-By-Reading | S    | Stop Endorsing "High Passive Drift Is Necessary for Ball Speed"                              |
| [`AD-M-24`](../issues/AD-M-24-finish-separating-the-pointwise-ztcf-from-the-forward-trajec.md) | Medium   | docs-vs-code        | Confirmed-By-Reading | M    | Finish Separating the Pointwise ZTCF From the Forward Trajectory                             |
| [`AD-M-25`](../issues/AD-M-25-add-a-tip-mass-to-the-executable-flexible-appendage-or-recor.md) | Low      | scientific-accuracy | Confirmed-Reproduced | S    | Add a Tip Mass to the Executable Flexible Appendage, or Record It as Out of Scope            |
| [`AD-M-28`](../issues/AD-M-28-report-prose-presence-tests-separately-from-behavioural-test.md) | Low      | validation-gap      | Confirmed-By-Reading | M    | Report Prose-Presence Tests Separately From Behavioural Tests                                |
| [`AD-M-30`](../issues/AD-M-30-give-the-linters-and-type-checker-one-version-each.md)           | Low      | architecture        | Confirmed-By-Reading | S    | Give the Linters and Type Checker One Version Each                                           |
| [`AD-M-31`](../issues/AD-M-31-build-the-wheel-under-test-in-a-temporary-directory.md)          | Medium   | validation-gap      | Confirmed-By-Reading | S    | Build the Wheel Under Test in a Temporary Directory                                          |
| [`AD-M-35`](../issues/AD-M-35-remove-the-last-links-to-files-that-do-not-exist.md)             | Medium   | docs-vs-code        | Confirmed-Reproduced | S    | Remove the Last Links to Files That Do Not Exist                                             |
| [`AD-M-36`](../issues/AD-M-36-remove-budget-entries-for-files-that-do-not-exist.md)            | Low      | architecture        | Confirmed-Reproduced | S    | Remove Budget Entries for Files That Do Not Exist                                            |
| [`AD-M-42`](../issues/AD-M-42-name-the-other-wrench-ordering-in-the-ch04-warning.md)           | Low      | scientific-accuracy | Confirmed-By-Reading | S    | Name the Other Wrench Ordering in the Ch04 Warning                                           |
| [`AD-M-45`](../issues/AD-M-45-label-penner-s-work-as-a-review-article.md)                      | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Label Penner's Work as a Review Article                                                      |
| [`AD-M-46`](../issues/AD-M-46-say-that-the-service-worker-prefetches-the-app-shell.md)         | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Say That the Service Worker Prefetches the App Shell                                         |
| [`AD-M-48`](../issues/AD-M-48-compare-replayed-branches-with-the-declared-tolerance.md)        | Low      | numerical-method    | Confirmed-By-Reading | S    | Compare Replayed Branches With the Declared Tolerance                                        |
| [`AD-M-49`](../issues/AD-M-49-tie-the-ztcf-model-authority-to-the-model-source.md)             | Low      | validation-gap      | Confirmed-By-Reading | S    | Tie the ZTCF Model Authority to the Model Source                                             |
| [`AD-M-50`](../issues/AD-M-50-record-the-driven-branch-in-the-ztcf-explorer-output.md)         | Low      | architecture        | Confirmed-By-Reading | S    | Record the Driven Branch in the ZTCF Explorer Output                                         |
| [`AD-M-51`](../issues/AD-M-51-verify-recorded-commit-identifiers-where-history-is-availabl.md) | Low      | validation-gap      | Confirmed-By-Reading | S    | Verify Recorded Commit Identifiers Where History Is Available                                |
| [`AD-M-52`](../issues/AD-M-52-use-or-remove-the-unused-putting-constants.md)                   | Low      | scientific-accuracy | Confirmed-Reproduced | S    | Use or Remove the Unused Putting Constants                                                   |
| [`AD-M-55`](../issues/AD-M-55-describe-the-dry-and-contract-gates-as-what-they-check.md)       | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Describe the DRY and Contract Gates as What They Check                                       |
| [`AD-M-56`](../issues/AD-M-56-correct-the-css-mirror-claims-in-claude-md.md)                   | Low      | docs-vs-code        | Confirmed-By-Reading | S    | Correct the CSS Mirror Claims in CLAUDE.md                                                   |
| [`AD-M-57`](../issues/AD-M-57-attach-the-cross-origin-listener-before-page-load-in-the-wid.md) | Low      | validation-gap      | Confirmed-By-Reading | S    | Attach the Cross-Origin Listener Before Page Load in the Widget Specs                        |
| [`AD-M-58`](../issues/AD-M-58-declare-the-test-dependencies-as-an-installable-extra.md)        | Low      | architecture        | Confirmed-Reproduced | S    | Declare the Test Dependencies as an Installable Extra                                        |
| [`AD-M-59`](../issues/AD-M-59-remove-the-personal-windows-path-from-find-magic-numbers-py.md)  | Low      | implementation-bug  | Confirmed-By-Reading | S    | Remove the Personal Windows Path From find_magic_numbers.py                                  |
| [`AD-M-61`](../issues/AD-M-61-correct-the-executable-cell-claims-in-claude-md.md)              | Low      | docs-vs-code        | Confirmed-Reproduced | S    | Correct the Executable-Cell Claims in CLAUDE.md                                              |

## Findings Merged or Left Without a Draft Issue

- `AD-M-01` Make the Claim-Audit Evidence Gate Execute Evidence Instead of Hashing It: merged into [`AD-L-02`](../issues/AD-L-02-make-the-claim-audit-reviewed-state-depend-on-executed-evide.md).
- `AD-M-02` Replace the Mock DDP With the Existing iLQR Solver in SwingOptimizer: merged into [`AD-A-03`](../issues/AD-A-03-pass-the-configured-cost-weights-to-the-solver-in-swingoptim.md).
- `AD-M-03` Correct the Measurement Variance of the Equipment Contrast: merged into [`AD-A-06`](../issues/AD-A-06-correct-the-halved-measurement-variance-in-the-equipment-res.md).
- `AD-M-04` Finish the Floating-Base Convention Reconciliation on the Conventions Page: merged into [`AD-J-05`](../issues/AD-J-05-correct-the-jaxsim-base-velocity-row-on-the-conventions-page.md).
- `AD-M-05` Withdraw the Claim That Gear-Effect Sidespin Needs Bulge, Roll or a Tilted Normal: merged into [`AD-F-02`](../issues/AD-F-02-correct-the-ch28-claim-that-gear-effect-sidespin-needs-bulge.md).
- `AD-M-08` Reconcile the Vendored MJCF Snapshots With Their Declared Upstream Commit: merged into [`AD-J-09`](../issues/AD-J-09-regenerate-the-vendored-mjcf-snapshots-from-the-commit-they.md).
- `AD-M-09` Use the Horizontal Plane for the Face-Normal Azimuth in Appendix E: merged into [`AD-J-10`](../issues/AD-J-10-use-the-horizontal-axes-for-face-closure-and-low-point-in-ap.md).
- `AD-M-10` Point the Right-Positive Azimuth of the Z-Up Delivery Table at −Y: merged into [`AD-F-03`](../issues/AD-F-03-fix-the-mixed-frame-rows-in-the-notation-md-delivery-angle-t.md).
- `AD-M-13` State Which Hermite–Simpson Layout Resolves the Sine Excursion: merged into [`AD-H-04`](../issues/AD-H-04-state-which-hermite-simpson-layout-resolves-the-sine-excursi.md).
- `AD-M-14` Replace the Additive Posterior-Information Formula With the Schur Complement: merged into [`AD-H-02`](../issues/AD-H-02-replace-the-additive-posterior-information-formula-with-the.md).
- `AD-M-15` Separate Conditional From Marginal Learning for the Unobserved Damping Coefficient: merged into [`AD-H-03`](../issues/AD-H-03-separate-conditional-from-marginal-learning-in-the-two-dampi.md).
- `AD-M-16` Replace the Positive-Semidefinite Condition on the Feedback Gain: merged into [`AD-H-05`](../issues/AD-H-05-replace-the-positive-semidefinite-condition-on-the-feedback.md).
- `AD-M-21` Update Critique Status Text That Describes Derivation Gaps Already Repaired: merged into [`AD-L-05`](../issues/AD-L-05-stop-critique-dispositions-from-overstating-what-was-adjudic.md).
- `AD-M-22` Stop Teaching That Software Maturity Shows Scientific Status: merged into [`AD-J-13`](../issues/AD-J-13-correct-five-small-statements-on-the-learning-software-model.md).
- `AD-M-23` Name the Metric and Conditions Behind the SwingNet Percentages: merged into [`AD-J-13`](../issues/AD-J-13-correct-five-small-statements-on-the-learning-software-model.md).
- `AD-M-26` Make the Riccati Convergence Test Relative to the Solution Size: merged into [`AD-A-10`](../issues/AD-A-10-scale-the-riccati-convergence-test-and-report-the-real-failu.md).
- `AD-M-27` Put the Physics Kernels in the Critical-Module Coverage Gate: merged into [`AD-K-08`](../issues/AD-K-08-javascript-coverage-is-measured-but-has-no-floor-and-the-san.md).
- `AD-M-29` Extend Cache Invalidation to Images and PDFs: merged into [`AD-K-04`](../issues/AD-K-04-service-worker-cache-trim-evicts-the-precached-offline-page.md).
- `AD-M-32` Give the End-Mass Double Pendulum Its Own Name: merged into [`AD-B-07`](../issues/AD-B-07-give-the-rl-funnel-comparison-a-valid-baseline-and-honour-it.md).
- `AD-M-38` Separate Centre-of-Mass and Rotational Velocity Changes in the Ch28 Impact Example: merged into [`AD-F-02`](../issues/AD-F-02-correct-the-ch28-claim-that-gear-effect-sidespin-needs-bulge.md).
- `AD-M-39` Label the Rest-State Sample as a Drift Acceleration: merged into [`AD-G-08`](../issues/AD-G-08-label-the-ztcf-worked-example-result-as-an-acceleration-not.md).
- `AD-M-40` Correct the 14° Row of the Ch31 Carry Table: merged into [`AD-F-05`](../issues/AD-F-05-recompute-the-ch31-carry-table-and-align-the-two-editions.md).
- `AD-M-41` Recompute the Drag-Only Carry Column From Its Declared Inputs: merged into [`AD-F-05`](../issues/AD-F-05-recompute-the-ch31-carry-table-and-align-the-two-editions.md).
- `AD-M-43` Remove the Bounded Particular Solution From the Resonance Remark: merged into [`AD-D-04`](../issues/AD-D-04-replace-the-resonance-sentence-in-volume-ii-which-relies-on.md).
- `AD-M-44` Write the Hyperplane Criterion With the Dimension of the Tangent Space: merged into [`AD-H-06`](../issues/AD-H-06-write-the-hyperplane-criterion-with-the-tangent-space-dimens.md).
- `AD-M-47` Set Integrator Tolerances for the RL-Funnel Reference Trajectory: merged into [`AD-B-07`](../issues/AD-B-07-give-the-rl-funnel-comparison-a-valid-baseline-and-honour-it.md).
- `AD-M-54` Replace or Remove the Test-Count Guard That Cannot Fire: merged into [`AD-K-08`](../issues/AD-K-08-javascript-coverage-is-measured-but-has-no-floor-and-the-san.md).
- `AD-M-64` Rebuild or Mark as Superseded the Pinned Physics of Golf PDF: merged into [`AD-E-01`](../issues/AD-E-01-rebuild-the-committed-physics-of-golf-pdf-and-gate-it-on-sou.md).
- `AD-M-65` Bring the Lay Guide's Abstract and Key Takeaway Into Line With Its Body: merged into [`AD-G-05`](../issues/AD-G-05-align-rendered-summaries-abstracts-and-key-takeaways-with-th.md).
- `AD-M-66` Apply the Corrected Grip and Velocity Thresholds to the Governed ZTCF Atlas: merged into [`AD-J-04`](../issues/AD-J-04-bring-the-governed-falsification-atlases-into-line-with-the.md).
- `AD-M-33` Share One Fixed-Step RK4 Implementation: no draft issue. Housekeeping item from the 2026-10-16 review. It is still open, but the fleet rules tell agents not to open cleanup issues for existing gaps, so it is listed in prior-findings-status.md and has no draft issue.
- `AD-M-34` Decide the Future of the Protocol-Declaration Modules: no draft issue. Housekeeping item from the 2026-10-16 review. It is still open, but the fleet rules tell agents not to open cleanup issues for existing gaps, so it is listed in prior-findings-status.md and has no draft issue.
- `AD-M-37` Decide Whether Terminal Transcripts Stay in the Repository: no draft issue. Housekeeping item from the 2026-10-16 review. It is still open, but the fleet rules tell agents not to open cleanup issues for existing gaps, so it is listed in prior-findings-status.md and has no draft issue.
- `AD-M-53` Import Standard Gravity From One Module: no draft issue. Housekeeping item from the 2026-10-16 review. It is still open, but the fleet rules tell agents not to open cleanup issues for existing gaps, so it is listed in prior-findings-status.md and has no draft issue.
- `AD-M-60` Reduce the Triple Lint Exemption on test_critical_physics_fixes.py: no draft issue. Housekeeping item from the 2026-10-16 review. It is still open, but the fleet rules tell agents not to open cleanup issues for existing gaps, so it is listed in prior-findings-status.md and has no draft issue.
- `AD-M-62` Decide How the Stylesheet Budget Should Work: no draft issue. Housekeeping item from the 2026-10-16 review. It is still open, but the fleet rules tell agents not to open cleanup issues for existing gaps, so it is listed in prior-findings-status.md and has no draft issue.
- `AD-M-63` Decide Whether Built PDFs Belong in Git: no draft issue. Housekeeping item from the 2026-10-16 review. It is still open, but the fleet rules tell agents not to open cleanup issues for existing gaps, so it is listed in prior-findings-status.md and has no draft issue.
