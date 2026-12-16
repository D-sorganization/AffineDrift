# Alpha War v1: Reconciled Roll Projection, Bases, and Sign Conventions (#5461)

## 1. Orthonormal Frames and Degeneracies

- **Functional Swing Plane (FSP) frame `(e_t, e_p, e_n)`**: right-handed
  orthonormal basis with `e_t` along the shaft axis, `e_p = (e_n x e_t) / |e_n x e_t|`
  in-plane, and `e_n = e_t x e_p` normal to the swing plane. Degenerate when
  `shaft_dir` or `plane_normal` has zero norm or when `shaft_dir || plane_normal`.
- **Grip-velocity tangent frame `(e_v, e_b, e_k)`**: separate right-handed
  orthonormal basis with `e_v = v_M / |v_M|`. `e_t` (shaft axis) and `e_v`
  (grip-velocity tangent) are distinct vectors; equating them breaks
  orthonormality with `e_p` and invalidates rotation-matrix transforms.

## 2. Single Roll Rotation and Zero Crossing

`R_club<-FSP(phi)` rotates about the shaft axis `e_t`, with exact inverse
`R_FSP<-club(phi) = R_club<-FSP(phi)^T`:

- `M_alpha,club(phi) = M_in * cos(phi) + M_out * sin(phi)`
- Zero crossing: `phi* = atan2(-M_in, M_out)`
- For illustrative inputs `(M_in = -15.0 N·m, M_out = 8.0 N·m)`:
  `phi* = +61.93 deg`, where `M_alpha,club(phi*) = 0`.

## 3. Convention Reversals and Body-Axis Projections

- Any sign-convention reversal must be stated as an explicit axis
  transformation (`convention_reversal_transform`), never by flipping a sign
  mid-example.
- Body-axis projections (such as `M_alpha,club`) are valid physical quantities;
  they become misleading only when compared across studies under mismatched
  definitions.

## 4. Scope Boundary

The algebraic transforms in `src/alpha_war/roll_projection.py` are
demonstrated mathematical identities. Mappings to external Nesbit, Jacobs, or
Kwon analysis pipelines remain unverified and are kept separate from these
orthonormal frame transforms.
