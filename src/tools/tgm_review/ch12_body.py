"""Chapter 12: the stationary head, the hub and where the club bottoms out.

Kinematic superposition on the shared double-pendulum baseline (dp_model): the arm and club
angles are taken from the baseline simulation, and a prescribed hub displacement is added to
the clubhead position. The hub path is a smooth ramp, s(t) = d (t/T)^2 (3 - 2 t/T), from rest
at the top to its full value at impact. Feedback of hub motion on the segment dynamics is
ignored (chapter 7 treats hub acceleration as a power source); this module only asks where
the arc bottoms out and how it meets the ball.

Coordinates in the swing plane: x along the plane line toward the target, y up the plane.
The plane is inclined at 60 degrees to the ground (dp_model uses g cos 30 deg in-plane), so an
in-plane distance y corresponds to a vertical distance y sin 60 deg. Hub shifts below are given
as x (toward target, in plane) and vertical (converted into the plane).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from . import dp_model
from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

PLANE_DEG = 60.0
SIN_PLANE = np.sin(np.radians(PLANE_DEG))


@lru_cache(maxsize=1)
def _baseline() -> tuple[Any, ...]:
    """Clubhead path relative to the hub, run past impact; ball at the arc's lowest point."""
    p = dp_model.DPParams()
    run = dp_model.simulate(
        p, dp_model.BASELINE_TORQUE, dp_model.Controls(t_max=0.30, stop_at_impact=False)
    )
    l1, l2 = p.arm_length, p.club_length
    x = -(l1 * np.sin(run["theta1"]) + l2 * np.sin(run["theta2"]))  # + toward target
    y = -l1 * np.cos(run["theta1"]) - l2 * np.cos(run["theta2"])
    i_ball = int(np.argmin(y))
    return run["t"], x - x[i_ball], y - y[i_ball], i_ball


def hub_ramp(t: Any, duration: float, distance: float) -> np.ndarray:
    """Smooth hub displacement from rest (0) to distance at t = duration."""
    require(duration > 0.0, "duration must be positive", duration)
    s = np.clip(np.asarray(t, dtype=float) / duration, 0.0, 1.0)
    return distance * s * s * (3.0 - 2.0 * s)


def _shifted_path(forward_m: float, vertical_m: float) -> tuple[Any, ...]:
    """Baseline clubhead path with the hub moved forward and up by impact."""
    t, x, y, i_ball = _baseline()
    dx = hub_ramp(t, t[i_ball], forward_m)
    dy = hub_ramp(t, t[i_ball], vertical_m / SIN_PLANE)
    return x + dx, y + dy


def strike(forward_m: float, vertical_m: float) -> dict[str, Any]:
    """Low point, height error at the ball and attack angle for a given hub shift."""
    require(abs(forward_m) < 0.3 and abs(vertical_m) < 0.3, "hub shifts must be under 0.3 m")
    xs, ys = _shifted_path(forward_m, vertical_m)
    near = (np.abs(xs) < 0.5) & (ys < 0.3)
    xs, ys = xs[near], ys[near]
    order = np.argsort(xs)
    xs, ys = xs[order], ys[order]
    h_ball = np.interp(0.0, xs, ys)
    slope = np.interp(0.0, xs, np.gradient(ys, xs))
    attack = np.degrees(np.arctan(slope * SIN_PLANE))
    return {
        "low_point_cm": float(100 * xs[np.argmin(ys)]),
        "height_error_cm": float(100 * h_ball * SIN_PLANE),
        "attack_deg": float(attack),
    }


def plot_hub_paths(path: Path) -> Path:
    """Clubhead path near the ball for a fixed hub and three hub movements."""
    path = png_path(path)
    cases = (
        ((0.0, 0.0), "Fixed hub", PALETTE["ink"]),
        ((0.05, 0.0), "Hub 5 cm toward target", PALETTE["teal"]),
        ((0.05, 0.02), "Hub 5 cm toward target, 2 cm up", PALETTE["violet"]),
        ((0.0, -0.02), "Hub 2 cm down", PALETTE["accent"]),
    )
    fig, ax = new_axes(width=8.0, height=3.8)
    for (fwd, up), label, col in cases:
        xs, ys = _shifted_path(fwd, up)
        keep = (np.abs(xs) < 0.35) & (ys < 0.3)
        ax.plot(100 * xs[keep], 100 * ys[keep] * SIN_PLANE, color=col, label=label)
    ax.plot([0], [0], "o", color=PALETTE["gold"], ms=8, label="Bottom of ball")
    ax.axhline(0.0, color=PALETTE["grey"], lw=0.8, ls=":")
    ax.set_ylim(-4, 10)
    ax.set_xlabel("Distance along plane line (cm; + toward target)")
    ax.set_ylabel("Clubhead height above ball bottom (cm)")
    ax.set_title("Where the Arc Bottoms Out When the Hub Moves")
    ax.legend(frameon=False, fontsize=8, loc="upper center")
    return save(fig, path)


def plot_hub_sensitivity(path: Path) -> Path:
    """Low point and strike-height error versus hub shift."""
    path = png_path(path)
    shifts = np.linspace(-0.06, 0.06, 13)
    fig, (a1, a2) = new_axes(ncols=2, width=9.0, height=3.6)
    fwd = [strike(s, 0.0) for s in shifts]
    a1.plot(100 * shifts, [r["low_point_cm"] for r in fwd], color=PALETTE["teal"])
    a1b = a1.twinx()
    a1b.plot(100 * shifts, [r["attack_deg"] for r in fwd], color=PALETTE["violet"], ls="--")
    a1.set_xlabel("Hub shift toward target at impact (cm)")
    a1.set_ylabel("Low point relative to ball (cm)", color=PALETTE["teal"])
    a1b.set_ylabel("Attack angle (deg)", color=PALETTE["violet"])
    a1.set_title("Sway Moves the Low Point")
    vert = [strike(0.0, s / 2.0) for s in shifts]
    a2.plot(50 * shifts, [r["height_error_cm"] for r in vert], color=PALETTE["accent"])
    a2.axhline(0.0, color=PALETTE["grey"], lw=0.8, ls=":")
    a2.set_xlabel("Hub rise (+) or drop (-) at impact (cm)")
    a2.set_ylabel("Clubhead height at the ball (cm)")
    a2.set_title("Bob Moves the Strike Height One for One")
    return save(fig, path)
