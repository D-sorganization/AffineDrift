"""Chapter 10: impact, 'compression leakage' and clubhead deceleration.

Models (all SI units):

* Rigid-body collinear impact with momentum conservation and a coefficient of restitution
  e (Penner 2003; Cross 2014).
* A Kelvin-Voigt spring-damper contact calibrated to a 0.45 ms contact (Penner 2003, 420-480 us)
  and to e. Kelvin-Voigt is a known simplification (Hunt and Crossley 1975 show it implies
  tension near separation); contact is ended when the force returns to zero.
* An oblique impact in which the ball leaves the face rolling (no slip). Cross and Dewhurst
  (2018) show real balls grip and can leave with more spin than this, so spin here is a
  lower-bound style estimate. The ball is a uniform sphere, I = 0.4 m r^2 (assumption).
* A bound on how much force the shaft can put on the head during contact: a bending
  disturbance travels only a flexural length during contact, so only that much shaft can act
  as a cantilever spring on the head. EI range 2-8 N m^2 is an assumption for a graphite
  driver shaft, mass per length 0.06 kg/m (65 g over 1.1 m, assumption).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp

from ._contracts import require
from ._events import Event
from ._style import PALETTE, new_axes, png_path, save
from .dp_dynamics import GRAVITY_M_S2

BALL_RADIUS = 0.04267 / 2.0  # m, regulation minimum diameter (Penner 2003)
SHAPE_K = 0.4  # I = k m r^2 for a uniform sphere (assumption)
SHAFT_MPL = 0.06  # kg/m (assumption)
G_PLANE = GRAVITY_M_S2


@dataclass(frozen=True)
class ImpactConfig:
    """Head-ball impact inputs. Defaults: a driver-like head at the shared-model speed."""

    head_mass: float = 0.200  # kg (typical modern driver head, assumption)
    ball_mass: float = 0.0459  # kg (regulation maximum 45.93 g)
    head_speed: float = 44.5  # m/s (shared double-pendulum baseline, chapter 4-6 model)
    cor: float = 0.80  # Penner (2003) reviews 0.78 at 45 m/s; 0.83 matches the CT limit
    contact_s: float = 0.45e-3  # s, middle of 420-480 us (Penner 2003); 446-490 us (Roberts 2001)


def collinear(cfg: ImpactConfig) -> tuple[Any, ...]:
    """Return (ball_speed, head_speed_after) for a central, collinear impact."""
    require(cfg.head_mass > 0.0 and cfg.ball_mass > 0.0, "masses must be positive")
    require(0.0 < cfg.cor <= 1.0, "COR must be in (0, 1]", cfg.cor)
    m, big, v, e = cfg.ball_mass, cfg.head_mass, cfg.head_speed, cfg.cor
    vb = (1.0 + e) * big * v / (big + m)
    vh = v * (big - e * m) / (big + m)
    return vb, vh


def _kv_constants(cfg: ImpactConfig) -> tuple[Any, ...]:
    """Kelvin-Voigt stiffness and damping that give the configured COR and contact time."""
    mu = cfg.ball_mass * cfg.head_mass / (cfg.ball_mass + cfg.head_mass)
    ln_e = np.log(cfg.cor)
    zeta = -ln_e / np.sqrt(np.pi**2 + ln_e**2)
    wd = np.pi / cfg.contact_s
    wn = wd / np.sqrt(1.0 - zeta**2)
    return mu * wn**2, 2.0 * zeta * mu * wn


def kv_impact(cfg: ImpactConfig, head_force: float = 0.0) -> dict[str, Any]:
    """Integrate a Kelvin-Voigt contact; head_force is an extra push on the head (N)."""
    require(cfg.contact_s > 0.0, "contact time must be positive", cfg.contact_s)
    k, c = _kv_constants(cfg)

    def contact_force(y: Any) -> Any:
        """Kelvin-Voigt contact force for the state y."""
        return k * (y[0] - y[2]) + c * (y[1] - y[3])

    def rhs(_t: float, y: Any) -> list[Any]:
        """State derivative of head and ball during contact."""
        f = contact_force(y)
        return [y[1], (head_force - f) / cfg.head_mass, y[3], f / cfg.ball_mass]

    def release_force(_t: float, y: Any) -> Any:
        """Contact force; contact ends when it falls through zero."""
        return contact_force(y)

    release = Event(release_force, direction=-1.0)
    y0 = [0.0, cfg.head_speed, 0.0, 0.0]
    sol = solve_ivp(
        rhs, (0.0, 4.0 * cfg.contact_s), y0, events=release, max_step=2e-6, rtol=1e-10, atol=1e-13
    )
    force = np.array([contact_force(y) for y in sol.y.T])
    return {
        "t": sol.t,
        "force": force,
        "v_head": sol.y[1],
        "v_ball": sol.y[3],
        "x_head": sol.y[0],
        "contact_time": float(sol.t[-1]),
    }


def ball_speed_gain_percent(cfg: ImpactConfig, head_force: float) -> float:
    """Percent change in ball speed if head_force acted directly on the head in contact."""
    require(cfg.head_speed > 0.0, "head speed must be positive", cfg.head_speed)
    base = kv_impact(cfg)["v_ball"][-1]
    pushed = kv_impact(cfg, head_force)["v_ball"][-1]
    return float(100.0 * (pushed - base) / base)


def flexural_length(bending_stiffness: float, mass_per_length: float, contact_s: float) -> float:
    """Distance (m) a bending wave at the contact frequency travels during contact."""
    require(
        bending_stiffness > 0.0 and mass_per_length > 0.0,
        "stiffness and mass per length must be positive",
    )
    require(contact_s > 0.0, "contact time must be positive", contact_s)
    omega = np.pi / contact_s
    speed = np.sqrt(omega) * (bending_stiffness / mass_per_length) ** 0.25
    return float(speed * contact_s)


def _head_lag(run: dict[str, Any], v0: float) -> float:
    """How far (m) the decelerating head falls behind a head that kept its speed."""
    return float(np.trapezoid(v0 - run["v_head"], run["t"]))


def shaft_to_contact_force_ratio(cfg: ImpactConfig, bending_stiffness: float) -> float:
    """Upper-bound shaft force on the head during contact divided by peak contact force."""
    require(bending_stiffness > 0.0, "bending stiffness must be positive", bending_stiffness)
    run = kv_impact(cfg)
    length = flexural_length(bending_stiffness, SHAFT_MPL, cfg.contact_s)
    spring = 3.0 * bending_stiffness / length**3
    return float(spring * _head_lag(run, cfg.head_speed) / run["force"].max())


def tension_stiffening(bending_stiffness: float, tension: float, cfg: ImpactConfig) -> float:
    """Fractional increase in the shaft-tip spring from axial tension T (string term T/L).

    A tensioned cantilever of length L gains a lateral stiffness of order T/L on top of the
    bending stiffness 3 EI / L^3; the ratio is T L^2 / (3 EI), with L the flexural length.
    """
    require(bending_stiffness > 0.0, "bending stiffness must be positive", bending_stiffness)
    require(tension >= 0.0, "tension must be non-negative", tension)
    length = flexural_length(bending_stiffness, SHAFT_MPL, cfg.contact_s)
    return float(tension * length**2 / (3.0 * bending_stiffness))


def _oblique_velocities(loft_deg: float, cfg: ImpactConfig) -> tuple[Any, ...]:
    """Ball normal and tangential launch speeds for a lofted face (rigid-body impact)."""
    big, m, v, e = cfg.head_mass, cfg.ball_mass, cfg.head_speed, cfg.cor
    lo = np.radians(loft_deg)
    v_n, v_t = v * np.cos(lo), v * np.sin(lo)
    vb_n = (1.0 + e) * v_n / (1.0 + m / big)
    vb_t = v_t / (1.0 + 1.0 / SHAPE_K + m / big)
    spin = vb_t / (SHAPE_K * BALL_RADIUS)
    return lo, v_n, v_t, vb_n, vb_t, spin


def oblique_impact(loft_deg: float, cfg: ImpactConfig) -> dict[str, Any]:
    """Ball speed, launch angle, spin and energy shares for a lofted face, rolling exit."""
    require(0.0 <= loft_deg < 90.0, "loft must be in [0, 90) deg", loft_deg)
    big, m = cfg.head_mass, cfg.ball_mass
    lo, v_n, v_t, vb_n, vb_t, spin = _oblique_velocities(loft_deg, cfg)
    launch = np.degrees(lo - np.arctan2(vb_t, vb_n))
    vh_n, vh_t = v_n - (m / big) * vb_n, v_t - (m / big) * vb_t
    e0 = 0.5 * big * cfg.head_speed**2
    trans = 0.5 * m * (vb_n**2 + vb_t**2) / e0
    rot = 0.5 * SHAPE_K * m * BALL_RADIUS**2 * spin**2 / e0
    head = 0.5 * big * (vh_n**2 + vh_t**2) / e0
    return {
        "ball_speed": float(np.hypot(vb_n, vb_t)),
        "launch_deg": float(launch),
        "spin_rpm": float(spin * 60.0 / (2.0 * np.pi)),
        "ball_trans": float(trans),
        "ball_spin": float(rot),
        "head_after": float(head),
        "loss": float(1.0 - trans - rot - head),
    }


def plot_impact_trace(path: Path) -> Path:
    """Head and ball speed and contact force through a 0.45 ms impact."""
    path = png_path(path)
    cfg = ImpactConfig()
    run = kv_impact(cfg)
    gain = ball_speed_gain_percent(cfg, 500.0)
    fig, (a1, a2) = new_axes(ncols=2, width=9.2, height=3.9)
    us = run["t"] * 1e6
    a1.plot(us, run["v_head"], color=PALETTE["ink"], label="Clubhead")
    a1.plot(us, run["v_ball"], color=PALETTE["accent"], label="Ball")
    a1.set_xlabel("Time from first contact (microseconds)")
    a1.set_ylabel("Speed (m/s)")
    a1.set_title("The Head Must Slow While the Ball Speeds Up")
    a1.legend(frameon=False, fontsize=8)
    a2.plot(us, run["force"] / 1e3, color=PALETTE["teal"])
    a2.set_xlabel("Time from first contact (microseconds)")
    a2.set_ylabel("Contact force (kN)")
    a2.set_title("Contact Force")
    a2.text(
        0.03,
        0.05,
        f"A 500 N push applied directly to the head\nchanges ball speed by " f"{gain:.2f}%",
        transform=a2.transAxes,
        fontsize=8,
    )
    return save(fig, path)


def plot_shaft_bound(path: Path) -> Path:
    """Upper bound on shaft force during contact as a share of the contact force."""
    path = png_path(path)
    stiff = np.linspace(2.0, 8.0, 61)
    fig, ax = new_axes(width=7.0, height=3.9)
    for tau, col in (
        (0.40e-3, PALETTE["teal"]),
        (0.45e-3, PALETTE["ink"]),
        (0.50e-3, PALETTE["violet"]),
    ):
        cfg = replace(ImpactConfig(), contact_s=tau)
        ratio = [100.0 * shaft_to_contact_force_ratio(cfg, s) for s in stiff]
        ax.plot(stiff, ratio, color=col, label=f"Contact {tau * 1e3:.2f} ms")
    ax.set_xlabel("Shaft bending stiffness EI near the tip (N m$^2$, assumed range)")
    ax.set_ylabel("Shaft force / peak contact force (%)")
    ax.set_title("How Much Can the Shaft Help During Contact?")
    ax.legend(frameon=False, fontsize=8)
    return save(fig, path)


def plot_energy_partition(path: Path) -> Path:
    """Where the head's kinetic energy goes, versus loft (rolling-exit model)."""
    path = png_path(path)
    lofts = np.linspace(8.0, 60.0, 53)
    keys = ("ball_trans", "ball_spin", "head_after", "loss")
    labels = ("Ball translation", "Ball spin", "Head after impact", "Dissipated")
    cols = (PALETTE["accent"], PALETTE["gold"], PALETTE["ink"], PALETTE["grey"])
    shares = {k: np.array([oblique_impact(lo, ImpactConfig())[k] for lo in lofts]) for k in keys}
    fig, ax = new_axes(width=7.0, height=3.9)
    ax.stackplot(lofts, *[100 * shares[k] for k in keys], labels=labels, colors=cols, alpha=0.85)
    ax.set_xlabel("Effective loft at impact (deg)")
    ax.set_ylabel("Share of head kinetic energy (%)")
    ax.set_title("What Kelley Calls Compression Leakage Is Energy Partition")
    ax.set_ylim(0, 100)
    ax.legend(fontsize=8, loc="upper right", framealpha=0.95)
    return save(fig, path)


