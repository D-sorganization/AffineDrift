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
from collections.abc import Iterable, Iterator, Mapping
from collections.abc import Set as AbstractSet

import numpy as np
from numpy.typing import NDArray

from src.affine_control.so3_representations import (
    quat_to_rotmat,
    validate_so3,
    validate_unit_quat,
)

type Array = NDArray[np.float64]

SMALL_ANGLE = 1e-8  # below this, theta/sin(theta) is evaluated by its Taylor series
PI_SIGN_TOL = 1e-13  # below this sin(theta), the skew part cannot fix the axis sign
TWO_PI = 2.0 * math.pi
_ALLOWED_KINDS = frozenset({"i", "u", "f"})
_MAX_SEQUENCE_DEPTH = 16
_REJECTED_TYPES = (str, bytes, bytearray, memoryview, Mapping, AbstractSet, Iterator)


def _reject_nested_bool_and_invalid(
    value: object,
    name: str,
    *,
    _depth: int = 0,
    _seen: set[int] | None = None,
) -> None:
    """Recursively reject bool, non-real dtypes, strings, and cyclic containers."""
    if isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must contain real numbers, not bool")
    if isinstance(value, (np.generic, np.ndarray)):
        if value.dtype.kind not in _ALLOWED_KINDS:
            raise ValueError(f"{name} must have a real numeric dtype, got {value.dtype}")
        return
    if isinstance(value, _REJECTED_TYPES):
        raise ValueError(
            f"{name} must be a real numeric scalar or array-like, got {type(value).__name__}"
        )
    if isinstance(value, range):
        return
    if isinstance(value, Iterable):
        if _depth >= _MAX_SEQUENCE_DEPTH:
            raise ValueError(f"{name} exceeds maximum nesting depth ({_MAX_SEQUENCE_DEPTH})")
        seen = set() if _seen is None else _seen
        obj_id = id(value)
        if obj_id in seen:
            raise ValueError(f"{name} contains a cyclic container reference")
        seen.add(obj_id)
        try:
            for item in value:
                _reject_nested_bool_and_invalid(item, name, _depth=_depth + 1, _seen=seen)
        finally:
            seen.remove(obj_id)


def _float_array(value: object, name: str) -> Array:
    """Coerce to a finite float64 array; reject bool/non-real/cyclic fail-closed."""
    _reject_nested_bool_and_invalid(value, name)
    try:
        raw = np.asarray(value)
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise ValueError(f"{name} could not be converted to a numeric array") from exc
    if raw.dtype.kind not in _ALLOWED_KINDS:
        raise ValueError(f"{name} must have a real numeric dtype, got {raw.dtype}")
    try:
        array = np.array(raw, dtype=np.float64, copy=True)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{name} could not be converted to float64") from exc
    if not bool(np.isfinite(array).all()):
        raise ValueError(f"{name} must contain only finite real values")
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


def _canonical_sign(axis: Array) -> Array:
    """At ``theta == pi`` make the first nonzero component positive (slice-1 tie-break)."""
    nonzero = np.flatnonzero(np.abs(axis) > 1e-9)
    _require(nonzero.size > 0, "degenerate axis extraction at pi")
    return -axis if axis[int(nonzero[0])] < 0.0 else axis


def rotmat_to_rotvec(matrix: object) -> Array:
    """Map SO(3) to its canonical rotation vector with norm in ``[0, pi]``.

    ``theta = atan2(|vee(R - R^T)| / 2, (tr R - 1) / 2)`` is well conditioned over the
    whole range (``acos`` loses half the digits near ``pi``). For ``theta > pi/2`` the
    axis magnitude is read from the symmetric part ``u u^T = ((R + R^T)/2 - c I)/(1 - c)``
    and its sign from the skew part whenever ``sin(theta)`` is resolvable; only at
    ``theta == pi`` (to ``PI_SIGN_TOL``) is the first nonzero component made positive,
    the ``q ~ -q`` tie-break shared with ``so3_representations.rotmat_to_quat``.

    Postcondition: ``0 <= |result| <= pi`` and ``rotvec_to_rotmat(result) == R``.
    """
    rotation = validate_so3(matrix)
    vee = _vee(rotation - rotation.T)  # = 2 sin(theta) axis
    sin_theta = 0.5 * float(np.linalg.norm(vee))
    cos_theta = 0.5 * (float(np.trace(rotation)) - 1.0)
    theta = math.atan2(sin_theta, cos_theta)
    if theta < SMALL_ANGLE:
        scale = 1.0 + theta * theta / 6.0  # theta/sin(theta) Taylor, O(theta^4) error
        vector = 0.5 * scale * vee
    elif cos_theta >= 0.0:
        vector = (theta / sin_theta) * (0.5 * vee)
    else:
        outer = (0.5 * (rotation + rotation.T) - cos_theta * np.eye(3)) / (1.0 - cos_theta)
        column = int(np.argmax(np.diag(outer)))
        axis = outer[:, column]
        norm = float(np.linalg.norm(axis))
        _require(norm > 0.0, "degenerate axis extraction near pi")
        axis = axis / norm
        alignment = float(np.dot(axis, vee))
        if sin_theta > PI_SIGN_TOL and alignment != 0.0:
            axis = axis if alignment > 0.0 else -axis
        else:
            axis = _canonical_sign(axis)
        vector = theta * axis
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
    wrapped = math.pi - ((math.pi - scalar) % TWO_PI)
    if wrapped <= -math.pi:  # float ``%`` can round up to exactly 2*pi
        wrapped = math.pi
    _require(-math.pi < wrapped <= math.pi, "wrapped angle outside (-pi, pi]")
    return wrapped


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
    with np.errstate(over="ignore", invalid="ignore"):
        steps = np.diff(angles)
        if not bool(np.isfinite(steps).all()):
            raise ValueError("sequence step differences must be finite in float64")
        reduced = (steps + math.pi) % TWO_PI - math.pi  # whole turns of 2*pi, never 2*disc
        reduced[(reduced == -math.pi) & (steps > 0.0)] = math.pi  # +pi step stays +pi
        correction = reduced - steps
        correction[np.abs(steps) < discontinuity] = 0.0
        out = angles.copy()
        out[1:] += np.cumsum(correction)  # add to the samples: untouched ones stay bit-exact
    if not bool(np.isfinite(out).all()):
        raise ValueError("unwrapped angles overflowed finite float64")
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
