"""SE(3) trivialized variational dynamics (Refs #5186, slice 2).

Featherstone angular-first twists ``xi = [omega, v]`` in R^6 throughout. This module
builds on the merged SO(3)/SE(3) primitives (``src.tools.so3_tangent_transform``,
``src.tools.se3_tangent_transform``, ``src.tools.exponential_coordinates_examples``
and ``src.tools.screw_examples``) and adds the SE(3) left/right Jacobians, their
inverses and the trivialization change rule ``A_y = (T_dot + T A_x) T^{-1}``.

In angular-first order the left Jacobian is block lower triangular::

    J_l(xi) = [[J(omega), 0], [Q(omega, v), J(omega)]] = sum_n ad_xi^n / (n + 1)!

with Barfoot's ``Q`` block (Barfoot, *State Estimation for Robotics*, 2017, eq. 7.86,
permuted from translation-first order). The right Jacobian is ``J_r(xi) = J_l(-xi)``.
Every input breach raises ``ValueError``; nothing is checked with a bare ``assert``.
"""

from __future__ import annotations

import math

import numpy as np
from numpy.typing import NDArray

from src.tools.exponential_coordinates_examples import left_jacobian as so3_left_jacobian
from src.tools.exponential_coordinates_examples import se3_exp, se3_log
from src.tools.screw_examples import adjoint, rigid_transform
from src.tools.se3_tangent_transform import (
    TWIST_SIZE,
    se3_ad_matrix,
    se3_adjoint_and_rate,
    se3_hat,
    se3_vee,
)
from src.tools.so3_tangent_transform import so3_hat

type Vec3 = NDArray[np.float64]
type Vec6 = NDArray[np.float64]
type Mat3 = NDArray[np.float64]
type Mat4 = NDArray[np.float64]
type Mat6 = NDArray[np.float64]

# Below this rotation angle Q uses its Taylor series through theta^6; the closed form
# loses ~eps / theta^5 to cancellation, the series truncation is O(theta^8 / 9!).
Q_SERIES_ANGLE = 0.1
# J(omega) is singular at nonzero full turns; refuse rotation angles this close to 2 pi.
FULL_TURN_MARGIN = 1.0e-6


def _vector(value: object, size: int, name: str) -> NDArray[np.float64]:
    """Return a finite float64 vector of length ``size`` or raise ``ValueError``."""
    array = np.asarray(value, dtype=np.float64)
    if array.shape != (size,) or not np.isfinite(array).all():
        raise ValueError(f"{name} must be a finite vector with {size} components")
    return array


def _twist(xi: object) -> Vec6:
    """Validate an angular-first twist ``[omega, v]``."""
    return _vector(xi, TWIST_SIZE, "twist xi = [omega, v]")


def _matrix(value: object, name: str) -> Mat6:
    """Return a finite ``TWIST_SIZE`` square matrix or raise ``ValueError``."""
    matrix = np.asarray(value, dtype=np.float64)
    if matrix.shape != (TWIST_SIZE, TWIST_SIZE) or not np.isfinite(matrix).all():
        raise ValueError(f"{name} must be a finite {TWIST_SIZE}x{TWIST_SIZE} matrix")
    return matrix


def validate_se3(transform: object) -> Mat4:
    """Return ``transform`` if it is a finite proper rigid transform; else ``ValueError``.

    Pre: 4x4, finite, last row ``[0, 0, 0, 1]``, orthonormal rotation with ``det = +1``.
    """
    return np.asarray(rigid_transform(np.asarray(transform, dtype=np.float64)), dtype=np.float64)


def hat_se3(xi: object) -> Mat4:
    """Map ``[omega, v]`` to its 4x4 ``se(3)`` matrix."""
    return se3_hat(_twist(xi))


def vee_se3(matrix: object) -> Vec6:
    """Map an ``se(3)`` matrix to ``[omega, v]``; non-algebra input raises ``ValueError``."""
    return se3_vee(np.asarray(matrix, dtype=np.float64))


def exp_se3(xi: object) -> Mat4:
    """Group exponential ``exp(hat(xi))``; translation is ``J(omega) v``."""
    return np.asarray(se3_exp(_twist(xi)), dtype=np.float64)


def log_se3(transform: object) -> Vec6:
    """Principal logarithm of a rigid transform (rotation angle in ``[0, pi]``)."""
    return np.asarray(se3_log(validate_se3(transform)), dtype=np.float64)


def adjoint_se3(transform: object) -> Mat6:
    """Angular-first adjoint ``Ad_g = [[R, 0], [hat(p) R, R]]``."""
    return np.asarray(adjoint(validate_se3(transform)), dtype=np.float64)


def ad_se3(xi: object) -> Mat6:
    """Lie-bracket matrix ``ad_xi = [[hat(omega), 0], [hat(v), hat(omega)]]``."""
    return se3_ad_matrix(_twist(xi))


def se3_adjoint_time_derivative(transform: object, xi_body: object) -> Mat6:
    """``d/dt Ad_g = Ad_g ad_xi`` along ``g_dot = g hat(xi_body)``."""
    return se3_adjoint_and_rate(validate_se3(transform), _twist(xi_body))[1]


