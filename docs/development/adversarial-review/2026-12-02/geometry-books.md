# Geometry of Motion and Books: Adversarial Technical Review

Review date: 2 December 2026. Baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6`.
This report reviews website sources and selected linked manuscript sources. It does
not certify the deployed HTML, PDF typesetting, every theorem, or the entire six-volume
series. No application or teaching source was changed for this review.

## Findings

### GOM-01: A Full Velocity-Reset Acceleration Is Incorrectly Equated With the Control Operand

- **Severity:** P2, substantive mathematical/interpretation error.
- **Confidence:** High; direct algebra and scalar counterexample.
- **Location:** `articles/The_Geometry_of_Motion/quarto/ch07_counterfactuals.qmd:181`.
- **Claim:** “A control-preserved velocity reset gives
  `a(q,0,u)=a_0(q,0)+B_a(q,0)u`, which matches pointwise ZVCF (control)
  when `u` is the declared torque channel.”
- **Contract:** `NOTATION.md:90` defines pointwise ZVCF control as
  `M(q)^(-1) tau`; `NOTATION.md:116` explicitly excludes the separate
  zero-velocity bias baseline from that name. The same chapter's line 178
  defines the baseline as `-M^(-1) g_q`.

The reset retains the baseline, while the control operand excludes it. Identifying
`u` with torque makes `B_a u=M^(-1)tau`; it does not make the baseline disappear.
The displayed equation for the full reset is correct; the following equality in prose
is false unless the retained baseline happens to vanish. This is consequential because
the site's instantaneous decomposition adds ZTCF drift and ZVCF control. Using a full
reset acceleration as the latter operand counts a retained gravity contribution twice.

An independent scalar example is a unit-inertia pendulum:

```text
qddot = -9.81 sin(q) + tau
q = pi/2, qdot = 0, tau = 2
zero-velocity baseline = -9.81 rad/s^2
canonical ZVCF control = +2 rad/s^2
control-preserved velocity-reset total = -7.81 rad/s^2
incorrect drift + reset-total recomposition = -17.62 rad/s^2
correct drift + control recomposition = -7.81 rad/s^2
```

This example is within the chapter's simple smooth unconstrained mechanical model;
it requires no contact assumptions or disputed biological interpretation. The defect
is not a criticism of the preceding correctly labeled zero-velocity baseline.

**Correction:** Replace “which matches” with an explicit distinction: the difference
`a(q,0,u)-a(q,0,0)=B_a(q,0)u` matches the control operand under the stated torque
mapping; the full reset generally does not. State the retained gravity/passive-load
protocol when reporting any reset. Update the exercise at line 711, which asks for
“zero-input and control-preserved ZVCF accelerations,” to use separate baseline,
reset-total, and control-increment names. Reproduce this nonzero-gravity example in
review; a gravity-free example alone cannot detect this error.

### GOM-02: The Book Route Still Publishes Incompatible ZVCF Definitions

- **Severity:** P2 for scientific source consistency; no additional independent
  dynamical error is claimed beyond the conflicting operand definitions.
- **Confidence:** High for current-source and pinned-source text; PDF contents were
  not independently extracted in the original lane; the later parent check in
  `supplemental-publication.md` now supplies actual PDF evidence.
- **Locations:**
  - `articles/The_Geometry_of_Motion/Volume_0/chapters/glossary.tex:88`.
  - `articles/The_Geometry_of_Motion/Volume_I/chapters/glossary.tex:88`.
  - `articles/The_Geometry_of_Motion/Volume_II/chapters/glossary.tex:88`.
  - `articles/The_Geometry_of_Motion/Volume_I/chapters/ch07_counterfactuals.tex:133`.
  - `books/tangent-space-methods.qmd:129` (public route to pinned Chapter 7).

All three glossary entries are headed “Zero-Velocity Counterfactual (ZVCF)” but
supply `a_ZVBL=-M^(-1)h(q,0,z_0;p)` followed by “zero-velocity baseline; not site
ZVCF.” The inline warning prevents treating the formula itself as an unconditional
misdefinition, but the glossary lookup label and its definition still refer to
different quantities. A glossary reader looking up the canonical control operand
is sent to the quantity explicitly excluded from that name.

The linked reviewed manuscript is more problematic. The Chapter 7 source link on the
book page pins revision `fbee4da94fd699e9710f4c29b42a73a5113f08d4`. A read-only retrieval
of that exact revision returned HTTP 200. Its lines 133–141 include:

```tex
\subsection{What a Zero-Velocity Counterfactual Removes}
A pointwise zero-velocity counterfactual (ZVCF) replaces the velocity by zero ...
a_{\mathrm{ZVCF}}=a_0(q,0)=-M(q)^{-1}g_q(q).
```

Source URL:
<https://github.com/D-sorganization/AffineDrift/blob/fbee4da94fd699e9710f4c29b42a73a5113f08d4/articles/The_Geometry_of_Motion/Volume_I/chapters/ch07_counterfactuals.tex#L133>

At that historical revision the operand is actually named ZVCF in the equation,
whereas the current checkout has renamed the equation to ZVBL without renaming the
surrounding subsection and definition prose. This demonstrates why a current-source
text substitution does not automatically correct the edition reached from the book.
`books/tangent-space-methods.qmd:46` clearly discloses that manuscript/PDF links pin a
reviewed edition; pinning is legitimate, and the historical content is not claimed to
be secretly current. Nevertheless the route supplies a conflicting definition of a
central technical term without a nearby erratum identifying this difference.

**Correction:** Rename the baseline glossary entries and add distinct canonical ZVCF
control entries. Repair the manuscript subsection, prose and exercises consistently.
Publish a corrected manuscript/PDF edition or attach an explicit erratum to the pinned
links, preserving historical provenance. Verify the PDF separately before claiming it
contains the updated definition. Do not merely point every historical link at `main`:
that would lose the intentionally reproducible edition identity.

**Independent re-review:** Compare `NOTATION.md:65`, current Chapter 7 lines 172–181,
all three glossary entries, and the exact pinned URL above. Use the GOM-01 pendulum
example to show these operands differ physically, rather than treating this solely
as an acronym preference. GOM-01 and GOM-02 share terminology debt and should not be
counted as two independent failures of the same numerical model.

## Checks That Survived Challenge

The following are positive review evidence, not a general correctness certificate.
These examples are manufactured mathematical checks, not empirical validation of golf.

| Topic | Source and Attack | Result |
| --- | --- | --- |
| Rigid-motion exponential | `vol0_ch06_exponential_coordinates.qmd`: Rodrigues signs, translation Jacobian, inverse Jacobian, branch cut, half-turn conditioning | Formulas distinguish integrated and per-angle generators. The displayed inverse coefficient has correct `1/12` limit. No new defect established. |
| Rotation geometry | Same chapter: shortest-path argument, quaternion double cover, half-turn ambiguity, kinetic-energy versus rotation-angle metric | Explicit hypotheses block common false claims about globally unique logarithms or mechanically optimal SLERP. |
| LQR value and norm decay | `ch06_duality.qmd:45`: completed-square identity, continuous/discrete rates, positivity, terminal conditions | Feedback cost term and factor-of-two norm/value distinction are retained. Scalar `S=1+sqrt(2)` example is consistent. |
| LTV stability | `ch02_variational.qmd:349`: frozen eigenvalues versus rotating basis | The rotated stable matrix produces transformed eigenvalues `-1 +/- sqrt(3)` as claimed; the counterexample is valid. |
| Contraction | `ch04_contraction.qmd`: metric bounds, moving metrics, feedback construction, saturation and stochastic scope | The chapter explicitly states the conditions that many overbroad contraction arguments omit. Executable check passes; this is not line-by-line proof certification. |
| Trajectory superposition | `ch03_superposition.qmd`: finite nonlinear trajectories versus instantaneous affine inputs | The nonlinear pendulum example avoids the odd-symmetry false-negative example and reports an actual nonsymmetric superposition defect. |
| Gravity compensation | `Volume_V/chapters/ch06_controller_design.tex:10`: regulation proof versus moving targets | LaSalle assumptions are stated, gravity-only PD is not misrepresented as exact tracking, and computed-torque gain units are distinguished. |
| Dimensionality | `Volume_IV/chapters/ch02_curse_of_dimensionality.tex:34`: exponential grid counts and dense trajectory-solver proxy | `8*10^6` and `8*10^10` bytes are correct; retained `H*n^3` term prevents a false flat low-dimensional complexity claim. |
| Neural decoder | `Volume_IV/chapters/ch03_neural_architecture.tex:52`: uniformly sampled versus uneven preferred directions | `4g` amplitude, zero-gain failure and uneven-sampling bias are mathematically consistent. Decoder success is not claimed to identify a neural algorithm. |
| Scientific status | `books/control-is-motion.qmd`, `books/tangent-space-methods.qmd`, `books/human-motor-control.qmd` | Provisional status and scaffolded notebooks are explicitly disclosed. Their existence is not evidence for a scientific overclaim. |

## Executed Reproductions

Python 3.12.14, NumPy 2.3.5, SciPy 1.17.0 were present. Thirteen self-contained
literal `python` fences were extracted and executed from the repository root in
fresh per-page namespaces; stdout was suppressed and assertion failures were not.
All thirteen completed without exceptions:

1. `vol0_ch03_configuration.qmd`.
2. `vol0_ch06_exponential_coordinates.qmd`.
3. `vol0_ch07_recursive_algorithms.qmd`.
4. `vol0_ch08_spatial_algebra.qmd`.
5. `vol0_ch09_product_of_exponentials.qmd`.
6. `vol0_ch10_articulated_body_algorithm.qmd`.
7. `vol0_ch11_lagrangian_mechanics.qmd`.
8. `ch02_variational.qmd`.
9. `ch03_superposition.qmd`.
10. `ch04_contraction.qmd`.
11. `ch06_duality.qmd`.
12. `ch07_counterfactuals.qmd`.
13. `ch08_applications.qmd`.

All these filenames are under `articles/The_Geometry_of_Motion/quarto/`.
The spatial-inertia example's mass matrix and `0.15875 J` energy assertions passed.
The structured rigid-motion exponential agrees with `scipy.linalg.expm` under the
printed tolerance. These tests exercise source modules as imported by the lessons;
they are not an independent reimplementation of every module. The `ch05` and `ch09`
files supplied no matching literal Python fence in this extraction and are not
reported as executed examples. The gradient fragment in `vol0_ch12` depends on prior
context and was not falsely treated as a standalone program.

Reproduction pattern:

```python
from pathlib import Path
import re

