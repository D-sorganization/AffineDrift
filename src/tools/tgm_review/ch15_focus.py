"""Chapter 15: external versus internal focus, redrawn from two meta-analyses.

Values are copied from the published abstracts (retrieved 2026-11-29 via PubMed):
Chua et al. 2021, Psychol Bull 147(6):618-645, Hedges' g with 95 % CI;
McKay et al. 2024, Psychol Bull 150(11):1347-1362, bias-corrected mean g from robust
Bayesian meta-analysis (intervals are not given in the abstract, so none are drawn).
Positive g favours an external focus. "Distance" is distal versus proximal external focus.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import norm

from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

CHUA_2021 = {
    "Performance": (0.264, 0.217, 0.310),
    "Retention": (0.583, 0.425, 0.741),
    "Transfer": (0.584, 0.325, 0.842),
    "EMG": (0.833, 0.453, 1.213),
    "Distance": (0.224, 0.019, 0.429),
}
MCKAY_2024 = {
    "Performance": 0.01,
    "Retention": 0.15,
    "Transfer": 0.09,
    "EMG": 0.06,
    "Distance": -0.01,
}


def shrinkage(outcome: str) -> float:
    """Difference between the uncorrected and bias-corrected mean effect."""
    require(outcome in CHUA_2021 and outcome in MCKAY_2024, "unknown outcome", outcome)
    return CHUA_2021[outcome][0] - MCKAY_2024[outcome]


def plot_focus_forest(path: Path) -> Path:
    """Forest-style comparison of the two meta-analyses."""
    path = png_path(path)
    names = list(CHUA_2021)
    y = np.arange(len(names))[::-1]
    fig, ax = new_axes(width=7.5, height=3.8)
    for yy, name in zip(y, names, strict=True):
        g, lo, hi = CHUA_2021[name]
        ax.plot([lo, hi], [yy + 0.12] * 2, color=PALETTE["ink"], lw=2)
        ax.plot(g, yy + 0.12, "s", color=PALETTE["ink"], ms=6)
        ax.plot(MCKAY_2024[name], yy - 0.12, "D", color=PALETTE["accent"], ms=6)
    ax.plot([], [], "s-", color=PALETTE["ink"], label="Chua et al. 2021 (g, 95 % CI)")
    ax.plot([], [], "D", color=PALETTE["accent"], label="McKay et al. 2024 (bias-corrected g)")
    ax.axvline(0.0, color=PALETTE["grey"], ls=":", lw=1)
    ax.set_yticks(y, names)
    ax.set_xlabel("Effect size, Hedges' g (positive favours external focus)")
    ax.set_title("External Versus Internal Focus: Before and After Bias Correction")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    return save(fig, path)


def prob_superiority(g: float) -> float:
    """Chance a random treated learner outscores a random control, for effect size g (normal)."""
    require(abs(g) < 10.0, "effect size out of range", g)
    return float(norm.cdf(g / np.sqrt(2.0)))


def published_mean_under_null(n_per_group: int, z_crit: float = 1.96) -> tuple[Any, ...]:
    """(mean published g, smallest significant g) if the true effect is zero and only
    positive significant results are published. Two equal groups; SE of g ~ sqrt(2/n)."""
    require(n_per_group >= 2, "need at least two per group", n_per_group)
    require(z_crit > 0.0, "critical value must be positive", z_crit)
    se = np.sqrt(2.0 / n_per_group)
    mean = se * norm.pdf(z_crit) / norm.sf(z_crit)
    return float(mean), float(z_crit * se)
