# AffineDrift Technical and Scientific Audit (2026-12-22)

An audit of the AffineDrift publications (textbooks, articles, website, Python and JavaScript models, trust ledgers and CI)
at commit `d3e1c0dd8822`. It changes no source code. It contains this report, one page per audited domain, one draft
issue per finding, and an implementation plan written so that low-level agents can carry out the fixes.

| Document                                             | Purpose                                                                               |
| ---------------------------------------------------- | ------------------------------------------------------------------------------------- |
| This page                                            | Conclusions, root causes, Critical and High findings, limits of the audit             |
| [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md)     | Waves, parallel lanes, agent protocol, gates, owner decisions                         |
| [LANES.md](LANES.md)                                 | Which issues can run in parallel, and shared files that need one owner at a time      |
| [domains/](domains/)                                 | One page per audited domain: coverage, what was verified correct, findings            |
| [issues/](issues/)                                   | One draft issue per finding: evidence, fix steps, tests, acceptance criteria          |
| [findings-index.csv](findings-index.csv)             | Every finding with severity, size, wave, dependencies and files                       |
| [verification.md](verification.md)                   | What the independent verifiers confirmed or corrected, and which findings were merged |
| [prior-findings-status.md](prior-findings-status.md) | Status of findings from earlier reviews                                               |
| [evidence/](evidence/)                               | Reproduction scripts and captured output cited by the issues                          |

The draft issues are files, not filed GitHub issues. The owner decides which to file.

## Conclusion

**The mathematics is in good condition. The machinery that vouches for it is weaker than it looks.**

Auditors re-derived the displayed equations and worked numbers in the domains they covered and re-ran the listings. They found few
scientific errors, and no Critical ones. What remains falls into four groups:

1. **Trust claims without enforcement.** A page's reviewed state is a file hash that the normal workflow refreshes after any edit
   (`AD-L-02`). The published check of the ZTCF/ZVCF decomposition passes even when the sign of the drift is reversed (`AD-A-02`),
   and the gate that is meant to catch hand-drawn figures cannot fail (`AD-B-02`).
2. **Bibliography integrity.** Four public references are wrong as cited, thirteen more match no publication that a web search could
   find, and some author lists were entered by hand (`AD-L-01`, `AD-L-04`).
3. **Demonstrations that do not show the model.** One notebook plots an invented error curve (`AD-B-01`), and the sandbox sliders for
   club length and club mass leave the club's mass properties unchanged (`AD-K-01`).
4. **Editions that have drifted.** Committed PDFs predate later corrections (`AD-E-01`, `AD-D-03`, `AD-M-07`), and some web and PDF
   chapters define the same symbol differently (`AD-E-02`, `AD-D-02`).

## Findings at a Glance

140 findings: 6 High, 76 Medium, 58 Low.

| Domain                                                                                                                      | Critical | High | Medium | Low | Total |
| --------------------------------------------------------------------------------------------------------------------------- | -------: | ---: | -----: | --: | ----: |
| [AD-A](domains/AD-A.md) Python Scientific Kernel                                                                            |        – |    1 |      9 |   2 |    12 |
| [AD-B](domains/AD-B.md) Mathematical Tool Modules, Figure Generators, Notebooks and Benchmarks                              |        – |    2 |      5 |   3 |    10 |
| [AD-C](domains/AD-C.md) The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations                           |        – |    – |      4 |   3 |     7 |
| [AD-D](domains/AD-D.md) "The Geometry of Motion", Volumes I to V                                                            |        – |    – |      2 |   5 |     7 |
| [AD-E](domains/AD-E.md) "The Physics of Golf", Chapters 1–18                                                                |        – |    – |      4 |   – |     4 |
| [AD-F](domains/AD-F.md) "The Physics of Golf" Chapters 19–End, Glossary, and the Impact/Ball-Flight Articles                |        – |    – |      3 |   5 |     8 |
| [AD-G](domains/AD-G.md) Core Theory Articles: Affine Decomposition, Drift/Control, ZTCF/ZVCF, Superposition, Null Space     |        – |    – |      6 |   5 |    11 |
| [AD-H](domains/AD-H.md) Tangent-Hyperplane Series, Motion-Control Monograph, Forward-Dynamics Matching, Books Pages         |        – |    – |      5 |   3 |     8 |
| [AD-I](domains/AD-I.md) Biomechanics Monographs: Proximal-to-Distal Energy Transfer, Wrist, Muscles, Motor Learning         |        – |    – |      6 |   4 |    10 |
| [AD-J](domains/AD-J.md) Technology Reviews, Model/Engine Pages, Companion Pages and Cross-Repository Consistency            |        – |    – |      9 |   4 |    13 |
| [AD-K](domains/AD-K.md) Website Implementation: Interactive Simulations, Build, Service Worker, Accessibility, CI and Gates |        – |    1 |      5 |   3 |     9 |
| [AD-L](domains/AD-L.md) Evidence Governance, Claims, Bibliography and Citation Integrity                                    |        – |    2 |      9 |   1 |    12 |
| [AD-M](domains/AD-M.md) Findings Still Open From Earlier Reviews                                                            |        – |    – |      9 |  20 |    29 |

