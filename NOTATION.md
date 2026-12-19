This document serves as the authoritative reference for all mathematical symbols, notation conventions, and sign conventions used across Physics of Golf, Geometry of Motion, and all articles.

---

## Canonical Control-Affine Terminology

These definitions govern the site, textbooks, and terminology gate. A local
model may use a reduced inventory only when it states the omitted terms. A
counterfactual label never identifies muscle activation, biological effort, or
intent by itself.

<!-- TERMINOLOGY-CONTRACT:START -->

| Acronym  | Canonical Expansion          | First-Use Qualifiers                           |
| -------- | ---------------------------- | ---------------------------------------------- |
| **ZTCF** | Zero-Torque Counterfactual   | pointwise, stitched, forward, branched, family |
| **ZVCF** | Zero-Velocity Counterfactual | control, instantaneous                         |
| **DCR**  | Drift-Control Ratio          | ratio                                          |
| **DgCR** | Drag-Curve Ratio             | ratio                                          |

<!-- TERMINOLOGY-CONTRACT:END -->

### Drift and Control {#drift-and-control}

For a declared control-affine effective plant,

$$
\dot{x}=f_p(x)+G_p(x)u,
$$

$p$ collects declared model parameters, contact mode, prescribed motion, and
any frozen impedance or strategy variables. The **drift** $f_p$ is the complete
autonomous evolution of that declared plant when the declared control $u$ is
zero. It therefore includes every retained state-dependent term: inertia,
gravity, Coriolis and centrifugal effects, passive elasticity and damping,
shaft dynamics, and compatible constraint or contact reactions. A rigid,
frictionless gravity-plus-Coriolis drift is a special model, not the general
definition.

The **control** $u$ is the input channel explicitly removed by the
counterfactual. If activation changes impedance, then the analyst must either
model that change as control or declare the impedance frozen in $p$; it must not
silently move between drift and control. Exogenous disturbances that are not
zeroed belong in a separately declared disturbance channel rather than being
called control.

### ZTCF Construction Family {#term-ztcf}

The **Zero-Torque Counterfactual (ZTCF) family** sets the declared applied
generalized-control channel to zero while preserving the declared effective
plant. The family has four distinct constructions:

1. A **pointwise ZTCF sample** evaluates $f_p(x(t))$ at one achieved state.
2. A **stitched pointwise ZTCF trace** collects pointwise samples along achieved
   states; it is not a dynamically integrated trajectory.
3. A **forward ZTCF trajectory** integrates $\dot{x}=f_p(x)$ from one declared
   initial state.
4. A **branched ZTCF trajectory** is a forward trajectory initialized at an
   achieved state and compared with the achieved future.

The construction must be qualified on first use. ZTCF does not mean “no
muscle,” “no EMG,” or “flaccid body.” It means zero value in the declared
applied-control channel under the stated frozen-plant assumptions.

### Pointwise ZTCF Drift and ZVCF Control {#term-zvcf}

For the declared second-order plant at state $(q,v)$ (with $v=\dot q$ in
coordinate form) and actuator input $\tau$,

$$
M(q)a + C(q,v)v + g(q) + k(q) + D(q)v - p = B(q)\tau + J(q)^{\mathsf T}\lambda,
\qquad
J(q)a = -\dot J v - \beta(q,v),
$$

