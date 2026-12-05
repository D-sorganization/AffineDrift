# Review Validation and Reproduction

## Source and Change Boundary

Reviewed baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6`.
The branch adds review artifacts only. Scientific articles, application source,
tests, dependencies, lockfiles, and trust evidence remain unchanged. Findings are
proposals for independent review, not silent corrections or certified theorems.

The configured Git identity is Dieter Olson; GitHub authenticated as `dieterolson`.
The user explicitly authorized this identity and requested a draft PR. This
overrides the repository's ordinary bot-identity and ready-PR defaults.

## Executed Checks

| Check | Observed Result |
|---|---|
| `python -m ruff check .` | Passed |
| `python -m black --check --line-length 100 .` | Passed with requirements-pinned Black |
| Required direct mypy command | Failed: 21 errors in 14 unchanged files after installing Qt; initial missing-Qt run had 200 errors |
| Final `python -m pytest tests/ --cov=src` | 10,361 passed, 117 skipped, 315 deselected; two generated-root-artifact hygiene failures |
| Final cleanup rerun of `tests/test_root_hygiene.py --cov=src --cov-append` | All six passed, including both failed cases; combined coverage 93.53% |
| Final whole pre-push hook chain | Passed secrets, Ruff, Black, deferred validation, wildcard/debug/print checks, style, titles, SPEC, trust evidence, Bandit and unit tests; failed existing `noqa`, Prettier and mypy gates |
| `python scripts/check_title_case.py` | Passed |
| `python scripts/check_root_hygiene.py --check` | Passed |
| `make check` | Passed after supported generation of ignored frontend mirrors |
| `python -m scripts.check_qmd_citation_keys` | Passed |
| `python -m scripts.check_citation_resolution` | Passed |
| `python -m scripts.regenerate_claim_audit_evidence --check` | Passed |

The initial full-suite failures were specifically npm `ENOENT` errors trying to
create `/home/agent/.npm/_cacache`, rather than failed scientific assertions.
Setting `npm_config_cache=/workspace/review-cache/npm` fixed them. This rerun is
reported separately; no claim is made that the initial command exited green.

The final full run found two root-hygiene failures caused by wheel-building outputs left by the earlier run. Known task-generated `build/` and `dist/` trees were preserved under `/workspace/review-build-artifacts/f12cc248/`, rather than deleted or admitted to the root allowlist. All six root-hygiene tests then passed on rerun, including the two failures. The initial final-suite invocation itself exited nonzero; this is a full run plus a corrected-environment rerun, not one all-green invocation. Coverage reached 93.53%. Startup instructions now document preserving these generated outputs outside the checkout before repeated suites.

The final full suite began at report checkpoint `0111d438ed0788ac8dbea3455374ed8aba8eebcf`. Subsequent changes refine only this review package, including rejection of the qualified muscle-count critique. Git comparison verifies application, scientific source, tests, configuration and bound data remained identical throughout the run. No exact-head CI or merge-readiness claim is made.

Skipped tests include unavailable Quarto/native engines and explicitly obsolete
helpers. There was no full Quarto build, native-engine qualification, browser
validation, participant experiment, or live deployment revision check.

Domain reports separately record targeted suites, executed article examples,
independent algebra, seeded numerical checks, provenance hashing, and their
limitations. These do not establish empirical validation.

## Environment and Reproduction

The repository's pinned `requirements.txt` was installed in
`/workspace/review-venv`; PyQt6 was added as prescribed by the repository's CI.
Additional selected examples used MuJoCo 3.4.0 and Gymnasium 1.3.0 installed in the same review environment, with execution results recorded in the individual reports. An official Go archive was installed in `/workspace/review-tools/go` after
verifying its SHA-256 against the official release metadata. This replaces the
unrelated `/usr/bin/go` program for gitleaks installation. TLS and artifact
verification remained enabled.

Activate reproducible review commands with:

```sh
export PATH=/workspace/review-tools/go/bin:/workspace/review-venv/bin:$PATH
export PRE_COMMIT_HOME=/workspace/review-cache/pre-commit
export XDG_CACHE_HOME=/workspace/review-cache
export npm_config_cache=/workspace/review-cache/npm
export MPLBACKEND=Agg QT_QPA_PLATFORM=offscreen SDL_VIDEODRIVER=dummy
```

Use the existing isolated task checkouts. Do not create a Git worktree unless the
user explicitly requests one. Read repository instructions before making source
corrections; a future correction lane must regenerate any bound trust artifacts.

## Publication and Network Limits

Direct retrieval of `https://affinedrift.com` returned proxy HTTP 403. A network
draft adding `affinedrift.com` and `www.affinedrift.com` was successfully saved;
saving does not apply or publish it. The product requires reviewing and saving
the changes in environment settings, then publishing the environment. The draft also includes the required arXiv, DOI/Crossref and official rules destinations, and complete `install_script` and `start_skill` fields for the source-review workflow. No live
website parity is claimed. Some official rules/paper destinations were similarly
unavailable; affected findings explicitly retain that verification limitation.

The running review environment has working Python review tooling and source
checkouts. This does not claim full runtime setup of every application in all
three selected repositories.

## Push Gate

`AGENTS.md` requires the whole-repository gate to pass before pushing. The
unmodified source has outstanding type errors. The user has been asked for a
narrow exception to permit a reports-only draft PR with documented baseline
failures. No unanswered question is treated as permission.

The final clean-checkout hook run reproduced three remaining gate failures:
`check-noqa-justification`, Prettier (13 pre-existing formatting rewrites outside
review scope), and isolated-hook mypy (14 errors in eight source files). The
required direct mypy command separately reports 21 errors in fourteen files.
All unintended hook-generated edits were restored; root-generated wheel outputs
were preserved outside the checkout. Source and protected evidence remain unchanged.

Remote status: no push or draft PR has been created because the requested explicit
exception remains unanswered. A draft PR body, verified Git bundle and patch series
are prepared under `/workspace/scratch/`. These are concrete local handoff artifacts,
not a claim of GitHub publication or fresh-task restoration. Review/additional
configuration is saved as a draft, not published.
