"""SE(3) hat, vee and adjoint-rate operators for tangent linearisations (#5186).

Angular-first twists ``(omega, v)`` match the spatial-vector convention of
``NOTATION.md`` and :mod:`src.tools.screw_examples`.
"""

from __future__ import annotations

from typing import cast

import numpy as np
from numpy.typing import NDArray

from src.affine_control.dynamics import skew
from src.tools.screw_examples import adjoint
from src.tools.so3_tangent_transform import so3_vee

type Vec6 = NDArray[np.float64]
type Mat4 = NDArray[np.float64]
type Mat6 = NDArray[np.float64]

TWIST_SIZE = 6
HOMOGENEOUS_SIZE = 4
# Contract tolerance for "M is in se(3)" at the se3_vee boundary (#5186).
SE3_ALGEBRA_TOL = 1.0e-10


def _finite_twist(twist: Vec6) -> Vec6:
    """Require a single finite six-vector."""
    value = np.asarray(twist, dtype=np.float64)
    if value.shape != (TWIST_SIZE,) or not np.isfinite(value).all():
        raise ValueError(f"twist must have {TWIST_SIZE} finite components")
    return value


def se3_hat(twist: Vec6) -> Mat4:
    """Map an angular-first twist ``(omega, v)`` to ``se(3)``."""
    value = _finite_twist(twist)
    matrix = np.zeros((HOMOGENEOUS_SIZE, HOMOGENEOUS_SIZE), dtype=np.float64)
    matrix[:3, :3] = skew(value[:3])
    matrix[:3, 3] = value[3:]
    return matrix


def se3_vee(matrix: Mat4, tol: float = SE3_ALGEBRA_TOL) -> Vec6:
    """Map ``se(3)`` to an angular-first twist ``(omega, v)``.

    Pre: ``matrix`` is finite with a zero last row and a skew-symmetric
    rotational block to within ``tol``; otherwise ``ValueError``.
    """
    value = np.asarray(matrix, dtype=np.float64)
    if value.shape != (HOMOGENEOUS_SIZE, HOMOGENEOUS_SIZE) or not np.isfinite(value).all():
        raise ValueError("matrix must be a finite 4 by 4 matrix")
    if not np.allclose(value[3], 0.0, rtol=0.0, atol=tol):
        raise ValueError("se(3) matrix must have a zero last row")
    if not np.allclose(value[:3, :3] + value[:3, :3].T, 0.0, rtol=0.0, atol=tol):
        raise ValueError("rotational block must be skew symmetric")
    return cast(Vec6, np.r_[so3_vee(value[:3, :3]), value[:3, 3]])


def se3_ad_matrix(twist: Vec6) -> Mat6:
    """Return the Lie bracket matrix ``ad_xi`` for an angular-first twist.

    ``ad_xi`` is block lower triangular for ``(omega, v)``::

        ad_xi = [[hat(omega), 0], [hat(v), hat(omega)]]

    so that ``ad_xi @ eta`` is the twist bracket ``[xi, eta]``.
    """
    value = _finite_twist(twist)
    angular = skew(value[:3])
    linear = skew(value[3:])
    matrix = np.zeros((TWIST_SIZE, TWIST_SIZE), dtype=np.float64)
    matrix[:3, :3] = angular
    matrix[3:, :3] = linear
    matrix[3:, 3:] = angular
    return matrix


def se3_adjoint_and_rate(transform: Mat4, twist: Vec6) -> tuple[Mat6, Mat6]:
    """Return ``(Ad_g, d Ad_g / dt)`` along ``g_dot = g hat(twist)``.

    Pre: ``transform`` is a finite proper rigid transform and ``twist`` has six
    finite components. Post: with a constant body twist the second matrix is the
    exact time derivative of the adjoint, so the coordinate-change rule
    ``A_y = (Tdot + T A_x) T^{-1}`` maps ``A_b = -ad_xi`` to zero spatial rate.
    """
    adjoint_matrix = np.asarray(adjoint(transform), dtype=np.float64)
    return adjoint_matrix, adjoint_matrix @ se3_ad_matrix(twist)
