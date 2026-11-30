"""Chapter 1: sourced timeline of Homer Kelley and The Golfing Machine.

Every event carries a bibliography key. Dates come from the publisher's account
(tgmTGMLLCKelley), the Swing Engineer edition history (tgmSwingEngineerBook) and the
catalogue records in REFERENCES.bib. No date here is inferred.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from . import dp_model as dp
from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

EVENTS: list[dict[str, Any]] = [
    {"year": 1929, "label": "Arrives in Tacoma from Minnesota", "source": "tgmTGMLLCKelley"},
    {"year": 1940, "label": "Begins the notes that become TGM", "source": "tgmTGMLLCKelley"},
    {"year": 1960, "label": "Quits his job to write full time", "source": "tgmTGMLLCKelley"},
    {"year": 1967, "label": "Williams: the double-pendulum swing", "source": "tgmWilliams1967"},
    {
        "year": 1968,
        "label": "Cochran and Stobbs: Search for the Perfect Swing",
        "source": "tgmCochran1968",
    },
    {"year": 1969, "label": "First edition, Star System Press", "source": "tgmKelley1969"},
    {"year": 1970, "label": "Jorgensen: dynamics of the swing (AJP)", "source": "tgmJorgensen1970"},
    {"year": 1983, "label": "Kelley dies; sixth edition current", "source": "tgmSwingEngineerBook"},
    {
        "year": 2002,
        "label": "Rights bought by Authorized Instructors",
        "source": "tgmSwingEngineerBook",
    },
    {"year": 2006, "label": "Seventh edition from Kelley's notes", "source": "tgmKelley2006"},
    {"year": 2009, "label": "Gummer biography published", "source": "tgmGummer2009"},
]


def plot_timeline(path: Path) -> Path:
    """Draw the sourced timeline; returns the PNG path."""
    path = png_path(path)
    fig, ax = new_axes(width=8.0, height=4.6)
    years = [e["year"] for e in EVENTS]
    ax.axhline(0, color=PALETTE["ink"], lw=1.2)
    for i, e in enumerate(EVENTS):
        up = 1 if i % 2 == 0 else -1
        lvl = up * (0.6 + 0.35 * ((i // 2) % 3))
        colour = PALETTE["accent"] if e["source"].startswith("tgmKelley") else PALETTE["teal"]
        ax.plot([e["year"], e["year"]], [0, lvl], color=colour, lw=0.8)
        ax.plot(e["year"], 0, "o", color=colour, ms=5)
        ax.text(
            e["year"],
            lvl + 0.08 * up,
            f"{e['year']}: {e['label']}",
            ha="center",
            va="bottom" if up > 0 else "top",
            fontsize=7.2,
            color=PALETTE["ink"],
        )
    ax.set_xlim(min(years) - 6, max(years) + 6)
    ax.set_ylim(-1.9, 1.9)
    ax.set_yticks([])
    ax.grid(False)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("Year")
    ax.set_title("The Golfing Machine and Homer Kelley: A Sourced Timeline")
    return save(fig, path)


def strobe_frames(interval: float = 0.02) -> list[Any]:
    """Hub, wrist and clubhead positions (m) at fixed intervals of the baseline downswing.

    This is the two-lever model of Williams (1967) and Cochran and Stobbs (1968), run with the
    parameters stated in dp_model. Precondition: 0 < interval <= 0.1 s.
    """
    require(0.0 < interval <= 0.1, "interval must lie in (0, 0.1] s", interval)
    p = dp.DPParams()
    r = dp.simulate(p, dp.BASELINE_TORQUE)
    times = np.arange(0.0, r["t"][-1] + 1e-9, interval)
    th1 = np.interp(times, r["t"], r["theta1"])
    th2 = np.interp(times, r["t"], r["theta2"])
    frames = []
    for a, b in zip(th1, th2, strict=True):
        wrist = (p.arm_length * np.sin(a), -p.arm_length * np.cos(a))
        head = (wrist[0] + p.club_length * np.sin(b), wrist[1] - p.club_length * np.cos(b))
        frames.append(((0.0, 0.0), wrist, head))
    return frames


def plot_strobe(path: Path) -> Path:
    """Multi-exposure ('strobe') picture of the model downswing, 20 ms between frames."""
    path = png_path(path)
    frames = strobe_frames(0.02)
    fig, ax = new_axes(width=6.4, height=5.6)
    n = len(frames)
    for i, (hub, wrist, head) in enumerate(frames):
        shade = 0.25 + 0.75 * i / max(1, n - 1)
        ax.plot([hub[0], wrist[0]], [hub[1], wrist[1]], color=PALETTE["teal"], alpha=shade, lw=2.4)
        ax.plot([wrist[0], head[0]], [wrist[1], head[1]], color=PALETTE["accent"], alpha=shade)
        ax.plot(*head, "o", color=PALETTE["ink"], ms=3, alpha=shade)
    ax.plot(0, 0, "ks", ms=6)
    ax.set_aspect("equal")
    ax.set_xlabel("Position in the swing plane (m)")
    ax.set_ylabel("Position in the swing plane (m)")
    ax.set_title("The Two-Lever Model: Arm (Teal) and Club (Red) Every 20 ms")
    return save(fig, path)
