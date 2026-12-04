"""Chapter 7: where the club's kinetic energy comes from (the 'hitting versus swinging' test).

The club is a free body acted on by three things only: the force of the hands at the grip,
the torque (couple) of the hands, and gravity. Its kinetic-energy rate is therefore
    dT_c/dt = F . v_grip + tau_h * omega_c + m_c g . v_G,
and the grip-force term splits exactly into a part along the shaft (pull, Kelley's
'swinging') and a part across the shaft (push, closer to Kelley's 'hitting'). This is
the same decomposition used in the energy analyses of Nesbit and Serrano (2005) and
Sprigings and Mackenzie (2002); here it is applied to our own planar model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from . import dp_model as dp
from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save


@dataclass(frozen=True)
class SwingCase:
    """Model parameters and a shoulder-torque scale; the default is the baseline swing."""

    params: dp.DPParams = field(default_factory=dp.DPParams)
    torque_scale: float = 1.0

    def __post_init__(self) -> None:
        """Check the invariant."""
        require(self.torque_scale > 0.0, "torque scale must be positive", self.torque_scale)

    def torque(self, t: float) -> float:
        """Shoulder torque magnitude (N m) at time t."""
        return self.torque_scale * dp.BASELINE_TORQUE(t)


def _hand_torque(case: SwingCase, r: dict[str, Any]) -> np.ndarray:
    """Torque of the hands on the club, including the holding torque before release."""
    drive = dp.signed_drive(case.torque)
    y = np.vstack([r["theta1"], r["theta2"], r["omega1"], r["omega2"]])
    locked = [
        dp.locked_wrist_torque(case.params, t, yy, drive) for t, yy in zip(r["t"], y.T, strict=True)
    ]
    return np.where(r["phase"] == "locked", np.array(locked), r["wrist_torque_on_club"])


def power_components(wrist_torque: float = 0.0, case: SwingCase | None = None) -> dict[str, Any]:
    """Instantaneous power delivered to the club by each agent (W).

    Precondition: wrist_torque is finite. Postcondition (tested): the powers integrate to the
    club's kinetic-energy gain.
    """
    require(bool(np.isfinite(wrist_torque)), "wrist torque must be finite", wrist_torque)
    case = case or SwingCase()
    p = case.params
    r = dp.simulate(p, case.torque, dp.Controls(wrist_torque=wrist_torque))
    m2, c2, _ = p.club
    vw = r["v_wrist"]
    vg = vw + c2 * r["omega2"] * np.array([np.cos(r["theta2"]), np.sin(r["theta2"])])
    return {
        "t": r["t"],
        "phase": r["phase"],
        "release_time": r["release_time"],
        "radial": r["grip_radial"] * (vw * r["e_r"]).sum(0),
        "tangential": r["grip_tangential"] * (vw * r["e_t"]).sum(0),
        "wrist": _hand_torque(case, r) * r["omega2"],
        "gravity": -m2 * p.g_plane * vg[1],
        "ke_club": r["ke_club"],
    }


def energy_partition(wrist_torque: float = 0.0, case: SwingCase | None = None) -> dict[str, Any]:
    """Work (J) done on the club by each agent from the top to impact."""
    require(bool(np.isfinite(wrist_torque)), "wrist torque must be finite", wrist_torque)
    pc = power_components(wrist_torque, case)
    out = {
        k: float(np.trapezoid(pc[k], pc["t"])) for k in ("radial", "tangential", "wrist", "gravity")
    }
    out["club_ke_gain"] = float(pc["ke_club"][-1] - pc["ke_club"][0])
    after = pc["t"] >= pc["release_time"]
    for k in ("radial", "tangential", "wrist"):
        out[f"{k}_after_release"] = float(np.trapezoid(pc[k][after], pc["t"][after]))
    return out


def _sensitivity_row(name: str, overrides: dict[str, Any], torque_scale: float) -> dict[str, Any]:
    """Swing-versus-hit energy partition at impact for one robustness case."""
    case = SwingCase(dp.DPParams(**overrides), torque_scale)
    swing, hit = energy_partition(0.0, case), energy_partition(HIT_LEVELS[-1], case)
    total = sum(swing[k] for k in ("radial", "tangential", "wrist", "gravity"))
    return {
        "case": name,
        "pull_share_swing": swing["radial"] / swing["club_ke_gain"],
        "couple_share_swing": swing["wrist"] / swing["club_ke_gain"],
        "pull_share_hit": hit["radial"] / hit["club_ke_gain"],
        "couple_share_hit": hit["wrist"] / hit["club_ke_gain"],
        "balance_error": (total - swing["club_ke_gain"]) / swing["club_ke_gain"],
    }


def partition_sensitivity() -> list[Any]:
    """Energy shares for a pure swing and a 20 N m hit under each chapter 5 sensitivity case."""
    from .ch05_accumulators import SENSITIVITY_CASES

    return [_sensitivity_row(*c) for c in SENSITIVITY_CASES]


def plot_power_partition(path: Path) -> Path:
    """Plot the power delivered to the club by each force component; returns the PNG path."""
    path = png_path(path)
    pc = power_components()
    t_ms = 1e3 * pc["t"]
    fig, ax = new_axes(width=7.0, height=4.3)
    styles = (
        ("radial", PALETTE["ink"], "Pull along the shaft (radial grip force)"),
        ("tangential", PALETTE["accent"], "Push across the shaft (tangential grip force)"),
        ("wrist", PALETTE["gold"], "Hand couple (wrist torque)"),
        ("gravity", PALETTE["grey"], "Gravity"),
    )
    for key, col, lab in styles:
        ax.plot(t_ms, pc[key] / 1e3, color=col, label=lab)
    ax.axvline(1e3 * pc["release_time"], color=PALETTE["grey"], ls=":", lw=0.9)
    ax.axhline(0, color="black", lw=0.5)
    ax.set_xlabel("Time from start of downswing (ms)")
    ax.set_ylabel("Power delivered to the club (kW)")
    ax.set_title("Power Delivered to the Club by Each Agent")
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, path)


HIT_LEVELS = (0.0, 10.0, 20.0)  # N m of post-release wrist torque (assumption)


def partition_comparison() -> list[Any]:
    """Energy partition for a pure 'swing' (no post-release torque) and two 'hits'."""
    rows = []
    for lv in HIT_LEVELS:
        row = energy_partition(lv)
        row["wrist_torque"] = lv
        rows.append(row)
    return rows


def plot_hit_vs_swing(path: Path) -> Path:
    """Plot the impact energy partition for swinging versus hitting; returns the PNG path."""
    path = png_path(path)
    rows = partition_comparison()
    fig, ax = new_axes(width=7.0, height=4.2)
    keys = (
        ("radial", PALETTE["ink"], "Pull along shaft"),
        ("tangential", PALETTE["accent"], "Push across shaft"),
        ("wrist", PALETTE["gold"], "Hand couple"),
        ("gravity", PALETTE["grey"], "Gravity"),
    )
    x = np.arange(len(rows))
    bottom_pos = np.zeros(len(rows))
    for key, col, lab in keys:
        vals = np.array([r[key] for r in rows])
        ax.bar(x, np.clip(vals, 0, None), 0.55, bottom=bottom_pos, color=col, label=lab)
        bottom_pos += np.clip(vals, 0, None)
        ax.bar(x, np.clip(vals, None, 0), 0.55, color=col)
    labels = [f"{r['wrist_torque']:.0f} N m\n({r['club_ke_gain']:.0f} J)" for r in rows]
    ax.set_xticks(x, labels)
    ax.axhline(0, color="black", lw=0.5)
    ax.set_xlabel("Post-release wrist torque (club kinetic energy at impact)")
    ax.set_ylabel("Work done on the club, top to impact (J)")
    ax.set_title("Sources of Club Energy for a Pure Swing and Two Hits")
    ax.set_ylim(top=1.25 * max(r["club_ke_gain"] for r in rows))
    ax.legend(fontsize=8, loc="upper center", ncol=4)
    return save(fig, path)


def clubhead_radius_range() -> dict[str, Any]:
    """Distance from hub to clubhead over the baseline downswing (m)."""
    p = dp.DPParams()
    r = dp.simulate(p, dp.BASELINE_TORQUE)
    x = p.arm_length * np.sin(r["theta1"]) + p.club_length * np.sin(r["theta2"])
    y = -p.arm_length * np.cos(r["theta1"]) - p.club_length * np.cos(r["theta2"])
    rad = np.hypot(x, y)
    return {
        "min": float(rad.min()),
        "max": float(rad.max()),
        "at_top": float(rad[0]),
        "at_impact": float(rad[-1]),
    }


CONTINUUM_LEVELS = tuple(float(v) for v in range(-10, 31, 5))  # N m (assumption)


def wrist_share_continuum() -> tuple[Any, ...]:
    """(levels, hand-couple share of club energy, impact speed) across wrist-torque levels."""
    levels = np.array(CONTINUUM_LEVELS)
    shares, speeds = [], []
    for lv in levels:
        part = energy_partition(lv)
        shares.append(part["wrist"] / part["club_ke_gain"])
        run = dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE, dp.Controls(wrist_torque=lv))
        speeds.append(run["impact_speed"])
    return levels, np.array(shares), np.array(speeds)


def plot_continuum(path: Path) -> Path:
    """Hand-couple share of club energy rises smoothly with wrist torque: no gap, no switch."""
    path = png_path(path)
    levels, share, speed = wrist_share_continuum()
    fig, ax = new_axes(width=7.0, height=4.2)
    ax.plot(levels, 100 * share, "o-", color=PALETTE["gold"], label="Hand couple share of energy")
    ax.set_xlabel("Post-release wrist torque (N m; 0 = pure swing)")
    ax.set_ylabel("Share of club energy from the hand couple (%)")
    ax2 = ax.twinx()
    ax2.plot(levels, speed, "s--", color=PALETTE["ink"], ms=4, label="Impact speed")
    ax2.set_ylabel("Clubhead speed at impact (m/s)")
    ax2.grid(False)
    ax.set_title("From Swinging to Hitting Is a Dial, Not a Switch")
    lines = ax.get_lines() + ax2.get_lines()
    ax.legend(lines, [ln.get_label() for ln in lines], fontsize=8, loc="upper left")
    return save(fig, path)
