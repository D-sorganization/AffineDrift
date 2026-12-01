<!-- CANONICAL-HANDOFF: docs/development/HANDOFF.md -->
<!-- CANONICAL-DEVELOPMENT-LOG: docs/development/DEVELOPMENT_LOG.md -->

# AGENTS.md

Entry point for AI agents working in AffineDrift, a Quarto-rendered textbook. This file
is injected into every agent run, so it is budget-bound and enforced by
`tests/test_agents_md_budget.py`: rules that change what you type live here; everything
explanatory lives in the owned docs linked below and is read on demand. Treat a stale
line here as a defect — verify against the current source before relying on it, and
prefer fixing the doc to working around it.

## Pre-Push Quality Gate (Mandatory)

Nothing is pushed until these pass locally, from a clean checkout, after the final
commit. CI runs the same checks on the self-hosted fleet, and a red required check
blocks the merge queue for every other lane, so an ungated push is not a free attempt:

```bash
pre-commit run --hook-stage pre-push --all-files      # the repo's whole hook chain
python3 -m ruff check .                               # linter (never `ruff format`)
python3 -m black --check --line-length 100 .           # formatter of record
python3 -m mypy src/tools/ scripts/check_agent_automation_artifacts.py --ignore-missing-imports
python3 -m pytest tests/ --cov=src                    # floor comes from pyproject.toml
python3 scripts/check_title_case.py                   # if headings or captions changed
python3 -m scripts.regenerate_claim_audit_evidence    # if a data/trust binding changed
```

`make check` verifies the `css/` and `js/` mirrors, `python3 -m pytest tests/unit -m "not slow"`
is the fast subset, and `python3 scripts/check_root_hygiene.py --check` guards the root
allowlist. Add `python3 -m pytest --cov` before any push that touches `src/`. Never
substitute a green local run for a check you did not actually run.

## Hard Invariants (Never Relaxed)

- **Coverage:** the only floor is `[tool.coverage.report] fail_under` in `pyproject.toml`.
  Never restate it as a CLI flag, and never lower it to make a run pass; coverage may
  not decrease. Widening a tolerance or budget needs measurements on an issue.
- **Formatting:** black at 100 columns. `ruff format` is forbidden in this repository.
- **Hooks:** never bypass a hook (`--no-verify`, `FLEET_GUARD=off`) and never loosen one
  to get past it. A `shadow` warning from fleet-guard blocks.
- **Secrets:** never commit keys, tokens, passwords, or connection strings. Use `.env`
  with `python-dotenv`, ship a `.env.example` template, and stop immediately on a leak —
  purge it from history with BFG or `git filter-branch` and coordinate before any force
  push. No binaries over 50 MB, no personal data.
- **Self-hosted runners:** fork pull-request code must never execute on the fleet; fork
  jobs are routed to hosted runners. Do not launch GUI processes from a headless lane
  (no `pythonw.exe`, no `*.pyw`); set `QT_QPA_PLATFORM=offscreen`, `MPLBACKEND=Agg`,
  `SDL_VIDEODRIVER=dummy` and exercise the code offscreen. Never alter a DLL path to
  dodge a GUI dialog — report its text and stop.
- **Review:** never approve or arm your own head, and never request a human reviewer on
  an agent PR — CI, branch protection, and the merge queue are the gates. Open every PR
  ready (non-draft); if blocked, put a `Blocked:` section in the body. Arm only through
  `scripts/automerge_guard.py`; never `gh pr merge --admin` and never change rulesets or
  branch protection outside an explicitly admin-scoped issue.
- **Trust ledgers:** after editing any file bound by a `data/trust/*.json` evidence path,
  run `python3 -m scripts.regenerate_claim_audit_evidence` and commit the result.
- **Generated mirrors:** edit CSS only in `css/`, never in `_site/`; Quarto output is not
  a source. Do not edit rendered HTML directly.
- **Scope:** change only what the request covers, leave unrelated work untouched, and
  stop rather than guess when a decision is genuinely ambiguous.

## Read on Demand

| Question                                                  | Owned document                                    |
| --------------------------------------------------------- | ------------------------------------------------- |
| Python, JS, CSS, Quarto style; commit format              | `docs/development/code-style-guide.md`            |
| Design rules (DRY, DbC, size, Demeter, TDD, MATLAB)       | `docs/development/agent-design-principles.md`     |
| pytest layout, fixtures, markers, Jest, coverage policy   | `docs/development/testing-guide.md`               |
| Vectorization, profiling, benchmarks, budgets             | `docs/development/performance-tuning-guide.md`    |
| Secrets, injection, path traversal, XSS, dependency audit | `docs/development/security-guidelines.md`         |
| Branches, rebases, PR flow, agent branches                | `docs/development/git-workflow-guide.md`          |
| Full contribution walkthrough, common tasks               | `CONTRIBUTING.md`                                 |
| Review rules and merge requirements                       | `REVIEW.md`                                       |
| Architecture map, module navigation                       | `docs/architecture/C4.md`, `docs/codemap.md`      |
| Current lane state and handoff                            | `AGENT_HANDOFF.md`, `docs/development/HANDOFF.md` |

