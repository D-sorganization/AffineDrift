# Dec 8 Owner Decision Sheet for AffineDrift

Owner Decision 4A, recorded on RM#3150 from Expert Panel `th_4d15783fb4dd`,
asks for a ruling on every AffineDrift issue the 2026-12-01 Codex audit
classified `NEEDS_OWNER_DECISION`. There are 37 issues plus 1 Dec 10
programming-companion bundle release item. This sheet does not close any
issue. Mark one ruling on each item before Dec 8.

- **Proceed** accepts the decision asked below as the implementation scope.
- **Defer** keeps the issue open and out of the current wave.
- **Close** records that the issue should be closed without that scope.

Audited `main` is `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6` (companion
bundle status updated after `#5933` `3200932e` merged on `main`).
Source audit: `codex-issue-audit-20261201/affinedrift.json`.
Tracking epic: AffineDrift#5932.
Companion recommendation sheet: [ad-dec8-owner-decision-sheet-2026-12-02.md](ad-dec8-owner-decision-sheet-2026-12-02.md).

## Deadline-Ordered Summary

| Deadline Tier | Target Date | Scope | Count |
| --- | --- | --- | --- |
| Tier 1 — Active Wave B, Publication, Security, and Content | Due Dec 8 | ZTCF/ZVCF & CF/CP (`#5122`, `#5915`, `#5917`), article sign-offs (`#5134`, `#5135`, `#5393`, `#5408`, `#5416`), DNS (`#5203`), rendering (`#5248`, `#5253`), Alpha War (`#5206`, `#5365`–`#5463`), platform/governance (`#5550`, `#5565`, `#5606`, `#5632`, `#5923`) | 32 issues |
| Tier 2 — Programming-Companion Bundle Release | Due Dec 10 (ruled by Dec 8) | `UpstreamDrift` artifact `13791484652` expiry (`2026-12-10T18:48:42Z`) and `draft` release decision | 1 release item |
| Tier 3 — Deferred Expansions and Long-Term Holds | Reaffirm or promote by Dec 8 | Humanoid & blocked Tangent-Space/Baseball expansions (`#5172`, `#5186`, `#5187`, `#5201`), Ask an Expert help desk (`#5204`) | 5 issues |
| **Total** | **Dec 8 / Dec 10** | **All Owner Decision 4A items** | **37 issues + 1 Dec 10 companion bundle item** |

## Deadline Tier 1 — Due Dec 8: Active Wave B, Publication, Security, and Content Rulings

### Zero-Torque and Counterfactual Experiments

