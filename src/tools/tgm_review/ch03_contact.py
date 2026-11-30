"""Chapter 3: a compliant-contact model of impact with the hands coupled through the shaft.

Three bodies move along the line of impact: the grip (the hands' effective mass), the clubhead
and the ball. The ball contact is a linear spring-dashpot whose stiffness and damping are set to
give a chosen contact time and coefficient of restitution. The grip is joined to the head by a
spring standing for the shaft. Sweeping that coupling stiffness from zero (a hinge) to
effectively rigid shows when, and only when, the hands can affect the ball.
All values are stated modelling assumptions.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp

from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save
from .ch03_newton import BALL_MASS, CONTACT_TIME, COR_TYPICAL, GRIP_FORCE_ALONG_PATH, impact_1d

# First bending mode in the swing at 45 m/s: 7.07-7.37 Hz (Mather and Jowett, via Penner 2003)
SHAFT_FREQUENCY = 7.2  # Hz, mid-range
SHAFT_STIFFNESS = 0.200 * (2.0 * np.pi * SHAFT_FREQUENCY) ** 2  # N/m at the head, ~410 N/m


@dataclass(frozen=True)
class ContactSetup:
    """Impact parameters (SI). Invariant: masses, speed and contact time positive; 0 < cor < 1."""

    head_mass: float = 0.200
    head_speed: float = 45.0
    cor: float = COR_TYPICAL
    contact_time: float = CONTACT_TIME  # s, Ujihashi's 420-480 us (Penner 2003)
    grip_mass: float = 1.0  # kg, effective mass of the hands at the grip (assumption)
    grip_push: float = GRIP_FORCE_ALONG_PATH  # N, constant push on the grip (generous)
    coupling_stiffness: float = SHAFT_STIFFNESS

    def __post_init__(self) -> None:
        """Check the invariant."""
        require(self.head_mass > 0 and self.grip_mass > 0, "masses must be positive")
        require(self.head_speed > 0 and self.contact_time > 0, "speed and time must be positive")
        require(0.0 < self.cor < 1.0, "cor must lie in (0, 1)", self.cor)
        require(self.coupling_stiffness >= 0.0, "coupling stiffness must be non-negative")


def contact_law(s: ContactSetup) -> tuple[Any, ...]:
    """Spring stiffness k and dashpot c giving the setup's contact time and restitution.

    For a linear spring-dashpot with reduced mass mu: e = exp(-zeta pi / sqrt(1 - zeta^2)) and
    the contact lasts pi / omega_d. Precondition: s is a ContactSetup.
    """
    require(isinstance(s, ContactSetup), "need a ContactSetup")
    mu = s.head_mass * BALL_MASS / (s.head_mass + BALL_MASS)
    ln_e = np.log(s.cor)
    zeta = -ln_e / np.sqrt(np.pi**2 + ln_e**2)
    omega_n = (np.pi / s.contact_time) / np.sqrt(1.0 - zeta**2)
    return mu * omega_n**2, 2.0 * zeta * mu * omega_n


def _rhs(s: ContactSetup, k: float, c: float) -> Callable[..., list[Any]]:
    """Right-hand side for grip, head and ball with contact stiffness k and damping c."""

    def f(_t: float, y: Any) -> list[Any]:
        """State derivative (positions then velocities of grip, head and ball)."""
        xg, xh, xb, vg, vh, vb = y
        overlap, rate = xh - xb, vh - vb
        fc = max(0.0, k * overlap + c * rate) if overlap > 0.0 else 0.0
        fs = s.coupling_stiffness * (xg - xh)
        return [
            vg,
            vh,
            vb,
            (s.grip_push - fs) / s.grip_mass,
            (fs - fc) / s.head_mass,
            fc / BALL_MASS,
        ]

    return f


def contact_impact(s: ContactSetup) -> dict[str, Any]:
    """Integrate the impact; returns ball speed, head speed after, contact time and histories.

    Precondition: s is a ContactSetup. Postcondition: the ball leaves faster than the head.
    """
    require(isinstance(s, ContactSetup), "need a ContactSetup")
    k, c = contact_law(s)
    y0 = [0.0, 0.0, 0.0, s.head_speed, s.head_speed, 0.0]
    t_end = 4.0 * s.contact_time
    sol = solve_ivp(
        _rhs(s, k, c), (0.0, t_end), y0, max_step=s.contact_time / 400.0, rtol=1e-9, atol=1e-12
    )
    overlap, rate = sol.y[1] - sol.y[2], sol.y[4] - sol.y[5]
    force = np.where(overlap > 0.0, np.maximum(0.0, k * overlap + c * rate), 0.0)
    touching = sol.t[force > 0.0]
    out = {
        "t": sol.t,
        "force": force,
        "ball_speed": float(sol.y[5, -1]),
        "head_speed_after": float(sol.y[4, -1]),
        "contact_time": float(touching[-1] - touching[0]) if touching.size else 0.0,
    }
    assert out["ball_speed"] > out["head_speed_after"]  # noqa: S101  internal invariant
    return out


def rigid_reference(s: ContactSetup | None = None) -> tuple[Any, ...]:
    """Instantaneous-impact (rigid-body) result for the same head, ball and restitution."""
    s = s or ContactSetup()
    require(isinstance(s, ContactSetup), "need a ContactSetup")
    return impact_1d(s.head_mass, BALL_MASS, s.cor, s.head_speed)


def coupling_sweep(stiffnesses: Any) -> np.ndarray:
    """Ball speed for each coupling stiffness (N/m). Precondition: all values >= 0."""
    ks = np.asarray(stiffnesses, dtype=float)
    require(bool(np.all(ks >= 0.0)), "stiffnesses must be non-negative")
    base = ContactSetup()
    return np.array([contact_impact(replace(base, coupling_stiffness=k))["ball_speed"] for k in ks])


def plot_contact(path: Path) -> Path:
    """(a) contact force history; (b) ball speed against shaft coupling stiffness."""
    path = png_path(path)
    run = contact_impact(ContactSetup())
    ks = np.logspace(0, 9, 28)
    speeds = coupling_sweep(ks)
    fig, (a1, a2) = new_axes(ncols=2, width=9.5, height=3.9)
    a1.plot(1e6 * run["t"], run["force"] / 1e3, color=PALETTE["ink"])
    a1.set_xlim(0, 1e6 * 1.5 * run["contact_time"])
    a1.set_xlabel("Time from first contact (microseconds)")
    a1.set_ylabel("Contact force (kN)")
    a1.set_title("Ball-Face Contact Force")
    a2.semilogx(ks, speeds, "o-", color=PALETTE["accent"], ms=3)
    a2.axvline(SHAFT_STIFFNESS, color=PALETTE["teal"], ls="--", lw=1.0)
    a2.text(
        SHAFT_STIFFNESS * 1.5,
        speeds.min() + 1.0,
        "Shaft-like\ncoupling",
        fontsize=8,
        color=PALETTE["teal"],
    )
    a2.set_xlabel("Coupling stiffness between hands and head (N/m)")
    a2.set_ylabel("Ball speed (m/s)")
    a2.set_title("The Hands Matter Only If the Shaft Were Rigid")
    return save(fig, path)