WOOD_VERTICAL = (
    ("Driver", 10.5, 0.83, 0.08),
    ("7-iron", 33.0, 0.81, 0.05),
    ("Wedge", 50.0, 0.72, 0.06),
)  # Wood et al. 2018 Table 1; lofts assumed


def plot_launch_ratio(path: Path) -> Path:
    """Launch angle / loft and spin versus loft; Wood et al. (2018) means overlaid."""
    path = png_path(path)
    lofts = np.linspace(6.0, 60.0, 55)
    out = [oblique_impact(lo, ImpactConfig()) for lo in lofts]
    fig, (a1, a2) = new_axes(ncols=2, width=9.2, height=3.9)
    a1.plot(
        lofts,
        [o["launch_deg"] / lo for o, lo in zip(out, lofts, strict=True)],
        color=PALETTE["ink"],
        label="Rolling-exit model",
    )
    for name, lo, mean, ci in WOOD_VERTICAL:
        a1.errorbar(lo, mean, yerr=ci, xerr=4.0, fmt="o", color=PALETTE["accent"], ms=4)
        a1.annotate(name, (lo, mean + ci + 0.01), fontsize=8, ha="center")
    a1.set_ylim(0.5, 1.0)
    a1.set_xlabel("Effective loft (deg)")
    a1.set_ylabel("Launch angle / loft")
    a1.set_title("Ball Launches Between Face and Path")
    a1.legend(frameon=False, fontsize=8, loc="lower left")
    a2.plot(lofts, [o["spin_rpm"] for o in out], color=PALETTE["teal"])
    a2.set_xlabel("Effective loft (deg)")
    a2.set_ylabel("Backspin (rpm) at 44.5 m/s head speed")
    a2.set_title("Spin Comes From Loft and Friction")
    return save(fig, path)
