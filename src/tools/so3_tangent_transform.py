"""SO(3) chart-change rules for tangent linearisations (#5186)."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

import numpy as np
from numpy.typing import NDArray

type Vec3 = NDArray[np.float64]
type Mat3 = NDArray[np.float64]

# Finite-difference knobs tuned for adjoint checks on random SO(3) samples (#5186).
ADJOINT_FD_DT = 4.0e-3
ADJOINT_FD_EPS = 1.0e-5

# Contract tolerance for "R is in SO(3)" at the so3_log boundary (#5186).
SO3_ORTHOGONALITY_TOL = 1.0e-10
# Below this angle the log uses the series theta / sin(theta) = 1 + theta^2 / 6 + ...
_LOG_SMALL_ANGLE = 1.0e-6
# At or above this angle sin(theta) is no longer a usable divisor; the axis is
# recovered from the symmetric part of R instead.
_LOG_LARGE_ANGLE = np.pi / 2.0


def so3_hat(omega: Vec3) -> Mat3:
    """Map R3 to so(3)."""
    x, y, z = (float(omega[0]), float(omega[1]), float(omega[2]))
    return np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]], dtype=np.float64)


def so3_vee(matrix: Mat3) -> Vec3:
    """Map so(3) to R3."""
    return (
        np.array(
            [matrix[2, 1] - matrix[1, 2], matrix[0, 2] - matrix[2, 0], matrix[1, 0] - matrix[0, 1]]
        )
        / 2.0
    )


def so3_expm(omega: Vec3, dt: float) -> Mat3:
    """Rodrigues exponential for incremental rotation ``exp(hat(omega) dt)``."""
    angle = float(np.linalg.norm(omega) * dt)
    if abs(angle) < 1e-12:
        return np.eye(3, dtype=np.float64) + so3_hat(omega) * dt
    axis = omega / np.linalg.norm(omega)
    hat = so3_hat(axis)
    return cast(
        Mat3,
        np.eye(3, dtype=np.float64) + np.sin(angle) * hat + (1.0 - np.cos(angle)) * (hat @ hat),
    )


def _near_pi_axis(rotation: Mat3, skew_vec: Vec3, sine: float, cosine: float, tol: float) -> Vec3:
    """Unit axis of a rotation whose angle is at or above ``_LOG_LARGE_ANGLE``.

    ``S = (R + R^T) / 2 = cos I + (1 - cos) n n^T`` stays well conditioned at pi, while
    the skew residue ``sin(theta) * n`` does not: it is as small as the caller's
    tolerance on ``R``.  Above that floor the residue carries the principal-branch sign
    and is followed; at or below it the sign is unrecoverable from the matrix, so the
    canonical largest-component rule decides and the result stops depending on how the
    input happened to round.
    """
    outer = (((rotation + rotation.T) / 2.0) - cosine * np.eye(3)) / (1.0 - cosine)
    pivot = int(np.argmax(np.diag(outer)))
    axis = outer[:, pivot] / np.sqrt(outer[pivot, pivot])
    axis = axis / np.linalg.norm(axis)
    canonical_is_negative = axis[int(np.argmax(np.abs(axis)))] < 0.0
    if sine <= tol:
        return cast(Vec3, -axis if canonical_is_negative else axis)
    direction = float(axis @ skew_vec)
    if direction < 0.0 or (direction == 0.0 and canonical_is_negative):
        return cast(Vec3, -axis)
    return cast(Vec3, axis)


def so3_log(rotation: Mat3, tol: float = SO3_ORTHOGONALITY_TOL) -> Vec3:
    """Principal logarithm: ``omega`` in R3 with ``exp(hat(omega)) == rotation``.

    Pre: ``rotation`` is a finite 3x3 matrix with ``max|R^T R - I| <= tol`` and
    ``|det R - 1| <= tol``; otherwise ``ValueError``.
    Post: ``0 <= |omega| <= pi``.  Where ``sin(theta)`` is within ``tol`` the axis sign
    is ambiguous and the component of largest magnitude is chosen non-negative.
    """
    rot = np.asarray(rotation, dtype=np.float64)
    if rot.shape != (3, 3) or not np.all(np.isfinite(rot)):
        raise ValueError("rotation must be a finite 3x3 matrix")
    if float(np.max(np.abs(rot.T @ rot - np.eye(3)))) > tol or abs(np.linalg.det(rot) - 1.0) > tol:
        raise ValueError("rotation must be orthogonal with determinant +1")
    skew_vec = so3_vee(rot)  # = sin(theta) * axis
    sine = float(np.linalg.norm(skew_vec))
    cosine = (float(np.trace(rot)) - 1.0) / 2.0
    angle = float(np.arctan2(sine, cosine))
    if angle < _LOG_SMALL_ANGLE:
        return skew_vec * (1.0 + angle * angle / 6.0)
    if angle < _LOG_LARGE_ANGLE:
        return skew_vec * (angle / sine)
    return angle * _near_pi_axis(rot, skew_vec, sine, cosine, tol)


def propagate_rotation_body(rotation: Mat3, omega_body: Vec3, dt: float) -> Mat3:
    """Advance rotation with body-fixed angular velocity."""
    if dt <= 0.0:
        raise ValueError("dt must be positive")
    return rotation @ so3_expm(omega_body, dt)


def propagate_rotation_spatial(rotation: Mat3, omega_spatial: Vec3, dt: float) -> Mat3:
    """Advance rotation with spatial angular velocity."""
    if dt <= 0.0:
        raise ValueError("dt must be positive")
    return so3_expm(omega_spatial, dt) @ rotation


def numerical_jacobian(
    func: Callable[[Vec3], Vec3],
    point: Vec3,
    eps: float = 1e-7,
) -> Mat3:
    """Central-difference Jacobian for a map R3 -> R3."""
    jac = np.zeros((3, 3), dtype=np.float64)
    base = np.asarray(func(point), dtype=np.float64).reshape(3)
    for axis in range(3):
        step = np.zeros(3, dtype=np.float64)
        step[axis] = eps
        forward = np.asarray(func(point + step), dtype=np.float64).reshape(3)
        backward = np.asarray(func(point - step), dtype=np.float64).reshape(3)
        jac[:, axis] = (forward - backward) / (2.0 * eps)
    _ = base  # anchor evaluation for deterministic call pattern
    return jac


def chart_pushforward_matrix(
    linearisation_x: Mat3,
    transform: Mat3,
    transform_dot: Mat3,
) -> Mat3:
    """Return A_y = (Tdot + T A_x) T^{-1} from the coordinate-change rule."""
    transform_inv = np.linalg.inv(transform)
    return cast(Mat3, (transform_dot + transform @ linearisation_x) @ transform_inv)


def _square_matrix(value: object, name: str, order: int | None = None) -> NDArray[np.float64]:
    """Return a finite square matrix, optionally of a fixed ``order``, or raise ``ValueError``."""
    matrix = np.asarray(value, dtype=np.float64)
    if matrix.ndim != 2 or matrix.shape[0] != matrix.shape[1]:
        raise ValueError(f"{name} must be a square matrix")
    if order is not None and matrix.shape[0] != order:
        raise ValueError(f"{name} must be an {order}x{order} matrix")
    if not np.isfinite(matrix).all():
        raise ValueError(f"{name} must contain only finite entries")
    return matrix


def state_transition_chart_change(
    phi_x: object,
    transform_t: object,
    transform_s: object,
) -> NDArray[np.float64]:
    """Move a finite-interval propagator between charts: ``Phi_y = T_t Phi_x T_s^-1``.

    A propagator is a two-point object, so it carries the chart differential at each
    endpoint and no ``T_dot``; the ``T_dot`` term of :func:`chart_pushforward_matrix` is
    exactly the ``t -> s`` derivative of this rule.

    Pre: ``phi_x`` is a finite square matrix and both chart maps are finite, square, of
    its order and invertible.  A singular differential, such as an Euler pushforward at
    gimbal lock, raises ``ValueError``.
    Post: ``Phi_x(s,s) = I`` gives ``Phi_y(s,s) = I`` to round-off, and the result
    composes over an intermediate time as ``Phi_y(t,r) = Phi_y(t,s) Phi_y(s,r)``.
    """
    flow = _square_matrix(phi_x, "phi_x")
    order = flow.shape[0]
    charts = (
        _square_matrix(transform_t, "transform_t", order),
        _square_matrix(transform_s, "transform_s", order),
    )
    for name, chart in zip(("transform_t", "transform_s"), charts, strict=True):
        if np.linalg.matrix_rank(chart) < order:
            raise ValueError(f"{name} must be an invertible chart differential")
    return (charts[0] @ flow) @ np.linalg.inv(charts[1])


def body_to_spatial_omega(rotation: Mat3, omega_body: Vec3) -> Vec3:
    """Map body-frame angular velocity to spatial coordinates."""
    return rotation @ omega_body


def omega_evolution_jacobian_body(
    rotation: Mat3,
    omega_body: Vec3,
    dt: float,
    eps: float = 1e-7,
) -> Mat3:
    """Finite-difference Jacobian d omega_body^+ / d omega_body for one body step."""

    def step(omega: Vec3) -> Vec3:
        """One body-frame integration step mapped back to body angular rate."""
        rotation_next = propagate_rotation_body(rotation, omega, dt)
        return so3_vee(rotation.T @ rotation_next) / dt

    return numerical_jacobian(step, omega_body, eps=eps)


def omega_evolution_jacobian_spatial(
    rotation: Mat3,
    omega_spatial: Vec3,
    dt: float,
    eps: float = 1e-7,
) -> Mat3:
    """Finite-difference Jacobian d omega_spatial^+ / d omega_spatial for one spatial step."""

    def step(omega: Vec3) -> Vec3:
        """One spatial integration step mapped back to spatial angular rate."""
        rotation_next = propagate_rotation_spatial(rotation, omega, dt)
        return so3_vee(rotation_next @ rotation.T) / dt

    return numerical_jacobian(step, omega_spatial, eps=eps)
