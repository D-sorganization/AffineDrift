"""Rotation-vector, angle wrap/unwrap, and quaternion hemisphere continuity (Refs #5408).

Extends the strict kernel in ``so3_representations`` (slice 1) by delegation: every
rotation matrix is SO(3)-validated there and every quaternion is unit-validated there,
so this module adds only the axis-angle (rotation-vector / exponential-map) conversions,
the ``(-pi, pi]`` wrap/unwrap contract, and hemisphere sign continuity for quaternion
sequences (double cover ``q ~ -q``). Deterministic float64; bool/complex/non-finite and
wrong-shape inputs are rejected fail-closed with ``ValueError``.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

from src.affine_control.so3_representations import (
    quat_to_rotmat,
    validate_so3,
    validate_unit_quat,
)

type Array = NDArray[np.float64]

SMALL_ANGLE = 1e-8  # below this, theta/sin(theta) is evaluated by its Taylor series
PI_NEAR = 1e-6  # within this of pi, the axis comes from the symmetric part (R+I)/2
TWO_PI = 2.0 * math.pi
_REJECTED_KINDS = frozenset({"b", "c", "O", "U", "S"})


def _float_array(value: object, name: str) -> Array:
    """Coerce to a finite float64 array; reject bool/complex/object/str fail-closed."""
    raw = np.asarray(value)
    if raw.dtype.kind in _REJECTED_KINDS:
        raise ValueError(f"{name} must be a real float64 array, got dtype kind {raw.dtype.kind!r}")
    array = np.array(raw, dtype=np.float64, copy=True)
    if not bool(np.isfinite(array).all()):
        raise ValueError(f"{name} must be finite")
    return array


def _require(condition: bool, message: str) -> None:
    """Fail-closed DbC postcondition."""
    if not condition:
        raise AssertionError(message)


def _vee(skew: Array) -> Array:
    """Vector of a skew-symmetric matrix: [S32, S13, S21] for [omega]_x."""
    return np.array([skew[2, 1], skew[0, 2], skew[1, 0]], dtype=np.float64)


def rotvec_to_rotmat(vec: object) -> Array:
    """Map a rotation vector ``theta * axis`` (``|vec| <= pi`` canonical) to SO(3).

    Delegates to ``quat_to_rotmat`` so the axis-angle algebra stays in the canonical
    Volume 0 listing. ``|vec| > pi`` wraps through the axis-angle form (same rotation),
    but callers should prefer the canonical ``rotmat_to_rotvec`` output.
    """
    vector = _float_array(vec, "rotation vector")
    if vector.shape != (3,):
        raise ValueError(f"rotation vector must have shape (3,), got {vector.shape}")
    theta = float(np.linalg.norm(vector))
    if theta == 0.0:
        return np.eye(3, dtype=np.float64)
    unit_axis = vector / theta
    half = 0.5 * theta
    quat = np.array([math.cos(half), *(math.sin(half) * unit_axis)], dtype=np.float64)
    return quat_to_rotmat(quat)


def rotmat_to_rotvec(matrix: object) -> Array:
    """Map SO(3) to its canonical rotation vector with norm in ``[0, pi]``.

    Near ``pi`` the skew part vanishes, so the axis is read from the symmetric part
    ``(R + I) / 2 = axis axis^T`` and sign-canonicalised by making the
    largest-magnitude component positive (the ``q ~ -q`` tie-break at the hemisphere
    boundary).
    """
    rotation = validate_so3(matrix)
    cos_theta = float(np.clip((np.trace(rotation) - 1.0) / 2.0, -1.0, 1.0))
    theta = math.acos(cos_theta)
    if theta < SMALL_ANGLE:
        scale = 1.0 + theta * theta / 6.0  # theta/sin(theta) Taylor, O(theta^4) error
        vector = 0.5 * scale * _vee(rotation - rotation.T)
    elif math.pi - theta < PI_NEAR:
        symmetric = 0.5 * (rotation + np.eye(3))
        column = int(np.argmax(np.linalg.norm(symmetric, axis=0)))
        axis = symmetric[:, column]
        norm = float(np.linalg.norm(axis))
        _require(norm > 0.0, "degenerate axis extraction at pi")
        axis = axis / norm
        pivot = int(np.argmax(np.abs(axis)))
        if axis[pivot] < 0.0:
            axis = -axis
        vector = theta * axis
    else:
        vector = (theta / (2.0 * math.sin(theta))) * _vee(rotation - rotation.T)
    _require(float(np.linalg.norm(vector)) <= math.pi * (1.0 + 1e-12), "rotvec norm exceeds pi")
    return np.array(vector, dtype=np.float64)


def wrap_angle(angle: object) -> float:
    """Wrap one finite angle (rad) to the canonical interval ``(-pi, pi]``."""
    if isinstance(angle, bool) or isinstance(angle, np.bool_):
        raise ValueError("angle must be a real number, got bool")
    value = _float_array(angle, "angle")
    if value.shape != ():
        raise ValueError(f"angle must be scalar, got shape {value.shape}")
    scalar = float(value)
    return math.pi - ((math.pi - scalar) % TWO_PI)


def unwrap_angles(sequence: object, discontinuity: float = math.pi) -> Array:
    """Unwrap a 1-D angle sequence (rad), removing jumps larger than ``discontinuity``.

    ``discontinuity`` must be a plain finite float in ``(0, pi]`` (default ``pi``, the
    standard +/-180 deg wrap). The output is a continuous representative congruent to
    the input modulo ``2*pi`` at every sample.
    """
    if isinstance(discontinuity, bool) or not isinstance(discontinuity, float):
        raise ValueError("discontinuity must be a plain float in (0, pi]")
    if not math.isfinite(discontinuity) or not 0.0 < discontinuity <= math.pi:
        raise ValueError(f"discontinuity must lie in (0, pi], got {discontinuity!r}")
    angles = _float_array(sequence, "angle sequence")
    if angles.ndim != 1 or angles.size == 0:
        raise ValueError(f"angle sequence must be a non-empty 1-D array, got shape {angles.shape}")
    steps = np.diff(angles)
    corrected = (steps + discontinuity) % (2.0 * discontinuity) - discontinuity
    out = np.empty_like(angles)
    out[0] = angles[0]
    np.cumsum(corrected, out=out[1:])
    out[1:] += angles[0]
    return out


def ensure_quat_continuity(quats: object) -> Array:
    """Flip signs in a quaternion sequence so consecutive dots are ``>= 0``.

    Each row must be a unit quaternion (REQ-5408-01, delegated). Only the relative
    sign is fixed: the first row, and hence the input array, is never mutated, and a
    single-row sequence passes through unchanged.
    """
    raw = _float_array(quats, "quaternion sequence")
    if raw.ndim != 2 or raw.shape[1] != 4 or raw.shape[0] < 1:
        raise ValueError(f"quaternion sequence must have shape (N, 4), N >= 1, got {raw.shape}")
    out = np.array([validate_unit_quat(row) for row in raw], dtype=np.float64)
    for index in range(1, out.shape[0]):
        if float(np.dot(out[index - 1], out[index])) < 0.0:
            out[index] = -out[index]
    return out
