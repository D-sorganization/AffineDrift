# AD-C-06: Print Edition Omits Primary Citations That the Web Edition Carries

| Field                    | Value                                                                                                  |
| ------------------------ | ------------------------------------------------------------------------------------------------------ |
| Audit ID                 | `AD-C-06`                                                                                              |
| Severity                 | Low                                                                                                    |
| Category                 | docs-vs-code                                                                                           |
| Auditor Confidence       | Confirmed-By-Reading                                                                                   |
| Independent Verification | Not independently re-verified                                                                          |
| Domain                   | [AD-C](../domains/AD-C.md) — The Geometry of Motion, Volume 0: Mathematical and Mechanical Foundations |
| Suggested Issue Template | Bug report                                                                                             |
| Suggested Labels         | `bug`                                                                                                  |
| Size                     | S                                                                                                      |
| Suggested Assignee       | Low-level agent                                                                                        |
| Wave                     | 3                                                                                                      |
| Depends On               | None                                                                                                   |
| Related                  | `AD-C-05`                                                                                              |
| Shares Files With        | `AD-C-01`, `AD-C-02`                                                                                   |
| Owner Decision Needed    | No                                                                                                     |
| Prior Coverage           | New                                                                                                    |
| Baseline Commit          | `d3e1c0dd8822`                                                                                         |

## Locations

- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch07_recursive_algorithms.tex` (lines 209)
- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch08_spatial_algebra.tex` (lines 246)
- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch09_product_of_exponentials.tex` (lines 14)
- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch10_articulated_body_algorithm.tex` (lines 259, 283)
- `articles/The_Geometry_of_Motion/Volume_0/chapters/ch12_machine_learning.tex` (lines 551-559)
- `articles/The_Geometry_of_Motion/geometry_of_motion.bib`

## Problem

Eight sources are cited in the web chapters and not in their print twins. The print product-of-exponentials
chapter never credits Brockett, whose name the volume overview attaches to the formula. The composite-rigid-body
algorithm and the centroidal momentum matrix are presented without their sources. Five reinforcement-learning
papers are bare hyperlinks, so they are missing from the PDF bibliography.

## Evidence

| Web location             | Web text                                                                                                                        | Print location      | Print text                                                          |
| ------------------------ | ------------------------------------------------------------------------------------------------------------------------------- | ------------------- | ------------------------------------------------------------------- |
| `vol0_ch09_…qmd:25`      | "Brockett's product-of-exponentials formula made joint displacements explicit exponentials along fixed screws [@brockett1984]." | `ch09_…tex:14`      | Sentence absent; "Brockett" does not occur in the file.             |
| `vol0_ch07_…qmd:248`     | "(CRBA) is a different algorithm [@WalkerOrin1982; @Featherstone2008]."                                                         | `ch07_…tex:209`     | "(CRBA) is a different algorithm."                                  |
| `vol0_ch10_…qmd:416`     | "from locked-subtree inertias [@WalkerOrin1982]."                                                                               | `ch10_…tex:283`     | "from locked-subtree inertias."                                     |
| `vol0_ch08_…qmd:306`     | "follows Walker and Orin and Featherstone's algorithmic treatment"                                                              | `ch08_…tex:246`     | Sentence absent.                                                    |
| `vol0_ch10_…qmd:386`     | "developed for humanoid multibody models by Orin, Goswami and Lee [@OrinGoswamiLee2013]."                                       | `ch10_…tex:259`     | Sentence absent.                                                    |
| `vol0_ch12_…qmd:528-536` | `[@Mnih2015]`, `[@Silver2014DPG]`, `[@Lillicrap2015]`, `[@Fujimoto2018]`, `[@Haarnoja2018]`                                     | `ch12_…tex:551-559` | `\href{…}{Mnih and Colleagues (2015), DQN}` and four similar links. |

All eight keys exist in `geometry_of_motion.bib` with correct metadata.

## Why It Is Wrong

The claims are specific attributions. The web edition supports them; the print edition does not, although the
bibliography already holds the records.

## Impact

PDF readers cannot trace three named algorithms to their sources, and the PDF bibliography is missing eight
works the book relies on.

## Fix Specification

1. `ch09_product_of_exponentials.tex:14`: after `…neighboring link frames~\cite{dh1955}.` insert
   `Brockett's product-of-exponentials formula made joint displacements explicit exponentials along fixed screws~\cite{brockett1984}.`
2. `ch07_recursive_algorithms.tex:209`: change "is a different algorithm." to
   `is a different algorithm~\cite{WalkerOrin1982,Featherstone2008}.`
3. `ch10_articulated_body_algorithm.tex:283`: change "from locked-subtree inertias." to
   `from locked-subtree inertias~\cite{WalkerOrin1982}.`
4. `ch08_spatial_algebra.tex:246`: after "…express each body inertia $\mathcal I_i$ in its own frame." insert
   `The composite-rigid-body construction that accumulates locked-subtree inertias into the joint-space mass matrix follows Walker and Orin~\cite{WalkerOrin1982} and Featherstone's algorithmic treatment~\cite{Featherstone2008}.`
5. `ch10_articulated_body_algorithm.tex:259`: at the start of the paragraph beginning "The sums contain
   nongravitational external forces" insert
   `The centroidal momentum matrix $A_G$ and its whole-body consequences are developed for humanoid multibody models by Orin, Goswami and Lee~\cite{OrinGoswamiLee2013}.`
6. `ch12_machine_learning.tex:551-559`: replace each `\href{…}{…}` lead-in with the author phrase followed by
   `~\cite{Mnih2015}`, `~\cite{Silver2014DPG}`, `~\cite{Lillicrap2015}`, `~\cite{Fujimoto2018}`,
   `~\cite{Haarnoja2018}` respectively, keeping the descriptive sentence that follows each.
7. Rebuild the Volume 0 PDF and confirm no undefined-citation warnings. Add a change fragment.

## Tests to Add

- `tests/test_gom_vol0_citation_parity.py`: for each Volume 0 chapter pair, collect `[@key]` keys from the `.qmd`
  and `\cite{…}` keys from the `.tex`; assert the web set minus the print set is empty apart from an explicit,
  commented allow-list.

## Acceptance Criteria

- [ ] The eight keys are cited in the print chapters named above.
- [ ] The citation-parity test passes with an allow-list of at most the keys that are deliberately web-only.

## Size and Dependencies

S. Independent. Subsumed by the parity gate in AD-C-05 once that exists.

## Implementation Protocol

Follow the [agent work protocol](../IMPLEMENTATION_PLAN.md#agent-work-protocol): claim the issue,
re-check every cited line against current `main`, reproduce the defect with a failing test,
implement the Fix Specification, run the repository gates, and open one ready pull request.
If the defect no longer reproduces on current `main`, record that with evidence instead of
changing code.