page = Path("articles/The_Geometry_of_Motion/quarto/vol0_ch08_spatial_algebra.qmd")
namespace = {}
for block in re.findall(r"```python\n(.*?)```", page.read_text(), re.S):
    exec(compile(block, str(page), "exec"), namespace)
```

A citation-key scan of top-level Geometry-of-Motion QMD pages and all `books/*.qmd`
against repository bibliography keys found no missing citation keys. A separate
check of pages explicitly setting `bibliography: ../geometry_of_motion.bib` also
found no missing keys in that file. Two `@staticmethod` tokens were Python decorators,
not citations. This checks identifier presence, not bibliographic accuracy or whether
the cited studies entail each surrounding scientific claim.

## Coverage and Limits

The Geometry-of-Motion top-level Quarto corpus has 27 QMD files and approximately
17,165 lines. `volume2_content.qmd` is excluded as an independent main-site render
target but included by `volume2.qmd`; it remains reader-visible content. Exclusion
from direct rendering must not be interpreted as exclusion from technical review.

| Area | Review Depth |
| --- | --- |
| `vol0_ch06_exponential_coordinates.qmd` | Full text read, derivations challenged, code run. |
| `ch07_counterfactuals.qmd` | Definition/contact/authority passages read; code run; source-edition comparison. |
| `ch02_variational.qmd`, `ch03_superposition.qmd`, `ch04_contraction.qmd`, `ch06_duality.qmd` | Targeted mathematical passages, counterexamples and assumptions challenged; code run. |
| Other eight `vol0_ch*` pages and `ch08_applications.qmd` | Keyword/claim/citation scan; executable fences run where listed. Not every derivation re-proved. |
| `vol0_ch01_linear_algebra.qmd`, `vol0_ch02_state_space.qmd`, `vol0_ch05_screw_axes.qmd`, `ch01_foundations.qmd`, `ch03b_induced_acceleration_biomechanics.qmd`, `ch05_optimal_control.qmd`, `ch09_parallel_mechanisms_constrained_dynamics.qmd` | Claim/citation/code inventory scan; selected first-variation, Gâteaux and phase-volume passages read. This is not complete deep coverage. |
| `index.qmd`, `volume0.qmd`, `volume1.qmd`, `volume2.qmd` | Structure and inclusion route inspection. |
| `volume2_content.qmd` | Opening motion/feasibility/event sections inspected; remaining roughly 3,300 lines not independently re-derived in this lane. |
| `books/*.qmd` | All citation identifiers scanned; key scientific-status, chapter-route, notebook-status and convention passages inspected. |
| LaTeX Volume I Chapter 7 and Volume 0/I/II glossaries | Targeted definition consistency review, including exact historical Chapter 7 URL retrieval. |
| LaTeX Volume IV Chapters 2 and 3; Volume V Chapter 6 | Full text read and selected derivations checked. |
| Remaining LaTeX chapters, appendices, PDFs, notebooks, diagrams, print/web equivalence | Unreviewed beyond keyword discovery; no claim of comprehensive validation. |

Priority follow-up is a separate proof/implementation pass through the remainder of
`volume2_content.qmd`, the six linked manuscript volumes and all historical notebook
snapshots. Reference presence and successful teaching-code execution cannot substitute
for that work. The two findings above are concrete, bounded defects that survive the
current chapters' substantial scientific caveats.
