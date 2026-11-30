"""Equations of motion of the planar two-segment (double-pendulum) golf swing model.

Arm segment pivots at a hub (optionally accelerated); club pivots at the wrist. Absolute angles
theta1 (arm) and theta2 (club) are measured counter-clockwise from the downward vertical in the
swing plane, and the downswing runs toward decreasing angles. A prescribed hub acceleration
enters exactly like a uniform gravity field (a = g - h_ddot): the equivalence of base
acceleration and gravity in a non-inertial frame.

Model lineage: Williams (1967); Jorgensen (1970, 1999); Pickering and Vickers (1999); Sprigings
and Mackenzie (2002). Parameter values are modelling assumptions of the same order as those
papers, not measurements; results are qualitative.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np

from ._contracts import require

GRAVITY_M_S2 = 9.81  # standard gravity (m/s^2)

WRIST_STOP_HI = np.radians(115.0)  # passive limit on cocking (assumption)
WRIST_STOP_LO = np.radians(-60.0)  # passive limit on over-release (assumption)
WRIST_STOP_K = 300.0  # N m / rad


@dataclass(frozen=True)
class DPParams:
    """Model parameters (SI units). All are stated modelling assumptions.

    Invariant: masses, lengths and the arm inertia are positive; COM offsets lie on the segment.
    """

    arm_length: float = 0.62
    arm_mass: float = 5.0
    arm_com: float = 0.31
    arm_inertia_com: float = 0.30
    club_length: float = 1.12
    head_mass: float = 0.200
    shaft_mass: float = 0.110
    shaft_com: float = 0.45
    g_plane: float = GRAVITY_M_S2 * np.cos(np.radians(30.0))
    theta1_0: float = np.radians(150.0)
    wrist_cock_0: float = np.radians(90.0)

    def __post_init__(self) -> None:
        """Check the invariant."""
        for name in ("arm_length", "arm_mass", "arm_inertia_com", "club_length", "head_mass"):
            require(getattr(self, name) > 0.0, f"{name} must be positive", getattr(self, name))
        require(self.shaft_mass >= 0.0, "shaft_mass must be non-negative", self.shaft_mass)
        require(0.0 < self.arm_com < self.arm_length, "arm_com must lie on the arm", self.arm_com)
        require(0.0 < self.shaft_com < self.club_length, "shaft_com must lie on the shaft")

    @property
    def club(self) -> tuple[Any, ...]:
        """Club (mass, COM distance from the wrist, moment of inertia about the COM)."""
        mass = self.head_mass + self.shaft_mass
        length, s_com = self.club_length, self.shaft_com
        com = (self.head_mass * length + self.shaft_mass * s_com) / mass
        inertia = self.head_mass * (length - com) ** 2
        inertia += self.shaft_mass * length**2 / 12.0 + self.shaft_mass * (s_com - com) ** 2
        return mass, com, inertia


@dataclass(frozen=True)
class Drive:
    """Signed drive functions: shoulder torque tau_s(t), wrist torque tau_w(t, y), hub(t)."""

    tau_s: Callable[..., Any]
    tau_w: Callable[..., Any]
    hub_accel: Callable[..., Any] | None = None


def passive_wrist(cock: float) -> float:
    """Stiff passive stop torque on the club (positive increases theta2).

    Precondition: cock is finite. Postcondition: zero between the two stops.
    """
    require(bool(np.isfinite(cock)), "wrist cock angle must be finite", cock)
    if cock > WRIST_STOP_HI:
        return -WRIST_STOP_K * (cock - WRIST_STOP_HI)
    if cock < WRIST_STOP_LO:
        return -WRIST_STOP_K * (cock - WRIST_STOP_LO)
    return 0.0


def _mass_matrix(p: DPParams, th1: float, th2: float) -> np.ndarray:
    """2x2 generalised mass matrix in absolute angles."""
    m2, c2, i2 = p.club
    m11 = p.arm_inertia_com + p.arm_mass * p.arm_com**2 + m2 * p.arm_length**2
    m12 = m2 * p.arm_length * c2 * np.cos(th1 - th2)
    m22 = i2 + m2 * c2**2
    return np.array([[m11, m12], [m12, m22]])


def _bias(p: DPParams, state: Any, field_xy: tuple[Any, ...]) -> np.ndarray:
    """Velocity-product plus field terms on the left-hand side; state = (th1, th2, w1, w2)."""
    th1, th2, w1, w2 = state
    m2, c2, _ = p.club
    ax, ay = field_xy
    s = np.sin(th1 - th2)
    k1 = p.arm_mass * p.arm_com + m2 * p.arm_length
    b1 = m2 * p.arm_length * c2 * s * w2**2 - k1 * (ax * np.cos(th1) + ay * np.sin(th1))
    b2 = -m2 * p.arm_length * c2 * s * w1**2 - m2 * c2 * (ax * np.cos(th2) + ay * np.sin(th2))
    return np.array([b1, b2])


def _field(p: DPParams, hub_accel: Callable[..., Any] | None, t: float) -> tuple[Any, ...]:
    """Effective field (gravity minus hub acceleration) in the plane at time t."""
    hx, hy = hub_accel(t) if hub_accel else (0.0, 0.0)
    return (-hx, -p.g_plane - hy)


def rhs_free(p: DPParams, drive: Drive) -> Callable[..., Any]:
    """Right-hand side with the wrist hinge free (wrist torque plus passive stops act).

    Preconditions: p is a DPParams and drive a Drive.
    """
    require(isinstance(p, DPParams) and isinstance(drive, Drive), "need DPParams and Drive")

    def f(t: float, y: Any) -> list[Any]:
        """State derivative with the wrist free."""
        th1, th2, w1, w2 = y
        m = _mass_matrix(p, th1, th2)
        tw = drive.tau_w(t, y) + passive_wrist(th2 - th1)
        rhs = np.array([drive.tau_s(t) - tw, tw])
        acc = np.linalg.solve(m, rhs - _bias(p, (th1, th2, w1, w2), _field(p, drive.hub_accel, t)))
        return [w1, w2, acc[0], acc[1]]

    return f


def _locked_accel(p: DPParams, drive: Drive, t: float, y: Any) -> tuple[Any, ...]:
    """Common angular acceleration with the wrist held, plus the mass matrix and bias terms."""
    th1, th2, w1, _ = y
    m = _mass_matrix(p, th1, th2)
    b = _bias(p, (th1, th2, w1, w1), _field(p, drive.hub_accel, t))
    return (drive.tau_s(t) - b.sum()) / m.sum(), m, b


def rhs_locked(p: DPParams, drive: Drive) -> Callable[..., Any]:
    """Right-hand side with the wrist angle held fixed (one rigid body about the hub).

    Preconditions: p is a DPParams and drive a Drive.
    """
    require(isinstance(p, DPParams) and isinstance(drive, Drive), "need DPParams and Drive")

    def f(t: float, y: Any) -> list[Any]:
        """State derivative with the wrist angle held."""
        w1 = y[2]
        acc = _locked_accel(p, drive, t, y)[0]
        return [w1, w1, acc, acc]

    return f


def locked_wrist_torque(p: DPParams, t: float, y: Any, drive: Drive) -> float:
    """Wrist torque the hands must supply to keep the cocking angle fixed.

    Precondition: y is a 4-vector state. Its sign change marks the natural release.
    """
    require(len(y) == 4, "state must be (theta1, theta2, omega1, omega2)", len(y))
    acc, m, b = _locked_accel(p, drive, t, y)
    return float(m[1, 0] * acc + m[1, 1] * acc + b[1])
