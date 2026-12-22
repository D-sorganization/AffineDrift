# AD-L-10: Close the Blind Spots in the Bibliography Gates and Retire Stale Exemptions

| Field                    | Value                                                                                                                                                    |
| ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-10`                                                                                                                                                |
| Severity                 | Medium                                                                                                                                                   |
| Category                 | validation-gap                                                                                                                                           |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                                                     |
| Independent Verification | Not independently re-verified                                                                                                                            |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity                                                            |
| Suggested Issue Template | Bug report                                                                                                                                               |
| Suggested Labels         | `bug`                                                                                                                                                    |
| Size                     | M                                                                                                                                                        |
| Suggested Assignee       | Low-level agent                                                                                                                                          |
| Wave                     | 2                                                                                                                                                        |
| Depends On               | `AD-L-01`, `AD-L-04`                                                                                                                                     |
| Related                  | None                                                                                                                                                     |
| Shares Files With        | `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-01`, `AD-L-02`, `AD-L-04`, `AD-L-07`, `AD-L-08`, `AD-L-09`, `AD-M-28`, `AD-M-30`                       |
| Owner Decision Needed    | No                                                                                                                                                       |
| Prior Coverage           | referenced in code as issue #1531 (missing DOIs); the tooling notes at `check_bibliography_metadata.py:1-40` describe the class. The blind spots are new |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                                           |

## Locations

- `.github/workflows/ci-standard.yml` (lines 372-381)
- `config/bibliography_quality_budget.json` (lines 2-62)
- `data/bibliography.json`
- `data/bibliography.yaml`
- `scripts/check_bibliography_cross_file.py` (lines 35-52)
- `scripts/check_bibliography_metadata.py` (lines 19-21)
- `scripts/check_bibliography_quality.py` (lines 144-162)

## Problem

Every wrong entry in AD-L-01, -04, -07 and -08 passes CI, for four structural reasons:

1. The quality gate checks field presence only, and exempts 58 ids from needing a DOI or URL. Of 102 `paper` entries in the public JSON, 52 have neither, and all 52 are exempt.
2. The exemption list is not maintained: 6 exempt ids now have a DOI or URL (`nesbit2005three`, `hogan1985impedance`, `worobets2012effects`, `cranmer2020lagrangian`, `greydanus2019hamiltonian`, `cross2014impact`), and it mixes famous papers with trivially available DOIs (`todorov2004optimality`, `harris1998signal`, `flash1985coordination`) with the unverifiable entries of AD-L-01.
3. The only tool that compares entries with Crossref is manual, checks cited keys only, and by design never reports an entry Crossref cannot find ("Unmatched entries are counted, never reported"). A fabricated entry is exactly an unmatched one.
4. The duplicate-DOI check exempts the five largest files.

A fifth, practical defect: run without arguments, the metadata tool writes `bibliography-audit.txt` into the
repository root (`:291`: `out = Path(args[0]) if args else REPO / "bibliography-audit.txt"`), which is neither
ignored nor on the root allow-list.

## Evidence

```text
$ python -B -m scripts.check_bibliography_quality
INFO: Bibliography quality check passed (170 entries, 0 violations).
```

Counts from `data/bibliography.json`: 170 entries = 102 paper, 58 book, 6 software, 4 article; papers with DOI
46, URL only 4, neither 52. `scripts/check_bibliography_metadata.py:19-21`: "This is a manual audit tool, not
a CI gate -- it needs network access and CrossRef coverage is uneven. Findings are advisory". During this
audit an argument-less run of that tool created `<checkouts>/AffineDrift/bibliography-audit.txt` (10.6 kB of
`DOI-LOOKUP-FAILED` lines; all 20 Crossref connections were refused by the proxy). I removed the file, which
I had created; `git status --porcelain` is empty again.

## Why It Is Wrong

"Papers have DOI or URL (with budget exemptions)" is the stated contract; with 51% of papers exempt it does
not constrain the entries most likely to be wrong. A check that cannot report "no such paper" cannot detect
fabricated references.

## Impact

The gate's green status is read as bibliography quality assurance (CLAUDE.md CI requirement 4: "BibTeX
well-formed, no broken refs").

## Fix Specification

1. Remove the 6 stale ids from `exempt_ids` now. Add a test that fails when an exempt id has a `doi` or `url`.
2. Fill DOIs for the well-known exempt papers from Crossref and remove them from the list; what remains is the true unverifiable set, to be handled under AD-L-01.
3. Add a scheduled (weekly, network-enabled, not PR-blocking) workflow running `check_bibliography_metadata.py` over **all** entries of every loaded `.bib` and `data/bibliography.yaml`, cited or not, and change the report so that entries of type `article`/`inproceedings` dated after 1950 with no Crossref candidate above the title floor are listed under a separate heading `UNMATCHED-NEEDS-HUMAN` (keep the existing rule that this alone is not an error). Upload the report as an artifact; do not write into the repository.
4. Change the default output path to `Path(tempfile.gettempdir()) / "bibliography-audit.txt"` or require the argument; add `bibliography-audit.txt` to `.gitignore`.
5. Ratchet: store the count of no-locator paper entries in `config/bibliography_quality_budget.json` and fail CI if it rises.
6. Do not make the Crossref lookup a PR-blocking gate (network flakiness), and do not auto-insert the top Crossref hit into an entry.

## Tests to Add

- Stale-exemption test (step 1); ratchet test (step 5); a unit test that the metadata tool with no arguments does not create a file under the repository root.

## Acceptance Criteria

- [ ] `exempt_ids` contains no id that has a DOI/URL
- [ ] No-locator paper count is recorded and can only fall
- [ ] A scheduled job lists unmatched entries, including uncited ones
- [ ] Running the metadata tool without arguments leaves `git status` clean

## Size and Dependencies

M. After AD-L-01 and AD-L-04 so the ratchet starts from a cleaned list.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
