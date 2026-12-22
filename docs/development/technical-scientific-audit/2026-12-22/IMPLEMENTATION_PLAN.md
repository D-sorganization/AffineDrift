# AffineDrift Audit Implementation Plan

This plan turns the 140 findings of the [audit](README.md) into work that agents can do in parallel. Each issue file
under [issues/](issues/) is the specification for its fix. This page says who may take an issue, in what order, and
how to prove it is done.

## Summary

| Wave     | Severity Addressed | Issues | Independent Lanes | Entry Condition                                              |
| -------- | ------------------ | -----: | ----------------: | ------------------------------------------------------------ |
| 1        | 6 High             |      6 |                 6 | Owner decisions that block the wave are recorded             |
| 2        | 75 Medium, 1 Low   |     76 |                41 | Wave 1 merged, or no overlap with its files and dependencies |
| 3        | 57 Low             |     57 |                47 | Any time after the lane's dependencies merge                 |
| Withheld | Security findings  |      1 |                 – | Scheduled by the owner from the private write-up             |

A lower-severity issue appears in an earlier wave when a more severe one depends on it.

Suggested assignees: low-level agent: 134; senior agent or interactive session: 5; owner decision first, then low-level agent: 1.

## Before Work Starts

1. The owner records the decisions below and chooses which draft issues to file.
2. Copy the text of an issue file into the GitHub issue without shortening it. The template and labels to use are in its table.
3. A person with access to publisher databases should confirm the references in `AD-L-01` before any entry is deleted or replaced.
4. Assign lanes, not single issues, so that one agent keeps the context of a chapter and its PDF twin.
5. Rebuild the committed PDFs once, after the text corrections they depend on. `AD-E-01` holds the freshness manifest that
   `AD-D-03` and `AD-M-07` should reuse.

### Owner Decisions

These choices change what the correct fix is. An agent must not guess them. Record each answer in the issue before the
work is assigned.

| Decision                                                                   | Issues Affected                 | Recommendation                                                                                                             |
| -------------------------------------------------------------------------- | ------------------------------- | -------------------------------------------------------------------------------------------------------------------------- |
| Which edition of Volume 0 Chapter 1 is canonical?                          | `AD-C-05`                       | The Quarto source. Generate or check the LaTeX twin against it.                                                            |
| What must be true before a claim is marked reviewed?                       | `AD-L-02`, `AD-L-05`, `AD-L-06` | A named check that ran on the current content, or a named reviewer. A refreshed hash alone resets the state to unreviewed. |
| Are the published critique response times still a commitment?              | `AD-L-03`                       | Enforce them with dates, or publish times that can be met.                                                                 |
| Should the wrist benchmark harness be published?                           | `AD-I-01`                       | Commit it with its registration date. Otherwise withdraw the pre-registered wording.                                       |
| Are the committed PDFs rebuilt, marked as superseded, or removed from Git? | `AD-E-01`, `AD-D-03`, `AD-M-07` | Rebuild the ones the site links to and gate them on source freshness. Mark or remove the rest.                             |
| Which definition of the drift-control ratio is used in all volumes?        | `AD-E-02`, `AD-E-03`            | The site definition in generalized-acceleration units, with other forms given their own names.                             |

## Agent Work Protocol

One agent takes one issue, on one branch, in one pull request. Follow these steps in order.

1. **Check the claim.** Follow the repository's lease and lane rules. Do not start an issue that another agent holds, or
   one whose listed dependencies are not merged.
2. **Read.** Read the whole issue file, its linked evidence, and `CLAUDE.md` and `AGENTS.md`. Line numbers refer to the
   baseline commit `d3e1c0dd8822`. If the code has moved, find it by symbol name.
3. **Reproduce.** Write the first test listed under _Tests to Add_ and run it on unmodified `main`. It must fail for the
   reason the issue gives.
4. **Stop if it does not reproduce.** Do not change the code to fit the issue. Comment on the issue with the command, the
   output and the commit, and hand it back. The finding may be fixed already, or wrong.
5. **Fix.** Make the smallest change that satisfies the _Fix Specification_. Do not fix neighbouring findings unless the
   issue says to land them together.
6. **Prove the physics independently.** The expected value in a new test must come from a source other than the code under
   test: a closed form, a hand derivation in the test's docstring, a published value with its citation, or a different
   library. A test that calls the function under test to build its own expected value does not count.
