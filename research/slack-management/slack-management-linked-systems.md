---
title: "Managing Slack in Linked Systems: When to Model It Away, When It Must Stay"
draft: true
listing: false
status: do-not-publish
issue: 5135
---

::: {.callout-warning}
Unpublished research note (`status: do-not-publish`, `draft: true`, `listing: false`).
Do not publish until the #5135 publication gate (owner sign-off, panel review, and open
critiques `hard_constraint_fallacy`, `input_dependent_boundary_conditions`, and
`nullspace_interpretation`) is resolved.

Why this note exists beside the article: `articles/slack-management-linked-systems.qmd` is
unpublished by `!articles/slack-management-linked-systems.qmd` in `project.render` and
`draft: true`. This note holds only the short decision rule for gate review. It copies no
article text, and it is never rendered or listed: `research/` is outside `project.render`
and `SITEMAP_CONTENT_DIRS`.
:::

## Decision Rule

Treating a linked system as slack-free ("ignoring the slack") is a **model reduction**,
not a neutral default. Whether linked slack can be omitted depends on whether the declared
output is invariant across slack representations within a stated tolerance.

### When Linked Slack Can Be Left Out

A rigid or slack-free idealization is admissible **only** when all of the following hold for
the declared output and operating regime:

1. **Monotonic loading without sign reversal:** Contact or joint channels stay loaded in one
   direction (`no channel reversal`, `no contact opening`), so a persistent-preload regime
   behaves like a continuous-transmission link.
2. **Zero or negligible dead zone relative to output tolerance:** Sensitivity sweeps across
   representations (rigid/weld, memoryless dead zone, backlash with memory, stiffening
   spring, and series-elastic activation) show the target output (e.g., clubhead speed,
   torque-error impulse, or event timing) remains within the declared equivalence margin.
3. **Model reduction is explicitly declared:** The report states which slack mechanisms
   (grip gap, series-elastic extension, low tangent stiffness, activation delay, or low
   activation) are omitted and bounds the resulting approximation.

### When Linked Slack Must Stay

Linked slack **must be represented** whenever any of the following conditions occurs:

1. **Channels reverse sign or contacts open:** Under role reversal or unilateral contact,
   zero-transmission gaps appear (e.g., 11.5 ms and 22.0 ms in the grid-cell reversal
   comparison vs. zero gap under preload) and open/taut classification depends on preload
   matching.
2. **Output depends on transmission continuity or history:** Backlash carries state memory
   (unlike a memoryless dead zone) and alters impulse timing, allocation envelopes, or
   whether conclusions flip as dead-zone size grows.
3. **Management strategies are compared:** Evaluating preload/persistent direction,
   co-contraction (which stiffens at an energetic cost), compliance exploitation, early
   timing take-up, or deliberate role reversal requires representing the slack mechanism
   and its energetic or timing cost explicitly.

## Scope & Open Evidence Gaps

- Different physical slack mechanisms (grip gap, series-elastic extension, low tangent
  stiffness, activation delay, and low activation) are not interchangeable, and a single
  output channel does not uniquely identify the underlying mechanism.
- Real-world magnitudes of human grip, wrist, or forearm slack and their effects on speed,
  dispersion, injury, or feel are **not established** here; bilateral six-axis grip-wrench
  plus pressure measurements and perturbation tangent-stiffness tests remain uncollected.