Severity describes consequence, not certainty:

- **Critical**: a main result is wrong on a normal path, with no warning.
- **High**: a wrong number, a false claim or a gate that cannot fail, on a path a user or release decision relies on.
- **Medium**: wrong in a narrower case, or a defect that misleads without changing a main result.
- **Low**: small, latent or cosmetic.

## What Holds Up

- Lie-group, screw, spatial-inertia and Lagrangian kernels agree with SciPy, Pinocchio and closed forms to round-off.
- Volume 0 and the control-theory chapters contain no arithmetic or dimensional error in the material that was re-derived.
- The three-link explorer, drift-control visualiser, rotation converter and energy ledger match their Python counterparts.
- Every citation key used in the prose resolves, and sampled quantitative literature claims did not contradict their sources.
- All four High findings of the December review and the Critical finding of the October review are fixed.
- The deployment workflow renders the whole site from scratch and stops on accessibility violations, so a stale page reused in CI
  does not reach readers.
- ZTCF and ZVCF naming agrees with UpstreamDrift `SPEC.md` §4 on the pages that define it.

## Root Causes

Most findings are instances of a few patterns. Fixing the pattern matters more than fixing the instances, because the
same pattern will otherwise return.

### Trust Records That Do Not Test What They State

A ledger, label or gate records that something was reviewed or passed, but the record can be produced without the review.

Findings: `AD-L-02`, `AD-L-03`, `AD-L-05`, `AD-L-06`, `AD-L-10`, `AD-L-11`, `AD-A-02`, `AD-I-01`, `AD-I-04`, `AD-I-06`, `AD-B-02`, `AD-H-08`, `AD-J-02`, `AD-J-06`.

### Bibliography Records Without a Source

Entries and author lists were created or completed by hand and do not match the declared source.

Findings: `AD-L-01`, `AD-L-04`, `AD-L-07`, `AD-L-08`, `AD-L-09`, `AD-C-07`, `AD-I-09`.

### Web, PDF and Upstream Copies That Have Drifted

The same definition or chapter exists in several places and only one was corrected.

Findings: `AD-E-01`, `AD-E-02`, `AD-E-03`, `AD-E-04`, `AD-D-01`, `AD-D-02`, `AD-D-03`, `AD-M-06`, `AD-M-07`, `AD-C-03`, `AD-C-04`, `AD-C-05`, `AD-C-06`, `AD-G-01`, `AD-G-02`, `AD-G-09`, `AD-J-01`, `AD-J-03`.

### Figures and Demonstrations That Do Not Show the Model

A figure, notebook or slider suggests a computed result but is drawn, invented or disconnected from the model.

Findings: `AD-B-01`, `AD-B-02`, `AD-B-03`, `AD-K-01`, `AD-G-06`, `AD-I-03`, `AD-I-05`.

### Simulation Library Defects That No Page Shows Yet