where $k(q)$ is elastic and shaft-recoil force, $D(q)v$ is viscous damping,
$p$ is preload, $B(q)$ is the actuation map, and $\beta(q,v)$ is
input-independent Baumgarte stabilization. The historical acronym **ZVCF**
(Zero-Velocity Counterfactual) names the **control** operand in the original
MATLAB pipeline
([`SCRIPT_ZVCF_GENERATOR.m`](https://github.com/D-sorganization/UpstreamDrift/blob/b700e58941205af6f673f13ebbffcd30f8cca9d8/src/engines/Simscape_Multibody_Models/2D_Golf_Model/matlab/Scripts/SCRIPT_ZVCF_GENERATOR.m)):
torques on, generalized velocities zeroed, and gravity excluded from the ZVCF
operand so gravity is counted once in drift. That protocol computed the control
operand; it is not a separate physical state. Define the locked operators

$$
W = J M^{-1} J^{\mathsf T},
\qquad
P_c = I - J^{\mathsf T} W^+ J M^{-1},
\qquad
H = M^{-1} - M^{-1} J^{\mathsf T} W^+ J M^{-1} = M^{-1} P_c,
$$

where $W^+$ is the Moore–Penrose pseudo-inverse (admitting rank-deficient $J$).
When no constraint is active ($J$ empty), $H = M(q)^{-1}$. Writing
$f_0(q,v) = -C(q,v)v - g(q) - k(q) - D(q)v + p$, eliminating $\lambda$ gives
the closed form
$a(q,v,\tau) = H(f_0(q,v) + B\tau) - M^{-1} J^{\mathsf T} W^+(\dot J v + \beta)$.

Per ADR-0062, persisted and published counterfactuals use five versioned
identifiers:

| Identifier | Definition                                   | Closed Form                                               |
| ---------- | -------------------------------------------- | --------------------------------------------------------- |
| `ztcf/1`   | $a(q,v,0)$ (pointwise drift)                 | $H f_0(q,v) - M^{-1} J^{\mathsf T} W^+(\dot J v + \beta)$ |
| `zvcf/2`   | $a(q,v,\tau) - a(q,v,0)$ (canonical control) | $H B \tau = M^{-1} P_c B \tau$                            |
| `zvbl/1`   | $a(q,0,0)$ (static baseline)                 | $H f_0(q,0) - M^{-1} J^{\mathsf T} W^+ \beta(q,0)$        |
| `zvcp/1`   | $a(q,0,\tau)$ (control-preserved)            | $a_{\mathrm{ZVBL}} + a_{\mathrm{ZVCF}}$                   |
| `zvcf/1`   | Read-only legacy alias of `zvbl/1`           | Never written by new code                                 |

**Canonical ZVCF is `zvcf/2`.** At a fixed achieved state, the exact pointwise
affine identity holds to machine precision with zero double-counting:

$$
a_{\mathrm{ZTCF}} + a_{\mathrm{ZVCF}} = a_{\mathrm{full}},
$$

reducing in the unconstrained case ($J$ empty, $H = M(q)^{-1}$) to
$a_{\mathrm{ZVCF}} = M(q)^{-1} B(q)\tau$ (or $M(q)^{-1}\tau$ when $B=I$).
Integrated forward or branched ZTCF trajectories do **not** generally add to
integrated ZVCF evaluations; the identity is instantaneous at a fixed state
only.

All autonomous drift sub-components belong **strictly to ZTCF** (`ztcf/1`) and
never to ZVCF (`zvcf/2`): gravity $H(-g)$, Coriolis and centrifugal $H(-Cv)$,
elastic and shaft recoil $H(-k(q))$, viscous damping $H(-Dv)$, preload $Hp$,
Baumgarte stabilization $-M^{-1} J^{\mathsf T} W^+ \beta$, and constraint
curvature $-M^{-1} J^{\mathsf T} W^+ \dot J v$.

**Evaluation rule (TH-04):** Zeroing velocity and turning off gravity does
**not** isolate `zvcf/2` when elastic recoil $k(q)$, preload $p$, or active
constraints are present; evaluate canonical ZVCF via the direct operator
$H B \tau$ or the same-branch difference $a(q,v,\tau) - a(q,v,0)$. The separate
**zero-velocity baseline acceleration** `zvbl/1` ($a(q,0,0)$, formerly
$-M(q)^{-1}h(q,0,z;p)$ in unconstrained notation) isolates static bias at zero
velocity; do not abbreviate that diagnostic (or legacy `zvcf/1`) as canonical
ZVCF.

### DCR and DgCR {#term-dcr}

The **Drift-Control Ratio (DCR)** compares drift acceleration with the maximum
available control acceleration in the same declared space:

$$
\operatorname{DCR}_{W,\mathcal U}(x)
=\frac{\lVert W a_d(x)\rVert_2}
{\sup_{u\in\mathcal U(x)}\lVert W B_a(x)u\rVert_2+\varepsilon}.
$$

$a_d$ and $B_a u$ are the drift and control blocks in one acceleration or
task-projected space. The **weighting** $W$ is applied on the left:
$\lVert W z\rVert_2$ is the site-wide convention (row selector, diagonal
scales, or task Jacobian). When a page instead writes
$\lVert z\rVert_M=\sqrt{z^{\mathsf T}M z}$ with positive-definite $M$, declare
$M$ and the equivalence to some $W$ with $\lVert W z\rVert_2=\lVert z\rVert_M$
(for example $W=L^{\mathsf T}$ from a Cholesky factor $M=LL^{\mathsf T}$).
$\mathcal U(x)$ is the admissible control set; $\varepsilon$ has the
denominator's units and is a **reported** regularizer (use $\varepsilon=0$
when capacity is strictly positive). A full-state norm that mixes position and
velocity units is not a DCR. The **realized drift-to-input ratio (DIR)** uses the
achieved input:
$\lVert W a_d\rVert_2/(\lVert W B_a u\rVert_2+\varepsilon)$; never call that
quantity DCR. Under a nonlinear coordinate change $q\mapsto\phi(\tilde q)$,
the control capacity $\sup_{u\in\mathcal U}\lVert W B_a u\rVert_2$ built from
covariant input effects is chart-consistent, but the drift acceleration
$a_d=-M^{-1}h$ is chart-dependent unless a covariant (material) acceleration is
used; a kinetic-energy norm does not make the drift term coordinate-invariant.

The **Drag-Curve Ratio (DgCR)** is the restitution-derived ratio
$(1-\mathrm{COR})/(1+\mathrm{COR})$; it is not an aerodynamic quantity and
must never use the bare **DCR** acronym.

### Two-Hand Grip Force Modes {#two-hand-grip-force-modes}

Bilateral grip mechanics in the proximal-distal monograph use **lead** ($L$) and
**trail** ($T$) hand contacts. The separation vector is
$\mathbf d=\mathbf r_T-\mathbf r_L$. Common and differential force modes are

$$
\mathbf F_c=\frac{\mathbf F_L+\mathbf F_T}{2},
\qquad
\mathbf F_d=\frac{\mathbf F_L-\mathbf F_T}{2}.
$$

The force-generated midpoint moment is
$\mathbf M_{F,M}=-\mathbf d\times\mathbf F_d$. Use $\mathbf F_d$ and
$\mathbf d$ with these signs throughout; do not reintroduce trail-minus-lead or
right-minus-left variants under other symbols ($\Delta\mathbf F$, $D$, and so on).

### Equation Symbol Definitions

Pages that opt in to symbol hover references show these definitions when a
reader points at a marked symbol, and list them under each marked equation.
Authors mark a symbol as `\symref{key}{tex}`; the key must appear below. The
site registry `data/symbol_references.json` is generated from this table.

<!-- SYMBOL-REFERENCES:START -->

| Key    | Symbol            | Name                        | Definition                                                                                                                                                 | Unit                | Shape            | Frame             | Sign | Source anchor                                    |
| ------ | ----------------- | --------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------- | ---------------- | ----------------- | ---- | ------------------------------------------------ |
| `x`    | $x$               | State x                     | Modeled state of the declared effective plant; for a mechanical model, the generalized coordinates and their velocities.                                   | —                   | vector           | model coordinates | —    | /pages/notation.html#equation-symbol-definitions |
| `f`    | $f(x)$            | Drift f(x)                  | Complete autonomous drift of the declared effective plant: its evolution when the declared control is zero, including every retained state-dependent load. | —                   | vector field     | state             | —    | /pages/notation.html#drift-and-control           |
| `G`    | $G(x)$            | Input map G(x)              | Matrix or collection of control vector fields that multiplies the declared control; uppercase G throughout control-affine equations.                       | —                   | matrix           | state             | —    | /pages/notation.html#drift-and-control           |
| `u`    | $u$               | Control input u             | Declared control input: the channel a counterfactual sets to zero. State its physical level and admissible set.                                            | model-specific      | vector           | control           | —    | /pages/notation.html#drift-and-control           |
| `M`    | $M(q)$            | Mass matrix M(q)            | Generalized inertia matrix: the symmetric positive-definite kinetic-energy metric in the chosen coordinates.                                               | —                   | matrix           | generalized       | SPD  | /pages/notation.html#term-zvcf                   |
| `q`    | $q$               | Generalized coordinates q   | Joint or body coordinates in the mechanical state.                                                                                                         | rad or m            | vector           | joint/body        | —    | /pages/notation.html#term-zvcf                   |
| `qdot` | $\dot q$          | Generalized velocity q-dot  | Time derivative of the generalized coordinates.                                                                                                            | rad/s or m/s        | vector           | joint/body        | —    | /pages/notation.html#term-zvcf                   |
| `h`    | $h(q,\dot q,z;p)$ | Bias load h                 | Velocity-dependent, gravity, passive, and constraint loads in the equation $M(q)\ddot q+h=B(q)u$.                                                          | N or N·m            | vector           | generalized       | —    | /pages/notation.html#term-zvcf                   |
| `z`    | $z$               | Auxiliary state z           | Declared auxiliary coordinates or frozen strategy variables in the effective plant.                                                                        | model-specific      | vector           | model-defined     | —    | /pages/notation.html#term-zvcf                   |
| `p`    | $p$               | Model parameters p          | Contact mode, frozen impedance, and other declared frozen parameters collected in $p$.                                                                     | —                   | —                | —                 | —    | /pages/notation.html#drift-and-control           |
| `tau`  | $\tau$            | Generalized control tau     | Applied generalized force or torque in the ZVCF evaluation protocol.                                                                                       | N or N·m            | vector           | generalized       | —    | /pages/notation.html#term-zvcf                   |
| `C`    | $C(q,\dot q)$     | Coriolis matrix C(q, q-dot) | Velocity-product matrix of the kinetic model; C times the generalized velocity gives the Coriolis and centrifugal loads.                                   | —                   | matrix           | generalized       | —    | /pages/notation.html#equation-symbol-definitions |
| `g`    | $g(q)$            | Gravity vector g(q)         | Gravity generalized-force vector, the gradient of the gravitational potential; lowercase g is reserved for gravity.                                        | N or N·m            | vector           | generalized       | —    | /pages/notation.html#equation-symbol-definitions |
| `B`    | $B(q)$            | Actuation matrix B(q)       | Maps the declared control input to generalized forces, so the applied load is B(q) times u.                                                                | —                   | matrix           | generalized       | —    | /pages/notation.html#equation-symbol-definitions |
| `ad`   | $a_d$             | Drift acceleration block    | Drift contribution in the task or acceleration space used in the DCR.                                                                                      | m/s² or rad/s²      | vector           | task or state     | —    | /pages/notation.html#term-dcr                    |
| `Ba`   | $B_a$             | Actuation acceleration map  | Control block mapping admissible inputs to acceleration in the DCR.                                                                                        | per input           | matrix           | task or state     | —    | /pages/notation.html#term-dcr                    |
| `W`    | $W$               | DCR weighting W             | Declared scaling or metric for DCR norms.                                                                                                                  | —                   | matrix           | task              | PSD  | /pages/notation.html#term-dcr                    |
| `Uset` | $\mathcal U(x)$   | Admissible control set      | Set of admissible control vectors at state $x$ for the DCR supremum.                                                                                       | —                   | set              | control           | —    | /pages/notation.html#term-dcr                    |
| `eps`  | $\varepsilon$     | DCR regularizer epsilon     | Regularizer preventing division by zero in the DCR denominator.                                                                                            | same as denominator | scalar           | —                 | >0   | /pages/notation.html#term-dcr                    |
| `J`    | $J$               | Constraint Jacobian J       | Constraint or task Jacobian; rows are individual constraints.                                                                                              | —                   | matrix           | model-defined     | —    | /pages/notation.html#j-j-p-n-and-z               |
| `v`    | $v$               | Velocity vector v           | Linear velocity vector (bold or bar notation in prose tables).                                                                                             | m/s                 | vector           | stated frame      | —    | /pages/notation.html#vectors--tensors            |
| `lam`  | $\lambda$         | Lambda                      | Eigenvalue or Lagrange multiplier depending on context.                                                                                                    | context             | scalar or vector | —                 | —    | /pages/notation.html#vectors--tensors            |

<!-- SYMBOL-REFERENCES:END -->

---

## Coordinate Systems & Rotation

### SO(3) vs so(3)

| Notation   | Meaning                              | Context                                          | Example                                                                                                                       |
| ---------- | ------------------------------------ | ------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------- |
| **SO(3)**  | Special Orthogonal Group (Lie Group) | Rotation matrices, group elements                | $R \in SO(3)$                                                                                                                 |
| **so(3)**  | Lie algebra of SO(3)                 | Skew-symmetric matrices, infinitesimal rotations | $[\omega]_\times \in so(3)$                                                                                                   |
| **R**      | Rotation matrix                      | 3×3 orthogonal matrix                            | $\mathbf{R} = \begin{pmatrix} r_{11} & r_{12} & r_{13} \\ r_{21} & r_{22} & r_{23} \\ r_{31} & r_{32} & r_{33} \end{pmatrix}$ |
| **[·]\_×** | Skew-symmetric matrix operator       | Cross-product matrix form                        | $[\mathbf{v}]_\times = \begin{pmatrix} 0 & -v_3 & v_2 \\ v_3 & 0 & -v_1 \\ -v_2 & v_1 & 0 \end{pmatrix}$                      |

### Quaternions

| Notation                  | Meaning                    | Convention                    |
| ------------------------- | -------------------------- | ----------------------------- |
| **q**                     | Unit quaternion            | Hamilton convention (default) |
| **q = (w, x, y, z)**      | Quaternion components      | Scalar-first format           |
| **$\lVert q \rVert = 1$** | Unit quaternion constraint | Normalized quaternion         |
| **q^{-1} = q^\***         | Quaternion inverse         | Conjugate of unit quaternion  |

**Hamilton vs JPL Conventions:**

- **Hamilton (default, site-wide):** $ijk=-1$ (right-handed algebra). Storage is
  scalar-first $(w,x,y,z)$. Active rotation $\mathbf{v}'=q\mathbf{v}q^*$ on column
  vectors; $q_{WB}$ maps body coordinates to world, with composition
  $q_{WC}=q_{WB}\,q_{BC}$. Some libraries (for example SciPy, ROS) store the same
  Hamilton algebra scalar-last; translate storage, not the algebra.
- **JPL (aerospace literature):** $ijk=+1$ (left-handed algebra) with its usual passive
  interpretation. Not used in AffineDrift unless a source is quoted and translated.
- **Current project:** Hamilton algebra, scalar-first storage, active rotations,
  consistent with [Rotation Representation Converter](../articles/rotation-converter.html).

### Euler Angles

| Notation        | Meaning                     | Convention                     |
| --------------- | --------------------------- | ------------------------------ |
| **φ (phi)**     | Roll angle                  | Rotation about X-axis (first)  |
| **θ (theta)**   | Pitch angle                 | Rotation about Y-axis (second) |
| **ψ (psi)**     | Yaw angle                   | Rotation about Z-axis (third)  |
| **Intrinsic**   | Rotations about moving axes | Default for body-fixed frames  |
| **Extrinsic**   | Rotations about fixed axes  | For inertial frame rotations   |
| **Z-Y-X order** | Rotation sequence           | Most common in golf mechanics  |

**Order Convention:** Z-Y-X (Yaw-Pitch-Roll)

- **Intrinsic** $Z$–$Y'$–$X''$ on moving body axes: yaw $\psi$ about $Z$, then pitch
  $\theta$ about $Y'$, then roll $\phi$ about $X''$
- **Equivalently extrinsic** $X$–$Y$–$Z$ on fixed axes (same active rotation matrix)
- Active rotation of column vectors; $R(\psi,\theta,\phi)=R_Z(\psi)R_Y(\theta)R_X(\phi)$
  maps body coordinates to world coordinates
- Gimbal lock at pitch $\theta=\pm\pi/2$

---

## Group Theory Notation

### Adjoint Representations

| Notation  | Meaning                              | Definition                                 |
| --------- | ------------------------------------ | ------------------------------------------ |
| **Ad**    | Adjoint map                          | $\text{Ad}_g(v) = g v g^{-1}$              |
| **ad**    | Adjoint representation (Lie algebra) | $\text{ad}_v(u) = [v, u]$                  |
| **[·,·]** | Lie bracket                          | Commutator for matrices: $[A,B] = AB - BA$ |

### Screw/Twist Notation

| Notation      | Meaning             | Type       | Components                                                                                            |
| ------------- | ------------------- | ---------- | ----------------------------------------------------------------------------------------------------- |
| **ξ**         | Screw/twist element | 6-D vector | $\xi=(\omega_x,\omega_y,\omega_z,v_x,v_y,v_z)^T$ — angular block first                                |
| **V**         | Spatial velocity    | 6-D twist  | $V=(\omega,v)$ — angular velocity, then linear velocity of the reference point                        |
| **W**         | Spatial wrench      | 6-D wrench | $W=(\boldsymbol{\mathsf{n}},\mathbf{f})$ — moment about the reference point, then force               |
| $\widehat\xi$ | se(3) hat matrix    | 4×4 matrix | $\widehat\xi=\begin{pmatrix}[\omega]_\times&\mathbf{v}\\0&0\end{pmatrix}$ (see screw-theory chapters) |

**Block order and power pairing:** twists use $(\omega,v)$, wrenches use
$(\boldsymbol{\mathsf{n}},\mathbf{f})$; $P=\mathsf{W}^T\mathsf{V}$ is instantaneous
power. Name the reference point and frame (body vs spatial).

---

## Vectors & Tensors

### Vector Notation

| Notation              | Meaning              | Example                                                                               |
| --------------------- | -------------------- | ------------------------------------------------------------------------------------- |
| **v** or **v̄**        | Vector (bold or bar) | Velocity: $\mathbf{v}$ or $\bar{v}$                                                   |
| **v_i** or **[v]\_i** | Component notation   | $v_1, v_2, v_3$ for (x, y, z)                                                         |
| **$\lVert v \rVert$** | Magnitude/norm       | $\lVert\mathbf{v}\rVert = \sqrt{v_1^2 + v_2^2 + v_3^2}$                               |
| **v^T** or **v^†**    | Transpose/conjugate  | Row vector form                                                                       |
| **u · v**             | Dot product          | $u_1v_1 + u_2v_2 + u_3v_3$                                                            |
| **u × v**             | Cross product        | $\begin{pmatrix} u_2v_3 - u_3v_2 \\ u_3v_1 - u_1v_3 \\ u_1v_2 - u_2v_1 \end{pmatrix}$ |

### Tensor Notation

| Notation       | Meaning                 | Rank                   |
| -------------- | ----------------------- | ---------------------- |
| **I**          | Identity tensor/matrix  | 2 (3×3)                |
| **ω** or **Ω** | Angular velocity tensor | 2 (skew-symmetric)     |
| **I_body**     | Inertia tensor          | 2 (symmetric)          |
| **ε\_{ijk}**   | Levi-Civita symbol      | 3 (pseudotensor)       |
| **δ\_{ij}**    | Kronecker delta         | 2 (identity indicator) |

---

## Physical Quantities

### Kinematics

| Symbol   | Quantity             | Units         | Sign Convention           |
| -------- | -------------------- | ------------- | ------------------------- |
| **r, x** | Position             | meters (m)    | Distance from origin      |
| **v**    | Velocity             | m/s           | Direction of motion       |
| **a**    | Acceleration         | m/s²          | Direction of force        |
| **ω**    | Angular velocity     | rad/s         | Right-hand rule           |
| **α**    | Angular acceleration | rad/s²        | Right-hand rule           |
| **θ**    | Angle                | radians (rad) | Counterclockwise positive |

### Dynamics

| Symbol | Quantity          | Units          | Notes                            |
| ------ | ----------------- | -------------- | -------------------------------- |
| **m**  | Mass              | kilograms (kg) | Always positive                  |
| **F**  | Force             | newtons (N)    | Vector quantity                  |
| **τ**  | Torque            | N⋅m            | Vector quantity, right-hand rule |
| **I**  | Moment of inertia | kg⋅m²          | Tensor, always positive-definite |
| **p**  | Linear momentum   | kg⋅m/s         | = m**v**                         |
| **L**  | Angular momentum  | kg⋅m²/s        | = **I** **ω**                    |

### Golf-Specific Quantities

| Symbol   | Quantity                       | Definition                                                                                                                                                                                                                                                                               | Units                     |
| -------- | ------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------- |
| **CoG**  | Center of gravity              | Center of mass                                                                                                                                                                                                                                                                           | m (relative to reference) |
| **COR**  | Coefficient of restitution     | $e=-(\mathbf{v}_b^+-\mathbf{v}_c^+)\cdot\mathbf{n}\;/\;(\mathbf{v}_b^--\mathbf{v}_c^-)\cdot\mathbf{n}$ with unit normal $\mathbf{n}$; signed approach normal speed is negative, so $e\in[0,1]$ for passive, non-superelastic rebounds (no net external energy supplied to the collision) | Dimensionless, 0-1        |
| **DCR**  | Drift-Control Ratio            | $\lVert W a_d(x)\rVert_2 /(\sup_{u\in\mathcal U(x)}\lVert W B_a(x)u\rVert_2+\varepsilon)$; see the canonical definition above                                                                                                                                                            | Dimensionless             |
| **DgCR** | Drag–Curve Ratio (restitution) | $(1-\mathrm{COR})/(1+\mathrm{COR})$; impact diagnostic from COR, not aerodynamic drag                                                                                                                                                                                                    | Dimensionless, 0-1        |
| **e**    | Coefficient of restitution     | Same as COR                                                                                                                                                                                                                                                                              | Dimensionless             |
| **v_0**  | Ball launch speed              | Ball center-of-mass speed immediately after separation (not the pre-impact approach speed)                                                                                                                                                                                               | m/s                       |
| **α**    | Launch angle                   | Angle above horizontal                                                                                                                                                                                                                                                                   | degrees (°) or radians    |
| **β**    | Spin rate                      | Revolutions per minute (RPM) or rad/s                                                                                                                                                                                                                                                    | RPM or rad/s              |
| **θ**    | Launch elevation (Ch. 31)      | Angle above horizontal at ball release in the Physics of Golf launch chapter; distinct from site-wide launch angle **α** when both appear                                                                                                                                                | degrees (°) or radians    |
| **φ**    | Slope (putting green, Ch. 32)  | Green tilt in the putting chapter; distinct from roll-angle **φ** elsewhere when context differs                                                                                                                                                                                         | degrees (°) or radians    |

**Acronym note (DCR):** The bare acronym **DCR** is reserved site-wide for the **Drift–Control Ratio**, the load-bearing controllability quantity defined in [Controllability & the Drift-Control Ratio](../articles/drift-control-ratio.html). The restitution-based drag–curve ratio (formerly also abbreviated "DCR") is written **DgCR** to avoid the collision.

**DgCR (Drag–curve ratio) Sign Convention:** Always positive

- DgCR = (1 - COR) / (1 + COR)
- COR = 0 (perfectly inelastic) → DgCR = 1
- COR = 1 (perfectly elastic) → DgCR = 0

---

## Sign Conventions

### Cross Product (Right-Hand Rule)

**Convention:** Right-hand rule for all cross products

- Point fingers along the first vector and curl them toward the second through the
  smaller angle between them (palm faces the turn)
- The extended thumb gives the direction of $\mathbf{u}\times\mathbf{v}$

**Example:** Torque = **r** × **F**

- **r**: Position vector from origin to force application point
- **F**: Force vector
- **τ**: Torque (points along axis of rotation by right-hand rule)

### Angular Velocity

**Convention:** Right-hand rule for axis of rotation

- Thumb points in direction of **ω**
- Fingers curl in direction of rotation
- Positive angular velocity = counterclockwise when viewed from tip of **ω** vector

**Sign in Equations:**

- Clockwise (viewed from above): ω < 0
- Counterclockwise (viewed from above): ω > 0

### Quaternion Convention

**Hamilton Convention (default):**

- $q=(w,x,y,z)$ scalar-first; $w^2+x^2+y^2+z^2=1$
- Active rotation: $\mathbf{v}'=q\mathbf{v}q^*$ (column vectors)
- $q_{WB}$ maps body to world; same algebra as the Euler $R$ above when both are declared

### Euler Angle Rotation

**Convention:** Intrinsic $Z$–$Y'$–$X''$ (yaw–pitch–roll), equivalently extrinsic $X$–$Y$–$Z$

- **Intrinsic (moving axes):** $\psi$ about body $Z$, then $\theta$ about $Y'$, then $\phi$
  about $X''$
- **Extrinsic (fixed axes, same $R$):** $\phi$ about fixed $X$, then $\theta$ about fixed $Y$,
  then $\psi$ about fixed $Z$

**Matrix multiplication (active rotation, body to world):**
$$R = R_Z(\psi) R_Y(\theta) R_X(\phi)$$

### Coordinate Frame Conventions {#coordinate-frame-conventions}

| Axis             | Direction            | Notation            |
| ---------------- | -------------------- | ------------------- |
| **X**            | Forward/Longitudinal | Roll axis           |
| **Y**            | Lateral/Side         | Pitch axis          |
| **Z**            | Vertical/Up          | Yaw axis            |
| **Right-handed** | z = x × y            | Standard convention |

**Frame Types:**

- **Inertial frame**: Fixed in space, non-rotating
- **Body frame**: Fixed to moving object, rotates with it
- **Local frame**: Centered at local point of interest

**Site default target frame (Z-up):** Right-handed inertial frame with **+X** along the
target line downrange, **+Y** to the golfer's **left** when looking downrange, and **+Z**
up. State the origin (ground point, pelvis, clubhead at address, etc.) wherever a model uses
this frame. **Forward** and **lateral** in prose mean downrange and left-of-target unless a
chapter declares another frame.

**Club frame (typical):** Origin at the hosel, shaft midpoint, head center of mass,
or another declared head point. Unless a chapter defines face-normal head axes
instead, take **$+z$ along the shaft toward the grip**, **$+x$ in the face plane**
toward the toe (heel–toe), and **$+y = +z \times +x$** (right-handed). Face azimuth,
loft, and path angles always refer to a declared normal or shaft direction in the
stated parent frame.

**Ball frame (typical):** Origin at the ball's geometric center. Axes are usually
aligned with the site target frame at address or at impact, as declared in the
collision or aerodynamics model.

**Common article variants (always declare locally):**

| Name                | +X                                | +Y                    | +Z                     | Where used                                 |
| ------------------- | --------------------------------- | --------------------- | ---------------------- | ------------------------------------------ |
| Site default (Z-up) | Target line                       | Left (downrange view) | Up                     | `NOTATION.md`, many fitting articles       |
| Y-up impact / green | Target line                       | Up                    | Right (downrange view) | Ball-flight and green chapters             |
| ISB-style segment   | Anterior                          | Left                  | Superior               | Some spine and clinical passages           |
| Planar PoG inertial | Chapter-specific (often +x right) | Often up              | Out of plane           | Physics of Golf Ch. 3–9 multibody examples |

Before combining outputs from two chapters, apply the fixed axis permutation stated in each
source (or in [UpstreamDrift Conventions](upstreamdrift-conventions.html) on the
publication site — do not
assume identical world axes because both triads are right-handed.

**Spatial 6-vectors:** twists $\mathsf{V}=(\boldsymbol{\omega},\mathbf{v})$ and wrenches
$\mathsf{W}=(\boldsymbol{\mathsf{n}},\mathbf{f})$ use **angular blocks first** (Featherstone /
Lynch & Park; see table above). A chapter that stacks $(\mathbf{v},\boldsymbol{\omega})$ or
$(\mathbf{f},\boldsymbol{\mathsf{n}})$ must say so at first use and give the permutation to the
site ordering before building a 6-row Jacobian from multiple chapters.

**Golf delivery angles (site default Z-up target frame).** Declare the frame before
comparing chapters or vendor exports.

| Quantity                         | Positive sense in site default frame                        | Typical symbol    |
| -------------------------------- | ----------------------------------------------------------- | ----------------- |
| Club path (horizontal)           | Toward **+Y** (golfer's left downrange)                     | Path, $\gamma$    |
| Launch azimuth / face horizontal | Toward **+Z** (golfer's right) when stated “right positive” | Varies by chapter |
| Attack / dynamic loft tilt       | **+Z** up (above horizontal in $x$–$y$ plane)               | Attack, $\alpha$  |
| Spin axis tilt                   | Right-hand rule about stated axis                           | Spin axis         |

Y-up article frames permute which axis carries “up” and “lateral”; map to this table before
signing a quantity from one chapter against another. Vendor and launch-monitor monographs state
their own target triads in place (see [Launch Monitor Technology](../articles/technology-launch-monitors.html) and the Launch Monitor Technology Review LaTeX monograph).

---

### Physics of Golf Multibody Symbols (All Chapters) {#pog-multibody-symbols}

These symbols are shared across the planar multibody chapters that build the
affine club-arm model. The rows below apply to every Physics of Golf chapter,
not only Ch. 3–9: Ch. 10 and Ch. 23 reuse the COM-distance and velocity-bias
rows. Local redefinitions must be bridged at first use.

| Symbol                 | Meaning                                                         | Rule                                                                                                                                                                          |
| ---------------------- | --------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **$m_i$**              | Mass of link $i$                                                | Lowercase $m_i$; uppercase $\bm M$ and its entries $M_{ij}$ are the mass matrix, never a link mass (Ch. 3 formerly wrote $M_1, M_2$)                                          |
| **$r_i$**              | COM distance from the proximal hinge of link $i$                | Lowercase $r_i$, not $c_i$                                                                                                                                                    |
| **$c$** or **$c_i$**   | Velocity-bias (Christoffel) vector or component                 | Not a COM distance                                                                                                                                                            |
| **$v_i$**              | Generalized velocity $\dot q_i$                                 | Components of $v=\dot q$; not the control input $u$ in $M\ddot q+h=B(q)u$                                                                                                     |
| **$g_0$**              | Gravitational acceleration magnitude                            | Scalar ($9.81\,\mathrm{m/s^2}$); write $g_0$ or $\bm g_0$ in potential energy ($V = m g_0 y$), force, and momentum equations; reserve bare $g$ for generalized gravity $g(q)$ |
| **$\bm g$** or **$g$** | Gravity generalized-force vector                                | Lowercase; not the input map $G(x)$                                                                                                                                           |
| **$J_c$**              | Constraint Jacobian                                             | Not $A$ unless the meaning is stated in a chapter-local note                                                                                                                  |
| **$\bm S$**            | Constraint-space inverse inertia ($J_c M^{-1} J_c^{\mathsf T}$) | Schur complement; not the delivery map                                                                                                                                        |
| **$h$**                | Full bias load in $M\ddot q + h = B u + \cdots$                 | Includes velocity terms and gravity unless a chapter lists exclusions                                                                                                         |

Second-order equations of motion in this block use $M(q)\ddot q + h(q,\dot q;\,p) = B(q)u + J_c^{\mathsf T}\lambda$ (plus any declared external loads). Gravity belongs in $h$ or in an explicitly named lowercase $\bm g$ vector, never uppercase $G$. A chapter that writes a coordinate-rate map as $N(q)$ must say at first use that it is the coordinate-rate map, not a null-space basis.

### Motor Control Delay and Activation (Ch. 24–27)

| Symbol         | Meaning                                                                                             | Rule                                                                                                                                                          |
| -------------- | --------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **$d$**        | Sensorimotor delay (seconds) in delayed feedback models                                             |                                                                                                                                                               |
| **$T_a$**      | First-order muscle or activation time constant (scalar or diagonal matrix; not joint torque $\tau$) |                                                                                                                                                               |
| **$u$**        | Neural excitation, the input to first-order activation dynamics                                     |                                                                                                                                                               |
| **$\delta_t$** | Temporal-difference reward prediction error $\delta_t=R_{t+1}+\gamma V(\chi_{t+1})-V(\chi_t)$       | Shared Ch. 24–25 form (reward named at the end of the interval); $0\leq\gamma\leq1$ with a complete episode or discounting assumption required for $\gamma=1$ |

### Physics of Golf Muscle Moment-Arm Matrix (Ch. 16–18)

| Symbol       | Meaning                                                            | Rule                                                                            |
| ------------ | ------------------------------------------------------------------ | ------------------------------------------------------------------------------- |
| **$r_{ij}$** | Moment-arm matrix; row $i$ is a coordinate and column $j$ a muscle | $r_{ij}=-\partial\ell_j^{MT}/\partial q_i$; Ch. 16 writes $\tau_{ij}=r_{ij}F_j$ |
| **$R(q)$**   | Moment-arm map in Ch. 18's muscle moment balance                   | The same matrix as $\bm r$; not a rotation matrix                               |

### Physics of Golf Second-Order Loads and Inverse Dynamics (Ch. 18–19)

| Symbol               | Meaning                                                                    | Rule                                                                        |
| -------------------- | -------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| **$Q_{\mathrm{p}}$** | Passive or other constitutive generalized loads on the EOM right-hand side | Not linear momentum $p$ nor the parameter set in $h(q,\dot q;\,p)$          |
| **$\varrho$**        | Known model residual in underdetermined inverse dynamics (Ch. 18)          | $\varrho=M\ddot q+h-Q_{\mathrm{p}}-Q_e$; not a position vector $\mathbf{r}$ |
| **$m$**              | Applied-input dimension in $u\in\mathbb{R}^m$ (Ch. 18)                     | Not mass nor momentum                                                       |

### Physics of Golf Contact Events and Launch Symbols (Ch. 14, 28, 31)

| Symbol                  | Meaning                                                        | Rule                                        |
| ----------------------- | -------------------------------------------------------------- | ------------------------------------------- |
| **$\psi$**              | Contact event function $\psi(x,t)=0$                           | Not the gravity load $g(q)$                 |
| **$\sigma_L$**          | Spin loft angle                                                | Not the state-transition matrix $\Phi(T,s)$ |
| **$w_{\mathrm{face}}$** | Empirical face/path weight in horizontal launch-direction laws | Not wind velocity                           |
| **$v_w$**               | Wind velocity field                                            | $v_r=v_B-v_w$ is air-relative velocity      |

### Physics of Golf Mass-Metric Projector (Ch. 23)

| Symbol    | Meaning                                        | Rule                                                                                                    |
| --------- | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------- |
| **$P_M$** | Dynamically consistent projector onto $\ker J$ | $P_M=I-\bar J J$ with $\bar J=M^{-1}J^T(JM^{-1}J^T)^{-1}$; this is $P_W$ at $W=M$, not a null basis $N$ |

### J, J^+, P, N and Z (Constraint Jacobian, Pseudo-Inverse, Projector, Null Basis)

| Symbol    | Meaning                                                                    | Metric                                                        | Rule                                                                                           |
| --------- | -------------------------------------------------------------------------- | ------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| **$J$**   | Constraint (or task) Jacobian, rows are constraints                        | None: a linear map between coordinate spaces                  | In the allocation problem $A x = b$ the balance matrix $A$ plays the role of $J$               |
| **$J^+$** | Moore-Penrose pseudo-inverse of $J$                                        | Euclidean in both spaces                                      | Weighted version $W^{-1}J^\top(JW^{-1}J^\top)^{+}$ must name its weight $W$                    |
| **$P_W$** | Projector onto $\ker J$ along the $W$-orthogonal complement                | The $W$ inner product; self-adjoint there ($WP_W=P_W^\top W$) | Not symmetric unless $W$ is a multiple of $I$; $P_I=I-J^+J$ is the Euclidean case              |
| **$N$**   | Matrix whose columns are a basis of $\ker J$                               | None: any basis of $\ker J$ serves                            | A basis is not unique; $N$ is not $P_W$, and a result must not depend on which basis is chosen |
| **$Z$**   | The same null-space basis, written $Z$ in the AffineDrift Python companion | None                                                          | The companion writes $u$ and $Z$ where the UpstreamDrift package writes $x$ and $N$            |

**Disambiguation rule:** A projector $P$ is a square matrix that depends on a metric; a basis $N$ or
$Z$ is a tall matrix that does not. Name the metric whenever a projector or pseudo-inverse is used,
and note that $u$ here is an allocation variable, not the control input of the control-affine
dynamics.

## Symbol Overloading Reference

Some symbols are used for multiple meanings depending on context. Use surrounding context to disambiguate.

### f, G, g, and u (Control-Affine Dynamics)

| Symbol     | Meaning                                                   | Type                                          | Rule                                                                        |
| ---------- | --------------------------------------------------------- | --------------------------------------------- | --------------------------------------------------------------------------- |
| **$f(x)$** | Complete autonomous drift of the declared effective plant | State vector field                            | State and declared frozen parameters only; no direct $u$ contribution       |
| **$G(x)$** | Input map                                                 | Matrix or collection of control vector fields | Uppercase $G$ throughout control-affine equations                           |
| **$g(q)$** | Gravity generalized-force vector                          | Generalized force                             | Lowercase $g$ is reserved for gravity in mechanics equations                |
| **$u$**    | Declared control input                                    | Input vector                                  | State its physical level, admissible set, and what the counterfactual zeros |

**Disambiguation rule:** Do not use lowercase $g(x)$ for the input map. Do not
use uppercase $G(q)$ for gravity. When a source convention must be quoted,
identify it as source notation and translate immediately to the canonical
symbols.

### f₀, 𝒜(x), and the Title “Hyperplane” (Instantaneous Rate Set)

For control-affine $\dot x=f_0(x,t)+G(x,t)u$, the **instantaneous rate set** at
state $x$ is

$$
\mathcal A(x)=f_0(x,t)+\operatorname{im}G(x,t)\subset T_x\mathcal M,
\qquad
\dim\mathcal A(x)=\operatorname{rank}G(x,t).
$$

It lies in the tangent space, not in the state manifold. It is a **hyperplane in
$T_x\mathcal M$** exactly when $\operatorname{rank}G(x,t)=n-1$. The affine
tangent space $x+T_xM$ of a constraint level set and the tangent plane to the
graph of a scalar map are different geometric objects; the tangent-hyperplane
series defines the title wording through $\mathcal A(x)$ in [Part 1](../articles/tangent-hyperplanes-series/part-1-geometry.html).

### h, R, and Ξ (Hybrid Guard, Reset, Saltation)

| Symbol    | Meaning                                                                                    | Rule                                                                                                                                                              |
| --------- | ------------------------------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **$h$**   | Guard function for a mode transition; event when $h(x,t)=0$ (or $h(t,x^-)=0$ at an impact) | Lowercase $h$ for hybrid guards in the tangent-hyperplane corpus; not the ZVCF bias load $h(q,\dot q,z;p)$ unless the section is explicitly about mechanics loads |
| **$R$**   | Reset map $x^+=R(t,x^-)$ at an event                                                       | Distinguish from rotation matrix **R** only by context (hybrid vs attitude)                                                                                       |
| **$\Xi$** | Saltation matrix: first-variation map across a state-triggered event at common clock time  | Standard symbol in Part 6 and Hybrid Tangent Spaces; do not label saltation as $S$ (Riccati/value matrix elsewhere)                                               |

**Disambiguation rule:** Event sensitivity uses $\Xi$, not $S$. Hybrid guards use
$h$, not $g$. Within smooth modes, propagate with the variational transition
matrix; at events, compose with $\Xi$ before continuing the flow.

### J, J^+, P, N and Z (Constraint Jacobian, Pseudo-Inverse, Projector, Null Basis)

| Symbol    | Meaning                                                                    | Metric                                                        | Rule                                                                                           |
| --------- | -------------------------------------------------------------------------- | ------------------------------------------------------------- | ---------------------------------------------------------------------------------------------- |
| **$J$**   | Constraint (or task) Jacobian, rows are constraints                        | None: a linear map between coordinate spaces                  | In the allocation problem $A x = b$ the balance matrix $A$ plays the role of $J$               |
| **$J^+$** | Moore-Penrose pseudo-inverse of $J$                                        | Euclidean in both spaces                                      | Weighted version $W^{-1}J^\top(JW^{-1}J^\top)^{+}$ must name its weight $W$                    |
| **$P_W$** | Projector onto $\ker J$ along the $W$-orthogonal complement                | The $W$ inner product; self-adjoint there ($WP_W=P_W^\top W$) | Not symmetric unless $W$ is a multiple of $I$; $P_I=I-J^+J$ is the Euclidean case              |
| **$N$**   | Matrix whose columns are a basis of $\ker J$                               | None: any basis of $\ker J$ serves                            | A basis is not unique; $N$ is not $P_W$, and a result must not depend on which basis is chosen |
| **$Z$**   | The same null-space basis, written $Z$ in the AffineDrift Python companion | None                                                          | The companion writes $u$ and $Z$ where the UpstreamDrift package writes $x$ and $N$            |

**Disambiguation rule:** A projector $P$ is a square matrix that depends on a metric; a basis $N$ or
$Z$ is a tall matrix that does not. Name the metric whenever a projector or pseudo-inverse is used,
and note that $u$ here is an allocation variable, not the control input of the control-affine
dynamics.

### F (Force, Frame, Frequency)

| Context            | Meaning          | Units       | Example                          |
| ------------------ | ---------------- | ----------- | -------------------------------- |
| Dynamics chapter   | Force vector     | N (newtons) | **F** = m**a**                   |
| Coordinate systems | Reference frame  | (none)      | "In frame F, the velocity is..." |
| Signal processing  | Frequency        | Hz (hertz)  | F = ω/(2π)                       |
| Trajectory         | Frequency domain | Hz          | Fourier transform                |

**Disambiguation rule:** Check chapter/section context. Dynamics chapters use **F** for force. Coordinate chapters use F for frames. Signal articles use F for frequency.

### R (Rotation, Resistance, Radius)

| Context           | Meaning                | Type          | Example                    |
| ----------------- | ---------------------- | ------------- | -------------------------- |
| Rotation matrices | Rotation matrix        | SO(3) element | **R** ∈ SO(3)              |
| Electrical        | Resistance             | Scalar        | R = V/I                    |
| Geometry          | Radius                 | Length        | r = 0.5 m                  |
| Drag force        | Aerodynamic resistance | Force         | **R**\_drag = ½ ρ A C_d v² |

**Disambiguation rule:** Matrices use bold **R**. Scalars use italic R.

### m (Mass, Meter)

| Context | Meaning           | Type   | Example      |
| ------- | ----------------- | ------ | ------------ |
| Physics | Mass              | Scalar | m = 0.046 kg |
| Units   | Meter (SI length) | Unit   | x = 2 m      |

**Disambiguation rule:** Usually clear from context. Mass in equations. Meters in dimension statements.

### ω (Angular velocity, Frequency)

| Context     | Meaning           | Units | Type                  |
| ----------- | ----------------- | ----- | --------------------- |
| Rotation    | Angular velocity  | rad/s | Vector **ω**          |
| Oscillation | Angular frequency | rad/s | Scalar ω = 2πf        |
| Signals     | Angular frequency | rad/s | ω = 2πf where f in Hz |

**Disambiguation rule:** Rotation chapters use bold vector **ω**. Signal/oscillation chapters use scalar ω.

### v (Velocity, Volt)

| Context    | Meaning  | Units     | Type         |
| ---------- | -------- | --------- | ------------ |
| Kinematics | Velocity | m/s       | Vector **v** |
| Electrical | Voltage  | V (volts) | Scalar v     |

**Disambiguation rule:** Bold **v** = velocity. Plain v = voltage (context dependent).

---

## Geometry of Motion Notation (Volumes 0–II)

This section harmonises symbols across _Geometry of Motion_ chapters with the
canonical rules above. Chapters may keep historical local glyphs when a **notation
note** in the chapter points here; new material follows the canonical row.

### Volume 0: Rotations and Exponential Coordinates (Chapters 4–6)

Canonical finite-rotation symbols (Volume 0 Chapter 6 is the reference chapter):

| Object             | Canonical symbol                                          | Meaning                                              |
| ------------------ | --------------------------------------------------------- | ---------------------------------------------------- |
| Unit rotation axis | $\hat{n}$ or $s$                                          | Unit vector in the rotation frame                    |
| Rotation angle     | $\theta$                                                  | Signed angle about $\hat{n}$                         |
| Rotation vector    | $\boldsymbol{\phi}=\hat{n}\,\theta$                       | $\|\boldsymbol{\phi}\|=\theta$                       |
| Skew generator     | $[\boldsymbol{\phi}]_\times$ or $\hat{\boldsymbol{\phi}}$ | Element of $\mathfrak{so}(3)$                        |
| Body/space frames  | $\{s\}$, $\{b\}$                                          | $R_{sb}$ maps $b$-components to $s$-components       |
| Relative rotation  | $R_{sb}$                                                  | Not $R_{bs}$ without an explicit inversion statement |

Chapter 4 historically uses axis $a$, angle $\alpha$ and rotation vector $u$ for
the same objects; Chapter 5 uses screw direction $s$ and angle $\theta$. Treat
those as chapter-local aliases linked by this table. Do not reuse $u$ for a unit
axis in the same section where $u$ is a control input. Reserve $\varphi$ for
Euler roll; do not also denote the rotation vector by $\varphi$.

**SLERP:** interpolation fraction $s\in[0,1]$ (not $u$). Angular velocity along
the geodesic may be written $\Omega$ in Chapter 4 and $\omega$ elsewhere; both
are frame-labelled angular velocities.

**Integrated exponential coordinates vs twist:** $(\boldsymbol{\phi},\boldsymbol{\rho})$
denotes exponential coordinates on $SE(3)$ when stated; the 6-vector screw twist
$\xi$ follows [Screw/Twist Notation](#screwtwist-notation). They are related by
the exponential map but are not interchangeable symbols.

### Volume 0: Spatial Algebra and Recursion (Chapters 7–12)

| Object                | Canonical symbol                                 | Rule                                                                                                          |
| --------------------- | ------------------------------------------------ | ------------------------------------------------------------------------------------------------------------- |
| Spatial twist         | $\mathcal{V}=(\boldsymbol{\omega},\mathbf{v})^T$ | Angular component first                                                                                       |
| Spatial wrench        | $\mathcal{F}=(\mathbf{n},\mathbf{f})^T$          | Moment first; lowercase $\mathbf{f}$ is only the 3-force block                                                |
| se(3) hat             | $[\xi]_\times$ or $\widehat{\xi}$                | Same $4\times4$ matrix as NOTATION screw row                                                                  |
| Joint motion subspace | $S_i$                                            | Columns span allowed joint motion in link frame                                                               |
| PoE space screw axis  | $\xi_i$ or $\mathcal{A}_i$                       | Not $S_i$ (reserved for joint subspace)                                                                       |
| Parent link index     | $\lambda(i)$                                     | Not $p(i)$ unless $p$ is explicitly position                                                                  |
| Spatial inertia       | $\mathcal{I}_i$                                  | Distinct from configuration mass matrix $M(q)$                                                                |
| Joint-space bias      | $h(q,\dot q)$                                    | Matches manipulator equation in [Canonical Control-Affine Terminology](#canonical-control-affine-terminology) |
| Constraint Jacobian   | $J_c$                                            | Rows are independent constraints; not $A$ when $A$ is a state Jacobian                                        |

Symbols $c$, $b$, $h$ and $S$ have chapter-local meanings (Coriolis offset, joint
bias in Chapter 8, step size in optimization). A chapter notation note must flag
any reuse.

### Constrained Acceleration and Projectors (Chapters 3, 3b, 7, 9)

For independent equality constraints $J_c\dot v=-\gamma$ with
$\gamma=\dot J_c v$ in a fixed contact mode:

| Symbol          | Definition                                       | Type                                                      |
| --------------- | ------------------------------------------------ | --------------------------------------------------------- |
| $K_c$           | $J_c M^{-1} J_c^\top$                            | Constraint inverse inertia                                |
| $\Lambda_c$     | $K_c^{-1}$                                       | Operational-space inertia for independent constraint rows |
| $\Pi_M$         | $I-M^{-1}J_c^\top K_c^{-1}J_c$                   | $M$-orthogonal projector ($\Pi_M^2=\Pi_M$)                |
| $P_v$           | Same matrix as $\Pi_M$                           | Velocity-space projector (Chapter 9 name)                 |
| $\mathcal{H}_M$ | $\Pi_M M^{-1}$                                   | Constrained acceleration operator (not a projector)       |
| $a_0^c$         | $-P_v M^{-1} h - M^{-1} J_c^\top K_c^{-1}\gamma$ | Constrained drift acceleration                            |
| $B_a^c$         | $P_v M^{-1} B$                                   | Constrained input acceleration map                        |

For two translational coordinates with $M=\operatorname{diag}(2,4)$ kg
and $J_c=[1,1]$, the constraint matrix is $K_c=0.75$ kg$^{-1}$ and
$\Lambda_c=4/3$ kg. The reciprocal units distinguish the two operators.

Volume I Chapters 3, 3b, 7 and 9 all use the symbols in this table. Chapter 3b
and induced-acceleration ledgers use $\mathcal{H}_M$, not a projector symbol,
for the map that premultiplies $Q_0$ or $B$.

**Bridge to ADR-0062 (`zvcf/2`):** In [Pointwise ZTCF Drift and ZVCF Control](#term-zvcf),
the constrained acceleration operator $H = M^{-1} P_c$ coincides with
$\mathcal{H}_M = \Pi_M M^{-1}$ via $P_c = \Pi_M^{\mathsf T} = I - J^{\mathsf T} W^+ J M^{-1}$,
generalizing $K_c^{-1} = W^{-1}$ to the Moore–Penrose pseudo-inverse $W^+$ so
rank-deficient constraint Jacobians $J$ are admitted.

### Contraction Metrics (Volume I Chapter 4)

| Symbol      | Meaning in CCM chapters                                                                             |
| ----------- | --------------------------------------------------------------------------------------------------- |
| $M(x)$      | Riemannian metric or contraction metric (not $M(q)$ mass matrix in the same section without a note) |
| $\rho(x)$   | CCM multiplier (positive function, not necessarily in $(0,1)$)                                      |
| $\varrho$   | Discrete contraction factor in $(0,1)$ when both appear                                             |
| $\Phi(t,s)$ | State-transition matrix of the first variation                                                      |
| $\psi_k$    | Nonlinear discrete map when distinct from $\Phi$                                                    |

Chapters that overload $\rho$, $\Phi$, $D$, $d$, or $\lambda$ carry a local
**notation note** listing the chapter-specific sense.

### Optimal Control Hamiltonian vs Hessian (Volume I Chapters 5–6)

| Symbol               | Chapter 5 discrete DDP        | Chapter 5 / 6 continuous or Riccati                |
| -------------------- | ----------------------------- | -------------------------------------------------- |
| $\mathcal{H}_k$      | Hamiltonian (costate pairing) | —                                                  |
| $H_{uu}$ or $Q_{uu}$ | Control Hessian block         | —                                                  |
| $N$                  | Horizon length                | Cross-weight matrix $N_k$ only with a chapter note |

**Feedback sign convention:** Chapter 5 writes $A_{\mathrm{cl}}=A+BK$ with $K$ absorbing
the sign; Chapters 6 and 8 use $u=-Kx$ so $A_{\mathrm{cl}}=A-BK$. Converting gains
between chapters requires an explicit sign flip on $K$.

### Volume II: Transverse Coordinates Along a Nominal Curve

Let $\gamma(\tau)$ be a nominal trajectory, $T=\gamma'/v$ the unit tangent, and
$E(\tau)\in\mathbb{R}^{n\times(n-1)}$ a smooth orthonormal normal frame
($E^TE=I$, $E^TT=0$). **Reduced transverse coordinates** are
$z=E(\tau)^T\delta x\in\mathbb{R}^{n-1}$. The orthogonal projector
$P=EE^T=I-TT^T$ is an $n\times n$ matrix; $P\delta x\in\mathbb{R}^n$ is not
the reduced coordinate vector. Phase is indexed by $\tau$ (or an equivalent
scalar phase), not automatically by clock time $t$ alone.

**Control-affine columns and stochastic diffusion (Volume II).** Write
$G_j=G(x)e_j$ for the $j$-th input column. In linear SDE expansions,
$\sigma_j\in\mathbb{R}^n$ denotes a diffusion direction associated with
Brownian component $W_j$; it is not the gravity vector $g(q)$ and not an
unindexed input map $g(x)$.

**Manipulator Bias (Volume II).** The equation-of-motion bias is
$h(q,v)$ (equivalently $h(q,\dot q)$), the same load as in
[Canonical Control-Affine Terminology](#canonical-control-affine-terminology).
When a section also uses $h(q)$ as a configuration output, write that load
$h_{\mathrm{dyn}}$. The output-acceleration drift is $b_y$, not an unindexed
$b$. A declared split $h(q,v)=c(q,v)+g(q)$ uses $c$ only for Christoffel
velocity terms and lowercase $g(q)$ only for gravity.

---

## Component Notation

### Index Notation (Einstein Convention)

| Notation          | Meaning                            | Example                            |
| ----------------- | ---------------------------------- | ---------------------------------- |
| **v_i**           | i-th component                     | v₁, v₂, v₃ for x, y, z             |
| **v_i u_i**       | Summation (repeated index)         | = v₁u₁ + v₂u₂ + v₃u₃ (dot product) |
| **v_i w_i**       | Implicit sum over i                | Matrix/tensor contraction          |
| **A_ij v_j**      | Matrix-vector product              | = Σ_j A_ij v_j                     |
| **ε_ijk v_i w_j** | Cross product via Levi-Civita      | (v × w)\_k = ε_ijk v_i w_j         |
| **δ_ij**          | Kronecker delta (1 if i=j, 0 else) | **I** = δ_ij (identity matrix)     |
| **ε_ijk**         | Levi-Civita symbol                 | ±1 or 0 depending on i,j,k order   |

### Matrix Component Notation

| Notation          | Meaning                    | Dimension                     |
| ----------------- | -------------------------- | ----------------------------- |
| **A**             | Matrix (bold capital)      | m × n                         |
| **A_ij**          | Element in row i, column j | Single value                  |
| **A**\_·j         | j-th column                | Column vector                 |
| **A**\_i·         | i-th row                   | Row vector                    |
| **A^T** or **A'** | Transpose                  | Swap rows/columns             |
| **A^{-1}**        | Inverse                    | If A is square and invertible |
| **det(A)**        | Determinant                | Single value                  |
| **tr(A)**         | Trace                      | Sum of diagonal elements      |

---

## Glossary by Symbol

Quick lookup table for symbols used in the project:

### Lowercase Greek

| Symbol | Name    | Uses                             | Context                      |
| ------ | ------- | -------------------------------- | ---------------------------- |
| α      | alpha   | Roll angle, angular acceleration | Kinematics, Euler angles     |
| β      | beta    | Spin rate, side-slip angle       | Golf, aerodynamics           |
| γ      | gamma   | Shear rate, gyration tensor      | Dynamics, materials          |
| δ      | delta   | Kronecker delta, variation       | Tensor notation, calculus    |
| ε      | epsilon | Strain, Levi-Civita symbol       | Materials, tensor            |
| ζ      | zeta    | Damping ratio, vorticity         | Dynamics, fluids             |
| η      | eta     | Viscosity, efficiency            | Fluids, energy               |
| θ      | theta   | Pitch angle, generic angle       | Euler angles, geometry       |
| ι      | iota    | (rarely used)                    | —                            |
| κ      | kappa   | Curvature, torsion               | Differential geometry        |
| λ      | lambda  | Eigenvalue, Lagrange multiplier  | Linear algebra, optimization |
| μ      | mu      | Friction coefficient, mean       | Materials, statistics        |
| ν      | nu      | Poisson's ratio, frequency       | Materials, waves             |
| ξ      | xi      | Screw/twist, damping ratio       | Mechanics, dynamics          |
| ο      | omicron | (rarely used)                    | —                            |
| π      | pi      | 3.14159..., projection           | Constants, geometry          |
| ρ      | rho     | Density, radius                  | Materials, coordinates       |
| σ      | sigma   | Stress, standard deviation       | Materials, statistics        |
| τ      | tau     | Torque, shear stress, time       | Dynamics, materials, time    |
| υ      | upsilon | (rarely used)                    | —                            |
| φ      | phi     | Roll angle, phase angle          | Euler angles, signals        |
| χ      | chi     | (rarely used)                    | —                            |
| ψ      | psi     | Yaw angle, potential             | Euler angles, physics        |
| ω      | omega   | Angular velocity, frequency      | Rotation, signals            |

### Uppercase Greek

| Symbol | Name   | Uses                                                          |
| ------ | ------ | ------------------------------------------------------------- |
| Γ      | Gamma  | Surface tension, Christoffel symbols                          |
| Δ      | Delta  | Change/difference operator                                    |
| Θ      | Theta  | Moment of inertia tensor, potential                           |
| Λ      | Lambda | Eigenvalue matrix, cosmological constant                      |
| Ξ      | Xi     | Saltation matrix at hybrid events (tangent-hyperplane series) |
| Π      | Pi     | Product operator, Poincaré map                                |
| Σ      | Sigma  | Summation operator, covariance                                |
| Φ      | Phi    | Potential energy, flux                                        |
| Ψ      | Psi    | Wave function, potential                                      |
| Ω      | Omega  | Solid angle, frequency, domain                                |

---

## References & Authoritative Sources

**For external validation:**

- [ISO 80000-2:2019](https://www.iso.org/standard/64973.html) — Mathematical notation and symbols
- [NIST Special Publication 330](https://physics.nist.gov/cuu/pdf/sp330.pdf) — SI Units
- [NIST Special Publication 811](https://physics.nist.gov/cuu/pdf/sp811.pdf) — Guide for the Use of SI

**Project-specific:**

- Physics of Golf (Chapters 1-31) — Foundational reference
- Geometry of Motion (Volumes 0-1) — Advanced mechanics
- Articles on screw theory, Euler angles, quaternions

---

## How to Update This Document

1. **New notation discovered:** Add to relevant section with meaning, units, and context
2. **Ambiguity found:** Add to [Symbol Overloading Reference](#symbol-overloading-reference)
3. **Sign convention clarified:** Update [Sign Conventions](#sign-conventions)
4. **New chapter published:** Review for consistency with NOTATION.md

**Maintenance:** Review quarterly or when new content published. Update links in chapter preambles when notation changes.

---

## Examples: Using This Reference

### Example 1: Quaternion Rotation

"The rotation of point **v** by quaternion q is: **v'** = q **v** q⁻¹"

From NOTATION.md:

- q = (w, x, y, z) [Quaternions section] — Hamilton convention
- **v** = vector [Vectors section]
- q⁻¹ = q\* [Quaternions section] — inverse of unit quaternion

### Example 2: Torque Equation

"Torque **τ** = **r** × **F** follows the right-hand rule"

From NOTATION.md:

- **τ** = torque [Physical Quantities] in N⋅m
- **r** = position vector [Physical Quantities]
- **F** = force vector [Physical Quantities] in N
- × = cross product [Cross Product section] — right-hand rule applies

### Example 3: Euler Angle Convention

"Rotate by Euler angles (ψ, θ, φ) in Z-Y-X order"

From NOTATION.md:

- ψ (psi) = yaw [Euler Angles section]
- θ (theta) = pitch [Euler Angles section]
- φ (phi) = roll [Euler Angles section]
- Z-Y-X = intrinsic $Z$–$Y'$–$X''$ / extrinsic $X$–$Y$–$Z$ [Euler Angle Rotation section]
- R = R_Z(ψ) R_Y(θ) R_X(φ) maps body to world [Matrix form]

---

**Last Updated:** 2026-11-13  
**Version:** 1.0  
**Maintained By:** AffineDrift Documentation Team  
**Status:** Authoritative Reference ✓
