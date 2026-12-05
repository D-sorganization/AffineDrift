# Supplemental Physics of Golf Final Full-Source Sweep

## Scope and Outcome

Baseline: `b3ad040b2ea33a24fbacdfc61e732b86eb77a6b6`. The following six chapters were read **in full**, including the previously surveyed or selected passages, all displayed formulas, tables, captions/alt descriptions, exercises and supplied answers. This closes the residual prose gaps in this review lane. Figure pixels and primary-literature replication are not implied by full source reading.

| Source under `articles/The_Physics_of_Golf/quarto/` | Full source lines | Completed technical examination |
|---|---:|---|
| `ch03_double_pendulum.qmd` | 1–702 | Full derivation; actuator transformation, endpoint acceleration, chaos qualifications, small-oscillation and exercise checks |
| `ch08_triple_pendulum.qmd` | 1–529 | Full COM construction, expanded mass/bias, release, rollout, power accounting, model reduction, evidence and exercises |
| `ch11_flexible_shaft.qmd` | 1–436 | Full beam/modal model, coupled input map, parameter power, boundary forcing, fitting evidence and answers |
| `ch19_aerodynamic_drag.qmd` | 1–502 | Full distributed loads, frame power, inverse correction, pendulum counterfactual, flight/environment and exercises |
| `ch28_impact_collision.qmd` | 1–348 | Full collision, spin loft, boundary coupling and measurement discussion; existing GP01/GP03 reconfirmed |
| `ch31_swing_plane_launch.qmd` | 1–1055 | Full geometry, event derivatives, contact, manufactured flight comparison, uncertainty, intervention and answers |

Total **3,572 source lines**. Also read both direct includes in full: `articles/_includes/upstream-implementation/pog-ch28.qmd` and `pog-ch31.qmd`. These are descriptive pinned-code links; remote code parity was not independently proved here. This supplements `golf-physics.md`; it does not supersede its existing GP01–GP03 findings. The other POG chapters are covered in the collaborating reviewers' reports.

## POG-F01 — Manufactured Carry Table Contains an Arithmetic Error

**Severity:** Low. **Confidence:** High.

**Location:** `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd:613`. The defining equation and coefficients are at lines 587–596.

The comparison table reports **228.8 yards** for the quadratic surface at 140 mph, 14 degrees and 2,200 RPM. Here `delta_v=0`, `delta_theta=0`, `delta_Omega=-200`; its own equation gives

```text
D = 230 - .5 * .00002 * (-200)^2 = 229.6 yards.
```

The stated 228.8 is correct for the adjacent 13- and 16-degree rows, not this row. The 14.5-degree row correctly gives 229.7 yards. This is an error in an explicitly manufactured model, not evidence that an empirical golfer target is wrong.

**Effect:** The table implies an artificial plateau from 13 to 14 degrees and overstates the modeled gain from 14 to 14.5 degrees by ninefold (0.9 rather than 0.1 yard).

**Correction:** Change the quadratic cell to 229.6 yards; regenerate this table from the declared surface so repeated values cannot drift from the equation. No revision to the conditional optimum or its derivation is needed.

## POG-F02 — Drag-Only Carry Column Does Not Reproduce Its Declared Inputs

**Severity:** Low. **Confidence:** High for the numerical discrepancy under equal launch/landing elevation; medium for identifying its source, because the table provides neither generator nor an explicit landing elevation.

**Location:** `articles/The_Physics_of_Golf/quarto/ch31_swing_plane_launch.qmd:608`–`:615`.

The paragraph says its point-mass flight integration uses `CD=.15`, `CL=0`, density `1.2 kg/m^3`, mass `.04593 kg`, radius `.02135 m`, ball speed `140 mph`. With standard `g=9.81 m/s^2`, exact mph conversion `1 mph=.44704 m/s`, spherical frontal area `pi*r^2` and landing at the launch elevation, integration of the cited drag equation gives:

| Launch | Published approximate carry (yd) | Recomputed carry (yd) | Recomputed minus published (yd) |
|---|---:|---:|---:|
| 13 degrees | 143 | 146.208380363 | 3.208 |
| 14 degrees | 151 | 154.086541695 | 3.087 |
| 14.5 degrees | 154 | 157.880455336 | 3.880 |
| 16 degrees | 165 | 168.700776796 | 3.701 |

These discrepancies exceed rounding to integer yards. The qualitative conclusion—higher angle increases carry over this narrow drag-only set—survives. The separate constant-lift illustration at line 617 is qualitatively consistent: setting `CL=.25` with positive backspin lift under the same assumptions gives approximately 318.144, 317.630, 317.273 and 315.817 yards. Neither computation validates real golf-ball coefficients; the source explicitly labels them illustrative.

**Reproduction:** This standalone code was executed with the prepared NumPy/SciPy environment:

```python
import numpy as np
from scipy.integrate import solve_ivp

mass, radius, density, cd = .04593, .02135, 1.2, .15
area, speed = np.pi * radius**2, 140 * .44704

def rhs(t, state):
    velocity = state[2:]
    acceleration = np.array([0., -9.81]) - (
        .5 * density * area * cd / mass
        * np.linalg.norm(velocity) * velocity
    )
    return np.r_[velocity, acceleration]

def landing(t, state):
    return state[1]

landing.terminal = True
landing.direction = -1
for angle in [13, 14, 14.5, 16]:
    theta = np.deg2rad(angle)
    initial = [0., 0., speed*np.cos(theta), speed*np.sin(theta)]
    result = solve_ivp(
        rhs, [0, 20], initial, events=landing,
        rtol=1e-10, atol=1e-12, max_step=.01,
    )
    print(angle, result.y[0, -1] / .9144)
```

The descending event avoids ending at the initial ascending zero-height state. Carry is converted from metres using `1 yard=.9144 m`.

**Correction:** Publish the actual generator, gravity and landing condition, then regenerate the column from the declared inputs. If a different elevation, coefficient, conversion or area was intended, expose it and rerun rather than assigning a cause without evidence. Retain the existing statement that this is a deliberately simplified illustrative flight model.

## Positive Checks and Retained Findings

- **Double pendulum:** Full rereading confirms the energy and matrix equations use consistent relative coordinates, centroidal inertia and gravity signs. The finite-time sensitivity discussion correctly avoids diagnosing chaos from a short separation. The small-oscillation stiffness is the Hessian of the stated potential, and the event-time qualification prevents a fixed-clock perturbation from being mistaken for impact error. The endpoint acceleration includes `Jdot qdot`; the exercise's aligned-link normal acceleration remains 396 m/s² for all listed acceleration solutions. No new issue was established in the formerly surveyed tail.
- **Triple pendulum:** GP02's scalar/vector/bias notation contradiction remains. Apart from that notation issue, the expanded coupling, positive-definite inertia argument, complete Christoffel vector, impulse-free lock removal, spring-energy accounting and distinction between relative and absolute distal rates are consistent. The extra-link optimization comparison explicitly conditions feasible-set inclusion on enough holding torque, so it does not promise a speed benefit from merely removing a lock. The literature discussion does not treat modeled net loads as direct muscle measurements.
- **Flexible shaft:** The static shape gives modal mass `33 mu L/140 + mh` and stiffness `3EI/L^3`; the distinction between admissible shape and eigenmode is explicit. The two-mass input map has nonzero elastic acceleration despite zero direct force-coordinate row, with correct reaction and reduced mass. Relative and absolute energy balances use different forcing powers consistently. The prescribed-base matrix-exponential construction retains the initial head kinetic energy. Parameter power `kdot eta^2/2` is retained for changing stiffness. Existing report checks therefore stand; no new universal recoil or fitting claim was found in the remaining text.
- **Aerodynamics:** Direct integration of the fixed-pivot shaft load gives the printed cubic force and quartic moment factors. Generalized loads are mapped by virtual power; inverse dynamics subtracts the already signed aerodynamic load without an extra mass inverse. Relative-air drag is dissipative while ground-frame power can be positive under a faster tailwind. The falling-branch substitution `y=omega^2` gives `y(0)=4-2 exp(-pi/4)` for its declared damped pendulum. Its bottom-crossing speed is properly distinguished from peak speed. Temperature and headwind calculations are conditional rather than universal carry rules.
- **Impact:** GP01's false prerequisite for gear effect and GP03's COM/contact-velocity equality remain. The rest of the reread preserves the distinctions between restitution, relative-energy loss, ball-energy share, directional effective mass, impulse isolation and control timing. Exact spin loft uses the unit-vector dot product. The Y-up departure is explicitly declared, so it is not itself a frame defect.
- **Swing plane and launch:** The full read confirms plane fitting versus velocity direction, noncommuting rotations, local azimuth derivative, covariance propagation and event-time correction. The manufactured curvature matrix is positive definite; its conditional optimum, finite Taylor remainder cancellation, coupled ellipse and expected losses `0.8+.4*rho` yards all check. The independent product-variance identity includes the variance-product term. These qualifications prevent treating the manufactured surface or a face-angle slice as a universal fitting prescription. POG-F01/F02 concern the numerical comparison table, not those correct derivations.

## Validation and Limits

The earlier `golf-physics.md` targeted seven-file physics run already passed **96 tests**, including double/triple pendulum, drag, impact and swing-plane rigor suites. That evidence is reused rather than counted as a second execution. This final sweep additionally executed the standalone integration and explicit quadratic substitutions above. Passing the existing tests does not cover the newly identified table cells: the prose/table values must be brought under a generator-based numerical check.

No website source, implementation, or tests were changed. Existing report findings are not counted again as new findings. Full literature re-extraction, visual figure/data comparison, live deployed rendering and remote implementation attestation remain distinct from the completed full-source reading and mathematical checks documented here.
