"""Chapter 13: rhythm, tempo and timing in the shared double-pendulum model.

Tempo scaling uses dynamic similarity. If the shoulder torque profile tau(t) is replaced by
k tau(sqrt(k) t), a double pendulum without gravity follows exactly the same path in time
scaled by 1/sqrt(k): every event happens at the same fraction of the downswing and every
speed scales by sqrt(k). Gravity (g cos 30 deg in the plane, dp_model) is not scaled, so it
breaks the similarity, most at slow tempos. Release is natural (dp_model, release_time=None).
"""

from __future__ import annotations

from dataclasses import replace
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np

from . import dp_model
from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

TEMPO_FACTORS = (0.25, 0.4, 0.6, 0.8, 1.0, 1.25, 1.5)


@lru_cache(maxsize=32)
def tempo_run(k: float, gravity: bool = True) -> dict[str, Any]:
    """Downswing with the baseline torque scaled by dynamic similarity factor k."""
    require(k > 0.0, "tempo factor must be positive", k)
    p = dp_model.DPParams()
    if not gravity:
        p = replace(p, g_plane=0.0)
    root = np.sqrt(k)

    def torque(t: float) -> float:
        """Baseline shoulder torque time-scaled for the slower stroke."""
        return k * dp_model.BASELINE_TORQUE(root * t)

    run = dp_model.simulate(p, torque, dp_model.Controls(t_max=3.0))
    t_imp = float(run["t"][-1])
    lead = np.degrees(run["theta1"][-1] - run["theta2"][-1])
    return {
        "downswing_s": t_imp,
        "release_fraction": run["release_time"] / t_imp,
        "impact_speed": run["impact_speed"],
        "arm_lead_deg": float(lead),
    }


def shaft_deg_per_ms() -> float:
    """Club in-plane angular speed at impact (deg per millisecond), baseline model."""
    require(len(TEMPO_FACTORS) > 0, "need tempo factors")
    run = dp_model.simulate(dp_model.DPParams(), dp_model.BASELINE_TORQUE, dp_model.Controls())
    return float(abs(np.degrees(run["omega2"][-1])) / 1000.0)


def plot_tempo_scaling(path: Path) -> Path:
    """Relative timing and impact speed against tempo, with and without gravity."""
    path = png_path(path)
    ks = np.array(TEMPO_FACTORS)
    fig, (a1, a2) = new_axes(ncols=2, width=9.0, height=3.6)
    for grav, col, ls in ((True, PALETTE["ink"], "-"), (False, PALETTE["teal"], "--")):
        runs = [tempo_run(float(k), grav) for k in ks]
        dur = [r["downswing_s"] for r in runs]
        lab = "With gravity" if grav else "Without gravity"
        a1.plot(dur, [r["release_fraction"] for r in runs], ls, color=col, marker="o", label=lab)
        a2.plot(dur, [r["impact_speed"] for r in runs], ls, color=col, marker="o", label=lab)
    a1.set_xlabel("Downswing duration (s)")
    a1.set_ylabel("Natural release time / downswing time")
    a1.set_title("Relative Timing Across Tempos")
    a1.set_ylim(0.0, 0.8)
    a2.set_xlabel("Downswing duration (s)")
    a2.set_ylabel("Clubhead speed at impact (m/s)")
    a2.set_title("Speed Across Tempos")
    a1.legend(frameon=False, fontsize=8)
    return save(fig, path)


def plot_timing_window(path: Path) -> Path:
    """Shaft angle from its impact position around impact; a +/-1 ms window."""
    path = png_path(path)
    p = dp_model.DPParams()
    run = dp_model.simulate(
        p, dp_model.BASELINE_TORQUE, dp_model.Controls(t_max=0.35, stop_at_impact=False)
    )
    t_imp = dp_model.simulate(p, dp_model.BASELINE_TORQUE, dp_model.Controls())["t"][-1]
    t_ms = (run["t"] - t_imp) * 1000.0
    ang = np.degrees(run["theta2"] - np.interp(t_imp, run["t"], run["theta2"]))
    keep = np.abs(t_ms) <= 5.0
    fig, ax = new_axes(width=7.0, height=3.6)
    ax.plot(t_ms[keep], -ang[keep], color=PALETTE["ink"])
    ax.axvspan(-1.0, 1.0, color=PALETTE["gold"], alpha=0.25, label="Arrival 1 ms early or late")
    ax.axhline(0.0, color=PALETTE["grey"], lw=0.8, ls=":")
    ax.set_xlabel("Time from intended impact (ms)")
    ax.set_ylabel("Shaft angle past its impact position (deg)")
    ax.set_title("How Fast the Shaft Turns Through Impact")
    ax.legend(frameon=False, fontsize=8)
    return save(fig, path)
