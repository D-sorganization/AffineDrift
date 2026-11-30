"""Chapter 4: what Kelley calls centrifugal force, computed in an inertial frame.

The force the hands exert on the club is F = m_c (a_G - g), where a_G is the acceleration of
the club's centre of mass (Newton's second law for the club as a free body; Taylor 2005).
Its component along the shaft, pointing from clubhead toward the hands, is the shaft tension:
the real, measurable counterpart of the 'centrifugal pull' that a golfer feels.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from . import dp_model as dp
from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

LATE_WINDOW = 0.030  # s before impact used for the 'late' tangential comparison
PULL_DISTANCE = 0.08  # m, the order of hand pull-in reported by Miura (2001)
PULL_DURATION = 0.040  # s, the impact-stage window used by Miura (2001)


def baseline_run() -> dict[str, Any]:
    """Baseline downswing with natural release."""
    return dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE)


def grip_force_summary() -> dict[str, Any]:
    """Peak shaft tension versus late tangential (lever-like) grip force."""
    r = baseline_run()
    t = r["t"]
    late = t >= t[-1] - LATE_WINDOW
    tension = -r["grip_radial"]
    return {
        "peak_tension": float(tension.max()),
        "tension_at_impact": float(tension[-1]),
        "peak_abs_tangential_late": float(np.abs(r["grip_tangential"][late]).max()),
        "peak_abs_tangential": float(np.abs(r["grip_tangential"]).max()),
        "impact_speed": r["impact_speed"],
        "release_time": r["release_time"],
        "impact_time": float(t[-1]),
    }


def plot_grip_force(path: Path) -> Path:
    """Plot shaft tension and the across-shaft grip force; returns the PNG path."""
    path = png_path(path)
    r = baseline_run()
    t_ms = 1e3 * r["t"]
    fig, ax = new_axes(width=7.0, height=4.2)
    ax.plot(t_ms, -r["grip_radial"], color=PALETTE["ink"], label="Shaft tension (along shaft)")
    ax.plot(
        t_ms,
        r["grip_tangential"],
        color=PALETTE["accent"],
        label="Grip force across shaft (tangential)",
    )
    ax.axvline(1e3 * r["release_time"], color=PALETTE["grey"], ls="--", lw=0.9)
    ax.text(
        1e3 * r["release_time"] + 3,
        ax.get_ylim()[1] * 0.85,
        "Natural release",
        fontsize=8,
        color=PALETTE["grey"],
    )
    ax.set_xlabel("Time from start of downswing (ms)")
    ax.set_ylabel("Force from hands on club (N)")
    ax.set_title("Grip Force Components in a Planar Double-Pendulum Downswing")
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, path)


def _pull_profile(t_start: float) -> Callable[[float], tuple[float, float]]:
    """Constant upward hub acceleration that moves the hub PULL_DISTANCE in PULL_DURATION."""
    accel = 2.0 * PULL_DISTANCE / PULL_DURATION**2

    def hub(t: float) -> tuple[float, float]:
        """Hub acceleration (x, y) at time t."""
        return (0.0, accel) if t_start <= t <= t_start + PULL_DURATION else (0.0, 0.0)

    return hub


def _pull_runs() -> tuple[Any, ...]:
    """Baseline run and a run with the hub pulled inward just before impact."""
    base = baseline_run()
    t_start = float(base["t"][-1]) - PULL_DURATION
    pulled = dp.simulate(
        dp.DPParams(), dp.BASELINE_TORQUE, dp.Controls(hub_accel=_pull_profile(t_start))
    )
    return base, pulled


def inward_pull_speeds() -> tuple[Any, ...]:
    """Horizontal (ball-direction) clubhead speed at impact without and with an inward pull."""
    base, pulled = _pull_runs()
    return float(abs(base["v_head"][0, -1])), float(abs(pulled["v_head"][0, -1]))


def plot_inward_pull(path: Path) -> Path:
    """Plot clubhead speed with and without the late inward pull; returns the PNG path."""
    path = png_path(path)
    base, pulled = _pull_runs()
    fig, ax = new_axes(width=7.0, height=4.2)
    for r, col, lab in (
        (base, PALETTE["grey"], "Fixed hub"),
        (pulled, PALETTE["teal"], "Hub pulled 8 cm in the last 40 ms"),
    ):
        ax.plot(1e3 * r["t"], np.hypot(*r["v_head"]), color=col, label=lab)
    ax.set_xlim(150, 1e3 * max(base["t"][-1], pulled["t"][-1]) + 5)
    ax.set_xlabel("Time from start of downswing (ms)")
    ax.set_ylabel("Clubhead speed (m/s)")
    ax.set_title("Effect of Pulling the Hub Inward Late in the Downswing")
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, path)


def fictitious_force_work_inertial(n: int = 2001) -> float:
    """Work done by the real (centripetal) string force on a mass in uniform circular motion.

    In the inertial frame there is no centrifugal force; the inward tension is perpendicular
    to the velocity at every instant, so its power, and hence its work, is zero.
    """
    require(n >= 3, "need at least three samples", n)
    mass, radius, omega = 0.2, 1.0, 40.0
    t = np.linspace(0.0, 2 * np.pi / omega, n)
    pos = radius * np.array([np.cos(omega * t), np.sin(omega * t)])
    vel = radius * omega * np.array([-np.sin(omega * t), np.cos(omega * t)])
    tension = -mass * omega**2 * pos
    return float(np.trapezoid((tension * vel).sum(0), t))


def rotating_frame_terms() -> dict[str, Any]:
    """Fictitious-force magnitudes (N) on the club, in a frame turning with the arm.

    With the hub fixed, r is the hub-to-club-COM vector and v_rel the COM velocity seen in the
    frame rotating at the arm's rate w1 (angular acceleration a1). The three terms of
    eq-ch04-rotating are m w1^2 |r| (centrifugal), 2 m |w1| |v_rel| (Coriolis) and m |a1| |r|
    (Euler). No precondition: the baseline run is fixed.
    """
    p = dp.DPParams()
    r = baseline_run()
    m2, c2, _ = p.club
    th1, th2, w1, w2 = r["theta1"], r["theta2"], r["omega1"], r["omega2"]
    pos = p.arm_length * np.array([np.sin(th1), -np.cos(th1)])
    pos = pos + c2 * np.array([np.sin(th2), -np.cos(th2)])
    vel = p.arm_length * w1 * np.array([np.cos(th1), np.sin(th1)])
    vel = vel + c2 * w2 * np.array([np.cos(th2), np.sin(th2)])
    v_rel = vel - w1 * np.array([-pos[1], pos[0]])
    radius = np.hypot(*pos)
    return {
        "t": r["t"],
        "centrifugal": m2 * w1**2 * radius,
        "coriolis": 2.0 * m2 * np.abs(w1) * np.hypot(*v_rel),
        "euler": m2 * np.abs(r["alpha1"]) * radius,
        "release_time": r["release_time"],
    }


def plot_frame_terms(path: Path) -> Path:
    """The three fictitious forces on the club in the arm's rotating frame."""
    path = png_path(path)
    f = rotating_frame_terms()
    t_ms = 1e3 * f["t"]
    fig, ax = new_axes(width=7.0, height=4.2)
    ax.plot(t_ms, f["centrifugal"], color=PALETTE["ink"], label="Centrifugal")
    ax.plot(t_ms, f["coriolis"], color=PALETTE["accent"], label="Coriolis")
    ax.plot(t_ms, f["euler"], color=PALETTE["gold"], label="Euler (frame acceleration)")
    ax.axvline(1e3 * f["release_time"], color=PALETTE["grey"], ls=":", lw=0.9)
    ax.set_xlabel("Time from start of downswing (ms)")
    ax.set_ylabel("Fictitious force on the club (N)")
    ax.set_title("In the Arm's Rotating Frame, Centrifugal Force Is One Term of Three")
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, path)


