# Geometry Of Motion Volume Zero Mechanics Supplement

## Scope And Result

Full source reading of the five assigned remaining Volume 0 chapters 07, 09–12 (3,402 lines), their shared spatial-notation include, and all five chapter-specific UpstreamDrift implementation includes. Read derivations, examples, code listings, caveats, figure captions and exercises. One new confirmed finding follows. This supplement does not cover Volume 0chapters01–06/08, the other volumes, or every external reference; those have separate reviewers.

## GMB01 — Fixed-Base ABA Gravity Initialization Reverses Gravity

**Severity:** High technical correctness; bounded to the displayed algorithm and explanatory prose. **Confidence:** High; independent scalar derivation, direct code comparison, executed counterexample and a separate reviewer crosscheck. The local teaching implementation and displayed numerical example use the correct sign; this is not a demonstrated runtime bug in that implementation.

**Evidence:** `articles/The_Geometry_of_Motion/quarto/vol0_ch10_articulated_body_algorithm.qmd:285` explicitly defines the downward spatial vector to match `DynamicsLoads.gravity`, then instructs fixed-base algorithmic initialization `a0=gvec`. The acceleration recovery at lines297–300 gives `qdd=(u-U.T*abar)/d`. Line330 repeats the fixed-base initialization and invents an exception to the floating-base physical recovery `a_phys=a_alg+gvec`; that exception does not correct the already reversed joint acceleration. The same exception recurs at line 363. In contrast `src/tools/articulated_body_examples.py:79` defines its input as **physical** gravity, its default at 90 is `(0,-9.81,0)`, and its conversion at 124 explicitly sets the algorithmic root acceleration to **negative** physical gravity. RNEA chapter 07:199 also correctly states `a0=(0,-physical_g)`.

**Counterexample:** One horizontal rigid link, hinge at origin, positive rotation about+z, COM at(.5,0,0)m, mass1kg, length1m, zero velocity and zero torque. For a slender rod `d=1/3kgm²`, `U_linear_y=.5kgm`; gravity acts downward. The displayed initialization has `a0_y=-9.81`, so `qdd=-U.T*a0/d=+14.715rad/s²`. Physical torque is−4.905Nm, giving−14.715rad/s². This is upward angular acceleration in place of a falling pendulum. No floating-base or accelerometer convention is involved.

**Executed check:** To stay within the implementation positive-definite-spatial-inertia precondition, used its `cylinder_chain` with length1m,mass1kg,radius.025m,q0. Its hinge inertia is.33348958333333334kgm². Applying the displayed scalar recovery directly gives+14.70810557551148rad/s² for the prescribed downward root. Reversing that root gives−14.70810557551148. Actual `forward_dynamics` with its default physical downward gravity gives−14.70810558 and `inverse_dynamics` at zero acceleration gives the correct+4.905Nm holding torque. The finite-radius difference from the slender idealization is expected, and does not affect the sign contradiction.

**Impact:** A reader implementing the printed fixed-base algorithm predicts gravity-driven motion in the wrong direction. Existing passing code/tests do not validate this printed initialization because the implementation negates the input correctly. The sign also conflicts with the preceding chapter and with the claimed match to the repository default.

**Remediation:** Name the downward vector **physical** spatial gravity and prescribe fixed-root `a_alg=-gvec`. Then use the common relation `a_phys=a_alg+gvec` consistently: fixed root gives0, freely falling root with solved `a_alg=0` gives physical gravity. Remove the artificial fixed/floating recovery exception. Keep gravity omitted from external body loads when using this bookkeeping. Preserve the correct implementation and numerical table; verify the printed convention using a horizontal zero-input pendulum and free-body fall.

## Exact Reviewed Inventory

| Source Under `articles/The_Geometry_of_Motion/quarto/` | Lines | Depth |
|---|---:|---|
| `vol0_ch07_recursive_algorithms.qmd` | 583 | Full source |
| `vol0_ch09_product_of_exponentials.qmd` | 699 | Full source |
| `vol0_ch10_articulated_body_algorithm.qmd` | 873 | Full source |
| `vol0_ch11_lagrangian_mechanics.qmd` | 681 | Full source |
| `vol0_ch12_machine_learning.qmd` | 566 | Full source |