7. **Handle changed goldens honestly.** A fix here often changes stored results. Regenerate a golden file only in the same
   pull request, list the old and new values, and explain the difference from the issue's own numbers. Never widen a
   tolerance, lower a coverage floor or skip a test to get a pass.
8. **Find the siblings.** Search for other copies of the defective code. List them in the pull request. Fix them only if the
   issue includes them.
9. **Run the gates** listed below, then every item under the issue's _Acceptance Criteria_.
10. **Open one ready pull request** to `main` with a conventional title, a `Closes #<issue>` line, the failing-then-passing
    test output, and a Handoff section. Add a change fragment.
11. **Stop after two failed CI repair attempts** and hand the issue to a senior agent with the logs.

### When to Escalate

Hand the issue back, with what you found, if any of these is true:

- the fix needs a decision listed under Owner Decisions that has no recorded answer;
- the change alters a public function used by another repository and the issue does not say so;
- the acceptance criteria cannot be met without hardware, a licensed program or private data;
- your independent reference disagrees with both the code and the issue;
- the change grows beyond about 500 lines.

### Gates

```bash
pre-commit run --hook-stage pre-push --all-files
python3 -m ruff check .
python3 -m black --check --line-length 100 .          # never `ruff format` here
python3 -m mypy src/tools/ scripts/check_agent_automation_artifacts.py --ignore-missing-imports
python3 -m pytest tests/ --cov=src
npx jest                                              # if JavaScript changed
python3 scripts/check_title_case.py                   # if a heading or caption changed
python3 -m scripts.regenerate_claim_audit_evidence    # if a file bound in data/trust/ changed
make check                                            # css/ and js/ mirrors
python3 shared_scripts/changes_fragment.py new --issue N --summary "..."
```

Render the pages you change with the Quarto version in `.quarto-version` and look at the result. The fleet rules mention
`python -m scripts.pre_pr`; that module does not exist in this repository, so run the commands above directly.

### Definition of Done

- The new test fails on the baseline and passes on the branch, and the pull request shows both outputs.
- Every acceptance criterion in the issue is checked, with evidence.
- Expected values are independent of the code under test.
- Documentation, labels and units shown to the user match the new behaviour.
- No tolerance, budget, floor or baseline was loosened.
- Local gates ran and their real results are reported, including anything that could not be run.

## Cross-Repository Work

- `AD-A-05` and UpstreamDrift's `UD-N-01` are the same physics: a rolling sphere accelerates at 5/7 of the slope component of gravity.
- `AD-G-09` corrects one sentence in UpstreamDrift's `SPEC.md` §4 and its copies. Do it with UpstreamDrift audit finding `UD-Q-01`.
- Pages that describe UpstreamDrift must cite a pinned commit. When an UpstreamDrift audit fix merges, re-check `AD-J-01`, `AD-J-02`
  and `AD-J-03`.
- Several AffineDrift pages describe quantities whose UpstreamDrift implementation has an open audit finding. Do not cite those
  outputs as evidence until the fix merges.

## Waves

The lanes inside each wave are listed in [LANES.md](LANES.md).

- **Wave 1.** No finding is Critical, so this wave holds the High findings and their prerequisites. Start with the trust ledger and bibliography findings, which affect how readers judge everything else. _Finished when_ every High issue is merged or has a recorded owner decision, and the rebuilt PDF matches the current sources.
- **Wave 2.** Narrower scientific corrections, edition drift and CI gaps. Most are small and suit low-level agents. _Finished when_ every Medium issue is merged or explicitly deferred with a reason.
- **Wave 3.** Small corrections. _Finished when_ the remaining issues are merged or closed as not planned by the owner.

## Preventing Recurrence

- **Tie review state to content.** An edit returns a claim to unreviewed until a check or a person looks at it again.
- **Generate twins from one source.** Where that is not possible, compare the definitions in both in CI.
- **Require a generator for every quantitative figure**, and compare its output with the committed file.
- **Validate bibliography entries by identifier.** An entry without a resolvable DOI, ISBN or archive link is marked unverified.
- **Compute the CI render scope from actual includes**, not from a list of file types.
- **Connect every slider test to a changed output**, so that a control with no effect fails a test.