#### Issue 5122
**Title:** [Epic: ZTCF + ZVCF additive decomposition and null-space visualization (companion to UD #13624)](https://github.com/D-sorganization/AffineDrift/issues/5122)
**Ask:** Agree the upstream export, coordinate frame, time base and additive tolerance with UD #13624. A real recorded fixture must establish closure for the overlay. #5911 overlaps, but also asks for shaft and gravity interventions.
**Why:** PR #5912 reconciles terminology. The v1 explorer is a teaching rollout. The requested recorded-swing additive vectors in both orders and a fixed-ZTCF null-space overlay have a different data contract from a terminology fix.
**Open pull requests:** [#5890](https://github.com/D-sorganization/AffineDrift/pull/5890) Add closed-chain ZTCF/ZVCF hand-load schema and loader
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5915
**Title:** [[EPIC] MORAD CF vs. CP Scientific Article, Reproducibility Bundle & Explorer (Panel th_de2fbca9a442, UD#16010)](https://github.com/D-sorganization/AffineDrift/issues/5915)
**Ask:** Recover the panel’s agreed experiment, audience, scientific acceptance and upstream evidence from UD #16010. Record which deliverables count before closing the epic.
**Why:** The epic body contains only a panel attribution. The linked UD #16010 also supplies a panel attribution without an experiment specification. PR #5921 implements WP-5 reproducibility schema and verification. WP-6 (#5917) remains open. An integrity verifier cannot establish article findings or explorer acceptance.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5917
**Title:** [CF/CP WP-6: Quarto scientific article & self-hosted OJS explorer (#5915)](https://github.com/D-sorganization/AffineDrift/issues/5917)
**Ask:** Confirm the WP-6 scope with the panel/UD owner: approved input bundle, CF/CP outcome measures, plotted comparisons, offline assets and publication gate. Use the existing verifier for inputs.
**Why:** The ticket body contains only parent and panel references. #5921 delivered a bundle schema and verifier, while the title asks for a Quarto article and a self-hosted OJS explorer. No experiment inputs or interaction acceptance are specified in the issue.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Article and Series Sign-Off

#### Issue 5134
**Title:** [Article idea: The Firm Lead Wrist as Preload: Backlash, Internal Wrench, and the Heavy Hit](https://github.com/D-sorganization/AffineDrift/issues/5134)
**Ask:** Dieter must clear the draft and its review conditions. Retain the conditional biological-model comparison at sign-off.
**Why:** The original “not drafted” status is stale. There is publication work on held PR #5158. The reduced biological model and the dead-zone example impose different limits on the preload hypothesis.
**Open pull requests:** [#5158](https://github.com/D-sorganization/AffineDrift/pull/5158) docs(articles): consolidate lead-wrist preload stack (#5134, do not merge)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5135
**Title:** [Article idea: Managing Slack in Linked Systems: When to Model It Away, When It Must Stay](https://github.com/D-sorganization/AffineDrift/issues/5135)
**Ask:** Reconcile the current navigation and article status with the owner’s clearance and lay review. Verify the source ledger before authorizing publication.
**Why:** The article and its regression tests exist. A draft or a previous merge does not establish the subsequent publication clearance. The thread also records a conflict between discoverability and the source gate.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5393
**Title:** [Article idea: Measured or modelled? Camera vs radar launch monitors and what each can see at impact](https://github.com/D-sorganization/AffineDrift/issues/5393)
**Ask:** Owner to approve drafting and the boundaries between measured, inferred and modelled launch quantities.
**Why:** PR #5504 registered the idea. Existing sensor chapters and the vendor review are reusable background, while the requested camera/radar observability article requires explicit drafting approval.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5408
**Title:** [[EPIC] Article: Measuring motion in the golf swing (rotation representations)](https://github.com/D-sorganization/AffineDrift/issues/5408)
**Ask:** Accept the review and render evidence and record the owner publication decision on MM-7.
**Why:** Two draft parts, analytic fixtures, figures and a render receipt exist on main. MM-7 (#5416) remains open and requires Assessment Board clearance and Dieter’s written approval.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5416
**Title:** [[MM-7] Dieter's sign-off and publish (gated)](https://github.com/D-sorganization/AffineDrift/issues/5416)
**Ask:** Supply a linked board decision and written owner sign-off on this issue before any listing or draft flag changes.
**Why:** Both article parts remain drafts. The render receipt establishes render work only. The issue explicitly reserves the publication decision to Dieter.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Site Operations

#### Issue 5203
**Title:** [DNS: add a DMARC record for affinedrift.com (start p=none, rua to dashboard@)](https://github.com/D-sorganization/AffineDrift/issues/5203)
**Ask:** DNS and Workspace owners must verify DKIM, publish the specified monitoring record, review aligned reports and record the review date. The repo citation identifies the site only.
**Why:** The audit host’s TXT lookup for _dmarc.affinedrift.com returned “DNS name does not exist”. This corroborates the monitoring-record gap. Git cannot prove Workspace DKIM alignment, receipt of aggregate reports, or the follow-up date.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Evidence and Rendering Measurement

#### Issue 5248
**Title:** [Epic: Evidence-first platform audit (ideas doc 2026-10-29)](https://github.com/D-sorganization/AffineDrift/issues/5248)
**Ask:** Decide the prototype renderer dependency in #5253. Keep the separate navigation and chapter-linter decisions with the owner and record the measurement before considering implementations.
**Why:** The evidence-first tracker still has open measurement #5253. A client-side baseline and a build comparison helper exist. The report explicitly leaves true SSR evaluation open.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5253
**Title:** [measure: math-rendering cost on Theory Part 1 (client MathJax vs SSR prototype)](https://github.com/D-sorganization/AffineDrift/issues/5253)
**Ask:** Approve or decline a build-time SSR dependency. If approved, compare three matched mobile runs per build, retain the raw receipts and report the build-time delta with the pinned Quarto version.
**Why:** Three production baseline receipts and a timed comparison command supersede the old one-run status. The KaTeX Pandoc override does not produce the requested true SSR experiment; the report states the remaining gap.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Alpha War Thesis

#### Issue 5206
**Title:** [Epic (deferred, long-term): Alpha War thesis-level research and article](https://github.com/D-sorganization/AffineDrift/issues/5206)
**Ask:** Owner controls the research-to-publication decision. Resolve the source-permission and scientific review gates on the draft before considering the umbrella complete.
**Why:** The long-term research epic has two open children (#5371 and #5395). Bibliography and a review memo on main establish context. The full manuscript remains in draft PR #5327.
**Open pull requests:** [#5327](https://github.com/D-sorganization/AffineDrift/pull/5327) docs(research): Alpha War thesis-level review draft (v0), corpus digest, and sensitivity calcs (#5206); [#5483](https://github.com/D-sorganization/AffineDrift/pull/5483) Alpha War: source clearance register and private-group URL pin (#5366)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5365
**Title:** [Alpha War v0: neutrality and tone pass (conflict of interest, loaded language)](https://github.com/D-sorganization/AffineDrift/issues/5365)
**Ask:** Obtain the specified independent reading and reconcile its assessment with the surviving draft before accepting the neutrality pass.
**Why:** The branch includes a conflict disclosure. PR #5481 remains open for neutral wording, and the original acceptance includes an independent steelman read for each camp.
**Open pull requests:** [#5481](https://github.com/D-sorganization/AffineDrift/pull/5481) docs(alpha-war): neutral wording for people and camps (#5365)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5366
**Title:** [Alpha War v0: source clearance for Facebook and private-group material](https://github.com/D-sorganization/AffineDrift/issues/5366)
**Ask:** Dieter must adjudicate the outstanding source-group versus item-level clearance and any private permalinks. Record decisions without reproducing private material.
**Why:** A clearance register and corpus-exclusion test exist on the research branch. A gitignore test cannot establish item-level permission to use a private post. PR #5483 remains open.
**Open pull requests:** [#5483](https://github.com/D-sorganization/AffineDrift/pull/5483) Alpha War: source clearance register and private-group URL pin (#5366)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5368
**Title:** [Alpha War v0: figures replacing ASCII tables and adding key diagrams](https://github.com/D-sorganization/AffineDrift/issues/5368)
**Ask:** Decide whether to accept a labelled schematic or require digitization from the primary figure. Record this separately from the figure-generation tests.
**Why:** The research branch generates figures, including the couple time series and filter sweep. The original Fig. 11 request distinguishes a faithful quantitative replot from a qualitative schematic. PR #5487 remains open.
**Open pull requests:** [#5487](https://github.com/D-sorganization/AffineDrift/pull/5487) Alpha War: Fig 11 without untabulated values, figure integrity pin (#5368)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5369
**Title:** [Alpha War v0: restructure for lay readers (summary, layered math, length)](https://github.com/D-sorganization/AffineDrift/issues/5369)
**Ask:** Have the designated reader judge the current summary length, definitions and layering. A structural assertion alone cannot verify lay comprehension.
**Why:** The v1 branch has an executive summary, layered caveats and a revised structure. The additional lay review calls for a shorter summary and less repeated moment-transport material. PR #5488 remains open.
**Open pull requests:** [#5488](https://github.com/D-sorganization/AffineDrift/pull/5488) Alpha War: pin summary, glossary link and callout structure (#5369)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5370
**Title:** [Alpha War v0: Quarto render check while staying unpublished](https://github.com/D-sorganization/AffineDrift/issues/5370)
**Ask:** Accept a real render log and check generated listings/sitemap on the exact research revision. Keep publication approval under #5403.
**Why:** The branch now has render instructions and a Quarto unpublished test; #5878 added CI work after the older no-Quarto receipt. Main has no Alpha War manuscript. A locally skipped render cannot establish a successful compiled, unpublished build.
**Open pull requests:** [#5489](https://github.com/D-sorganization/AffineDrift/pull/5489) Alpha War: render log and site-listing pin (#5370)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5371
**Title:** [Epic: bring Alpha War article (v0) to professional quality](https://github.com/D-sorganization/AffineDrift/issues/5371)
**Ask:** Map each original criterion to the current v1 evidence and obtain an explicit disposition for qualitative and rights gates. Do not treat the version rename as an exact duplicate.
**Why:** The issue tracks v0 professional-quality obligations. The research draft has advanced to v1. Six linked issues remain open, including primary-source verification and clearance. The successor epic has different acceptance.
**Open pull requests:** [#5480](https://github.com/D-sorganization/AffineDrift/pull/5480) docs(alpha-war): verify Nesbit 2005 claims against primary sources (#5364, slice 1); [#5483](https://github.com/D-sorganization/AffineDrift/pull/5483) Alpha War: source clearance register and private-group URL pin (#5366); [#5485](https://github.com/D-sorganization/AffineDrift/pull/5485) Alpha War: verify bibliography, DOI notes and key pin (#5367); [#5487](https://github.com/D-sorganization/AffineDrift/pull/5487) Alpha War: Fig 11 without untabulated values, figure integrity pin (#5368); [#5488](https://github.com/D-sorganization/AffineDrift/pull/5488) Alpha War: pin summary, glossary link and callout structure (#5369); [#5489](https://github.com/D-sorganization/AffineDrift/pull/5489) Alpha War: render log and site-listing pin (#5370)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5395
**Title:** [Epic: Alpha War: v0 to publication](https://github.com/D-sorganization/AffineDrift/issues/5395)
**Ask:** Complete the branch-specific verification matrix and obtain the #5403 decision before treating the publication epic as complete.
**Why:** Multiple scientific and figure slices merged into the thesis branch. The v1 parent still has open children for claims, figures and the wrench/roll/provenance/shaft corrections. Publication is explicitly owner-gated.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5396
**Title:** [Alpha War v1 [1/8]: claims audit, ZTCF share fix and CLM relabels](https://github.com/D-sorganization/AffineDrift/issues/5396)
**Ask:** Owner to accept the branch-scoped audit or wait for disposition of #5327. The source and test references below identify the verification target.
**Why:** The research-branch audit and Table 7 tests address claims labels and the corrected pointwise ZTCF percentage. PRs #5404 and #5877 landed off main. The manuscript and these tests are absent from main.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5397
**Title:** [Alpha War v1 [2/8]: VRF cut and reframe (VRF-09, rain clip, 01, 03, 04, 07, 08)](https://github.com/D-sorganization/AffineDrift/issues/5397)
**Ask:** Record owner acceptance of the branch-only VRF removals and qualifications, or wait for disposition of #5327.
**Why:** The research branch contains the specific VRF cut/reframe regression and revised draft. Its substantive merge #5405 targeted the thesis branch. Verification of that branch is distinct from publication.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5400
**Title:** [Alpha War v1 [5/8]: Figures 2 and 4 (WSCG time series, Butterworth sweep) and filter tests](https://github.com/D-sorganization/AffineDrift/issues/5400)
**Ask:** Verify generated SVGs and cutoff/truncation inputs against the current branch and obtain its owner disposition.
**Why:** Figure 2 time-series and Figure 4 filter-sweep tests exist on the research branch. #5415 and #5682 merged there. This is positive branch evidence, with no corresponding main figure package.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5403
**Title:** [Alpha War v1 [8/8]: owner sign-off and publish](https://github.com/D-sorganization/AffineDrift/issues/5403)
**Ask:** Dieter must decide whether to publish and where to list the manuscript after the scientific and clearance gates pass.
**Why:** PR #5327 is still an open draft. The research manuscript declares its draft state, and the owner-only publish gate is the requested deliverable.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5459
**Title:** [Alpha War v1: repair spatial-wrench ordering and power proof](https://github.com/D-sorganization/AffineDrift/issues/5459)
**Ask:** Owner to accept the branch proof after checking the hand-power clause, reference point and force/moment ordering together.
**Why:** The thesis branch includes the force-first wrench and power-invariance tests, including the corrections after a revert. #5554 and #5673 merged to that branch. Main lacks the corresponding draft appendix.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5461
**Title:** [Alpha War v1: reconcile roll projection, bases and sign conventions](https://github.com/D-sorganization/AffineDrift/issues/5461)
**Ask:** Owner to accept the documented right-handed basis, signed crossing and separation from unverified empirical frame mappings.
**Why:** Research-branch code and tests now cover the signed crossing and projection conventions. This changes the original defect diagnosis on that branch. #5559, #5573 and #5679 are branch-targeted merges.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5462
**Title:** [Alpha War v1: correct WSCG provenance and pointwise ZTCF interpretation](https://github.com/D-sorganization/AffineDrift/issues/5462)
**Ask:** Verify the pinned input and pointwise interpretation together before owner disposition. A ratio at a single time does not establish a population or causal contribution.
**Why:** The research branch records the WSCG provenance and describes the 86.04% as a ratio at one time. #5581 and #5876 updated the branch wording and evidence. The work is absent from the main manuscript tree.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5463
**Title:** [Alpha War v1: separate assumed shaft-rebound loads from model results](https://github.com/D-sorganization/AffineDrift/issues/5463)
**Ask:** Owner to accept the separation and source status of the stiffness inputs on the research branch before closing.
**Why:** The branch separates matched-rollout outputs from assumed shaft loads in Study 6. The table and CLM-MCH-03 tests cover that separation. Research-targeted merges do not satisfy main closure.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Platform Backlog and Reviews

#### Issue 5550
**Title:** [Epic: Week-4 Option A preregistration amendment → IC family → A-4 (#5209)](https://github.com/D-sorganization/AffineDrift/issues/5550)
**Ask:** Identify the distinct Slice 2 validator and determine whether a separate upstream 10–20-member family meets Slice 3, or approve the reduced scope explicitly. Preserve the Assessment Board boundary on public claims.
**Why:** The dated amendment and A-4 comparison landed. The result reports eight trials, a null prediction and zero rad/metre label disagreement. Slice 3 explicitly requires a provenance-backed family of 10–20. A closed #5209 and a numerical result do not satisfy that count.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5565
**Title:** [[EPIC] Adversarial architecture review 2026-11-09: panel-validated findings (wave 1)](https://github.com/D-sorganization/AffineDrift/issues/5565)
**Ask:** Confirm whether this tracker closes at wave one or retains wave-two and cross-repo RM #2845 acceptance. Reconcile research-branch corrections with the published surfaces before sign-off.
**Why:** Both local wave-one child issues closed. The lifecycle kernel is present. The owner added wave-two panel triage, repro-before-filing and publication corrections. Completion of two numerical patches does not dispose of those obligations.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5606
**Title:** [[P1] Geometry of Motion: landing pages are stale against the manuscript and the rendered chapters](https://github.com/D-sorganization/AffineDrift/issues/5606)
**Ask:** Settle the series-versus-volume title and Volume V publication format, then verify advertised platform modules against pinned upstream code. Preserve the existing chapter-list contract.
**Why:** PRs #5653 and #5746 repaired landing-page concordance and anchors. The books index still routes Volume V to its PDF. The scope includes the public title, a Volume V landing experience and verification of its implementation claims.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5632
**Title:** [Backlog plan: AffineDrift workstreams (Fable, 2026-11-10)](https://github.com/D-sorganization/AffineDrift/issues/5632)
**Ask:** Retain as planning history. Decide who accepts thesis-branch issues, whether the smaller #5550 family is sufficient, and whether to approve the SSR dependency in #5253. The original Section 7 still contains substantive owner decisions.
**Why:** This is a dated workstream plan based on 80 open issues, 22 open PRs, and a November snapshot. The issue records the link-building work as completed. Its historical counts and proposed dispositions have been overtaken by later merges and the present inventory.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

#### Issue 5923
**Title:** [[EPIC] Refine & Finalize The Golfing Machine Adversarial Scientific Review (PR #5922, th_758cb809fd28)](https://github.com/D-sorganization/AffineDrift/issues/5923)
**Ask:** Keep the review with its assigned owner. Resolve the issue’s claim-specific scientific and copyright gates against that exact draft before Dieter decides publication.
**Why:** The deliverable lives on draft PR #5922, head 4efe9cfb83048db2c941b419fc9028b07c80f6eb. GitHub returned do-not-merge and needs-owner, with auto-merge null. The issue assigns execution to Barb and requires independent review and owner publication clearance.
**Open pull requests:** [#5922](https://github.com/D-sorganization/AffineDrift/pull/5922) Draft (Unpublished): The Golfing Machine — An Adversarial Scientific Review
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

## Deadline Tier 2 — Due Dec 10 (Ruled by Dec 8): Programming-Companion Bundle Release Decision

- **Deadline:** `UpstreamDrift` GitHub Actions artifact `13791484652` for commit `d56e3709e65a01f70dbd1a8db86856a160a8559d` (created `2026-11-10T18:48:46Z`) expires `2026-12-10T18:48:42Z` per [`docs/adr/0005-durable-companion-lock-source.md`](../adr/0005-durable-companion-lock-source.md).
- **Landed prerequisites on `main`:**
  - PR `#5930` (`b3ad040b`) committed the durable offline snapshot (`data/companion/snapshots/d56e3709e65a01f70dbd1a8db86856a160a8559d-062555ae7fd9cf3e/`), so `scripts/install_programming_companion.py --verify` remains verifiable offline after `2026-12-10T18:48:42Z`.
  - PR `#5933` (`3200932e`) merged the primary A6.1 verifier-skip fix on `main`: the install gate refuses every outcome other than `verified:` unless `--skip-attestation` is passed explicitly, refuses before writing the pin, and an explicit skip never satisfies `--verify`.
- **Current publication state:** `data/companion/active-lock.json` remains `publication_state: "draft"` pending 5 open provider blockers tracked on `models/programming/freshness.qmd` (13 of 17 engine capabilities unqualified pending exact passing evidence; 16 of 20 documentation records not current; 71 visible programs without a governed documentation record; known gaps under `#8853`; screenshot inventory slice `#9191`).
- **Ruling:** [ ] Approve Dec 10 Release (after blockers clear)  [ ] Keep Draft / Defer  [ ] Hold

## Deadline Tier 3 — Deferred Expansions and Long-Term Holds (Reaffirm Deferral or Promote by Dec 8)

### Issue 5172
**Title:** [Epic (deferred, planning only): AffineDrift expansion into general humanoid robotics](https://github.com/D-sorganization/AffineDrift/issues/5172)
**Ask:** Accept the phase-zero outputs or continue deferral. Keep the baseball follow-up #5201 behind its own promotion decision.
**Why:** All five phase-zero planning children are closed and the phase gate is documented. This establishes delivery of a plan, while promotion to implementation requires owner approval.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Issue 5186
**Title:** [Tangent-Space review 6/7 (enhancement): Lie-group SO(3)/SE(3) treatment of variational dynamics](https://github.com/D-sorganization/AffineDrift/issues/5186)
**Ask:** Confirm placement in the series and disposition of the existing PR, subject to the humanoid deferral (#5172). Require left/right adjoint and quaternion chart checks before accepting it.
**Why:** The series supplies the geometric starting point. PR #5562 is still open for the Lie-group treatment. An available implementation branch does not fulfil the merge and editorial gate.
**Open pull requests:** [#5194](https://github.com/D-sorganization/AffineDrift/pull/5194) docs(articles): draft A Swing Can't Be Stable, but It Can Be Robust (#5187); [#5562](https://github.com/D-sorganization/AffineDrift/pull/5562) feat(tangent): Lie-group SO(3) trivialisations and chart checks (#5186)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Issue 5187
**Title:** [Tangent-Space review 7/7 (enhancement): worked 3DOF golf example (Phi, FTLE, eps^2 scaling, cross-engine Jacobians, saltation)](https://github.com/D-sorganization/AffineDrift/issues/5187)
**Ask:** Choose local execution or a pinned import from UD #13789, including impact event and solver settings, subject to the humanoid deferral (#5172). Acceptance needs a 150 ms FTLE window, three perturbation sizes, two solver tolerances, cross-engine Jacobians and a saltation comparison.
**Why:** The residual and hybrid chapters supply theory; a reproducible three-engine experiment requires exported trajectories and Jacobians. PR #5194 is a different draft.
**Open pull requests:** [#5194](https://github.com/D-sorganization/AffineDrift/pull/5194) docs(articles): draft A Swing Can't Be Stable, but It Can Be Robust (#5187)
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Issue 5201
**Title:** [Future: Baseball division article series and visual explainers (humanoid expansion)](https://github.com/D-sorganization/AffineDrift/issues/5201)
**Ask:** Dieter must promote the baseball work and identify reusable upstream assets before drafting or dispatch.
**Why:** Baseball is an explicitly unscheduled expansion dependent on upstream models, source rights and broader humanoid promotion. Main does have a baseball pitching source-collection page. It does not deliver the proposed six-part series.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close

### Issue 5204
**Title:** [Epic (deferred): Ask an Expert help desk](https://github.com/D-sorganization/AffineDrift/issues/5204)
**Ask:** Decide whether to promote the demand-measurement phase. Require recorded demand and staffing before service or outbound email.
**Why:** The proposed expert help desk is phased and deferred. Its outbound-mail prerequisite remains live under #5203. Existing collaboration facilities do not demonstrate demand or an owner review cadence.
**Open pull requests:** None
**Ruling:** [ ] Proceed  [ ] Defer  [ ] Close
