"""Reconciled FSP/club roll projection, frames, and sign conventions (#5461).

Demonstrated mathematical transforms (separate from unverified external
Nesbit/Jacobs/Kwon pipeline mappings):

1. Functional Swing Plane (FSP) basis ``(e_t, e_p, e_n)``: right-handed
   orthonormal frame with ``e_t`` along the shaft axis, ``e_n`` normal to the
   swing plane, and ``e_p = e_n x e_t`` in-plane; ``(M_shaft, M_out, M_in)``
   project on ``(e_t, e_p, e_n)``. Distinct from the grip-velocity tangent
   frame ``(e_v, e_b, e_k)`` where ``e_v = v_M / |v_M|``.
2. Roll rotation ``R_club<-FSP(phi)`` about the shaft axis ``e_t`` and its
   exact inverse ``R_club<-FSP(phi).T``:

       M_alpha,club(phi) = M_in * cos(phi) + M_out * sin(phi)

   ``Rx(+phi)`` maps components passively; the club axes roll ``+phi`` about
   ``-e_t``, so ``phi = +90 deg`` gives ``(M_s, -M_in, +M_out)``.

   For illustrative inputs ``(M_in = -15.0, M_out = 8.0)``, the signed zero
   crossing is ``phi* = atan2(-M_in, M_out) = +61.93 deg``.
3. Convention reversals are represented by an explicit diagonal axis
   transformation matrix, never a silent sign flip mid-example.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

FloatArray = NDArray[np.float64]

ILLUSTRATIVE_M_IN_PLANE_NM = -15.0
ILLUSTRATIVE_M_OUT_OF_PLANE_NM = 8.0
ILLUSTRATIVE_M_SHAFT_NM = 4.5
_DEGENERACY_TOL = 1e-12


def _require_finite_scalar(value: float, name: str) -> float:
    """Reject booleans and non-finite scalars (DbC precondition)."""
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a real number, not bool")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return number


def _require_vec3(value: NDArray[np.floating] | tuple[float, ...], name: str) -> FloatArray:
    """Validate and copy a finite 3-vector (DbC precondition)."""
    arr = np.asarray(value, dtype=np.float64)
    if arr.shape != (3,) or not bool(np.all(np.isfinite(arr))):
        raise ValueError(f"{name} must be a finite 3-vector, got shape {arr.shape}")
    return arr.copy()


def _unit(vec: FloatArray, name: str) -> FloatArray:
    """Normalize a 3-vector, failing closed on zero length."""
    norm = float(np.linalg.norm(vec))
    if norm <= _DEGENERACY_TOL:
        raise ValueError(f"{name} is degenerate (norm <= {_DEGENERACY_TOL})")
    return vec / norm


def _orthonormal_frame(primary: FloatArray, secondary: FloatArray, label: str) -> FloatArray:
    """Build a right-handed orthonormal 3x3 basis [e1, e2, e3] from two non-collinear vectors."""
    e1 = _unit(primary, f"{label} primary")
    s_unit = _unit(secondary, f"{label} secondary")
    e2_raw = np.asarray(np.cross(s_unit, e1), dtype=np.float64)
    if float(np.linalg.norm(e2_raw)) <= _DEGENERACY_TOL:
        raise ValueError(f"{label} axes are collinear (degenerate frame)")
    e2 = _unit(e2_raw, f"{label} e2")
    e3 = _unit(np.asarray(np.cross(e1, e2), dtype=np.float64), f"{label} e3")
    basis = np.column_stack((e1, e2, e3)).astype(np.float64)
    if abs(float(np.linalg.det(basis)) - 1.0) > 1e-9:
        raise ValueError(f"{label} basis is not right-handed orthonormal")
    return basis


def fsp_basis_from_shaft_and_plane_normal(
    shaft_dir: FloatArray,
    plane_normal: FloatArray,
) -> FloatArray:
    """Construct right-handed orthonormal FSP basis ``[e_t, e_p, e_n]``.

    ``e_t`` points along the shaft axis; ``e_p = (e_n x e_t) / |e_n x e_t|``
    lies in the functional swing plane; ``e_n = e_t x e_p`` completes the triad.
    Fails closed when either vector is zero or when ``shaft_dir || plane_normal``.
    """
    return _orthonormal_frame(
        _require_vec3(shaft_dir, "shaft_dir"),
        _require_vec3(plane_normal, "plane_normal"),
        "FSP",
    )


def velocity_tangent_basis(
    grip_velocity: FloatArray,
    shaft_dir: FloatArray,
) -> FloatArray:
    """Construct right-handed orthonormal velocity-tangent basis ``[e_v, e_b, e_k]``.

    ``e_v = v_M / |v_M|``, ``e_b = (e_t x e_v) / |e_t x e_v|`` (``e_t`` = shaft),
    ``e_k = e_v x e_b``. Separate from the FSP frame: ``e_v`` and ``e_t`` are
    generally non-collinear, so comparison needs an explicit basis transform.
    """
    return _orthonormal_frame(
        _require_vec3(grip_velocity, "grip_velocity"),
        _require_vec3(shaft_dir, "shaft_dir"),
        "velocity-tangent",
    )


def rotation_fsp_to_club_about_shaft(phi_rad: float) -> FloatArray:
    """Return proper orthonormal ``R_club<-FSP(phi)`` for roll about the shaft axis.

    Passive component map ``m_club = R m_fsp`` with ``R = Rx(+phi)``. The club
    axes are the FSP axes rolled by ``+phi`` about ``-e_t`` (right-hand rule),
    hence ``M_alpha = M_in cos(phi) + M_out sin(phi)``; in world coordinates
    the club axes are the columns of ``fsp_basis @ R.T``.
    """
    phi = _require_finite_scalar(phi_rad, "phi_rad")
    cos_phi = math.cos(phi)
    sin_phi = math.sin(phi)
    return np.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, cos_phi, -sin_phi],
            [0.0, sin_phi, cos_phi],
        ],
        dtype=np.float64,
    )


def rotation_club_to_fsp_about_shaft(phi_rad: float) -> FloatArray:
    """Return inverse roll rotation ``R_FSP<-club(phi) = R_club<-FSP(phi)^T``."""
    return rotation_fsp_to_club_about_shaft(phi_rad).T.copy()


def couple_vector_fsp_to_club(
    m_shaft_nm: float,
    m_out_of_plane_nm: float,
    m_in_plane_nm: float,
    phi_rad: float,
) -> tuple[float, float, float]:
    """Map ``(M_shaft, M_out, M_in)_FSP`` to ``(M_gamma, M_beta, M_alpha)_club``."""
    m_fsp = np.array(
        [
            _require_finite_scalar(m_shaft_nm, "m_shaft_nm"),
            _require_finite_scalar(m_out_of_plane_nm, "m_out_of_plane_nm"),
            _require_finite_scalar(m_in_plane_nm, "m_in_plane_nm"),
        ],
        dtype=np.float64,
    )
    m_club = rotation_fsp_to_club_about_shaft(phi_rad) @ m_fsp
    return float(m_club[0]), float(m_club[1]), float(m_club[2])


def couple_vector_club_to_fsp(
    m_gamma_nm: float,
    m_beta_nm: float,
    m_alpha_nm: float,
    phi_rad: float,
) -> tuple[float, float, float]:
    """Map ``(M_gamma, M_beta, M_alpha)_club`` back to ``(M_shaft, M_out, M_in)_FSP``."""
    m_club = np.array(
        [
            _require_finite_scalar(m_gamma_nm, "m_gamma_nm"),
            _require_finite_scalar(m_beta_nm, "m_beta_nm"),
            _require_finite_scalar(m_alpha_nm, "m_alpha_nm"),
        ],
        dtype=np.float64,
    )
    m_fsp = rotation_club_to_fsp_about_shaft(phi_rad) @ m_club
    return float(m_fsp[0]), float(m_fsp[1]), float(m_fsp[2])


def alpha_couple_in_club_frame(
    m_in_plane_nm: float,
    m_out_of_plane_nm: float,
    phi_rad: float,
) -> float:
    """Return ``M_alpha,club(phi) = M_in * cos(phi) + M_out * sin(phi)``."""
    m_in = _require_finite_scalar(m_in_plane_nm, "m_in_plane_nm")
    m_out = _require_finite_scalar(m_out_of_plane_nm, "m_out_of_plane_nm")
    phi = _require_finite_scalar(phi_rad, "phi_rad")
    return m_in * math.cos(phi) + m_out * math.sin(phi)


def illustrative_alpha_zero_crossing_deg(
    m_in_plane_nm: float,
    m_out_of_plane_nm: float,
) -> float:
    """Roll angle (deg) where ``M_alpha,club(phi) = 0`` for non-zero planar couple."""
    m_in = _require_finite_scalar(m_in_plane_nm, "m_in_plane_nm")
    m_out = _require_finite_scalar(m_out_of_plane_nm, "m_out_of_plane_nm")
    if math.hypot(m_in, m_out) <= _DEGENERACY_TOL:
        raise ValueError("zero-crossing angle is undefined when both planar components are zero")
    return math.degrees(math.atan2(-m_in, m_out))


def couple_spatial_norm_nm(
    m_shaft_nm: float,
    m_out_of_plane_nm: float,
    m_in_plane_nm: float,
) -> float:
    """Frame-invariant Euclidean norm of the spatial couple vector."""
    m_s = _require_finite_scalar(m_shaft_nm, "m_shaft_nm")
    m_o = _require_finite_scalar(m_out_of_plane_nm, "m_out_of_plane_nm")
    m_i = _require_finite_scalar(m_in_plane_nm, "m_in_plane_nm")
    return math.sqrt(m_s**2 + m_o**2 + m_i**2)


def convention_reversal_transform(
    *,
    flip_shaft: bool,
    flip_out_of_plane: bool,
    flip_in_plane: bool,
    allow_improper: bool = False,
) -> FloatArray:
    """Return explicit diagonal axis-sign matrix for a declared convention reversal.

    An odd number of flips gives ``det -1``: the frame changes handedness and an
    axial (couple) vector gains an extra overall sign, so such improper
    reversals raise ``ValueError`` unless ``allow_improper`` declares them.
    """
    flips = (flip_shaft, flip_out_of_plane, flip_in_plane)
    if sum(flips) % 2 == 1 and not allow_improper:
        raise ValueError(
            "improper convention reversal (det -1) flips frame handedness; "
            "pass allow_improper=True to declare it"
        )
    signs = [-1.0 if flip else 1.0 for flip in flips]
    return np.diag(np.array(signs, dtype=np.float64))
