"""Chapter 2: verdict tallies over the claims ledger (data/claims.csv in the article folder)."""

from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

VERDICTS = (
    "Supported",
    "Partly supported",
    "Unfalsifiable",
    "Misapplied physics",
    "Contradicted",
)
_COLOURS = (PALETTE["teal"], PALETTE["gold"], PALETTE["grey"], PALETTE["violet"], PALETTE["accent"])


def _clean(verdict: str) -> str:
    """Verdict with any '(provisional)' tag removed."""
    return verdict.replace("(provisional)", "").strip()


def row_count(csv_path: Path) -> int:
    """Number of claim rows. Precondition: the CSV file exists."""
    require(Path(csv_path).is_file(), "claims CSV not found", str(csv_path))
    with open(csv_path, newline="", encoding="utf-8") as fh:
        return sum(1 for _ in csv.DictReader(fh))


def verdict_counts(csv_path: Path) -> dict[str, Any]:
    """Count verdicts, ignoring the provisional suffix. Unknown labels raise ValueError."""
    require(Path(csv_path).is_file(), "claims CSV not found", str(csv_path))
    with open(csv_path, newline="", encoding="utf-8") as fh:
        counts = Counter(_clean(r["verdict"]) for r in csv.DictReader(fh))
    unknown = set(counts) - set(VERDICTS)
    if unknown:
        raise ValueError(f"unknown verdict labels: {sorted(unknown)}")
    return dict(counts)


def plot_verdicts(csv_path: Path, path: Path) -> Path:
    """Plot the verdict counts from the ledger as bars; returns the PNG path."""
    path = png_path(path)
    counts = verdict_counts(csv_path)
    fig, ax = new_axes(width=7.0, height=3.6)
    vals = [counts.get(v, 0) for v in VERDICTS]
    bars = ax.barh(VERDICTS, vals, color=_COLOURS)
    for b, v in zip(bars, vals, strict=True):
        ax.text(b.get_width() + 0.3, b.get_y() + b.get_height() / 2, str(v), va="center")
    ax.invert_yaxis()
    ax.set_xlabel("Number of claims")
    ax.set_title(f"Verdicts Across the Claims Ledger (N = {sum(vals)})")
    return save(fig, path)


TGM_COMPONENTS = 24  # TGM 7-0: twenty-four basic stroke components, each with variations
LIFETIME_SWINGS = 100 * 300 * 50  # swings: 100 a day, 300 days a year, 50 years (assumption)
# Product of the variation counts in Kelley's chapter 11 tables (pp. 210-218 of our copy;
# see ch14_catalog.pattern_count); also stated by tgmSwingEngineerBook.
KELLEY_STATED_TOTAL = 446_512_500_000_000_000


def pattern_count(components: int, variations: int) -> int:
    """Number of distinct stroke patterns if each component has the same number of variations.

    Preconditions: components >= 1 and variations >= 1.
    """
    require(components >= 1, "need at least one component", components)
    require(variations >= 1, "need at least one variation", variations)
    return variations**components


def screening_runs(components: int, variations: int) -> int:
    """Smallest number of runs that can estimate every main effect (a saturated design).

    Each component with v levels has v - 1 main-effect parameters, plus one overall mean.
    Preconditions as for pattern_count.
    """
    require(components >= 1 and variations >= 1, "components and variations must be >= 1")
    return components * (variations - 1) + 1


def equivalent_variations(total: int, components: int) -> float:
    """Uniform number of variations per component that would give *total* patterns.

    Preconditions: total >= 1 and components >= 1.
    """
    require(total >= 1 and components >= 1, "total and components must be >= 1")
    return float(np.exp(np.log(float(total)) / components))


def plot_pattern_count(path: Path) -> Path:
    """Patterns versus a lifetime of swings and versus a main-effects screening experiment."""
    path = png_path(path)
    levels = np.arange(2, 7)
    patterns = [pattern_count(TGM_COMPONENTS, int(v)) for v in levels]
    runs = [screening_runs(TGM_COMPONENTS, int(v)) for v in levels]
    fig, ax = new_axes(width=7.0, height=4.2)
    ax.semilogy(levels, patterns, "o-", color=PALETTE["accent"], label="Distinct stroke patterns")
    ax.semilogy(
        levels, runs, "s-", color=PALETTE["teal"], label="Minimum runs to screen main effects"
    )
    ax.axhline(LIFETIME_SWINGS, color=PALETTE["grey"], ls="--", lw=1.0)
    ax.text(2.05, LIFETIME_SWINGS * 1.6, "A lifetime of swings (assumed 1.5 million)", fontsize=8)
    ax.axhline(KELLEY_STATED_TOTAL, color=PALETTE["gold"], ls=":", lw=1.2)
    ax.text(2.05, KELLEY_STATED_TOTAL * 2.0, "Stated total of combinations (4.47e17)", fontsize=8)
    ax.set_xticks(levels)
    ax.set_xlabel("Variations per component (24 components)")
    ax.set_ylabel("Count (log scale)")
    ax.set_title("Kelley's Catalogue Is Too Big to Try, but Not Too Big to Test")
    ax.legend(fontsize=8, loc="center right")
    return save(fig, path)
