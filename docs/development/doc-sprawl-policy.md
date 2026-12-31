# Documentation Sprawl Policy (Reversible Pilot)

Status: Pilot, report-only. Owner: Dieter (owner approval 2026-12-25). Panel: `th_0b130a077423`.
Review date: 2027-06-25.

This policy reduces agent search noise without hiding, moving or deleting documentation that
still has a purpose. Every rule below is reversible by deleting an ignore line or a marker; no
document is removed by any of them.

## Superseded Documents Stay in Place

A verified-superseded document keeps its path so every existing link keeps resolving. It gains
a banner on its first line and a successor pointer in the surrounding index:

```markdown
> **Superseded (2026-11-11, Refs #5606):** Historical sandbox audit only. Do not follow.
```

`docs/development/archive/gom-manuscript-audit-superseded/` is the only tree currently marked
this way (Refs #5606). Active ADRs, runbooks, architectural specs, guides, derivations, citation
records, audit and licensing records, incident history and anything of uncertain ownership are
never marked superseded without an explicit owner sign-off.

## Agent Search Exclusions

`.cursorignore` and `.agyignore` list that one verified path. Each file is checked separately,
because the agents read different files:

| Agent surface | File | Scope |
| --- | --- | --- |
| Cursor | `.cursorignore` | Default codebase search |
| Antigravity (`agy`) | `.agyignore` | Default codebase search |
| Shell / `git grep` / `rg` | none | Unchanged, history stays searchable |

Historical lookup is explicit, never accidental. Read the excluded tree directly:

```bash
git grep --no-ignore -n "<term>" -- docs/development/archive/
```

```bash
rg --no-ignore --hidden "<term>" docs/development/archive/
```

## Temporary Development Notes Need an Owner and a Review Date

Temporary notes live under:

```
docs/development/notes/
```

Each note declares who owns it and when it is due for review:

```markdown
- **Owner**: lane-e2e-6395
- **Review date**: 2027-06-25
```

An expired review date re-surfaces the note for a human decision. It never expires, archives or
deletes the note itself; the owner decides whether to extend the date, promote the content into a
durable document, or retire it.

## Warning-Only CI

`python3 scripts/check_doc_sprawl.py` reports all three rules and exits zero, so it never blocks a
merge. It runs in the static-checks job with `continue-on-error: true`. `--strict` makes the same
audit blocking and is available for a later, measured rollout.

The blocking `python3 scripts/check_root_hygiene.py` gate keeps its allowlist as the single source
of truth for root-level files; the sprawl audit imports that allowlist rather than restating it,
so a root file that one gate allows can never be warned about by the other.

The ignore-safety guard inspects `.cursorignore`, `.agyignore` and `.ignore` (when present) live
from disk and warns if any exact path, basename or glob rule can hide protected active
documentation (`docs/adr/`, `docs/development/doc-sprawl-policy.md`,
`docs/development/motion-measurement/REFERENCES.md`,
`docs/development/technical-scientific-audit/2026-12-22/README.md`, `SPEC.md`, `NOTATION.md`,
`PARAMETERS.md`, or any file inside a protected directory). Because `ci-standard.yml` only
path-ignores `LICENSE` and `.gitignore`, edits to exclusion files automatically trigger this guard.

## Post-Pilot Measurement

Before any exclusion spreads beyond this repository, replay ten representative tasks twice on the
same model and commit, toggling only archive visibility, and record the first authoritative hit,
elapsed time, input tokens and wrong turns. Expand to `Runner_Dashboard`, `Tools`, `UpstreamDrift`
and `Gasification_Model` only after that measurement and owner review. Any extension beyond
this pilot (more protected paths or rules) ships as its own separate PR, within the advisory
~500-line scope target.
