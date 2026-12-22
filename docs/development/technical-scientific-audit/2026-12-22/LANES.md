# AffineDrift Audit Lanes and Shared Files

Which issues can run in parallel, and which must wait for each other. Read the
[implementation plan](IMPLEMENTATION_PLAN.md) first; it holds the agent protocol, gates and owner decisions. Each ID is the start
of a file name in [issues/](issues/). Letters in brackets are the estimated size: S under 100 changed lines, M 100–400, L more.

## Shared Files

These files are touched by 4 or more issues. Give each file one owner at a time and merge the issues in the order
shown. Two agents editing the same file in parallel will conflict.

| File                                                              | Issues in Suggested Order                                                                                               |
| ----------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------- |
| `.github/workflows/ci-standard.yml`                               | `AD-L-02`, `AD-J-06`, `AD-K-03`, `AD-K-05`, `AD-K-08`, `AD-L-04`, `AD-L-09`, `AD-L-10`, `AD-M-28`, `AD-M-30`, `AD-M-56` |
| `_quarto.yml`                                                     | `AD-K-02`, `AD-K-03`, `AD-L-08`, `AD-M-06`, `AD-M-07`, `AD-D-03`, `AD-H-08`, `AD-L-12`                                  |
| `data/trust/claim_audit_inventory.json`                           | `AD-L-02`, `AD-D-01`, `AD-H-01`, `AD-H-02`, `AD-J-04`, `AD-C-07`, `AD-H-07`                                             |
| `books/tangent-space-methods.qmd`                                 | `AD-B-01`, `AD-B-04`, `AD-B-05`, `AD-E-01`, `AD-M-07`, `AD-D-03`                                                        |
| `articles/forward_dynamics_matching/source_manifest.json`         | `AD-H-02`, `AD-H-03`, `AD-H-04`, `AD-H-05`, `AD-H-08`                                                                   |
| `articles/proximal-distal-energy-transfer.qmd`                    | `AD-I-02`, `AD-I-03`, `AD-I-05`, `AD-M-06`, `AD-I-08`                                                                   |
| `data/trust/claim_registry.json`                                  | `AD-L-02`, `AD-A-10`, `AD-G-03`, `AD-M-18`, `AD-M-51`                                                                   |
| `articles/The_Geometry_of_Motion/nomenclature.tex`                | `AD-C-03`, `AD-C-04`, `AD-D-03`, `AD-D-06`                                                                              |
| `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd` | `AD-B-03`, `AD-F-01`, `AD-J-10`, `AD-F-05`                                                                              |
| `articles/affine-nature-golf-swing.qmd`                           | `AD-G-02`, `AD-M-06`, `AD-G-07`, `AD-M-17`                                                                              |
| `articles/upstreamdrift-learning-analytics.qmd`                   | `AD-C-02`, `AD-L-06`, `AD-J-07`, `AD-J-11`                                                                              |
| `data/bibliography.yaml`                                          | `AD-L-01`, `AD-L-04`, `AD-L-09`, `AD-L-10`                                                                              |
| `data/trust/claim_critique_ledger.json`                           | `AD-L-02`, `AD-L-03`, `AD-L-05`, `AD-L-11`                                                                              |
| `service-worker.js`                                               | `AD-K-04`, `AD-K-05`, `AD-K-06`, `AD-M-46`                                                                              |
| `src/affine_control/ztcf_contract.py`                             | `AD-M-24`, `AD-M-48`, `AD-M-49`, `AD-M-51`                                                                              |

## Waves and Lanes

Lanes in the same wave share no file that needs fixing, except the shared files above, so they can run in parallel. Within
a lane, work from left to right: later issues touch the same files as earlier ones or depend on them. The number of
agents at work is limited by the repository's cap on open pull requests, not by the number of lanes.

### Wave 1

| Lane | Issues in Order | Needs First | Assignee        |
| ---- | --------------- | ----------- | --------------- |
| 1.01 | `AD-A-02` (S)   | –           | Low-level agent |
| 1.02 | `AD-B-01` (S)   | –           | Low-level agent |
| 1.03 | `AD-B-02` (M)   | –           | Low-level agent |
| 1.04 | `AD-K-01` (M)   | –           | Low-level agent |
| 1.05 | `AD-L-01` (M)   | –           | Low-level agent |
| 1.06 | `AD-L-02` (L)   | –           | Senior agent    |

### Wave 2

