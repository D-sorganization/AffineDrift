"""Plant definition and rigid-body terms of the planar flexible shaft (#5911).

Mass, Coriolis, gravity and club-tip kinematics of the 2-DOF chain integrated by
:mod:`src.affine_control.shaft_flex_counterfactuals`.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Final, cast

import numpy as np
from numpy.typing import NDArray

Float64Array = NDArray[np.float64]

STANDARD_GRAVITY_M_S2: Final[float] = 9.80665
_DOF: Final[int] = 2
# Both coordinates, the hub angle q[0] and the shaft angle q[1], are in radians; time is in seconds.
GENERALIZED_ACCELERATION_UNIT: Final[str] = "rad/s^2"


@dataclass(frozen=True)
class PlanarShaftFlexPlant:
    """Immutable hub/shaft/club plant in SI units; every field is validated.

    ``d_shaft_Nm_s_per_rad`` is the viscoelastic shaft damping and
    ``g_scalar_m_s2`` the gravity magnitude along -Z (0 is the zero-g limit).
    """

    m_hub_kg: float
    l_hub_m: float
    m_club_kg: float
    l_club_m: float
    k_shaft_Nm_per_rad: float
    d_shaft_Nm_s_per_rad: float = 0.0
    g_scalar_m_s2: float = STANDARD_GRAVITY_M_S2

    def __post_init__(self) -> None:
        """Enforce finiteness and physical signs (DbC class invariant)."""
        for name in ("m_hub_kg", "l_hub_m", "m_club_kg", "l_club_m", "k_shaft_Nm_per_rad"):
            if not math.isfinite(value := float(getattr(self, name))) or value <= 0.0:
                raise ValueError(f"{name} must be finite and strictly positive")
        for name in ("d_shaft_Nm_s_per_rad", "g_scalar_m_s2"):
            if not math.isfinite(value := float(getattr(self, name))) or value < 0.0:
                raise ValueError(f"{name} must be finite and non-negative")


def _mass_matrices(plant: PlanarShaftFlexPlant, q: Float64Array) -> Float64Array:
    """Return the (samples, 2, 2) symmetric positive-definite mass matrices."""
    cosine = np.cos(q[:, 1])
    r1, r2 = 0.5 * plant.l_hub_m, 0.5 * plant.l_club_m
    i1 = plant.m_hub_kg * plant.l_hub_m**2 / 12.0
    i2 = plant.m_club_kg * plant.l_club_m**2 / 12.0
    m1, m2, l1 = plant.m_hub_kg, plant.m_club_kg, plant.l_hub_m
    mass = np.empty((len(q), _DOF, _DOF), dtype=np.float64)
    mass[:, 0, 0] = m1 * r1 * r1 + i1 + m2 * (l1 * l1 + r2 * r2 + 2.0 * l1 * r2 * cosine) + i2
    mass[:, 0, 1] = mass[:, 1, 0] = m2 * (r2 * r2 + l1 * r2 * cosine) + i2
    mass[:, 1, 1] = m2 * r2 * r2 + i2
    return mass


def _mass_matrix(plant: PlanarShaftFlexPlant, q: Float64Array) -> Float64Array:
    """Return the symmetric positive-definite ``M(q)`` for one configuration."""
    matrix: Float64Array = _mass_matrices(plant, np.atleast_2d(q))[0]
    return matrix


def _coriolis_vectors(
    plant: PlanarShaftFlexPlant, q: Float64Array, v: Float64Array
) -> Float64Array:
    """Return ``C(q, v) v`` rows from the skew-symmetric Christoffel factorization."""
    coupling = plant.m_club_kg * plant.l_hub_m * 0.5 * plant.l_club_m * np.sin(q[:, 1])
    return np.column_stack(
        (-coupling * (2.0 * v[:, 0] * v[:, 1] + v[:, 1] ** 2), coupling * v[:, 0] ** 2)
    )


def _gravity_vectors(plant: PlanarShaftFlexPlant, q: Float64Array) -> Float64Array:
    """Return ``g(q) = dV_gravity/dq`` rows for gravity along -Z."""
    r1, r2, l1 = 0.5 * plant.l_hub_m, 0.5 * plant.l_club_m, plant.l_hub_m
    m1, m2, g = plant.m_hub_kg, plant.m_club_kg, plant.g_scalar_m_s2
    cosine_1, cosine_12 = np.cos(q[:, 0]), np.cos(q[:, 0] + q[:, 1])
    return np.column_stack(
        ((m1 * r1 + m2 * l1) * g * cosine_1 + m2 * r2 * g * cosine_12, m2 * r2 * g * cosine_12)
    )


def _gravity_potentials(plant: PlanarShaftFlexPlant, q: Float64Array) -> Float64Array:
    """Return ``V_gravity = g * sum(m_i * z_i)`` rows in joules."""
    r1, r2, l1 = 0.5 * plant.l_hub_m, 0.5 * plant.l_club_m, plant.l_hub_m
    height = plant.m_hub_kg * r1 * np.sin(q[:, 0]) + plant.m_club_kg * (
        l1 * np.sin(q[:, 0]) + r2 * np.sin(q[:, 0] + q[:, 1])
    )
    return plant.g_scalar_m_s2 * height


def _tip_positions(plant: PlanarShaftFlexPlant, q: Float64Array) -> Float64Array:
    """Return the club-tip X coordinate ``x_tip(q)`` for each row."""
    return plant.l_hub_m * np.cos(q[:, 0]) + plant.l_club_m * np.cos(q[:, 0] + q[:, 1])


def _tip_jacobians(plant: PlanarShaftFlexPlant, q: Float64Array) -> Float64Array:
    """Return the ``d x_tip / d q`` rows for the club-tip X coordinate."""
    sine_1, sine_12 = np.sin(q[:, 0]), np.sin(q[:, 0] + q[:, 1])
    return np.column_stack(
        (-plant.l_hub_m * sine_1 - plant.l_club_m * sine_12, -plant.l_club_m * sine_12)
    )


def _tip_jdot_v_rows(plant: PlanarShaftFlexPlant, q: Float64Array, v: Float64Array) -> Float64Array:
    """Return ``(dJ/dt) v = v^T H(q) v`` for each row of the tip X coordinate."""
    cosine_1, cosine_12 = np.cos(q[:, 0]), np.cos(q[:, 0] + q[:, 1])
    h11 = -plant.l_hub_m * cosine_1 - plant.l_club_m * cosine_12
    h12 = -plant.l_club_m * cosine_12
    return cast(
        "Float64Array",
        h11 * v[:, 0] ** 2 + 2.0 * h12 * v[:, 0] * v[:, 1] + h12 * v[:, 1] ** 2,
    )


def _tip_jdot_v(plant: PlanarShaftFlexPlant, q: Float64Array, v: Float64Array) -> float:
    """Return ``(dJ/dt) v`` for one state."""
    return float(_tip_jdot_v_rows(plant, np.atleast_2d(q), np.atleast_2d(v))[0])
