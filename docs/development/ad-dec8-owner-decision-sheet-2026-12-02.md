# AffineDrift Dec 8 Owner Decision Sheet

**Status.** Ready for Dieter. Deadline 8 December 2026 (Dec 10 companion bundle ruled by Dec 8).
**Authority.** Owner Decision 4A on [Repository_Management#3150](https://github.com/D-sorganization/Repository_Management/issues/3150), tracked by [AffineDrift#5932](https://github.com/D-sorganization/AffineDrift/issues/5932).
**Inventory.** The 37 `NEEDS_OWNER_DECISION` issues in the 1 December 2026 Codex audit of AffineDrift, pinned to `main` `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6` (status updated on `main` after `#5933` `3200932e`, `#5937` `2ae37914`, and `#5939` `a8909311` merged; `#5936` and `#5938` remain in review for ZVCF v2 Phase P3).
**Source.** `codex-issue-audit-20261201/affinedrift.json`.

This sheet recommends one option for each issue. It closes nothing. A different ruling belongs on that issue alone. There is no bulk disposition.

[AffineDrift#5933](https://github.com/D-sorganization/AffineDrift/pull/5933) (`3200932e`, merged on `main`) landed the primary verifier-skip A6.1 fix and the sibling checkbox worksheet at [dec-8-owner-decision-sheet.md](dec-8-owner-decision-sheet.md). This file is the companion recommendation sheet. Both sheets cover the exact same 37 issues plus the Dec 10 companion bundle item, and neither one closes them.

## Deadline Order (Decision 4A)

Use the checkbox worksheet in [dec-8-owner-decision-sheet.md](dec-8-owner-decision-sheet.md) to record final rulings in deadline order:

| Deadline Tier | Target Date | Scope | Count |
| --- | --- | --- | --- |
| Tier 1 — Active Wave B, Publication, Security, and Content | Due Dec 8 | ZTCF/ZVCF & CF/CP (`#5122`, `#5915`, `#5917`), DNS (`#5203`), rendering (`#5248`, `#5253`), article sign-offs (`#5134`, `#5135`, `#5393`, `#5408`, `#5416`), Alpha War (`#5206`, `#5365`–`#5463`), platform/governance (`#5550`, `#5565`, `#5606`, `#5632`, `#5923`) | 32 issues |
| Tier 2 — Programming-Companion Bundle Release | Due Dec 10 (ruled by Dec 8) | `UpstreamDrift` artifact `13791484652` expiry (`2026-12-10T18:48:42Z`) and `draft` release gate (outside the 37 issues) | 1 release item |
| Tier 3 — Deferred Expansions and Long-Term Holds | Reaffirm or promote by Dec 8 | Humanoid & blocked Tangent-Space/Baseball expansions (`#5172`, `#5186`, `#5187`, `#5201`) and Ask an Expert help desk (`#5204`) | 5 issues |

## TH-04 Elasticity

Panel `th_60dc939864a9` (3 of 3 agree) and the 2 December 2026 owner ruling (canonical ZVCF is Version 2) fix the elasticity defect named TH-04.

The plant bias includes gravity, Coriolis, shaft recoil \(kq\), viscous damping, and preload. The constrained acceleration is affine in the applied torque. The control piece is the difference

$$
a_{\mathrm{ZVCF}} \equiv a(q,v,\tau)-a(q,v,0)=H\tau,
$$

with \(H=M^{-1}P_c B\). Setting velocity to zero and gravity off, while leaving stiffness and preload in the plant, still returns \(M^{-1}(\tau-kq-\mathrm{preload})\). Those autonomous loads are then counted twice.

**Recommended.** Keep shaft recoil \(kq\) and preload inside the autonomous acceleration. New ZVCF exports use the difference above, or \(H\tau\) directly. A simulator switch of \(v=0\) and gravity off is an acceptable implementation only when those loads are absent from the plant.

This recommendation closes none of the 37 issues. [#5122](https://github.com/D-sorganization/AffineDrift/issues/5122) still needs the recorded-swing contract below. For ZVCF v2 Phase P3 under `#5932`, `#5937` (`2ae37914`) and `#5939` (`a8909311`) have merged on `main`, while `#5936` and `#5938` remain in review.

[#5463](https://github.com/D-sorganization/AffineDrift/issues/5463) is the same physical split inside the Alpha War draft: assumed shaft-rebound loads stay apart from matched-rollout outputs.

## Outside These 37 Issues

The Dec 10 programming-companion bundle tracks `UpstreamDrift` Actions artifact `13791484652` for commit `d56e3709e65a01f70dbd1a8db86856a160a8559d`, which expires `2026-12-10T18:48:42Z` per [`docs/adr/0005-durable-companion-lock-source.md`](../adr/0005-durable-companion-lock-source.md). Two prerequisites are already on `main`: PR `#5930` (`b3ad040b`) committed the durable offline snapshot, and PR `#5933` (`3200932e`) merged the primary A6.1 verifier-skip fix. However, `data/companion/active-lock.json` remains `publication_state: "draft"` pending 5 open provider blockers tracked on `models/programming/freshness.qmd` (13 of 17 engine capabilities unqualified; 16 of 20 documentation records not current; 71 visible programs without a governed documentation record; known gaps under `#8853`; screenshot inventory slice `#9191`).

**Recommended.** Keep `publication_state: "draft"` and defer public release past Dec 10 until the 5 open provider blockers on `models/programming/freshness.qmd` clear. Offline verification remains intact past `2026-12-10T18:48:42Z` via the `#5930` committed snapshot. Record the binding ruling in Tier 2 of [dec-8-owner-decision-sheet.md](dec-8-owner-decision-sheet.md).

## ZTCF and ZVCF Contracts

| Issue | Recommended |
|---|---|
| [#5122](https://github.com/D-sorganization/AffineDrift/issues/5122) Recorded-swing additive overlay, companion to UD #13624 | Keep the epic open until Dieter and UD #13624 agree the export, coordinate frame, time base, and additive tolerance, and a recorded fixture closes the overlay. Use the TH-04 difference so shaft recoil and preload stay autonomous. PR #5912 stays a terminology reconciliation. |

## Lead Wrist and Slack

| Issue | Recommended |
|---|---|
| [#5134](https://github.com/D-sorganization/AffineDrift/issues/5134) Firm lead wrist as preload | Hold PR #5158. Clear it when Dieter accepts both limits on the preload hypothesis, the reduced biological model and the dead-zone example, and keeps the conditional biological comparison at sign-off. |
| [#5135](https://github.com/D-sorganization/AffineDrift/issues/5135) Managing slack in linked systems | Keep the article unpublished. Clear it when the source ledger and a lay review agree with the current navigation. |

## Deferred Expansions

| Issue | Recommended |
|---|---|
| [#5172](https://github.com/D-sorganization/AffineDrift/issues/5172) Humanoid robotics expansion | Accept the phase-zero plan as delivered and keep implementation deferred. |
| [#5186](https://github.com/D-sorganization/AffineDrift/issues/5186) Lie-group variational dynamics | Keep PR #5562 unmerged while #5172 stays deferred. On promotion, require left and right adjoint checks and quaternion chart checks before series placement. |
| [#5187](https://github.com/D-sorganization/AffineDrift/issues/5187) Worked 3DOF golf example | On promotion of #5172, import pinned trajectories and Jacobians from UD #13789, including the impact event and solver settings. Acceptance stays the 150 ms FTLE window, three perturbation sizes, two solver tolerances, cross-engine Jacobians, and a saltation comparison. PR #5194 is a separate draft. |
| [#5201](https://github.com/D-sorganization/AffineDrift/issues/5201) Baseball division series | Keep the series unscheduled until #5172 is promoted and Dieter names the reusable upstream assets and the source rights. |

## DNS and the Help Desk

| Issue | Recommended |
|---|---|
| [#5203](https://github.com/D-sorganization/AffineDrift/issues/5203) DMARC for affinedrift.com | Publish the monitoring record at `p=none` with aggregate mail to the dashboard mailbox named in the issue, verify Workspace DKIM alignment, and write down the report-review date. The repository citation only identifies the site. |
| [#5204](https://github.com/D-sorganization/AffineDrift/issues/5204) Ask an Expert help desk | Keep the help desk deferred until #5203 is done and Dieter has recorded both demand and a staffing cadence. |

## Evidence-First Rendering

| Issue | Recommended |
|---|---|
| [#5248](https://github.com/D-sorganization/AffineDrift/issues/5248) Evidence-first platform audit | Keep the epic open until the #5253 renderer choice is recorded here. Navigation and chapter-linter choices stay with the owner. |
| [#5253](https://github.com/D-sorganization/AffineDrift/issues/5253) Theory Part 1 math-rendering cost | Decline a build-time SSR dependency. Keep client MathJax and the three-run Lighthouse receipts, and record that choice on the issue. |

## Alpha War Research Branch

Draft PR #5327 stays unpublished under every row in this group. Accepting branch evidence leaves the manuscript off the public site. Publication is [#5403](https://github.com/D-sorganization/AffineDrift/issues/5403) alone.

| Issue | Recommended |
|---|---|
| [#5206](https://github.com/D-sorganization/AffineDrift/issues/5206) Thesis-level research epic | Keep the umbrella open on draft PR #5327 until #5366, the scientific slices, and #5403 are each decided. |
| [#5365](https://github.com/D-sorganization/AffineDrift/issues/5365) Neutrality and tone | Accept the pass when the independent steelman read of each camp is reconciled with PR #5481. |
| [#5366](https://github.com/D-sorganization/AffineDrift/issues/5366) Private-group source clearance | Require item-level permission before any private post is used. Record the ruling on the PR #5483 register, and keep every undecided private permalink out of the corpus. |
| [#5368](https://github.com/D-sorganization/AffineDrift/issues/5368) Figures, including Fig. 11 | Accept a labelled schematic for Fig. 11 and record that choice apart from the figure-generation tests. Leave untabulated primary values undigitized. |
| [#5369](https://github.com/D-sorganization/AffineDrift/issues/5369) Lay-reader restructure | Accept the restructure when the designated lay reader signs the summary length, the definitions, and the layering on the current v1 draft. |
| [#5370](https://github.com/D-sorganization/AffineDrift/issues/5370) Unpublished Quarto render | Accept the slice with a real Quarto render log and a listings and sitemap check on the exact research revision. Publication stays on #5403. |
| [#5371](https://github.com/D-sorganization/AffineDrift/issues/5371) v0 professional-quality epic | Keep this v0 tracker open. Map each original criterion onto current v1 evidence, including an explicit disposition of the qualitative and rights gates. |
| [#5395](https://github.com/D-sorganization/AffineDrift/issues/5395) v0-to-publication epic | Keep the epic open until the branch verification matrix is complete and #5403 is decided. |
| [#5396](https://github.com/D-sorganization/AffineDrift/issues/5396) Claims audit and ZTCF share | Accept the claims audit, the pointwise ZTCF share fix, and the CLM relabels as research-branch evidence. |
| [#5397](https://github.com/D-sorganization/AffineDrift/issues/5397) VRF cut and reframe | Accept the VRF cut and reframe as research-branch evidence. |
| [#5400](https://github.com/D-sorganization/AffineDrift/issues/5400) Figures 2 and 4 | Accept Figures 2 and 4 on the research branch once the generated SVGs match the pinned cutoff and truncation inputs. |
| [#5403](https://github.com/D-sorganization/AffineDrift/issues/5403) Owner sign-off and publish | Withhold publication and any public listing until #5366 and the open scientific slices on #5395 are accepted. |
| [#5459](https://github.com/D-sorganization/AffineDrift/issues/5459) Spatial-wrench ordering | Accept the branch proof after one combined check of the hand-power clause, the reference point, and force-then-moment ordering. |
| [#5461](https://github.com/D-sorganization/AffineDrift/issues/5461) Roll projection and bases | Accept the documented right-handed basis and signed crossing on the research branch, and keep empirical frame mappings on their own evidence. |
| [#5462](https://github.com/D-sorganization/AffineDrift/issues/5462) WSCG provenance and 86.04% | Accept 86.04% as a single-time ratio on the pinned WSCG input. Keep population wording and causal wording out of that sentence. |
| [#5463](https://github.com/D-sorganization/AffineDrift/issues/5463) Shaft-rebound loads versus rollout | Accept the Study 6 split between assumed shaft-rebound loads and matched-rollout outputs, including the stated source status of the stiffness inputs. Same split as TH-04. |

## Motion Measurement

| Issue | Recommended |
|---|---|
| [#5408](https://github.com/D-sorganization/AffineDrift/issues/5408) Measuring motion in the golf swing | Accept the draft review and render evidence. Leave listing to the written sign-off on #5416. |
| [#5416](https://github.com/D-sorganization/AffineDrift/issues/5416) MM-7 sign-off and publish | Withhold listing and any draft-flag change until this issue carries a linked Assessment Board decision and Dieter's written sign-off. |

## Camera and Radar

| Issue | Recommended |
|---|---|
| [#5393](https://github.com/D-sorganization/AffineDrift/issues/5393) Camera versus radar launch monitors | Approve a bounded draft that separates measured, inferred, and modelled launch quantities at impact. Use the existing sensor chapters as background. |

## Option A Family Size

| Issue | Recommended |
|---|---|
| [#5550](https://github.com/D-sorganization/AffineDrift/issues/5550) Week-4 Option A family | Keep Slice 3 open until a named Slice 2 validator supplies a provenance-backed family of 10 to 20. The eight-trial result stays on record. Public claims stay behind the Assessment Board. |

## Architecture Review Tracker

| Issue | Recommended |
|---|---|
| [#5565](https://github.com/D-sorganization/AffineDrift/issues/5565) Wave-1 adversarial architecture review | Keep wave-two triage, repro-before-filing, and RM #2845 acceptance on this tracker until each is checked against the published pages. |

## Geometry of Motion Landing Pages

| Issue | Recommended |
|---|---|
| [#5606](https://github.com/D-sorganization/AffineDrift/issues/5606) Stale Geometry of Motion landing pages | Keep the series title and the chapter-list contract. Leave Volume V on its PDF until a landing page exists, and check advertised platform modules against pinned upstream code before calling the pages current. |

## November Backlog Note

| Issue | Recommended |
|---|---|
| [#5632](https://github.com/D-sorganization/AffineDrift/issues/5632) 10 November 2026 workstream plan | Keep the note as the historical plan. Apply the choices it still names through #5550, #5253, and the Alpha War rows. |

## CF Versus CP

| Issue | Recommended |
|---|---|
| [#5915](https://github.com/D-sorganization/AffineDrift/issues/5915) MORAD CF versus CP epic | Keep the epic open until the experiment, audience, acceptance tests, and upstream evidence from panel `th_de2fbca9a442` are written on the issue from UD #16010. PR #5921 counts as the WP-5 verifier only. |
| [#5917](https://github.com/D-sorganization/AffineDrift/issues/5917) WP-6 article and OJS explorer | Hold the Quarto article and the explorer until #5915 records the approved input bundle, outcome measures, plotted comparisons, offline assets, and the publication gate. |

## Golfing Machine Review

| Issue | Recommended |
|---|---|
| [#5923](https://github.com/D-sorganization/AffineDrift/issues/5923) Adversarial scientific review, PR #5922 | Leave draft PR #5922 unpublished at head `4efe9cfb83048db2c941b419fc9028b07c80f6eb`. Barb keeps the review. Publish only after an independent review clears the claim-specific scientific and copyright gates on that head. |

## Count

37 recommendations. Zero closures. Issues: 5122, 5134, 5135, 5172, 5186, 5187, 5201, 5203, 5204, 5206, 5248, 5253, 5365, 5366, 5368, 5369, 5370, 5371, 5393, 5395, 5396, 5397, 5400, 5403, 5408, 5416, 5459, 5461, 5462, 5463, 5550, 5565, 5606, 5632, 5915, 5917, 5923.
