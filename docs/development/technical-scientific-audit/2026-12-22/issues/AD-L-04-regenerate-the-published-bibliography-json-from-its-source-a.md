# AD-L-04: Regenerate the Published Bibliography JSON From Its Source and Remove Hand-Entered Author Lists

| Field                    | Value                                                                                                                              |
| ------------------------ | ---------------------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-04`                                                                                                                          |
| Severity                 | Medium                                                                                                                             |
| Category                 | docs-vs-code                                                                                                                       |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                               |
| Independent Verification | Not independently re-verified                                                                                                      |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity                                      |
| Suggested Issue Template | Bug report                                                                                                                         |
| Suggested Labels         | `bug`                                                                                                                              |
| Size                     | S                                                                                                                                  |
| Suggested Assignee       | Low-level agent                                                                                                                    |
| Wave                     | 2                                                                                                                                  |
| Depends On               | `AD-L-01`                                                                                                                          |
| Related                  | None                                                                                                                               |
| Shares Files With        | `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-01`, `AD-L-02`, `AD-L-08`, `AD-L-09`, `AD-L-10`, `AD-M-28`, `AD-M-30`, `AD-M-56` |
| Owner Decision Needed    | No                                                                                                                                 |
| Prior Coverage           | referenced in code as issue #1532 ("Entries with 'et al.' pending full author resolution"); the divergence itself is new           |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                                     |

## Locations

- `.github/workflows/ci-standard.yml`
- `articles/The_Physics_of_Golf/golf_physics.bib` (lines 1523)
- `config/bibliography_quality_budget.json` (lines 63-64, 64)
- `data/bibliography.json` (lines 1274-1284)
- `data/bibliography.yaml` (lines 1354-1356)
- `references/affine-drift.bib` (lines 772-774)
- `scripts/check_bibliography_quality.py` (lines 98-104)
- `scripts/generate_bibliography_data.py` (lines 124-142)

## Problem

`scripts/generate_bibliography_data.py` builds the bibliography from `data/bibliography.yaml` plus
`articles/*-bibliography.md` and writes `_site/data/bibliography.json`. The file the CI gate validates and the
page loads is the committed `data/bibliography.json`, which differs from that source: 19 entries whose YAML
author list is "X, et al." carry full author lists in the JSON. No generator, override file or test produces
those names. At least two of the expansions are invented and two more are wrong.

## Evidence

`../evidence/AD-L/etal_expansion.py.txt` (full script):

```python
import json, yaml
R = "<checkouts>/AffineDrift"
y = {e["id"]: e for e in yaml.safe_load(open(f"{R}/data/bibliography.yaml")) if "id" in e}
j = {e["id"]: e for e in json.load(open(f"{R}/data/bibliography.json"))}
n = 0
for k, e in y.items():
    a = e.get("authors") or []
    a = [a] if isinstance(a, str) else a
    if any("et al" in str(x) for x in a):
        ja = j.get(k, {}).get("authors")
        tag = "STILL-ET-AL" if ja and any("et al" in str(x) for x in ja) else "EXPANDED"
        n += tag == "EXPANDED"
        print(f"{tag:11} {k}: yaml={a} -> json={ja}")
print("yaml et-al entries:", sum(1 for e in y.values() if any('et al' in str(x) for x in (e.get('authors') or []))), "expanded in json:", n)
print("yaml ids:", len(y), "json ids:", len(j), "json-only:", len(set(j) - set(y)), "yaml-only:", len(set(y) - set(j)))
```

Output (excerpt):

```text
EXPANDED    kwon2012kinematic: yaml=['Young-Hoo Kwon', 'et al.'] -> json=['Young-Hoo Kwon', 'Jae Woo Lee', 'Insik Shin', 'Byung-Moon Kwon']
EXPANDED    meister2011kinematic: yaml=['David W. Meister', 'et al.'] -> json=['David W. Meister', 'Amanda Ladd', 'Eleanor Butler', 'Boyi Zhao', 'Cara Bhatt', 'Casey Fardeau', 'Melissa Odermatt']
EXPANDED    krakauer2019motor: yaml=['John W. Krakauer', 'et al.'] -> json=['John W. Krakauer', 'Alkis M. Hadjiosif', 'Jing Xu', 'Andrew L. Wong', 'Adrian M. Haith']
EXPANDED    seth2018opensim: yaml=['Ajay Seth', 'et al.'] -> json=['Ajay Seth', 'Jennifer L. Hicks', 'Thomas S. Uchida', ... 'Marko Millard', ...]
STILL-ET-AL sandhu2020systematic: yaml=['Sukhdeep Sandhu', 'et al.'] -> json=['Sukhdeep Sandhu', 'et al.']
yaml et-al entries: 23 expanded in json: 19
yaml ids: 114 json ids: 170 json-only: 56 yaml-only: 0
```

Judgement of the 19 expansions: 15 match the known author lists (Pinocchio, OpenSim 2007, SciPy, CasADi,
Karniadakis 2021, DeepLabCut, Cranmer 2020, Dembia 2020, Werling 2021, Hwangbo 2019, DeepMimic, Koike 2019,
Uchida & Delp, Cheetham, Drake). `meister2011kinematic` is invented (AD-L-01). `kwon2012kinematic` is probably
invented. `krakauer2019motor` has "Andrew L. Wong" where the same work in
`articles/The_Physics_of_Golf/golf_physics.bib:1523` has "Wong, Aaron L." `seth2018opensim` has "Thomas S.
Uchida" and "Marko Millard" where the repository's other entries have Thomas K. Uchida
(`uchida2022biomechanics`) and Matthew Millard (`millard2013flexing`).

The gate that these edits satisfy (`scripts/check_bibliography_quality.py:98-104`) rejects the literal
string "et al." unless the id is one of four exempt ids (`config/bibliography_quality_budget.json:64`).

## Why It Is Wrong

The published artifact is not reproducible from its declared source, and the check intended to force author
resolution was met by typing names into the output. Running the generator would restore "et al." on 19
entries and the gate would then fail, so the two cannot both be honoured.

## Impact

Wrong or invented co-authors on a public reference list; a build step (`scripts/build-html.py:108-114`) that,
if run, silently replaces the validated JSON with different content in `_site/data/`.

## Fix Specification

1. Decide the single source: `data/bibliography.yaml` (+ article bibliographies). Move every verified author list into the YAML. Verify each of the 19 against Crossref by DOI/title first; correct `krakauer2019motor` (Aaron L. Wong) and `seth2018opensim` (Thomas K. Uchida, Matthew Millard, add Joy P. Ku) in YAML and in `references/affine-drift.bib:772-774`.
2. Change `scripts/generate_bibliography_data.py::main` to accept `--output` (default `_site/data`) and add `--check` that regenerates in memory and diffs against `data/bibliography.json`; exit non-zero on any difference.
3. Regenerate `data/bibliography.json` from the YAML and commit it. Add the `--check` call to `ci-standard.yml` beside `check_bibliography_quality.py`.
4. Point `check_bibliography_quality.py` at the regenerated file only after step 3.
5. Do not resolve an `et al.` by guessing; if the author list cannot be confirmed, keep "et al." and keep the id on the exempt list.

## Tests to Add

- `tests/test_bibliography_json_is_generated.py`: generator output equals committed JSON (ids, authors, title, year, venue, doi, url).
- A test that `seth2018opensim`/`uchida2022biomechanics` and `krakauer2019motor` author names agree across `.bib`, YAML and JSON.

## Acceptance Criteria

- [ ] `python3 scripts/generate_bibliography_data.py --check` passes in CI
- [ ] `../evidence/AD-L/etal_expansion.py.txt` reports zero entries expanded in JSON only
- [ ] The four wrong/invented author lists are corrected or removed

## Size and Dependencies

S–M. After AD-L-01 (which deletes two of the entries). Needs Crossref access.

## Reproduction Scripts

- [`etal_expansion.py.txt`](../evidence/AD-L/etal_expansion.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
