"""Strict rotation-representation kernel for measured golf-swing motion (Refs #5408, slice 1).

Notation lock (NOTATION.md): scalar-first Hamilton quaternions ``q = [q_w, q_x, q_y, q_z]^T``
on ``S^3`` and the active body-to-space map ``r_s = R_sb r_b``; the passive convention returns
the exact transpose ``R_sb^T = R_sb^{-1}``. The algebra is delegated to the canonical Volume 0
listing (``quaternion_demo``) that the book already typesets and pins with its own tests; this
module wraps it with the fail-closed contracts a measurement pipeline needs:

* REQ-5408-01: unit-norm quaternions, ``abs(norm(q) - 1) <= UNIT_QUAT_TOLERANCE``;
* REQ-5408-02: ``SO(3)`` membership, ``norm(R^T R - I)_F <= SO3_TOLERANCE`` and ``det(R) = +1``
  with improper reflections rejected;
* ENS-5408-01: gimbal-lock guard near pitch = +/-90 deg for the intrinsic Cardan Z-Y'-X''
  sequence (``R[2, 0] = -sin(theta)``);
* INV-5408-01: active/passive sign-convention lock (exact transpose parity).

Deterministic ``float64`` only: bool and complex dtypes are rejected before coercion, every
input breach raises ``ValueError`` (or ``GimbalLockError``), and every output drift past the
stated tolerance raises ``AssertionError`` rather than silently normalizing.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

from articles.The_Geometry_of_Motion.Volume_0.code import quaternion_demo

type Array = NDArray[np.float64]

UNIT_QUAT_TOLERANCE = 1e-12  # REQ-5408-01: |norm(q) - 1| bound for accepted quaternions.
SO3_TOLERANCE = 1e-12  # REQ-5408-02: orthogonality and determinant bounds.
DEFAULT_GIMBAL_TOLERANCE = 1e-7  # ENS-5408-01: |cos(theta)| below this counts as lock.
CONVENTIONS = ("active", "passive")  # INV-5408-01: the only accepted sign conventions.
_REJECTED_KINDS = frozenset({"b", "c", "O", "U", "S"})
_X_AXIS = np.array([1.0, 0.0, 0.0])
_Y_AXIS = np.array([0.0, 1.0, 0.0])
_Z_AXIS = np.array([0.0, 0.0, 1.0])


class GimbalLockError(ValueError):
    """Raised in strict mode when a Cardan extraction sits in the gimbal-lock neighbourhood."""


def _float_array(value: object, shape: tuple[int, ...], name: str) -> Array:
    """Coerce a real, finite float64 array of exactly ``shape``; reject bool/complex fail-closed."""
    raw = np.asarray(value)
    if raw.dtype.kind in _REJECTED_KINDS:
        raise ValueError(f"{name} must be a real float64 array, got dtype kind {raw.dtype.kind!r}")
    array = np.array(raw, dtype=np.float64, copy=True)
    if array.shape != shape or not bool(np.isfinite(array).all()):
        raise ValueError(f"{name} must be a finite float64 array with shape {shape}")
    return array


def _angle(value: object, name: str) -> float:
    """Return one finite radian measure, rejecting bool/complex/non-finite values."""
    return float(_float_array(value, (), name))


def _passive_requested(convention: str) -> bool:
    """Return True for the passive convention, False for active; unknown names raise."""
    if convention == "active":
        return False
    if convention == "passive":
        return True
    raise ValueError(f"convention must be one of {CONVENTIONS}, got {convention!r}")


def _require(condition: bool, message: str) -> None:
    """Fail-closed DbC postcondition that survives ``python -O`` (unlike ``assert``)."""
    if not condition:
        raise AssertionError(message)


def _assert_so3(matrix: Array) -> None:
    """Internal invariant for generated rotations (postcondition, not input validation)."""
    drift = float(np.linalg.norm(matrix.T @ matrix - np.eye(3), ord="fro"))
    _require(drift <= SO3_TOLERANCE, f"SO(3) postcondition drift {drift:.3e} > {SO3_TOLERANCE:.0e}")
    determinant = float(np.linalg.det(matrix))
    _require(
        abs(determinant - 1.0) <= SO3_TOLERANCE,
        f"SO(3) postcondition det drift {determinant - 1.0:.3e} > {SO3_TOLERANCE:.0e}",
    )


def _require_unit_norm(vector: Array) -> None:
    """Postcondition: a generated quaternion lies on S^3 within REQ-5408-01."""
    drift = abs(float(np.linalg.norm(vector)) - 1.0)
    _require(drift <= UNIT_QUAT_TOLERANCE, f"unit-quat postcondition drift {drift:.3e}")


def validate_unit_quat(q: object) -> Array:
    """Check REQ-5408-01 and return ``q`` as a float64 4-vector.

    Args:
        q: candidate scalar-first Hamilton quaternion ``[q_w, q_x, q_y, q_z]``.

    Returns:
        The validated quaternion as ``np.float64`` shape ``(4,)``.

    Raises:
        ValueError: bool/complex dtype, wrong shape, non-finite entry, or
            ``abs(norm(q) - 1) > UNIT_QUAT_TOLERANCE``.
    """
    vector = _float_array(q, (4,), "quaternion")
    drift = abs(float(np.linalg.norm(vector)) - 1.0)
    if drift > UNIT_QUAT_TOLERANCE:
        raise ValueError(
            f"quaternion must lie on S^3: |norm(q) - 1| = {drift:.3e} > {UNIT_QUAT_TOLERANCE:.0e}"
        )
    return vector


def validate_so3(matrix: object) -> Array:
    """Check REQ-5408-02 and return ``matrix`` as a float64 3x3 array.

    Args:
        matrix: candidate rotation matrix.

    Returns:
        The validated matrix as ``np.float64`` shape ``(3, 3)``.

    Raises:
        ValueError: bool/complex dtype, wrong shape, non-finite entry,
            ``norm(R^T R - I)_F > SO3_TOLERANCE``, or improper (det = -1) input.
    """
    array = _float_array(matrix, (3, 3), "rotation matrix")
    orthogonality = float(np.linalg.norm(array.T @ array - np.eye(3), ord="fro"))
    if orthogonality > SO3_TOLERANCE:
        raise ValueError(
            f"matrix must be orthogonal: norm(R^T R - I)_F = {orthogonality:.3e} "
            f"> {SO3_TOLERANCE:.0e}"
        )
    determinant = float(np.linalg.det(array))
    if abs(determinant - 1.0) > SO3_TOLERANCE:
        raise ValueError(
            f"matrix must have det(R) = +1, reflections rejected, got {determinant:.3f}"
        )
    return array


def quat_to_rotmat(q: object, convention: str = "active") -> Array:
    """Map a unit quaternion to its rotation matrix under INV-5408-01.

    Args:
        q: scalar-first Hamilton quaternion on ``S^3``.
        convention: ``"active"`` returns ``R_sb``; ``"passive"`` returns ``R_sb^T``.

    Returns:
        The rotation matrix (active) or its exact transpose (passive).

    Raises:
        ValueError: on any quaternion or convention breach (REQ-5408-01).
    """
    unit = validate_unit_quat(q)
    passive = _passive_requested(convention)
    matrix = quaternion_demo.to_matrix(unit)
    _assert_so3(matrix)
    return matrix.T if passive else matrix


def rotmat_to_quat(matrix: object) -> Array:
    """Map an ``SO(3)`` matrix to the unit quaternion with nonnegative scalar part.

    Args:
        matrix: proper rotation matrix (active convention).

    Returns:
        A float64 4-vector with ``abs(norm(q) - 1) <= UNIT_QUAT_TOLERANCE``.

    Raises:
        ValueError: when the input is not in ``SO(3)`` (REQ-5408-02).
    """
    array = validate_so3(matrix)
    quaternion = np.array(quaternion_demo.from_matrix(array), dtype=np.float64, copy=True)
    # Canonical hemisphere (double cover q ~ -q): the delegate only guarantees its largest
    # pivot is nonnegative, so flip to q_w >= 0, tie-broken by the first nonzero vector part.
    pivot = (
        quaternion[0] if quaternion[0] != 0.0 else quaternion[int(np.flatnonzero(quaternion)[0])]
    )
    if pivot < 0.0:
        quaternion = -quaternion
    _require_unit_norm(quaternion)
    return quaternion


def quat_multiply(left: object, right: object) -> Array:
    """Hamilton product ``left (x) right`` (applies ``right`` first) for unit quaternions.

    ``R(left (x) right) = R(left) @ R(right)`` under the active convention, pinning the
    homomorphism the Volume 0 chapter derives.

    Args:
        left: scalar-first unit quaternion applied second.
        right: scalar-first unit quaternion applied first.

    Returns:
        The unit product quaternion as a float64 4-vector.

    Raises:
        ValueError: when either input breaches REQ-5408-01.
    """
    first = validate_unit_quat(left)
    second = validate_unit_quat(right)
    product = quaternion_demo.hamilton_product(first, second)
    _require_unit_norm(product)
    return product


def _axis_rotation(axis: Array, angle: float) -> Array:
    """Active rotation by ``angle`` about a fixed unit axis, via the canonical listing."""
    matrix = quaternion_demo.to_matrix(quaternion_demo.from_axis_angle(axis, angle))
    _assert_so3(matrix)
    return matrix


def zyx_to_rotmat(psi: float, theta: float, phi: float, convention: str = "active") -> Array:
    """Compose the intrinsic Cardan Z-Y'-X'' sequence yaw-pitch-roll into a rotation.

    ``R = Rz(psi) Ry(theta) Rx(phi)`` (active), so ``R[2, 0] = -sin(theta)``; the passive
    convention returns the exact transpose (INV-5408-01).

    Args:
        psi: yaw about space z (rad, right-hand rule for the active convention).
        theta: pitch about the once-rotated y' (rad).
        phi: roll about the twice-rotated x'' (rad).
        convention: ``"active"`` or ``"passive"``.

    Returns:
        The composed rotation (or its transpose when passive).

    Raises:
        ValueError: on non-finite angles or an unknown convention.
    """
    yaw = _angle(psi, "psi (yaw)")
    pitch = _angle(theta, "theta (pitch)")
    roll = _angle(phi, "phi (roll)")
    passive = _passive_requested(convention)
    matrix = (
        _axis_rotation(_Z_AXIS, yaw)
        @ _axis_rotation(_Y_AXIS, pitch)
        @ _axis_rotation(_X_AXIS, roll)
    )
    _assert_so3(matrix)
    return matrix.T if passive else matrix


def rotmat_to_zyx(
    matrix: object,
    gimbal_tol: float = DEFAULT_GIMBAL_TOLERANCE,
    strict: bool = True,
) -> tuple[tuple[float, float, float], bool]:
    """Extract the intrinsic Cardan Z-Y'-X'' angles with the ENS-5408-01 lock guard.

    Args:
        matrix: proper rotation matrix in the active convention (REQ-5408-02 checked first).
        gimbal_tol: singularity threshold on ``abs(cos(theta))``, must lie in ``(0, 1)``.
        strict: plain ``bool``; raise ``GimbalLockError`` near lock, otherwise fold the
            ambiguity by setting ``phi = 0`` and
            ``psi = atan2(-R[0, 1], R[1, 1])``. That single expression is exact at both
            poles: ``-R[0, 1] = sin(psi - sign(sin(theta)) * phi)`` and
            ``R[1, 1] = cos(psi - sign(sin(theta)) * phi)`` there, i.e. it recovers
            ``psi - phi`` at ``theta = +pi/2`` and ``psi + phi`` at ``theta = -pi/2``.

    Returns:
        A pair ``((psi, theta, phi), is_singular)`` with radians and a plain bool, where
        ``theta`` lies in ``[-pi/2, pi/2]``. At an exact pole reconstruction is exact to
        machine precision; inside the lock neighbourhood (``strict=False``) the folded
        reconstruction error is ``O(gimbal_tol)``.

    Raises:
        TypeError: when ``strict`` is not a plain ``bool``.
        ValueError: on non-SO(3) input or a ``gimbal_tol`` outside ``(0, 1)``.
        GimbalLockError: when ``strict`` and ``abs(cos(theta)) < gimbal_tol``.
    """
    if type(strict) is not bool:
        raise TypeError(f"strict must be a plain bool, got {type(strict).__name__}")
    array = validate_so3(matrix)
    tolerance = _angle(gimbal_tol, "gimbal_tol")
    if not 0.0 < tolerance < 1.0:
        raise ValueError(f"gimbal_tol must lie in (0, 1), got {tolerance:.3e}")
    sin_theta = -float(array[2, 0])
    cos_theta = math.hypot(float(array[2, 1]), float(array[2, 2]))
    singular = cos_theta < tolerance
    theta = math.atan2(sin_theta, cos_theta)
    if singular:
        if strict:
            raise GimbalLockError(
                f"Cardan Z-Y'-X'' extraction is singular near pitch = +/-90 deg: "
                f"abs(cos(theta)) = {cos_theta:.3e} < gimbal_tol = {tolerance:.3e}; "
                f"yaw and roll are only recoverable as psi -/+ phi (use strict=False)"
            )
        psi = math.atan2(-float(array[0, 1]), float(array[1, 1]))
        phi = 0.0
    else:
        psi = math.atan2(float(array[1, 0]), float(array[0, 0]))
        phi = math.atan2(float(array[2, 1]), float(array[2, 2]))
    return (psi, theta, phi), singular
