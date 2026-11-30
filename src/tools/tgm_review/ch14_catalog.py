"""Chapter 14: the 24 components, the size of the catalogue, and redundancy.

Variation counts per component are approximate lower and upper bounds read from the private
OCR of TGM chapters 10 and 11 (11-0 summary). They will be re-checked against the improved
transcription; open-ended "X" classifications are not counted. The product of the counts is
an upper bound on the number of distinct stroke patterns, because TGM chapter 13 declares
some components incompatible.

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
    (1, "Grips, basic", 5, 5),
    (2, "Grips, types", 5, 7),
    (3, "Strokes, basic", 11, 11),
    (4, "Strokes, types", 15, 15),
    (5, "Plane line", 2, 3),
    (6, "Plane angle, basic", 3, 5),
    (7, "Plane angle, variations", 4, 4),
    (8, "Fix assembly point", 3, 3),
    (9, "Address", 2, 3),
    (10, "Hinge actions", 3, 5),
    (11, "Pressure point combinations", 15, 15),
    (12, "Pivot", 2, 3),
    (13, "Shoulder turn", 4, 4),
    (14, "Hip turn", 5, 6),
    (15, "Hip action", 4, 5),
    (16, "Knee action", 4, 5),
    (17, "Foot action", 4, 5),
    (18, "Left wrist action", 7, 7),
    (19, "Lag loading", 2, 4),
    (20, "Trigger types", 5, 5),
    (21, "Power package", 3, 4),
    (22, "Power package loading", 3, 4),
    (23, "Power package delivery path", 5, 5),
    (24, "Power package release", 5, 6),
)
LINKS = (0.20, 0.62, 1.12)  # m
IMPACT_POSTURE = np.radians((20.0, -10.0, 0.0))  # absolute link angles from downward vertical


def subset_count(n: int) -> int:
    """Number of non-empty subsets of n items (Kelley's point and accumulator combinations)."""
    require(n >= 0, "n must be non-negative", n)
    return sum(comb(n, k) for k in range(1, n + 1))


def log10_pattern_range() -> tuple[Any, ...]:
    """(low, high) log10 of the product of variation counts across the 24 components."""
    require(len(COMPONENTS) == 24, "Kelley lists 24 components", len(COMPONENTS))
    lo = sum(np.log10(c[2]) for c in COMPONENTS)
    hi = sum(np.log10(c[3]) for c in COMPONENTS)
    return float(lo), float(hi)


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
    names = [f"{n}. {name}" for n, name, _, _ in COMPONENTS]
    lo = np.array([c[2] for c in COMPONENTS])
    hi = np.array([c[3] for c in COMPONENTS])
    fig, (a1, a2) = new_axes(ncols=2, width=10.0, height=6.0)
    y = np.arange(len(COMPONENTS))[::-1]
    a1.barh(y, lo, color=PALETTE["ink"], label="Lower count")
    a1.barh(y, hi - lo, left=lo, color=PALETTE["gold"], label="Upper count")
    a1.set_yticks(y, names, fontsize=7)
    a1.set_xlabel("Variations listed (approximate)")
    a1.set_title("Variations per Component")
    a1.legend(frameon=False, fontsize=8, loc="lower right")
    steps = np.arange(1, len(COMPONENTS) + 1)
    a2.plot(
        steps, np.cumsum(np.log10(lo)), color=PALETTE["ink"], marker="o", ms=3, label="Lower bound"
    )
    a2.plot(
        steps, np.cumsum(np.log10(hi)), color=PALETTE["gold"], marker="o", ms=3, label="Upper bound"
    )
    a2.set_xlabel("Components included (in TGM order)")
    a2.set_ylabel("log10 of possible patterns")
    a2.set_title("Size of the Pattern Space")
    a2.legend(frameon=False, fontsize=8)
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
