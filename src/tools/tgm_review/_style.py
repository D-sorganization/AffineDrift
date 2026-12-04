"""Shared figure styling and output helpers for the TGM review figures (chapters 1-8)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

from ._contracts import require

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ARTICLE_DIR = Path(__file__).resolve().parents[3] / "articles" / "golfing-machine-review"
FIG_DIR = ARTICLE_DIR / "figures"
CLAIMS_CSV = ARTICLE_DIR / "data" / "claims.csv"
PALETTE = {
    "ink": "#1f2a44",
    "accent": "#c0392b",
    "teal": "#16817a",
    "gold": "#b7950b",
    "grey": "#7f8c8d",
    "violet": "#6c3483",
}


def new_axes(ncols: int = 1, width: float = 7.0, height: float = 4.2) -> tuple[Any, Any]:
    """Return (fig, axes) with house styling applied. Precondition: positive sizes."""
    require(ncols >= 1 and width > 0 and height > 0, "bad figure geometry", (ncols, width, height))
    plt.rcParams.update(
        {
            "font.family": "DejaVu Sans",
            "font.size": 10,
            "axes.titlesize": 11,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "grid.alpha": 0.25,
            "figure.dpi": 110,
            "savefig.dpi": 200,
        }
    )
    fig, axes = plt.subplots(1, ncols, figsize=(width, height))
    return fig, axes


def save(fig: Any, path: Path) -> Path:
    """Save and close a figure, creating parent folders. Returns the Path."""
    require(fig is not None, "no figure to save")
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)
    return out


def png_path(path: Path) -> Path:
    """Precondition helper for every plot function: the output must be a .png path."""
    out = Path(path)
    require(out.suffix.lower() == ".png", "figure path must end in .png", str(out))
    return out
