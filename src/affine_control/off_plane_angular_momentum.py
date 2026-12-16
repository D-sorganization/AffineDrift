"""Off-plane angular momentum transfer and non-coplanar loss kernel (#6118).

Extends the Tools/AffineDrift wrist universal-joint transmission model
(:func:`universal_joint_transmission_ratio`) with:

1. Off-plane angular-momentum vector decomposition for tilted shaft axes.
2. Geometric projection loss for inelastic non-coplanar axis transfer.
3. Independent 4th-order Runge-Kutta (RK4) integration of the Euler-Lagrange
   universal-joint pendulum dynamics with exact kinetic/potential/work/dissipation
   energy accounting.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from src.core.contracts import require

FloatArray = NDArray[np.float64]


@dataclass(frozen=True, slots=True)
class UniversalJointParams:
    """Physical parameters for the universal-joint pendulum system."""

    i_in: float
    i_out: float
    delta_rad: float
    c_out: float = 0.0
    m_pendulum_kg: float = 0.0
    g_l_m2: float = 0.0
    gravity_m_s2: float = 9.80665

    def __post_init__(self) -> None:
        """Validate inertias, bend angle and damping at construction (design by contract)."""
        require(math.isfinite(self.i_in) and self.i_in > 0.0, "i_in must be finite and > 0")
        require(math.isfinite(self.i_out) and self.i_out > 0.0, "i_out must be finite and > 0")
        require(
            math.isfinite(self.delta_rad) and 0.0 <= self.delta_rad < 0.5 * math.pi,
            "delta_rad must lie in [0, pi/2)",
        )
        require(math.isfinite(self.c_out) and self.c_out >= 0.0, "c_out must be finite and >= 0")
        for name, val in (
            ("m_pendulum_kg", self.m_pendulum_kg),
            ("g_l_m2", self.g_l_m2),
            ("gravity_m_s2", self.gravity_m_s2),
        ):
            require(math.isfinite(val) and val >= 0.0, f"{name} must be finite and >= 0")


@dataclass(frozen=True, slots=True)
class MomentumDecomposition:
    """Output-shaft angular momentum resolved onto parallel and off-plane axes."""

    l_total: float
    l_parallel: float
    l_off_plane: float


@dataclass(frozen=True, slots=True)
class ProjectionLossResult:
    """Energy and momentum losses from inelastic projection onto a tilted axis."""

    t_initial: float
    t_retained: float
    t_lost: float
    loss_fraction: float
    l_retained_axial: float
    l_absorbed_off_plane: float


@dataclass(frozen=True, slots=True)
class UniversalJointRollout:
    """Time series and closed energy ledger from RK4 integration."""

    t_s: FloatArray
    phi_rad: FloatArray
    omega_in: FloatArray
    omega_out: FloatArray
    kinetic_energy: FloatArray
    potential_energy: FloatArray
    w_input: float
    e_dissipated: float


@dataclass(frozen=True, slots=True)
class BendAngleSummary:
    """Quantified transfer and loss metrics at one shaft bend angle."""

    angle_deg: float
    omega_ratio_min: float
    omega_ratio_max: float
    speed_ripple: float
    peak_off_plane_momentum: float
    projection_loss_frac: float


def _require_angle(delta_rad: float) -> None:
    """Require a finite bend angle in ``[0, pi/2)``."""
    require(
        math.isfinite(delta_rad) and 0.0 <= delta_rad < 0.5 * math.pi,
        "delta_rad must lie in [0, pi/2)",
    )


def decompose_off_plane_momentum(
    *, i_out: float, omega_out: float, delta_rad: float
) -> MomentumDecomposition:
    """Resolve output angular momentum onto input-parallel and off-plane axes."""
    require(math.isfinite(i_out) and i_out > 0.0, "i_out must be finite and > 0")
    require(math.isfinite(omega_out), "omega_out must be finite")
    _require_angle(delta_rad)
    l_total = i_out * omega_out
    return MomentumDecomposition(
        l_total=l_total,
        l_parallel=l_total * math.cos(delta_rad),
        l_off_plane=l_total * math.sin(delta_rad),
    )


def geometric_projection_loss(
    *, i_proximal: float, omega_0: float, delta_rad: float
) -> ProjectionLossResult:
    """Quantify energy and off-plane momentum lost in inelastic axis projection."""
    require(math.isfinite(i_proximal) and i_proximal > 0.0, "i_proximal must be finite and > 0")
    require(math.isfinite(omega_0), "omega_0 must be finite")
    _require_angle(delta_rad)
    l0, t0 = i_proximal * omega_0, 0.5 * i_proximal * omega_0**2
    cos_d, sin_d = math.cos(delta_rad), math.sin(delta_rad)
    return ProjectionLossResult(
        t_initial=t0,
        t_retained=t0 * cos_d**2,
        t_lost=t0 * sin_d**2,
        loss_fraction=sin_d**2,
        l_retained_axial=l0 * cos_d,
        l_absorbed_off_plane=l0 * sin_d,
    )


def cardan_speed_ratio(phi_rad: float, delta_rad: float) -> float:
    """Fixed-bend Cardan speed ratio ``omega_out / omega_in = cos(d) / (1 - sin^2(d) sin^2(phi))``.

    Kept local because ``affine_control`` must not import ``src.tools``; parity with the Tools
    Universal-Joint Lab is asserted in the test suite.
    """
    require(math.isfinite(phi_rad) and math.isfinite(delta_rad), "Cardan angles must be finite")
    sin_d = math.sin(delta_rad)
    return math.cos(delta_rad) / (1.0 - (sin_d * math.sin(phi_rad)) ** 2)


def _cardan_kinematics(phi_rad: float, delta_rad: float) -> tuple[float, float, float]:
    """Return (psi, rho=dpsi/dphi, drho/dphi) consistent with cardan_speed_ratio."""
    rho = cardan_speed_ratio(phi_rad, delta_rad)
    cos_d = math.cos(delta_rad)
    sin_d = math.sin(delta_rad)
    psi = math.atan2(cos_d * math.sin(phi_rad), math.cos(phi_rad))
    denom = 1.0 - (sin_d * math.sin(phi_rad)) ** 2
    drho_dphi = cos_d * (sin_d**2) * math.sin(2.0 * phi_rad) / (denom**2)
    return psi, float(rho), drho_dphi


def integrate_universal_joint_rk4(
    *,
    params: UniversalJointParams,
    phi0: float,
    omega0: float,
    tau_in_fn: Callable[[float, float, float], float],
    t_end: float,
    dt: float,
) -> UniversalJointRollout:
    """Integrate the Euler-Lagrange universal-joint pendulum ODE using RK4."""
    require(math.isfinite(phi0), "phi0 must be finite")
    require(math.isfinite(omega0), "omega0 must be finite")
    require(math.isfinite(t_end) and t_end > 0.0, "t_end must be finite and > 0")
    require(math.isfinite(dt) and 0.0 < dt <= t_end, "dt must be in (0, t_end]")

    n_steps = max(1, int(round(t_end / dt)))
    step = t_end / n_steps
    t_arr = np.linspace(0.0, t_end, n_steps + 1, dtype=np.float64)
    phi_arr = np.empty(n_steps + 1, dtype=np.float64)
    w_in_arr = np.empty(n_steps + 1, dtype=np.float64)
    w_out_arr = np.empty(n_steps + 1, dtype=np.float64)
    ke_arr = np.empty(n_steps + 1, dtype=np.float64)
    pe_arr = np.empty(n_steps + 1, dtype=np.float64)

    mgl = params.m_pendulum_kg * params.gravity_m_s2 * params.g_l_m2

    def rhs(t: float, state: FloatArray) -> FloatArray:
        """Time derivative of the state ``(phi, omega)`` for the RK4 integrator."""
        phi, omega = float(state[0]), float(state[1])
        psi, rho, drho = _cardan_kinematics(phi, params.delta_rad)
        i_eff = params.i_in + params.i_out * rho**2
        tau_in = float(tau_in_fn(t, phi, omega))
        tau_damping = params.c_out * (rho**2) * omega
        tau_inertial = params.i_out * rho * drho * (omega**2)
        tau_grav = mgl * math.sin(psi) * rho
        alpha = (tau_in - tau_damping - tau_inertial - tau_grav) / i_eff
        p_in = tau_in * omega
        p_diss = params.c_out * ((rho * omega) ** 2)
        return np.array([omega, alpha, p_in, p_diss], dtype=np.float64)

    y = np.array([phi0, omega0, 0.0, 0.0], dtype=np.float64)
    for idx in range(n_steps + 1):
        t_cur = float(t_arr[idx])
        phi, omega = float(y[0]), float(y[1])
        psi, rho, _ = _cardan_kinematics(phi, params.delta_rad)
        phi_arr[idx] = phi
        w_in_arr[idx] = omega
        w_out_arr[idx] = rho * omega
        ke_arr[idx] = 0.5 * (params.i_in + params.i_out * rho**2) * (omega**2)
        pe_arr[idx] = mgl * (1.0 - math.cos(psi))
        if idx < n_steps:
            k1 = rhs(t_cur, y)
            k2 = rhs(t_cur + 0.5 * step, y + 0.5 * step * k1)
            k3 = rhs(t_cur + 0.5 * step, y + 0.5 * step * k2)
            k4 = rhs(t_cur + step, y + step * k3)
            y = y + (step / 6.0) * (k1 + 2.0 * k2 + 2.0 * k3 + k4)

    return UniversalJointRollout(
        t_s=t_arr,
        phi_rad=phi_arr,
        omega_in=w_in_arr,
        omega_out=w_out_arr,
        kinetic_energy=ke_arr,
        potential_energy=pe_arr,
        w_input=float(y[2]),
        e_dissipated=float(y[3]),
    )


def quantify_bend_angle_sweep(
    *,
    angles_deg: tuple[float, ...],
    i_in: float,
    i_out: float,
    omega0: float,
) -> list[BendAngleSummary]:
    """Quantify speed ripple, off-plane momentum, and projection loss across bend angles."""
    require(len(angles_deg) > 0, "angles_deg must be non-empty")
    require(math.isfinite(omega0) and omega0 > 0.0, "omega0 must be finite and > 0")
    phis = np.linspace(0.0, math.pi, 181)
    summaries: list[BendAngleSummary] = []
    for deg in angles_deg:
        delta = math.radians(deg)
        ratios = [cardan_speed_ratio(float(p), delta) for p in phis]
        r_min, r_max = min(ratios), max(ratios)
        omega_max = omega0 * r_max
        decomp = decompose_off_plane_momentum(i_out=i_out, omega_out=omega_max, delta_rad=delta)
        loss = geometric_projection_loss(i_proximal=i_in, omega_0=omega0, delta_rad=delta)
        summaries.append(
            BendAngleSummary(
                angle_deg=deg,
                omega_ratio_min=r_min,
                omega_ratio_max=r_max,
                speed_ripple=(r_max - r_min) / (0.5 * (r_max + r_min)),
                peak_off_plane_momentum=decomp.l_off_plane,
                projection_loss_frac=loss.loss_fraction,
            )
        )
    return summaries
