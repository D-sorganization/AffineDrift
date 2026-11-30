"""Chapter 8: inclined-plane geometry (straight plane line, attack angle and path).

Coordinates: x along the target line, y horizontal and pointing away from the golfer toward
the ball side, z up. The 'plane line' is the x axis. An inclined plane of angle beta contains
the x axis and rises toward the golfer along u = (0, -cos beta, sin beta); its unit normal is
n = (0, sin beta, cos beta). Pure geometry; no physical parameters are assumed.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

HANDS_UP_PLANE = 0.9  # m from the plane line to the hands, measured up the plane (assumption)


def _plane_vectors(plane_deg: float) -> tuple[Any, ...]:
    """In-plane unit vector toward the plane line and the plane normal for a plane angle."""
    b = np.radians(plane_deg)
    u = np.array([0.0, -np.cos(b), np.sin(b)])
    n = np.array([0.0, np.sin(b), np.cos(b)])
    return u, n


def miss_distance(shaft_angle: float, hub_offset: float = 0.0, plane_deg: float = 60.0) -> float:
    """Distance (m) from the plane line at which the extended shaft meets the ground.

    shaft_angle is the angle (rad) of the shaft within the plane, measured from the plane's
    fall line; hub_offset (m) displaces the hands along the plane normal while the shaft stays
    parallel to the plane. With zero offset the shaft lies in the plane, so its ground point
    lies on the plane line exactly.
    """
    require(0.0 < plane_deg < 90.0, "plane angle must lie in (0, 90) degrees", plane_deg)
    require(0.0 <= shaft_angle < np.pi / 2, "shaft angle must lie in [0, pi/2) rad", shaft_angle)
    u, n = _plane_vectors(plane_deg)
    ex = np.array([1.0, 0.0, 0.0])
    hands = HANDS_UP_PLANE * u + hub_offset * n
    d = -np.cos(shaft_angle) * u + np.sin(shaft_angle) * ex
    if d[2] >= 0:
        raise ValueError("shaft does not point toward the ground")
    s = -hands[2] / d[2]
    ground = hands + s * d
    return float(abs(ground[1]))


def plot_miss_distance(path: Path) -> Path:
    """Plot how far the shaft's extension misses the plane line against hand offset."""
    path = png_path(path)
    fig, ax = new_axes(width=7.0, height=4.0)
    offsets = np.linspace(0.0, 0.30, 61)
    for deg, col in ((45, PALETTE["teal"]), (60, PALETTE["ink"]), (75, PALETTE["gold"])):
        miss = [miss_distance(np.radians(40), o, deg) for o in offsets]
        ax.plot(100 * offsets, 100 * np.array(miss), color=col, label=f"Plane angle {deg} deg")
    ax.set_xlabel("Hands displaced off the plane (cm)")
    ax.set_ylabel("Shaft ground point from plane line (cm)")
    ax.set_title("How Far the Extended Shaft Misses the Plane Line")
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, path)


def attack_and_path(x: float, radius: float, plane_deg: float) -> tuple[Any, ...]:
    """Attack angle and path (deg) where the head crosses target-line position x.

    The head moves on a circle of the given radius in the inclined plane with its low point at
    x = 0. Attack < 0 means descending; path > 0 means moving away from the golfer (in-to-out).
    """
    require(radius > 0.0, "radius must be positive", radius)
    require(0.0 < plane_deg < 90.0, "plane angle must lie in (0, 90) degrees", plane_deg)
    psi = np.arcsin(np.clip(x / radius, -1.0, 1.0))
    u, _ = _plane_vectors(plane_deg)
    vel = np.cos(psi) * np.array([1.0, 0.0, 0.0]) + np.sin(psi) * u
    attack = np.degrees(np.arctan2(vel[2], np.hypot(vel[0], vel[1])))
    path_deg = np.degrees(np.arctan2(vel[1], vel[0]))
    return float(attack), float(path_deg)


def plot_attack_path(path: Path) -> Path:
    """Plot angle of attack and club path against ball position for two plane angles."""
    path = png_path(path)
    fig, ax = new_axes(width=7.0, height=4.0)
    xs = np.linspace(-0.15, 0.15, 121)
    for deg, ls in ((50, "--"), (60, "-")):
        ap = np.array([attack_and_path(x, 1.6, deg) for x in xs])
        ax.plot(
            100 * xs, ap[:, 0], color=PALETTE["ink"], ls=ls, label=f"Attack angle, plane {deg} deg"
        )
        ax.plot(100 * xs, ap[:, 1], color=PALETTE["accent"], ls=ls, label=f"Path, plane {deg} deg")
    ax.axhline(0, color="black", lw=0.5)
    ax.axvline(0, color=PALETTE["grey"], ls=":", lw=0.9)
    ax.set_xlabel("Ball position relative to low point (cm, + = toward target)")
    ax.set_ylabel("Angle (deg)")
    ax.set_title("Attack Angle and Path on an Inclined Circular Arc (Radius 1.6 m)")
    ax.legend(fontsize=7.5, loc="upper center", ncol=2)
    return save(fig, path)


ARC_RADIUS = 1.6  # m, clubhead arc radius about the hub near impact (model range 1.3-1.7 m)
BALL_X = -0.05  # m, ball 5 cm before the arc's low point (descending strike; assumption)


def strike_after_shift(plane_deg: float, rotation_deg: float) -> tuple[Any, ...]:
    """Attack angle and path (deg) at the ball after a plane change.

    A hinged shift changes plane_deg about the fixed plane line (Kelley's rule). A rotation
    turns the whole plane about a vertical axis by rotation_deg, which turns its ground line.
    Rotation about a vertical axis preserves the velocity's vertical component and horizontal
    magnitude, so the attack angle is unchanged and the path turns one-for-one.
    Preconditions: 0 < plane_deg < 90 and |rotation_deg| < 45.
    """
    require(abs(rotation_deg) < 45.0, "rotation must be under 45 degrees", rotation_deg)
    attack, path_deg = attack_and_path(BALL_X, ARC_RADIUS, plane_deg)
    return attack, path_deg + rotation_deg


def plot_plane_rotation(path: Path) -> Path:
    """Path and attack at the ball: hinged plane shifts versus rotating the plane line."""
    path = png_path(path)
    betas = np.linspace(45.0, 75.0, 31)
    gammas = np.linspace(-10.0, 10.0, 41)
    hinge = np.array([strike_after_shift(b, 0.0) for b in betas])
    turn = np.array([strike_after_shift(60.0, g) for g in gammas])
    fig, (a1, a2) = new_axes(ncols=2, width=9.5, height=3.9)
    a1.plot(betas, hinge[:, 0], color=PALETTE["ink"], label="Attack angle")
    a1.plot(betas, hinge[:, 1], color=PALETTE["accent"], label="Path")
    a1.set_xlabel("Plane angle after a hinged shift (deg)")
    a1.set_ylabel("Angle at the ball (deg)")
    a1.set_title("Hinged Shift: Line Fixed")
    a1.legend(fontsize=8)
    a2.plot(gammas, turn[:, 0], color=PALETTE["ink"], label="Attack angle")
    a2.plot(gammas, turn[:, 1], color=PALETTE["accent"], label="Path")
    a2.set_xlabel("Rotation of the plane about the vertical (deg)")
    a2.set_title("Rotated Plane: Line Turns")
    a2.legend(fontsize=8)
    return save(fig, path)