def _q_coefficients(angle: float) -> tuple[float, float, float]:
    """Return the three angle coefficients of Barfoot's Q block."""
    if angle < Q_SERIES_ANGLE:
        t2 = angle * angle
        t4, t6 = t2 * t2, t2 * t2 * t2
        return (
            1.0 / 6.0 - t2 / 120.0 + t4 / 5040.0 - t6 / 362880.0,
            1.0 / 24.0 - t2 / 720.0 + t4 / 40320.0 - t6 / 3628800.0,
            1.0 / 120.0 - t2 / 2520.0 + t4 / 120960.0 - t6 / 9979200.0,
        )
    sine, cosine = math.sin(angle), math.cos(angle)
    return (
        (angle - sine) / angle**3,
        (angle * angle + 2.0 * cosine - 2.0) / (2.0 * angle**4),
        (2.0 * angle - 3.0 * sine + angle * cosine) / (2.0 * angle**5),
    )


def barfoot_q(omega: object, v: object) -> Mat3:
    """Barfoot's coupling block ``Q(omega, v)`` of the SE(3) left Jacobian."""
    w = _vector(omega, 3, "omega")
    w_hat, v_hat = so3_hat(w), so3_hat(_vector(v, 3, "v"))
    c1, c2, c3 = _q_coefficients(float(np.linalg.norm(w)))
    wv, vw, wvw = w_hat @ v_hat, v_hat @ w_hat, w_hat @ v_hat @ w_hat
    w2 = w_hat @ w_hat
    return np.asarray(
        0.5 * v_hat
        + c1 * (wv + vw + wvw)
        + c2 * (w2 @ v_hat + v_hat @ w2 - 3.0 * wvw)
        + c3 * (wvw @ w_hat + w_hat @ wvw),
        dtype=np.float64,
    )


def _so3_jacobian(omega: Vec3) -> Mat3:
    """SO(3) left Jacobian, refusing the singular nonzero full turns."""
    angle = float(np.linalg.norm(omega))
    if angle > math.pi and abs(math.remainder(angle, 2.0 * math.pi)) < FULL_TURN_MARGIN:
        raise ValueError(f"J(omega) is singular at a full turn (|omega| = {angle:.6g})")
    return np.asarray(so3_left_jacobian(omega), dtype=np.float64)


def left_jacobian_se3(xi: object) -> Mat6:
    """``J_l(xi) = [[J, 0], [Q, J]] = int_0^1 exp(s ad_xi) ds``."""
    value = _twist(xi)
    so3 = _so3_jacobian(value[:3])
    jacobian = np.zeros((TWIST_SIZE, TWIST_SIZE), dtype=np.float64)
    jacobian[:3, :3] = so3
    jacobian[3:, 3:] = so3
    jacobian[3:, :3] = barfoot_q(value[:3], value[3:])
    return jacobian


def left_jacobian_se3_inverse(xi: object) -> Mat6:
    """``J_l^{-1} = [[J^-1, 0], [-J^-1 Q J^-1, J^-1]]`` (block inverse, no 6x6 solve)."""
    value = _twist(xi)
    so3_inv = np.linalg.inv(_so3_jacobian(value[:3]))
    inverse = np.zeros((TWIST_SIZE, TWIST_SIZE), dtype=np.float64)
    inverse[:3, :3] = so3_inv
    inverse[3:, 3:] = so3_inv
    inverse[3:, :3] = -so3_inv @ barfoot_q(value[:3], value[3:]) @ so3_inv
    return inverse


def right_jacobian_se3(xi: object) -> Mat6:
    """``J_r(xi) = J_l(-xi)``."""
    return left_jacobian_se3(-_twist(xi))


def right_jacobian_se3_inverse(xi: object) -> Mat6:
    """``J_r^{-1}(xi) = J_l^{-1}(-xi)``."""
    return left_jacobian_se3_inverse(-_twist(xi))


def transform_se3_variational_matrix(a_body: object, transform: object, xi_body: object) -> Mat6:
    """Move a body-trivialized variational matrix to the spatial trivialization.

    With ``delta_s = Ad_g delta_b`` and ``g_dot = g hat(xi_body)`` the rule
    ``A_y = (T_dot + T A_x) T^{-1}`` reads ``A_s = (Ad_g ad_xi + Ad_g A_b) Ad_g^{-1}``.
    Post: a constant-twist ``A_b = -ad_xi`` maps to the zero matrix.
    """
    a_matrix = _matrix(a_body, "a_body")
    g = validate_se3(transform)
    ad_g = adjoint_se3(g)
    rate = se3_adjoint_time_derivative(g, xi_body)
    ad_g_inverse = adjoint_se3(np.linalg.inv(g))  # Ad_g^{-1} = Ad_{g^{-1}}
    return np.asarray((rate + ad_g @ a_matrix) @ ad_g_inverse, dtype=np.float64)


def transform_se3_state_transition_matrix(phi_body: object, g_t: object, g_s: object) -> Mat6:
    """Move a body-trivialized propagator to the spatial charts at both endpoints.

    ``Phi_s(t,s) = Ad_{g(t)} Phi_b(t,s) Ad_{g(s)}^{-1}``.  The interval has two ends, so
    each carries its own adjoint and no ``Ad_dot`` appears; the rate term belongs to the
    infinitesimal rule in :func:`transform_se3_variational_matrix`, which is the ``t -> s``
    derivative of this one.

    Pre: ``phi_body`` is a finite 6x6 matrix and both poses are in ``SE(3)``.
    Post: a constant-twist ``exp(-ad_xi (t-s))`` maps to the identity, matching ``A_s = 0``.
    """
    phi = _matrix(phi_body, "phi_body")
    ad_t = adjoint_se3(validate_se3(g_t))
    ad_s_inverse = adjoint_se3(np.linalg.inv(validate_se3(g_s)))  # Ad^-1 = Ad_{g^-1}
    return np.asarray((ad_t @ phi) @ ad_s_inverse, dtype=np.float64)