| Lane | Issues in Order                                                                                                                                                                                                                                                                                                                                                                               | Needs First | Assignee        |
| ---- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------- | --------------- |
| 2.01 | `AD-B-03` (L) → `AD-E-02` (S) → `AD-E-03` (S) → `AD-E-04` (S) → `AD-E-01` (M) → `AD-G-01` (S) → `AD-G-03` (S) → `AD-G-05` (S) → `AD-G-06` (S) → `AD-I-01` (L) → `AD-I-06` (S) → `AD-J-02` (S) → `AD-J-01` (S) → `AD-J-06` (M) → `AD-J-13` (S) → `AD-L-04` (S) → `AD-L-06` (S) → `AD-L-07` (S) → `AD-L-08` (M) → `AD-L-10` (M) → `AD-M-06` (M) → `AD-M-07` (M) → `AD-M-12` (S) → `AD-M-24` (M) | `AD-L-01`   | Senior agent    |
| 2.02 | `AD-A-03` (M) → `AD-A-08` (M) → `AD-K-08` (S) → `AD-M-35` (S)                                                                                                                                                                                                                                                                                                                                 | `AD-K-01`   | Low-level agent |
| 2.03 | `AD-F-03` (S) → `AD-M-11` (S) → `AD-F-02` (S)                                                                                                                                                                                                                                                                                                                                                 | –           | Low-level agent |
| 2.04 | `AD-K-02` (M) → `AD-K-05` (S) → `AD-K-04` (S)                                                                                                                                                                                                                                                                                                                                                 | –           | Senior agent    |
| 2.05 | `AD-L-03` (M) → `AD-M-25` (S) → `AD-L-05` (M)                                                                                                                                                                                                                                                                                                                                                 | `AD-L-02`   | Low-level agent |
| 2.06 | `AD-A-04` (M) → `AD-A-01` (M)                                                                                                                                                                                                                                                                                                                                                                 | –           | Low-level agent |
| 2.07 | `AD-D-01` (S) → `AD-D-02` (S)                                                                                                                                                                                                                                                                                                                                                                 | –           | Low-level agent |
| 2.08 | `AD-J-04` (S) → `AD-L-11` (S)                                                                                                                                                                                                                                                                                                                                                                 | –           | Low-level agent |

Single-issue lanes, each independent of the others in this wave:

- AD-A: `AD-A-05` (S), `AD-A-06` (S), `AD-A-07` (M), `AD-A-09` (S), `AD-A-10` (S)
- AD-B: `AD-B-04` (S), `AD-B-05` (S), `AD-B-07` (S)
- AD-C: `AD-C-01` (S), `AD-C-02` (S), `AD-C-03` (S), `AD-C-05` (M, senior)
- AD-F: `AD-F-01` (S)
- AD-G: `AD-G-02` (S), `AD-G-04` (S)
- AD-H: `AD-H-01` (S), `AD-H-02` (S), `AD-H-03` (S), `AD-H-04` (S), `AD-H-05` (S)
- AD-I: `AD-I-02` (S), `AD-I-03` (M), `AD-I-04` (M), `AD-I-05` (S)
- AD-J: `AD-J-03` (S), `AD-J-05` (S), `AD-J-09` (M), `AD-J-10` (S)
- AD-K: `AD-K-03` (S)
- AD-L: `AD-L-09` (S)
- AD-M: `AD-M-18` (S), `AD-M-19` (S), `AD-M-31` (S)

### Wave 3

| Lane | Issues in Order                                                                | Needs First          | Assignee        |
| ---- | ------------------------------------------------------------------------------ | -------------------- | --------------- |
| 3.01 | `AD-C-07` (S) → `AD-D-06` (S) → `AD-D-08` (XS) → `AD-D-03` (M) → `AD-H-08` (S) | `AD-D-02`, `AD-E-01` | Low-level agent |
| 3.02 | `AD-D-04` (S) → `AD-D-05` (S) → `AD-H-07` (S)                                  | –                    | Low-level agent |
| 3.03 | `AD-M-28` (M) → `AD-M-30` (S) → `AD-M-58` (S)                                  | `AD-L-02`            | Low-level agent |
| 3.04 | `AD-K-07` (S) → `AD-K-09` (S)                                                  | –                    | Low-level agent |
| 3.05 | `AD-M-48` (S) → `AD-M-50` (S)                                                  | –                    | Low-level agent |

Single-issue lanes, each independent of the others in this wave:

- AD-A: `AD-A-11` (S), `AD-A-12` (S)
- AD-B: `AD-B-08` (S), `AD-B-09` (S), `AD-B-10` (S)
- AD-C: `AD-C-04` (S), `AD-C-06` (S)
- AD-F: `AD-F-04` (S), `AD-F-05` (S), `AD-F-06` (S), `AD-F-07` (S), `AD-F-08` (S)
- AD-G: `AD-G-07` (S), `AD-G-08` (S), `AD-G-09` (S), `AD-G-10` (S), `AD-G-11` (S)
- AD-H: `AD-H-06` (S)
- AD-I: `AD-I-07` (S), `AD-I-08` (S), `AD-I-09` (S, senior), `AD-I-10` (S)
- AD-J: `AD-J-07` (S), `AD-J-08` (S), `AD-J-11` (S), `AD-J-12` (S)
- AD-K: `AD-K-06` (S)
- AD-L: `AD-L-12` (S)
- AD-M: `AD-M-17` (S), `AD-M-20` (S), `AD-M-36` (S), `AD-M-42` (S), `AD-M-45` (S), `AD-M-46` (S), `AD-M-49` (S), `AD-M-51` (S), `AD-M-52` (S), `AD-M-55` (S), `AD-M-56` (S), `AD-M-57` (S), `AD-M-59` (S), `AD-M-61` (S)

## Withheld Security Findings

These are not in any lane above, because this repository is public and their files are withheld. They can share files with
issues listed here. The owner's private write-up gives the files and the order.

- Withheld: `AD-B-06` (Medium, S)