## Toolchain Facts

Python 3.12 (`python3`), Node 22 (`.nvmrc`), Quarto pinned in `.quarto-version`, lint by
`ruff check` (rules E, F, W, I, B, UP), format by black, types by mypy (strict, with the
targets CI lists). Verify identity before any `gh` write; `gh api user` returning HTTP 403
means you are the fleet App bot, which is correct.

## Content Rules

- Author in `.qmd`; new chapters need an entry in `_quarto.yml`; cross-reference with
  `@sec-`, `@fig-`, `@eq-`; cite with `[@key]` against `references/`.
- Every image needs descriptive alt text; math uses `$$...$$` for display and `$...$`
  inline, and mobile equations must scroll horizontally.
- Complex logic does not belong in a `.qmd` cell: import a module from `src/` and call one
  function, and cover it with tests. Rendering is gated by `check_quarto_render_coverage.py`.
- Every document title, heading, navigation label, and figure or chart caption is in title
  case; keep articles and short prepositions lowercase unless they lead, trail, or follow a
  colon, and preserve acronyms, units, filenames, and product names. Edit the canonical
  source and regenerate artifacts.
- Do not copy prose or examples between chapters; share `_includes/` fragments.

## Git and PR Flow

Conventional Commits (`feat`, `fix`, `docs`, `style`, `refactor`, `test`, `chore`) on a
`main`-based branch, never on `main` itself. Commit at every passing checkpoint and push to
`origin` — an unpushed commit is not handed off. One lane, one open non-draft PR; roughly
500 changed lines is the advisory target, not a merge gate. Each PR ships a change fragment
with `python3 shared_scripts/changes_fragment.py new --issue N --summary "..."` instead of
editing `HANDOFF.md`, `DEVELOPMENT_LOG.md`, or the `SPEC.md` change log; `collate-changes.yml`
applies fragments after merge, and a commit that changes nothing material records that.

Use the `gh` CLI for pull requests (never another client), and check `gh pr list --state open`
before creating one. Triage CI with `gh pr checks <n>` and `gh run view <id>`, and never edit a
workflow without reading the Actions section of `docs/development/git-workflow-guide.md` first.

## Fleet Policy Pack

The blocks below were previously pasted into this file from Repository_Management. Their
canonical text is `fleet-rules/<name>.md` in that repository: **edit there, never here**, so
this file stops drifting from the pack. These are the parts that bind an AffineDrift lane:

- **Git safety:** work in your own worktree; never push or force-push `main`; never commit
  conflict markers; rebase when the remote branch moved rather than overwriting it.
  Consolidating PR queues is disabled by the owner — never consolidate.
- **PR lifecycle:** run the local gate above, push once, open the PR ready, arm it, then end
  the session. Do not poll a PR, schedule check-ins, or revive a session to babysit it; if CI
  goes red a separate fix lane handles it. Rebase only for a real conflict, never to chase
  `main`. Include `Closes #N` on its own line only when the issue is yours to close.
- **Merge queue:** fleet repositories merge through GitHub's merge queue; let the repository
  select the method and never pass a merge-method flag.
- **Identity:** act as the fleet App bot, never as the owner's personal login, and never
  impersonate a human. No metered model API keys in the repository — subscriptions only.
- **Rate limits:** prefer local context over `gh`; use one API call at a breakpoint
  (`gh run watch <id>`), never a tight polling loop, and on a rate-limit error stop network
  work, report it, and continue locally.
- **Coordination:** claim before coding, one issue or PR per lane, and never touch another
  session's PR state. Presence is advisory, not a lock.
- **Work you cannot execute:** acceptance that needs a physical measurement, lab run, or
  human trial is deferred in the deferred-validation catalog, never faked or silently closed.
- **Remote cleanup:** never run an inline delete or cleanup one-liner on another host; use a
  reviewed script that defaults to dry-run and caps deletions.
- **Architecture budgets and progressive principles** apply to the active diff, not as a
  backfill mandate on untouched legacy.
- **Context:** use `docs/codemap.md` for navigation and do not commit scratch trees such as
  `.codemap/`.

## Retired

The overnight Jules "Control Tower" agent roster and its `Jules-*.yml` scheduled workflows no
longer exist in this repository; automation now runs through `.github/workflows/ci-standard.yml`
and `collate-changes.yml`, with governance state in `docs/GOVERNANCE.md`. C++ standards were
dropped because the repository contains no C++.