Additional full reads: `_includes/gom_spatial_algebra_notation_note.qmd` and `articles/_includes/upstream-implementation/gom-vol0-ch07.qmd`, `gom-vol0-ch09.qmd`, `gom-vol0-ch10.qmd`, `gom-vol0-ch11.qmd`, `gom-vol0-ch12.qmd`. Inspected local implementation normalization and prepared-cylinder construction for the gravity check. External historical pins in these includes were not all independently executed.

## Other Claims Checked And False Positives Rejected

- Chapter 07 motion adjoint and inverse-transpose same-direction force transform are consistent; transpose child-to-parent propagation is correct. Planar parallel angular axes do not force the linear spatial cross-product to vanish, and its bracket example correctly preserves that term. Spatial acceleration is distinguished from ordinary origin acceleration. Gravity is not double-counted. Constraint complementarity is properly restricted to closed zero-normal-velocity modes, not advertised as an impact solver.
- Chapter 09 home/body PoE axis conversion, factor order, prefix/suffix Jacobians and point-velocity recovery are consistent. The third axis of the spatial3R example passes along the home x line and legitimately has zero screw linear component; endpoint position can be independent of its rotation while orientation changes. Full pose versus position singularity, dual force bounds, normalized metrics, damped inversion leakage and local-logarithm derivative are explicitly distinguished. No extra defect inferred merely from a rectangular Jacobian.
- Chapter 10 elimination retains both articulated inertia and descendant-torque bias; armature changes the pivot and destroys the unarmatured annihilation property, as stated. Friction constraints do not pretend to choose every sliding force. The frozen-coefficient velocity step is correctly not labeled full implicit Euler. Contact and derivative costs are not hidden inside the rigid-tree linear complexity claim. Only GMB01 was confirmed.
- Chapter 11 Christoffel first/second kind, skew identity, absolute-angle elbow torque mapping, moving-constraint power, nonholonomic versus vakonomic distinction, uniform-rod inertia and coordinate-transformed equations are internally consistent. Its general nonseparable symplectic-Euler step is implicit in momentum; explicit Verlet is restricted to separable Hamiltonians. At oscillator step2 the Jordan-block instability caveat is retained.
- Chapter 12 backpropagation shapes/normalization, discounted score-function factor, detached baseline/critic targets, PPO plateaus, tanh action density, continuous-adjoint sign, learned-Hamiltonian conservation and unrestricted-versus-natural learned Lagrangians are internally consistent. The scalar continuous-adjoint example yields `exp(2theta)` as claimed. The chapter does not claim to have trained a golf policy; the regression demonstration is labeled separately. The potential-based shaping terminal condition and population/simulation validation distinction are explicit.

## Executed Verification

Ran from the checkout with `/workspace/review-venv/bin/python -m pytest -q` on:

- `tests/test_articulated_body_chapter.py`
- `tests/test_recursive_algorithms_chapter.py`
- `tests/test_product_exponentials_chapter.py`
- `tests/test_lagrangian_chapter.py`
- `tests/test_lagrangian_reference_review.py`
- `tests/test_learning_examples.py`

All 126 selected tests passed, no skips or failures. These include independent Cartesian/Lagrangian checks, PoE derivatives, log-error differential, energy/work consistency and manual-gradient regression verification. Passing these checks is evidence for those tested implementations and assumptions; it does not erase GMB01 because their code and the printed initialization differ. The separate executed scalar gravity calculation is detailed in the finding. No website source or runtime implementation was edited.

## Remaining Evidence Limits

Full source reading is not a new primary-literature systematic review, physiological validation, deployed rendering inspection or full re-execution of external pinned production engines. All linked publication/benchmark and biological implications remain limited to the evidence actually cited in the website. Existing cross-volume ZVCF terminology findings remain in the geometry reports and are not duplicated here.
