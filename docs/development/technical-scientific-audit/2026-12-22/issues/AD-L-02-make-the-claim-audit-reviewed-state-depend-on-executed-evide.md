# AD-L-02: Make the Claim-Audit "Reviewed" State Depend on Executed Evidence, Not a Refreshable Hash

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-02`                                                                                                                          |
| Severity                 | High                                                                                                                               |
| Category                 | validation-gap                                                                                                                     |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                               |
| Independent Verification | Confirmed by independent verifier                                                                                                  |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity                                      |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | L                                                                                                                                  |
| Suggested Assignee       | Senior agent or interactive session                                                                                                |
| Wave                     | 1                                                                                                                                  |
| Depends On               | None                                                                                                                               |
| Related                  | None                                                                                                                               |
| Shares Files With        | `AD-A-10`, `AD-C-07`, `AD-D-01`, `AD-G-03`, `AD-H-01`, `AD-H-02`, `AD-H-07`, `AD-J-04`, `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-K-08` |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | overlaps F-AD-005 (2026-10-16, still open). New here: the self-evidence statistic, the re-binding reproduction, and a narrower fix |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Verification Notes (Read First)

Written by the reviewer who tried to refute this finding. Where these notes disagree with the text below, the
notes govern.

I recounted the inventory: 301 reviewed routes, 144 with only the page itself as evidence, 233 with no code or test. In a scratch copy I added a failing test to a bound file. The check failed, the refresh command cleared it, and both affected routes stayed "reviewed" with the same reviewer, date and commit. This happens in practice. Across the available history (18–21 December), 75 routes had digests refreshed and none got a new review record; for 32 the page itself changed. Most edits were one to three lines, but the impact chapter gained a 19-line technical note under its 2026-09-13 review. One overstatement: a failing test would not pass CI unnoticed, because a separate job runs all of `tests/` on pull requests. The defect is that review status never expires, so "Reviewed: 301" on the public report overstates current review. It overlaps F-AD-005 from October.

## Locations

- `.github/workflows/ci-standard.yml` (lines 397-399, 399)
- `AGENTS.md`
- `data/trust/claim_audit_inventory.json`
- `data/trust/claim_critique_ledger.json`
- `data/trust/claim_registry.json`
- `data/trust/site_trust_surface_audit.json`
- `reports/scientific-claim-audit.md` (lines 7-9)
- `scripts/claim_audit_evidence.py` (lines 190-213)
- `scripts/generate_claim_audit_inventory.py`
- `scripts/regenerate_claim_audit_evidence.py` (lines 124, 124-137, 17-20)

## Problem

A route is "reviewed" when the SHA-256 of each file in its `evidence_paths` equals the stored digest. Nothing
runs. When a bound file changes, the documented and hook-enforced remedy is to recompute the digests; the
reviewer, date and commit stay as they were. The gate therefore certifies only that someone ran the refresh
command, and the published report ("Reviewed: 301") reads as a scientific review count.

## Evidence

`scripts/regenerate_claim_audit_evidence.py:17-20`:

```text
Only digest values are rewritten, in place, so prettier-formatted ledgers keep their
formatting; the declared evidence paths, rationales, reviewers and commits are never
touched. ``--check`` reports drift without writing anything and exits non-zero, which
is what the ``quality-gate`` job and the pre-commit hook run.
```

`reports/scientific-claim-audit.md:7-9`: `- Reviewed: 301`, `- Deferred: 0`, `- Exempt: 3`.

Statistics at HEAD (`../evidence/AD-L/inventory_selfevidence.py.txt`, full script):

```python
import json, collections
d = json.load(open("<checkouts>/AffineDrift/data/trust/claim_audit_inventory.json"))
recs = [r for r in d["routes"] if r["status"] == "reviewed"]
def kind(p):
    b = p.split("::")[0]
    if b.startswith("tests/"): return "test"
    if b.startswith(("src/", "scripts/")) and b.endswith(".py"): return "code"
    return "nonexec"
