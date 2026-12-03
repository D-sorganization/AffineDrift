# AffineDrift Project Status

Steward projection generated on 2026-11-29 from
[CHARTER.md](CHARTER.md), the published [catalog](../development/planning/catalog.json),
merged and open PRs, open issues, and CI state on `main`.
This is the impact/acoustics slice of the charter, not a whole-repository progress assessment.

Sources verified 2026-11-29: issue #4253 `CLOSED` (completed, 2026-10-09); main CI
**green** (the latest `CI Standard`, `Deploy Website`, `Performance Benchmarks`,
`Seed Quarto E2E Render Cache` and `Collate Change Fragments` push runs, 2026-11-29T00:39Z,
and `Cross-Browser Nightly`, 2026-11-29T07:06Z, all succeeded; one superseded
`Seed Quarto E2E Render Cache` push run was cancelled); 19 open PRs (8 drafts; 10 carry
`do-not-merge`); 51 open issues; 113 commits landed on `main` since the 2026-11-16 pass.
The planning catalog validates (`python3 -m shared_scripts.deferred_planning
docs/development/planning` → 1 plan, valid; catalog unchanged since 2026-09-22). No v2
`docs/planning/deferred-validation.json` exists, so there is a single authority.

## Progress

| ID | Feature | Status | Progress | Last Change |
| --- | --- | --- | --- | --- |
| IA-THEORY | Source review and qualified numerical synthesis | done | Tracking epic #4253 closed as completed 2026-10-09; no change this pass | 2026-10-09 |
| DV-4253 | Physical and perceptual evidence synthesis | parked | Awaiting verified prerequisites; [catalog.json](../development/planning/catalog.json) unchanged since 2026-09-22; Board proposal of 2026-11-16 has no recorded decision | 2026-11-16 |

## Recent Activity (since 2026-11-16)

113 commits landed in 13 days. None touches DV-4253's prerequisites or the planning catalog.
The work again falls outside this charter slice:

- **2026-11-16 to 2026-11-18**: a sweep of about 40 tooling-correctness fixes (link checker,
  fence parsing, LaTeX/HTML utilities, budgets), together with dev-log reconciliation
  (#5771, #5774, #5794, #5823).
- **Knowledge-gap epic #5587 children**: #5624 closed (#5860), #5625 closed (#5859, #5866),
  #5626 closed (#5858, #5756), #5610 acceptance closed (#5871, #5862) and #5590 closed
  (#5887, #5892). UpstreamDrift linking and pins went in for #5601 (#5869, #5863, #5880, #5752),
  and the agent-readiness and symbol registry work for #5596 (#5900, #5843, #5786).
- **Notation harmonisation**: #5602 (#5903, #5873, #5764), #5597 (#5902, #5874, #5846,
  #5765) and frame conventions #5593 (#5888, #5856, #5762).
- **New epics opened**: #5911 (shaft-flex drift and gravity counterfactuals; WP-1 landed in
  #5912 and #5910) and #5915 (MORAD CF vs. CP article, bundle and explorer; #5916 and #5917).
- PRs #5579 and #5572, which the last pass listed as stuck, merged on 2026-11-24 and
  2026-11-18.

## Stuck (72-Hour PR Rule)

- **#5868** (Geometry of Motion landing drift, #5606): opened 2026-11-23, merge state
  `CLEAN`, no failing checks, no review decision, auto-merge **not armed**. The owning lane
  must arm or close it. The steward does not change another session's PR state.
- **#5781** (UpstreamDrift protocol reference, #5620; opened 2026-11-16) and **#5562**
  (Lie-group SO(3) trivialisations, #5186; opened 2026-11-09): `BLOCKED` with review
  decision `CHANGES_REQUESTED` and no failing checks. Each needs its owning lane to address
  the requested changes.
- **#5197, #5196, #5194, #5158** (non-draft article drafts, 2026-10-24/25) and **#5480–#5489,
  #5327** (drafts): intentional holds on Alpha War owner sign-off (#5403) and on article
  decisions. #5898 and #5890 (opened 2026-11-25/26) also carry `do-not-merge`. None of these
  is a CI failure.

## Blockers

- DV-4253 lacks the qualified downstream physical/radiation and controlled blinded
  perception evidence that the owner plan requires. Numerical work does not clear
  these gates.

## Decisions Needed

- **(BOARD PROPOSAL SUBMITTED 2026-11-16; 67 days old; no Board decision recorded as of
  2026-11-29)** (first appeared 2026-09-23)
  DV-4253: **Should the Board resource the
  [Owner Plan](https://github.com/D-sorganization/AffineDrift/blob/main/docs/development/planning/DV-4253.md)?**
  Funding, access dates, execution capacity and an accountable human/equipment owner
  are all unverified. The project-steward run on 2026-11-16 submitted this to the Board
  through `submit_proposal` (`source: project-steward`, repo `AffineDrift`, title
  "Resource or formally shelve the DV-4253 physical/perceptual impact-acoustics validation
  plan"). This pass could not reach the Runner Dashboard API to read the proposal state, so it
  did not submit again.
- (first appeared 2026-09-23) DV-4253: Decide how to obtain and qualify
  Tools/UpstreamDrift physical impact and radiation results with uncertainty;
  prerequisite evidence remains unavailable.
- (first appeared 2026-09-23) DV-4253: Decide how to obtain and qualify controlled
  blinded perception evidence before any player-specific sweetness claim; prerequisite
  evidence remains unavailable.
- (first appeared 2026-11-16; 13 days old) Charter scope: now that IA-THEORY is done, the
  charter feature list tracks only parked DV-4253. Active epics #5587, #5638, #5565, #5395,
  #5171 and the new #5911 and #5915 have no charter rows, so this projection cannot report
  on most of the active work. The product owner or Dieter should decide whether to add
  those rows (#1823). The steward does not add features itself. This is a scope change: if
  it is still unanswered at the next pass (2026-11-30 or later), it reaches the 14-day
  limit and qualifies for a Board proposal.

## Reactivation

Follow the owner plan: record the Board decision and accountable owner, verify
all prerequisite evidence, then link the bounded activation issue in the catalog.
Preserve uncertainty, null findings and unavailable outcomes. A status projection
never substitutes for that decision or for physical/perceptual validation.
