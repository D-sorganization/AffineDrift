"""Design-by-Contract checks for physically realizable inertia tensors.

A rotational inertia is not just any symmetric positive definite matrix: its
principal moments must satisfy the triangle inequalities, and a spatial inertia
must additionally have the Steiner parallel-axis structure of a rigid body.
These guards are shared by :mod:`src.affine_control.dynamics` and the textbook
worked examples that take their numbers from it.

Conventions follow Featherstone: spatial quantities are angular-first.
"""

from __future__ import annotations

import numpy as np
from numpy.typing import NDArray

__all__ = ["INERTIA_ATOL", "validate_inertia_com"]

type Array = NDArray[np.float64]

INERTIA_ATOL = 1e-9
"""Absolute tolerance for the inertia realizability guards, scaled by magnitude."""


def _scaled_tolerance(values: Array, atol: float) -> float:
    """Tolerance for ``values``, widened in proportion to its largest entry."""
    return atol * max(1.0, float(np.abs(values).max()))


def validate_inertia_com(inertia_com: Array, *, atol: float = INERTIA_ATOL) -> Array:
    """Check that a 3x3 central inertia is physically realizable.

    A rigid body's rotational inertia about its centre of mass is symmetric,
    positive semidefinite, and has principal moments obeying the triangle
    inequalities ``I_1 + I_2 >= I_3``: mass cannot be concentrated on a line
    through the centre. Idealized point and line masses are allowed, so the
    checks are semidefinite, not definite.

    Args:
        inertia_com: Candidate 3x3 rotational inertia about the centre of mass.
        atol: Absolute tolerance, scaled by the tensor's magnitude.

    Returns:
        The tensor as a float array.

    Raises:
        ValueError: If it is the wrong shape, non-finite, asymmetric, has a
            negative principal moment, or violates a triangle inequality.
    """
    inertia = np.asarray(inertia_com, dtype=float)
    if inertia.shape != (3, 3):
        raise ValueError(f"inertia_com must be a 3 by 3 matrix, got shape {inertia.shape}")
    if not np.isfinite(inertia).all():
        raise ValueError("inertia_com must be finite")
    tolerance = _scaled_tolerance(inertia, atol)
    if not np.allclose(inertia, inertia.T, atol=tolerance):
        raise ValueError("inertia_com must be symmetric")
    principal = np.linalg.eigvalsh(0.5 * (inertia + inertia.T))
    if principal[0] < -tolerance:
        raise ValueError(
            f"inertia_com must be positive semidefinite, got principal moments {principal}"
        )
    if principal[0] + principal[1] < principal[2] - tolerance:
        raise ValueError(
            "inertia_com violates the triangle inequality I_1 + I_2 >= I_3, "
            f"got principal moments {principal}"
        )
    return inertia
