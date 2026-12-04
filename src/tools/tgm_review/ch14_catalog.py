"""Chapter 14: the 24 components, the size of the catalogue, and redundancy.

Variation counts per component are Kelley's own, from the chapter 11 summary tables of our
copy (pp. 209-218), verified page by page against photographs; open-ended "X" classifications
are not counted. The counts sum to 144, the total Kelley prints on p. 209, and their product is
446,512,500,000,000,000 (about 4.47e17). The product is an upper bound on the number of
distinct stroke patterns, because TGM chapter 13 declares some combinations incompatible.

Redundancy: a planar three-link chain (trunk-to-shoulder link, lead arm, club) has three
joint rates and a two-dimensional clubhead velocity, so a one-dimensional family of joint
rates gives the same clubhead velocity. Link lengths: arm 0.62 m and club 1.12 m (dp_model);
a 0.20 m trunk-to-shoulder link is an assumption.
"""

from __future__ import annotations

from math import comb
from pathlib import Path
from typing import Any

import numpy as np

from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

COMPONENTS = (
    (1, "Grips, basic", 5),
    (2, "Grips, types", 7),
    (3, "Strokes, basic", 10),
    (4, "Strokes, types", 15),
    (5, "Plane line", 5),
    (6, "Plane angle, basic", 5),
    (7, "Plane angle, variations", 8),
    (8, "Fix assembly point", 3),
    (9, "Address", 4),
    (10, "Hinge actions", 5),
    (11, "Pressure point combinations", 15),
    (12, "Pivot", 4),
    (13, "Shoulder turn", 5),
    (14, "Hip turn", 5),
    (15, "Hip action", 4),
    (16, "Knee action", 5),
    (17, "Foot action", 5),
    (18, "Left wrist action", 7),
    (19, "Lag loading", 3),
    (20, "Trigger types", 5),
    (21, "Power package assembly", 5),
    (22, "Power package loading", 3),
    (23, "Power package delivery path", 5),
    (24, "Power package release", 6),
)
KELLEY_TOTAL_VARIATIONS = 144  # printed on p. 209 of our copy
LINKS = (0.20, 0.62, 1.12)  # m
IMPACT_POSTURE = np.radians((20.0, -10.0, 0.0))  # absolute link angles from downward vertical


def subset_count(n: int) -> int:
    """Number of non-empty subsets of n items (Kelley's point and accumulator combinations)."""
    require(n >= 0, "n must be non-negative", n)
    return sum(comb(n, k) for k in range(1, n + 1))


def pattern_count() -> int:
    """Exact product of Kelley's variation counts across the 24 components."""
    require(len(COMPONENTS) == 24, "Kelley lists 24 components", len(COMPONENTS))
    total = 1
    for _, _, count in COMPONENTS:
        total *= count
    return total


def log10_pattern_count() -> float:
    """log10 of the product of variation counts across the 24 components."""
    return float(np.log10(float(pattern_count())))


def planar_jacobian(q: Any) -> np.ndarray:
    """2x3 map from absolute link angular rates to clubhead velocity (x, y)."""
    require(len(q) == len(LINKS), "need one angle per link", len(q))
    return np.array(
        [
            [ell * np.cos(a) for ell, a in zip(LINKS, q, strict=True)],
            [ell * np.sin(a) for ell, a in zip(LINKS, q, strict=True)],
        ]
    )


def _null_vector(jac: np.ndarray) -> np.ndarray:
    """Null-space direction of the Jacobian, scaled so the trunk rate is 1."""
    vec = np.linalg.svd(jac)[2][-1]
    return vec / vec[0]


def joint_rates_for(speed: float, null_amount: float, q: Any = IMPACT_POSTURE) -> np.ndarray:
    """Joint rates giving clubhead speed along +x, shifted by null_amount (rad/s of trunk)."""
    require(speed >= 0.0, "speed must be non-negative", speed)
    require(len(q) == len(LINKS), "need one angle per link", len(q))
    jac = planar_jacobian(q)
    base = np.linalg.pinv(jac) @ np.array([speed, 0.0])
    return base + null_amount * _null_vector(jac)


def plot_catalog(path: Path) -> Path:
    """Variation counts per component and the cumulative number of patterns (log scale)."""
    path = png_path(path)
    names = [f"{n}. {name}" for n, name, _ in COMPONENTS]
    counts = np.array([c[2] for c in COMPONENTS])
    fig, (a1, a2) = new_axes(ncols=2, width=10.0, height=6.0)
    y = np.arange(len(COMPONENTS))[::-1]
    a1.barh(y, counts, color=PALETTE["ink"])
    a1.set_yticks(y, names, fontsize=7)
    a1.set_xlabel("Variations listed (Kelley's chapter 11 tables)")
    a1.set_title("Variations per Component")
    steps = np.arange(1, len(COMPONENTS) + 1)
    a2.plot(steps, np.cumsum(np.log10(counts)), color=PALETTE["ink"], marker="o", ms=3)
    a2.set_xlabel("Components included (in TGM order)")
    a2.set_ylabel("log10 of possible patterns")
    a2.set_title("Size of the Pattern Space")
    return save(fig, path)


def plot_redundancy(path: Path) -> Path:
    """Joint-rate combinations that give the same 44.5 m/s clubhead velocity."""
    path = png_path(path)
    amounts = np.linspace(-8.0, 8.0, 81)
    rates = np.array([joint_rates_for(44.5, a) for a in amounts])
    fig, ax = new_axes(width=7.0, height=3.8)
    labels = ("Trunk-to-shoulder link", "Lead arm", "Club")
    cols = (PALETTE["teal"], PALETTE["ink"], PALETTE["accent"])
    for k in range(3):
        ax.plot(amounts, rates[:, k], color=cols[k], label=labels[k])
    ax.set_xlabel("Position along the redundant family (rad/s of extra trunk rate)")
    ax.set_ylabel("Link angular rate (rad/s)")
    ax.set_title("Many Joint Patterns, One Clubhead Velocity")
    ax.legend(frameon=False, fontsize=8)
    return save(fig, path)
