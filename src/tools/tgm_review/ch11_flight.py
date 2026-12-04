"""Chapter 11: ball flight, spin, the 'Venturi effect' and the plane line versus the D-plane.

Flight model: point-mass ball with drag and Magnus lift, integrated in 3-D.
Coordinates: x toward the target, y up, z to the golfer's right (right-handed golfer).
Aerodynamic coefficients follow the Smits and Smith (1994) driver model as reproduced by
Mehta and Pallis (2001): C_L = 0.54 S^0.4 and C_D = 0.24 + 0.18 S + 0.06 sin(pi (Re -
90,000)/200,000), stated for 70,000 < Re < 210,000 and 0.08 < S < 0.2. Outside that range
the formula is an extrapolation; Re is clipped to the stated range. Spin decays at 4 % per
second (the value used by Lyu et al. 2018). Air density 1.204 kg/m^3 and kinematic viscosity
1.5e-5 m^2/s (20 C, sea level) are assumptions. The model has no unsteady side forces, so
it cannot represent knuckling (Watts and Sawyer 1975) or the low-Re reverse Magnus effect
(Lyu, Kensrud and Smith 2020).

Launch conditions come from the rolling-exit oblique impact of chapter 10, written in 3-D.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import minimize_scalar

from . import ch10_impact as imp
from ._contracts import require
from ._events import Event
from ._style import PALETTE, new_axes, png_path, save
from .dp_dynamics import GRAVITY_M_S2

RHO = 1.204
NU = 1.5e-5
MASS = 0.0459
RADIUS = imp.BALL_RADIUS
AREA = np.pi * RADIUS**2
SPIN_DECAY = 0.04  # 1/s
WOOD_HORIZONTAL = (
    ("Driver", 10.5, 0.76, 0.08),
    ("7-iron", 33.0, 0.69, 0.03),
    ("Wedge", 50.0, 0.61, 0.07),
)  # Wood et al. 2018 Table 1; lofts assumed
WOOD_ROBOT_7IRON = (33.0, 0.63, 0.04)  # Wood et al. 2018 Table 1, robot, n = 15


@dataclass(frozen=True)
class Launch:
    velocity: tuple[Any, ...]  # m/s, (x, y, z)
    spin: tuple[Any, ...]  # rad/s vector


@dataclass(frozen=True)
class ClubDelivery:
    """Head state at impact. Angles in degrees; face and path positive to the right."""

    face_deg: float = 0.0
    path_deg: float = 0.0
    loft_deg: float = 12.0
    attack_deg: float = 0.0


def aero_coeffs(spin_factor: float, reynolds: float) -> tuple[Any, ...]:
    """Return (C_L, C_D) for spin factor S = r*omega/V and Reynolds number Re."""
    require(spin_factor >= 0.0, "spin factor must be non-negative", spin_factor)
    require(reynolds > 0.0, "Reynolds number must be positive", reynolds)
    s = max(0.0, float(spin_factor))
    re = float(np.clip(reynolds, 7.0e4, 2.1e5))
    c_l = 0.54 * s**0.4 if s > 0 else 0.0
    c_d = 0.24 + 0.18 * s + 0.06 * np.sin(np.pi * (re - 9.0e4) / 2.0e5)
    return c_l, float(c_d)


def _accel(t: float, state: np.ndarray, spin0: np.ndarray) -> np.ndarray:
    """State derivative of the ball in flight: gravity, drag and spin lift (spin decays)."""
    vel = state[3:]
    speed = float(np.linalg.norm(vel))
    omega = spin0 * np.exp(-SPIN_DECAY * t)
    cross = np.cross(omega, vel)
    s = RADIUS * float(np.linalg.norm(cross)) / (speed * speed) if speed > 0 else 0.0
    c_l, c_d = aero_coeffs(s, speed * 2.0 * RADIUS / NU)
    q = 0.5 * RHO * AREA * speed / MASS
    lift = q * c_l * speed * cross / np.linalg.norm(cross) if np.any(cross) else np.zeros(3)
    acc = -q * c_d * vel + lift + np.array([0.0, -GRAVITY_M_S2, 0.0])
    return np.concatenate([vel, acc])


def simulate_flight(launch: Launch) -> dict[str, Any]:
    """Integrate until the ball returns to launch height. Returns path and summary."""
    require(float(np.linalg.norm(launch.velocity)) > 0.0, "launch speed must be positive")
    spin0 = np.asarray(launch.spin, dtype=float)

    def height(_t: float, y: Any, *_a: Any) -> Any:
        """Height above launch; the flight ends when it falls through zero."""
        return y[1]

    land = Event(height, direction=-1.0)
    y0 = np.concatenate([np.zeros(3), np.asarray(launch.velocity, dtype=float)])
    sol = solve_ivp(
        _accel, (0.0, 20.0), y0, args=(spin0,), events=land, max_step=0.01, rtol=1e-8, atol=1e-10
    )
    x, y, z = sol.y[0], sol.y[1], sol.y[2]
    return {
        "t": sol.t,
        "x": x,
        "y": y,
        "z": z,
        "carry": float(x[-1]),
        "lateral": float(z[-1]),
        "apex": float(y.max()),
        "flight_time": float(sol.t[-1]),
    }


def launch_backspin(speed: float, elevation_deg: float, spin_rpm: float, tilt_deg: float) -> Launch:
    """Launch toward the target; negative spin_rpm is topspin; + tilt curves right."""
    require(speed > 0.0, "speed must be positive", speed)
    require(-90.0 < elevation_deg < 90.0, "elevation must be in (-90, 90) deg", elevation_deg)
    el = np.radians(elevation_deg)
    vel = speed * np.array([np.cos(el), np.sin(el), 0.0])
    tilt = np.radians(tilt_deg)
    axis = np.array([-np.sin(el) * np.sin(tilt), np.cos(el) * np.sin(tilt), np.cos(tilt)])
    axis_perp = axis - axis.dot(vel / speed) * vel / speed
    axis_perp /= np.linalg.norm(axis_perp)
    return Launch(tuple(vel), tuple(spin_rpm * 2.0 * np.pi / 60.0 * axis_perp))


def _unit(theta_up: float, theta_right: float) -> np.ndarray:
    """Unit vector at elevation theta_up and rightward angle theta_right (degrees)."""
    a, b = np.radians(theta_up), np.radians(theta_right)
    return np.array([np.cos(a) * np.cos(b), np.sin(a), np.cos(a) * np.sin(b)])


def launch_from_club(club: ClubDelivery, cfg: imp.ImpactConfig | None = None) -> Launch:
    """3-D rolling-exit impact: ball velocity and spin from face normal and head velocity."""
    require(0.0 < club.loft_deg < 90.0, "loft must be in (0, 90) deg", club.loft_deg)
    cfg = cfg or imp.ImpactConfig()
    ratio = cfg.ball_mass / cfg.head_mass
    normal = _unit(club.loft_deg, club.face_deg)
    v_head = cfg.head_speed * _unit(club.attack_deg, club.path_deg)
    v_n = v_head.dot(normal)
    v_t = v_head - v_n * normal
    vb_t = v_t / (1.0 + 1.0 / imp.SHAPE_K + ratio)
    v_ball = (1.0 + cfg.cor) * v_n / (1.0 + ratio) * normal + vb_t
    spin = -np.cross(normal, vb_t) / (imp.SHAPE_K * RADIUS)
    return Launch(tuple(v_ball), tuple(spin))


def face_weight(loft_deg: float) -> float:
    """Share of a small face-angle change that appears in the horizontal launch direction."""
    require(0.0 < loft_deg < 90.0, "loft must be in (0, 90) deg", loft_deg)
    launch = launch_from_club(ClubDelivery(face_deg=1.0, loft_deg=loft_deg))
    v = launch.velocity
    return float(np.degrees(np.arctan2(v[2], v[0])) / 1.0)


def carry_for_attack(attack_deg: float, dynamic_loft: float = 12.0) -> float:
    """Driver carry (m) at the default head speed for a given attack angle."""
    require(-20.0 <= attack_deg <= 20.0, "attack angle must be within +/-20 deg", attack_deg)
    require(0.0 < dynamic_loft < 60.0, "dynamic loft must be in (0, 60) deg", dynamic_loft)
    club = ClubDelivery(loft_deg=dynamic_loft, attack_deg=attack_deg)
    return simulate_flight(launch_from_club(club))["carry"]


def best_carry_for_attack(attack_deg: float) -> tuple[Any, ...]:
    """Return (carry, dynamic loft) maximising carry for an attack angle (loft 8-24 deg)."""
    require(-20.0 <= attack_deg <= 20.0, "attack angle must be within +/-20 deg", attack_deg)
    res = minimize_scalar(
        lambda lo: -carry_for_attack(attack_deg, lo),
        bounds=(8.0, 24.0),
        method="bounded",
        options={"xatol": 0.1},
    )
    return float(-res.fun), float(res.x)


def plot_spin_trajectories(path: Path) -> Path:
    """Side view: same launch speed and angle, different spin."""
    path = png_path(path)
    fig, ax = new_axes(width=8.0, height=3.9)
    cases = (
        (3500, PALETTE["violet"]),
        (2500, PALETTE["ink"]),
        (1500, PALETTE["teal"]),
        (500, PALETTE["gold"]),
        (0, PALETTE["grey"]),
        (-1500, PALETTE["accent"]),
    )
    for rpm, col in cases:
        run = simulate_flight(launch_backspin(70.0, 11.0, rpm, 0.0))
        label = f"{rpm} rpm backspin" if rpm >= 0 else f"{-rpm} rpm topspin"
        ax.plot(run["x"], run["y"], color=col, label=f"{label}: {run['carry']:.0f} m")
    ax.set_xlabel("Distance (m)")
    ax.set_ylabel("Height (m)")
    ax.set_title("Less Spin Means Less Lift, Not Wobble (70 m/s, 11°)")
    ax.legend(frameon=False, fontsize=8)
    return save(fig, path)


def plot_face_path(path: Path) -> Path:
    """Top view: start line follows the face, curvature follows face-to-path."""
    path = png_path(path)
    cases = (
        ((0.0, 0.0), PALETTE["ink"]),
        ((2.0, 0.0), PALETTE["accent"]),
        ((0.0, 4.0), PALETTE["teal"]),
        ((2.0, 4.0), PALETTE["violet"]),
        ((-2.0, -4.0), PALETTE["gold"]),
    )
    fig, ax = new_axes(width=8.0, height=3.9)
    for (face, pth), col in cases:
        run = simulate_flight(launch_from_club(ClubDelivery(face_deg=face, path_deg=pth)))
        ax.plot(run["x"], run["z"], color=col, label=f"Face {face:+.0f}, path {pth:+.0f} deg")
    ax.axhline(0.0, color=PALETTE["grey"], lw=0.8, ls=":")
    ax.set_xlabel("Distance toward target (m)")
    ax.set_ylabel("Right of target line (m)")
    ax.set_title("Driver Flight From Face and Path (Plan View)")
    ax.legend(frameon=False, fontsize=8)
    return save(fig, path)


def plot_face_weight(path: Path) -> Path:
    """Model face weight versus loft with Wood et al. (2018) horizontal means overlaid."""
    path = png_path(path)
    lofts = np.linspace(6.0, 60.0, 55)
    fig, ax = new_axes(width=7.0, height=3.9)
    ax.plot(
        lofts, [face_weight(lo) for lo in lofts], color=PALETTE["ink"], label="Rolling-exit model"
    )
    for name, lo, mean, ci in WOOD_HORIZONTAL:
        ax.errorbar(lo, mean, yerr=ci, xerr=4.0, fmt="o", color=PALETTE["accent"], ms=4)
        ax.annotate(name, (lo, mean - ci - 0.035), fontsize=8, ha="center")
    lo, mean, ci = WOOD_ROBOT_7IRON
    ax.errorbar(lo + 2.0, mean, yerr=ci, fmt="s", color=PALETTE["grey"], ms=4, label="Robot 7-iron")
    ax.axhline(0.85, color=PALETTE["grey"], ls="--", lw=1)
    ax.text(36, 0.86, "85 % TrackMan rule of thumb (2009)", fontsize=8, color=PALETTE["grey"])
    ax.set_ylim(0.45, 1.0)
    ax.set_xlabel("Effective loft (deg)")
    ax.set_ylabel("Share of face angle in start direction")
    ax.set_title("How Much Does the Face Set the Start Line?")
    ax.legend(frameon=False, fontsize=8, loc="lower left")
    return save(fig, path)


def plot_attack_carry(path: Path) -> Path:
    """Driver carry versus attack angle: fixed dynamic lofts and the best-loft envelope."""
    path = png_path(path)
    attacks = np.linspace(-5.0, 5.0, 11)
    fig, ax = new_axes(width=7.0, height=3.9)
    for loft, col in ((10.0, PALETTE["teal"]), (12.0, PALETTE["gold"]), (14.0, PALETTE["violet"])):
        ax.plot(
            attacks,
            [carry_for_attack(a, loft) for a in attacks],
            color=col,
            label=f"Dynamic loft fixed at {loft:.0f} deg",
        )
    best = [best_carry_for_attack(a)[0] for a in attacks]
    ax.plot(attacks, best, color=PALETTE["ink"], lw=2.2, label="Best dynamic loft for each")
    ax.axvline(0.0, color=PALETTE["grey"], ls=":", lw=1)
    ax.set_xlabel("Attack angle (deg; + is hitting up, after the low point)")
    ax.set_ylabel("Carry (m) at 44.5 m/s head speed")
    ax.set_title("Driver Carry Versus Attack Angle")
    ax.legend(frameon=False, fontsize=8)
    return save(fig, path)