The Python golf library contains errors that its tests accept. No published page uses these paths today, except the equipment-response interval (`AD-A-06`).

Findings: `AD-A-01`, `AD-A-03`, `AD-A-04`, `AD-A-05`, `AD-A-06`, `AD-A-07`, `AD-A-10`.

### CI Blind Spots

The planner, path filters and link checks skip files that affect the published site.

Findings: `AD-K-02`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-12`.

## Critical and High Findings

The verification column says whether an independent verifier, who did not write the finding, reproduced or re-read it.

| ID                                                                                          | Severity | Finding                                                                                              | Verification | Size |
| ------------------------------------------------------------------------------------------- | -------- | ---------------------------------------------------------------------------------------------------- | ------------ | ---- |
| [`AD-A-02`](issues/AD-A-02-replace-the-self-referential-ztcf-zvcf-decomposition-gates-w.md) | High     | Replace the Self-Referential ZTCF/ZVCF Decomposition Gates With an Independent Check                 | Confirmed    | S    |
| [`AD-B-01`](issues/AD-B-01-replace-the-fabricated-superposition-error-curve-in-the-volu.md) | High     | Replace the Fabricated Superposition-Error Curve in the Volume I Chapter 3 Notebook                  | Confirmed    | S    |
| [`AD-B-02`](issues/AD-B-02-make-the-core-theory-not-hand-drawn-gate-able-to-fail.md)        | High     | Make the Core-Theory "Not Hand-Drawn" Gate Able to Fail                                              | Confirmed    | M    |
| [`AD-K-01`](issues/AD-K-01-drift-control-sandbox-club-length-and-club-mass-sliders-do-n.md) | High     | Drift-Control Sandbox "Club Length" and "Club Mass" Sliders Do Not Update the Club's Mass Properties | Confirmed    | M    |
| [`AD-L-01`](issues/AD-L-01-remove-or-correct-nonexistent-and-chimeric-references-on-the.md) | High     | Remove or Correct Nonexistent and Chimeric References on the Public Bibliography                     | Confirmed    | M    |
| [`AD-L-02`](issues/AD-L-02-make-the-claim-audit-reviewed-state-depend-on-executed-evide.md) | High     | Make the Claim-Audit "Reviewed" State Depend on Executed Evidence, Not a Refreshable Hash            | Confirmed    | L    |

Medium and Low findings are listed on the domain pages and in the index.

## How the Audit Was Done

The repository was divided into 13 domains. Each had its own auditor, who read the scientific kernel of the domain in full,
searched the rest, and recorded both in a coverage ledger. Auditors were told to assume the code was wrong and then to try to
refute their own findings. Wherever the environment allowed, a finding was reproduced by running the repository's code against
an independent reference: a closed form, a symbolic derivation, or another library.

A second reviewer then tried to refute each Critical and High finding. No finding was refuted, but many were narrowed or lowered in severity. The results are in
[verification.md](verification.md).

Independent references included SymPy, SciPy, Pinocchio, hand derivations and the site's own Python twins run in Node.

Of the 6 Critical and High findings, 6 are marked “Confirmed”.
Medium and Low findings were not independently re-verified. They rest on the auditor's own reproduction or reading and an
automated check that every cited file exists. Every issue therefore starts by reproducing the defect with a failing test.

## Limits

- **Coverage is broad, not total.** Each domain page lists what was read in full, what was only searched and what was not examined.
  Absence of a finding there is not evidence of correctness.
- Quarto and LaTeX were not available, so pages were audited from source and from committed output, not from a fresh render.
- Crossref and publisher sites were not reachable. The seventeen references in `AD-L-01` were looked up by web search. A reference
  with no match is called unresolved, which does not prove that it does not exist.
- Medium and Low findings were not re-verified by a second reviewer. Each issue therefore starts by reproducing the defect.
- The audit judges internal consistency and mathematics. It does not judge whether the biomechanical models describe real golfers.

## Security Findings

This repository is public. The one finding in the security category appears here only by ID, audit domain, severity, size and how it
was confirmed. The full write-up, with the files to change, was given to the repository owner.