def _tension_growth(name: str, overrides: dict[str, Any], torque_scale: float) -> dict[str, Any]:
    """Shaft tension at impact relative to release for one robustness case."""
    p = dp.DPParams(**overrides)
    r = dp.simulate(p, lambda t: torque_scale * dp.BASELINE_TORQUE(t))
    tension = -r["grip_radial"]
    at_release = float(np.interp(r["release_time"], r["t"], tension))
    return {
        "case": name,
        "tension_release": at_release,
        "tension_impact": float(tension[-1]),
        "growth": float(tension[-1] / at_release),
        "peak_before_impact_ms": float(1e3 * (r["t"][-1] - r["t"][int(np.argmax(tension))])),
    }


def tension_growth_sensitivity(cases: Any = None) -> list[Any]:
    """C02-24 robustness: shaft tension at impact over tension at release, per case."""
    from .ch05_accumulators import SENSITIVITY_CASES

    cases = SENSITIVITY_CASES if cases is None else cases
    require(len(cases) > 0, "at least one sensitivity case is required", cases)
    return [_tension_growth(*case) for case in cases]


def _cross(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """z-component of the planar cross product of two 2 x n arrays."""
    return np.asarray(a[0] * b[1] - a[1] * b[0])


def _trapz(y: np.ndarray, t: np.ndarray) -> float:
    """Trapezoidal integral of samples y over times t."""
    return float(np.sum(0.5 * (y[1:] + y[:-1]) * np.diff(t)))


def club_angular_impulse(wrist_torque: float = 0.0) -> dict[str, Any]:
    """Change in the club's angular momentum about the fixed hub versus the external impulse.

    For the club as a free body, dL_O/dt = r_W x F_grip + r_G x m_c g + tau_couple about the
    fixed hub O (Taylor 2005). The three terms are integrated over the downswing and compared
    with L_O(impact) - L_O(top). wrist_torque is a constant post-release torque (N m).
    """
    p = dp.DPParams()
    drive = dp.signed_drive(dp.BASELINE_TORQUE, dp.Controls(wrist_torque=wrist_torque))
    r = dp.simulate(p, dp.BASELINE_TORQUE, dp.Controls(wrist_torque=wrist_torque))
    t, th1, th2, w1, w2 = r["t"], r["theta1"], r["theta2"], r["omega1"], r["omega2"]
    m_c, c, i_c = p.club
    e1 = np.array([np.sin(th1), -np.cos(th1)])
    e2 = np.array([np.sin(th2), -np.cos(th2)])
    r_w = p.arm_length * e1
    r_g = r_w + c * e2
    v_g = p.arm_length * w1 * np.array([np.cos(th1), np.sin(th1)])
    v_g = v_g + c * w2 * np.array([np.cos(th2), np.sin(th2)])
    ang_mom = m_c * _cross(r_g, v_g) + i_c * w2
    locked = r["phase"] == "locked"
    couple = np.array(r["wrist_torque_on_club"], dtype=float)
    y = np.array([th1, th2, w1, w2])
    couple[locked] = [
        dp.locked_wrist_torque(p, tt, yy, drive)
        for tt, yy in zip(t[locked], y.T[locked], strict=True)
    ]
    weight = np.array([np.zeros_like(t), -p.g_plane * m_c * np.ones_like(t)])
    terms = {
        "grip": _trapz(_cross(r_w, r["grip_force"]), t),
        "gravity": _trapz(_cross(r_g, weight), t),
        "couple": _trapz(couple, t),
    }
    change = float(ang_mom[-1] - ang_mom[0])
    total = sum(terms.values())
    return {"change": change, "impulse": total, "terms": terms, "residual": change - total}


def segment_peak_order(wrist_torque: float = 0.0) -> bool:
    """True if the arm's angular speed peaks before the club's (a proximal-to-distal order)."""
    r = dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE, dp.Controls(wrist_torque=wrist_torque))
    return bool(np.argmax(-r["omega1"]) < np.argmax(-r["omega2"]))
