# AD-L-09: Remove Fabricated Citation-Graph Edges and Doubtful Entries From Article Bibliography Pages

| Field                    | Value                                                                                                                   |
| ------------------------ | ----------------------------------------------------------------------------------------------------------------------- |
| Audit ID                 | `AD-L-09`                                                                                                               |
| Severity                 | Medium                                                                                                                  |
| Category                 | scientific-accuracy                                                                                                     |
| Auditor Confidence       | Confirmed-Reproduced                                                                                                    |
| Independent Verification | Not independently re-verified                                                                                           |
| Domain                   | [AD-L](../domains/AD-L.md) — Evidence Governance, Claims, Bibliography and Citation Integrity                           |
| Suggested Issue Template | correction                                                                                                              |
| Suggested Labels         | `content-correction`, `needs-verification`                                                                              |
| Size                     | S                                                                                                                       |
| Suggested Assignee       | Low-level agent                                                                                                         |
| Wave                     | 2                                                                                                                       |
| Depends On               | None                                                                                                                    |
| Related                  | None                                                                                                                    |
| Shares Files With        | `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-01`, `AD-L-02`, `AD-L-04`, `AD-L-10`, `AD-M-28`, `AD-M-30`, `AD-M-56` |
| Owner Decision Needed    | No                                                                                                                      |
| Prior Coverage           | none                                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                                          |

## Locations

- `.github/workflows/ci-standard.yml`
- `articles/affine-nature-golf-swing-bibliography.md` (lines 46)
- `articles/drift-components-wrench-double-pendulum-bibliography.md` (lines 25)
- `articles/intentional-constraint-collapse-bibliography.md` (lines 89-92)
- `articles/inverse-dynamics-bibliography.md` (lines 44-47)
- `articles/secondary-axis-stability-bibliography.md` (lines 45-58, 46-53)
- `data/bibliography.yaml`

## Problem

The companion "bibliographic analysis" files (linked from published articles, and one input of the
bibliography generator) carry a citation graph in `references_out_ids`. More than half of its edges assert
that an older work cites a newer one. The same files contain entries with wrong or unknown metadata.

## Evidence

`../evidence/AD-L/refgraph_chronology.py.txt` (core):

```python
for f, b in per.items():
    for k, (y, ids, line) in b.items():
        for t in ids:
            n_edges += 1
            ty = b.get(t, (None,))[0] or allyears.get(t)
            if ty is None: dangling += 1; continue
            if y and ty > y:
                bad += 1
                print(f"{f.replace(ROOT+'/','')}:{line}: {k} ({y}) -> cites {t} ({ty})")
print(f"edges={n_edges} impossible_chronology={bad} dangling_target={dangling}")
```

```text
articles/secondary-axis-stability-bibliography.md:71: cochran1968search (1968) -> cites penner2003physics (2003)
articles/secondary-axis-stability-bibliography.md:84: penner2002physics (2002) -> cites karlsen2008balance (2008)
articles/drift-components-wrench-double-pendulum-bibliography.md:25: jorgensen1970dynamics (1970) -> cites sharp2009mechanics (2009)
articles/affine-nature-golf-swing-bibliography.md:179: mcgeer1990passive (1990) -> cites tedrake2023underactuated (2023)
articles/superposition-bibliography.md:92: zajac1989determining (1989) -> cites koike2019dynamic (2019)
...
edges=91 impossible_chronology=47 dangling_target=10
```

Entries (Plausible unless noted): `articles/inverse-dynamics-bibliography.md:44-47` gives "A Three-Dimensional
Forward Dynamics Model of the Golf Swing" to "MacKenzie, Sasho J. and **Albracht, K.**", venue "**Human
Kinetics**" — contradicted by `articles/intentional-constraint-collapse-bibliography.md:89-92` ("MacKenzie, S.
J., & Sprigings, E. J.", "Sports Engineering"; Confirmed-By-Reading); `:108-111` "The Aerodynamics of Golf
Balls", Shorten, _Annual Review of Fluid Mechanics_ 2005; `:93-96` "The Validity of Inverse Dynamics Solutions
in Biomechanics", Vaughan 1982; `:100-103` "Instrumented Golf Clubs: A Review", "Cahill, F. and others";
`articles/secondary-axis-stability-bibliography.md:46-53` titles Ashbaugh, Chicone & Cushman 1991 "The tennis
racket theorem" (published as "The twisting tennis racket") and `:122-128` adds a second "The tennis racket
theorem" by "H. Scott Dumas", SIAM Review 1993.

## Why It Is Wrong

A 1968 book cannot cite a 2003 review. Edges of this kind show the graph was produced without consulting the
works' reference lists; every edge in it is therefore unsupported, including the 34 that happen to be
chronologically possible.

## Impact

Articles link to these files as their "annotated bibliography"
(`articles/proximal-distal-energy-transfer.qmd:1445`, `articles/wrist-universal-joint.qmd:1047`). The graph
presents invented scholarly lineage as fact.

## Fix Specification

1. Delete every `references_out_ids` field from `articles/*-bibliography.md` and `data/bibliography.yaml` unless each edge is verified against the citing work's reference list (record the source). Keep `related_ids`, which claims only topical relation.
2. Verify or delete the six entries above; fix the MacKenzie entry to match `intentional-constraint-collapse-bibliography.md:89-92`.
3. Add `scripts/check_bibliography_graph.py` (the script above, exit 1 on any impossible edge or dangling id) and run it in `ci-standard.yml`.
4. Do not "repair" edges by reversing their direction without checking the source.

## Tests to Add

- Unit test for the chronology check with a two-entry fixture; a repository test asserting zero impossible and zero dangling edges.

## Acceptance Criteria

- [ ] `../evidence/AD-L/refgraph_chronology.py.txt` prints `impossible_chronology=0 dangling_target=0`
- [ ] The six doubtful entries are verified (table in PR) or removed

## Size and Dependencies

S. Independent. Verification needs network access.

## Reproduction Scripts

- [`refgraph_chronology.py.txt`](../evidence/AD-L/refgraph_chronology.py.txt)

The scripts are the auditor's originals, stored as `.txt` so they are not collected by linters
or pytest. They contain absolute paths from the audit sandbox; adjust `sys.path` and paths
before running.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