only_self = no_exec = with_test = with_test_symbol = 0
nf = 0; fstat = collections.Counter()
for r in recs:
    rv = r["review"]; ev = rv["evidence_paths"]
    kinds = {kind(p) for p in ev}
    if set(ev) == {rv["source_path"]}: only_self += 1
    if kinds == {"nonexec"}: no_exec += 1
    if "test" in kinds: with_test += 1
    if any("::" in p and p.startswith("tests/") for p in ev): with_test_symbol += 1
    for f in r.get("findings") or []:
        nf += 1; fstat[str(f.get("status") or f.get("disposition"))] += 1
n = len(recs)
print(f"reviewed routes={n}")
print(f"evidence is ONLY the page's own source file: {only_self} ({only_self/n:.1%})")
print(f"evidence has no test/src/scripts python at all: {no_exec} ({no_exec/n:.1%})")
print(f"evidence includes any tests/ path: {with_test} ({with_test/n:.1%}); includes a tests/...::symbol: {with_test_symbol}")
print("findings:", nf, dict(fstat))
```

```text
reviewed routes=301
evidence is ONLY the page's own source file: 144 (47.8%)
evidence has no test/src/scripts python at all: 233 (77.4%)
evidence includes any tests/ path: 67 (22.3%); includes a tests/...::symbol: 3
findings: 521 {'corrected': 519, 'open': 2}
```

Across all ledgers (`../evidence/AD-L/evidence_stats.py.txt`): 1116 distinct evidence paths; prose `.qmd` 439, `reports/*.json`
166, prose `.md` 122, whole test files 117, `src` files 54, images 41, PDFs 34, test symbols 27, CSS 13;
tests+src+scripts = 224 (20.1%). Reviewed routes include `/404.html`, `/pages/privacy-policy.html`,
`/pages/contact.html`. 159 of the 301 reviews carry `reviewed_on: 2026-09-13` with reviewers named
`codex-40NN-20260913`.

Re-binding reproduction (`../evidence/AD-L/digest_rebind_repro.py.txt`; runs in a temp directory, executes the verbatim source of
`_refresh_digest_map` because `jsonschema` is absent from the audit venv):

```python
ev.write_text("def test_claim():\n    assert 2 + 2 == 4\n")
holder = {"review_status": "reviewed", "reviewer": "protected review", "reviewed_on": "2026-08-28",
          "review_commit": "524c28926f364631ed06b15be9c6fdf440acce64",
          "evidence_paths": ["tests/test_claim.py"]}
_refresh_digest_map(tmp, holder, "demo")
before = copy.deepcopy(holder)
ev.write_text("def test_claim():\n    assert 2 + 2 == 5  # would FAIL if anyone ran it\n")
changed = _refresh_digest_map(tmp, holder, "demo")
...
errs = cae.validate_digest_map(tmp, holder["evidence_paths"], holder["evidence_sha256"], label="demo")
```

```text
digest refreshed: True | digest changed: True
review fields untouched: True
validate_digest_map returned without raising (validated paths: ['tests/test_claim.py'] ) -> gate green for a failing test nobody executed
```

## Why It Is Wrong

A digest proves identity of bytes at one moment. It proves a review only if the digest is frozen at review
time and a later mismatch forces a new review. Here a mismatch is cleared by the author of the change, so the
"reviewed by X on date Y at commit Z" statement outlives the content it described. For 144 routes the only
evidence is the page itself, which cannot support the page. This is the brief's "validation gate that cannot
fail" in the sense that matters: no scientific error in a page or a test can turn it red.

## Impact

`reports/scientific-claim-audit.md` is rendered on the public site (`_quarto.yml:16`) under the title
"Scientific Claim-Audit Inventory". Readers and downstream agents take "Reviewed: 301 … corrected: 519" as
review coverage. The same hashes consume maintenance effort (the docstring records `main` red for three days).

## Fix Specification

1. Split the two meanings. In `data/trust/claim_audit_inventory.json` rename route `status: "reviewed"` to `status: "content_pinned"` for every route whose `evidence_paths` contain no `tests/…::name` node id. Keep `reviewed` only where at least one such node id exists. Update `scripts/generate_claim_audit_inventory.py`, its schema and `reports/scientific-claim-audit.md` wording ("Content pinned: N; Reviewed with executable evidence: M").
2. Add `scripts/run_claim_evidence_tests.py`: collect every `tests/…::name` in `data/trust/*.json`, run them with `python3 -m pytest <node ids> -q`, exit non-zero on any failure or on a node id that does not collect. Wire it into the `quality-gate` job next to the `--check` step.
3. Make refresh invalidate review: in `_refresh_digest_map` (`scripts/regenerate_claim_audit_evidence.py:124`), when a digest changes for a holder that has `reviewer`/`reviewed_on`/`review_commit`, set `holder["review_state"] = "stale"` (new field) instead of leaving the review intact. `--check` must fail while any `stale` record exists unless the same commit changes `reviewed_on` and `review_commit` for that record.
4. Drop non-scientific routes (`/404.html`, privacy, contact, accessibility, about, book-reviews) from the scientific inventory, or mark them `exempt` with reason `no scientific claims`.
5. Do not delete the digest mechanism, do not mass-edit `reviewed_on` to today's date, and do not add test node ids that assert only that a file exists.

## Tests to Add

- `tests/test_claim_audit_review_staleness.py`: build a temp ledger, change the evidence file, run the refresh; assert `review_state == "stale"` and that `regenerate(check=True)` reports it.
- `tests/test_claim_audit_executable_evidence.py`: assert every route with `status == "reviewed"` has at least one `tests/…::name` evidence path and that each node id collects.
- A test that `reports/scientific-claim-audit.md` never prints "Reviewed" for a route without executable evidence.

## Acceptance Criteria

- [ ] `../evidence/AD-L/digest_rebind_repro.py.txt` scenario ends with a failing `--check`
- [ ] CI runs the referenced test node ids and fails if one fails
- [ ] The public report distinguishes pinned from reviewed counts
- [ ] No route for a non-scientific page is counted as scientifically reviewed

## Size and Dependencies

L. Touches the inventory schema, generator, report and CI. Independent of the bibliography findings.

## Merged Report AD-M-01: Make the Claim-Audit Evidence Gate Execute Evidence Instead of Hashing It

A second auditor reported the same defect from a different angle. Fix both together; where the two
specifications differ, the one above governs unless a verification note says otherwise.

### Problem (AD-M-01)

The gate that backs the site's "claim audit" trust panels only verifies that each file listed under
`evidence_paths` has the SHA-256 recorded the last time someone ran the regenerate command. It never runs a
test, never checks that the evidence mentions the claim, and accepts prose, CSS, PDF and BibTeX files as
evidence. Nothing has changed since the 2026-10-16 review except that the evidence list is larger.

### Evidence (AD-M-01)

`.github/workflows/ci-standard.yml:397-399`:

```yaml
# Digest drift used to surface first on main (#4124, RM #1507); a stale
# ledger is fixed by `python3 -m scripts.regenerate_claim_audit_evidence`.
run: python3 -m scripts.regenerate_claim_audit_evidence --check
```

`scripts/regenerate_claim_audit_evidence.py:124-137` (`_refresh_digest_map`): "Recompute
`holder['evidence_sha256']` from `holder['evidence_paths']`" … `holder["evidence_sha256"] = fresh`.

Recount at this checkout (script in the work directory, read-only):

```text
distinct evidence_paths: 1116   (1016 at the 2026-10-16 review)
with a '::' symbol suffix: 27
by root:  articles 428 | reports 243 | tests 147 | src 54 | critiques 41 | css 11
by type:  .qmd 439 | .py 221 | .json 202 | .md 122 | .pdf 34 | .svg 33 | .tex 26 | .css 13 | .bib 8
claim_registry.json: 13 claims -> 12 "critique_status": "not_reviewed", 1 "adjudicated"
claim_critique_ledger.json: 35 critiques -> 25 open, 9 responded, 1 resolved; severities 19 high / 15 medium / 1 critical
critique keys: critique_id, source_path, severity, disposition, affected_pages, related_claim_ids  (no opened_on)
site_trust_surface_audit.json still holds an "adversarial_review" block for /pages/about.html and /pages/book-reviews.html
```

### Fix Specification (AD-M-01)

1. In `scripts/claim_audit_evidence.py` add `classify_evidence_path(path: str) -> Literal["test_node", "source_symbol", "artifact"]`: `tests/...py::name` is `test_node`; `src/...py::name` is `source_symbol`; everything else is `artifact`.
2. Add `scripts/check_claim_evidence_execution.py` with `main(argv)`: for every claim in `data/trust/claim_registry.json` and every adjudication in `data/trust/claim_critique_ledger.json`, require at least one `test_node` evidence entry unless the record's status is `not_reviewed`/`open`; collect all `test_node` ids and run `python3 -m pytest --override-ini addopts= -q <ids>` once; exit 1 if any id is missing or fails. Print one line per claim: claim id, node ids, pass/fail.
3. Keep the existing SHA check, but in `_refresh_digest_map` refuse (raise `EvidenceRegenerationError`) when a path's extension is `.css`, `.bib`, `.pdf` or the path starts with `reports/` and the holder is a claim or adjudication record. Migrate the existing 13 CSS, 8 bib, 34 PDF and 243 `reports/` entries to a separate `context_paths` list in the same record (hashed, displayed, never counted as evidence). Do this as a scripted one-off migration committed with the regenerated ledgers.
4. Add `opened_on` (ISO date) to every critique in `data/trust/claim_critique_ledger.json`; backfill from the first commit that added the critique file where history allows, otherwise use the date of this change and record `"opened_on_basis": "backfilled"`. Extend the ledger validator to fail when an `open` critique of severity `critical` or `high` is older than the SLA in `defaults`, unless it carries an `sla_waiver` object with `approved_by` and `reason`.
5. Remove the `adversarial_review` blocks for `/pages/about.html` and `/pages/book-reviews.html` from `data/trust/site_trust_surface_audit.json` (neither page makes a scientific claim) and regenerate.
6. Wire step 2 into `.github/workflows/ci-standard.yml` directly after line 399 as `python3 -m scripts.check_claim_evidence_execution`.
7. Do not delete the byte gate, do not mark any claim `adjudicated` as part of this change, and do not hand-edit generated includes; regenerate them.

### Tests to Add (AD-M-01)

- `tests/test_check_claim_evidence_execution.py::test_neutered_bound_test_fails_gate`: build a temporary registry whose claim binds `tests/tmp_test.py::test_x` containing `assert False`; expect exit code 1.
- `::test_artifact_only_claim_with_reviewed_status_is_rejected`: status `adjudicated`, evidence only a `.qmd`; expect exit 1.
- `::test_not_reviewed_claim_without_test_node_is_allowed`: expect exit 0.
- `tests/test_claim_critique_ledger_sla.py::test_open_critical_past_sla_fails` with `opened_on` 15 days before a frozen "today"; expect a validation error naming the critique id.

### Acceptance Criteria (AD-M-01)

- [ ] `python3 -m scripts.check_claim_evidence_execution` exits 0 on `main` and exits 1 when any bound test is edited to fail.
- [ ] No claim or adjudication record lists a `.css`, `.bib`, `.pdf` or `reports/` path under `evidence_paths`.
- [ ] Every critique has `opened_on`; the validator fails on an expired `critical`/`high` SLA without a waiver.
- [ ] The two non-scientific surface-audit entries are gone and the generated includes are regenerated.
- [ ] `python3 -m scripts.regenerate_claim_audit_evidence --check` still passes.

## Reproduction Scripts

- [`digest_rebind_repro.py.txt`](../evidence/AD-L/digest_rebind_repro.py.txt)
- [`evidence_stats.py.txt`](../evidence/AD-L/evidence_stats.py.txt)
- [`inventory_selfevidence.py.txt`](../evidence/AD-L/inventory_selfevidence.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
