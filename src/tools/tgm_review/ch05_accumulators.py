"""Chapter 5: release timing and energy flow in the double-pendulum model.

The 'release sweep' holds the initial wrist angle with whatever wrist torque is needed and frees
the wrist at a chosen time at or after the natural release instant (the instant when the
holding torque would have to change sign). This is the delayed-release experiment of Pickering
and Vickers (1999) and Sprigings and Mackenzie (2002), run in our own model.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from . import dp_model as dp
from ._style import PALETTE, new_axes, png_path, save

DELAYS = np.round(np.arange(0.0, 0.1201, 0.01), 3)  # s after natural release


def _run(release_time: float | None) -> dict[str, Any]:
    """Baseline downswing with the given release time (None = natural release)."""
    return dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE, dp.Controls(release_time=release_time))


def natural_release_time() -> float:
    """Time (s) at which the baseline wrist releases naturally."""
    return float(_run(None)["release_time"])


def release_sweep() -> tuple[Any, ...]:
    """Return (release_times, impact_speeds); first entry is the natural release."""
    t_nat = natural_release_time()
    times = t_nat + DELAYS
    speeds = np.array([_run(None)["impact_speed"]] + [_run(t)["impact_speed"] for t in times[1:]])
    return times, speeds


def release_sweep_geometry() -> tuple[Any, ...]:
    """Return (release_times, arm_angle_at_impact_deg) for the same sweep."""
    t_nat = natural_release_time()
    times = t_nat + DELAYS
    runs = [_run(None)] + [_run(t) for t in times[1:]]
    return times, np.array([np.degrees(r["theta1"][-1]) for r in runs])


def early_free_comparison() -> dict[str, Any]:
    """Wrist free from the start (cocks further against a passive stop) versus natural."""
    nat, free = _run(None), _run(0.0)
    cock = np.degrees(free["theta2"] - free["theta1"])
    return {
        "natural": nat["impact_speed"],
        "free_from_start": free["impact_speed"],
        "free_max_cock_deg": float(cock.max()),
    }


def plot_release_sweep(path: Path) -> Path:
    """Plot impact speed and arm geometry against release delay; returns the PNG path."""
    path = png_path(path)
    times, speeds = release_sweep()
    _, arm = release_sweep_geometry()
    fig, (a1, a2) = new_axes(ncols=2, width=9.0, height=3.9)
    ms = 1e3 * times
    a1.plot(ms, speeds, "o-", color=PALETTE["ink"], ms=4)
    a1.plot(ms[0], speeds[0], "o", color=PALETTE["accent"], ms=7, label="Natural release")
    a1.set_xlabel("Wrist release time (ms)")
    a1.set_ylabel("Clubhead speed at impact (m/s)")
    a1.set_title("Speed Versus Delayed Release")
    a1.legend(fontsize=8)
    a2.plot(ms, -arm, "s-", color=PALETTE["teal"], ms=4)
    a2.set_xlabel("Wrist release time (ms)")
    a2.set_ylabel("Arm past vertical at impact (deg)")
    a2.set_title("Hands-Ahead Geometry at Impact")
    return save(fig, path)


def energy_flow_summary() -> dict[str, Any]:
    """Arm and club kinetic energies of the baseline downswing, peak and at impact."""
    r = _run(None)
    total = r["ke_arm"] + r["ke_club"]
    return {
        "arm_ke_peak": float(r["ke_arm"].max()),
        "arm_ke_at_impact": float(r["ke_arm"][-1]),
        "club_ke_at_impact": float(r["ke_club"][-1]),
        "club_ke_fraction_at_impact": float(r["ke_club"][-1] / total[-1]),
        "shoulder_work": float(np.trapezoid(r["shoulder_power"], r["t"])),
        "t_arm_peak": float(r["t"][r["ke_arm"].argmax()]),
        "impact_time": float(r["t"][-1]),
    }


def plot_energy_flow(path: Path) -> Path:
    """Plot the energy flow from arm to club over the downswing; returns the PNG path."""
    path = png_path(path)
    r = _run(None)
    t_ms = 1e3 * r["t"]
    work = np.concatenate(
        [
            [0.0],
            np.cumsum(0.5 * (r["shoulder_power"][1:] + r["shoulder_power"][:-1]) * np.diff(r["t"])),
        ]
    )
    fig, ax = new_axes(width=7.0, height=4.2)
    ax.plot(t_ms, r["ke_arm"], color=PALETTE["teal"], label="Arm kinetic energy")
    ax.plot(t_ms, r["ke_club"], color=PALETTE["accent"], label="Club kinetic energy")
    ax.plot(t_ms, work, color=PALETTE["ink"], ls="--", label="Cumulative shoulder work")
    ax.axvline(1e3 * r["release_time"], color=PALETTE["grey"], ls=":", lw=0.9)
    ax.set_xlabel("Time from start of downswing (ms)")
    ax.set_ylabel("Energy (J)")
    ax.set_title("Energy Flows From Arm to Club Before Impact")
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, path)


SENSITIVITY_CASES: tuple[tuple[str, dict[str, Any], float], ...] = (
    ("baseline", {}, 1.0),
    ("arm mass -20%", {"arm_mass": 4.0, "arm_inertia_com": 0.24}, 1.0),
    ("arm mass +20%", {"arm_mass": 6.0, "arm_inertia_com": 0.36}, 1.0),
    ("club length -10%", {"club_length": 1.008, "shaft_com": 0.405}, 1.0),
    ("club length +10%", {"club_length": 1.232, "shaft_com": 0.495}, 1.0),
    ("shoulder torque -20%", {}, 0.8),
    ("shoulder torque +20%", {}, 1.2),
    ("initial wrist cock 75 deg", {"wrist_cock_0": np.radians(75.0)}, 1.0),
    ("initial wrist cock 105 deg", {"wrist_cock_0": np.radians(105.0)}, 1.0),
    ("no gravity", {"g_plane": 0.0}, 1.0),
)


def _case_row(name: str, overrides: dict[str, Any], torque_scale: float) -> dict[str, Any]:
    """Late energy transfer to the club for one robustness case."""
    p = dp.DPParams(**overrides)
    r = dp.simulate(p, lambda t: torque_scale * dp.BASELINE_TORQUE(t))
    late = r["t"] >= r["t"][-1] - 0.030
    total = r["ke_arm"][-1] + r["ke_club"][-1]
    return {
        "case": name,
        "impact_speed": r["impact_speed"],
        "natural_release": r["release_time"],
        "omega_ratio": float(r["omega2"][-1] / r["omega1"][-1]),
        "tension_over_late_tangential": float(
            -r["grip_radial"][-1] / np.abs(r["grip_tangential"][late]).max()
        ),
        "club_ke_fraction": float(r["ke_club"][-1] / total),
    }


def sensitivity() -> list[Any]:
    """Re-run the baseline with one parameter changed at a time (ranges are assumptions)."""
    return [_case_row(*case) for case in SENSITIVITY_CASES]


def drag_decomposition() -> dict[str, Any]:
    """Split the club's pull on the hands into the wrist-acceleration part and the rest.

    From F = m_c (a_w + a_rel - g): m_c a_w is proportional to the leading segment's (the hands')
    acceleration, as TGM 6-C-0 says; m_c a_rel comes from the club's own angular velocity and
    acceleration about the wrist (centripetal and tangential terms). Shares are by magnitude.
    """
    p = dp.DPParams()
    r = _run(None)
    m2, c2, _ = p.club
    th2, w2, a2, t = r["theta2"], r["omega2"], r["alpha2"], r["t"]
    a_rel = c2 * np.array(
        [a2 * np.cos(th2) - w2**2 * np.sin(th2), a2 * np.sin(th2) + w2**2 * np.cos(th2)]
    )
    a_w = r["grip_force"] / m2 + np.array([np.zeros_like(t), -p.g_plane * np.ones_like(t)]) - a_rel
    acc_mag = m2 * np.hypot(*a_w)
    rot_mag = m2 * np.hypot(*a_rel)
    share_rot = rot_mag / (acc_mag + rot_mag)
    early = t <= r["release_time"]
    return {
        "t": t,
        "accel_term": acc_mag,
        "rotation_term": rot_mag,
        "rotation_share_at_impact": float(share_rot[-1]),
        "accel_share_early": float(np.mean(1.0 - share_rot[early])),
    }


def plot_sensitivity(path: Path) -> Path:
    """Tornado chart: impact speed and natural-release time under one-at-a-time changes."""
    path = png_path(path)
    rows = sensitivity()
    base = rows[0]
    cases = rows[1:]
    names = [r["case"] for r in cases]
    dv = np.array([r["impact_speed"] - base["impact_speed"] for r in cases])
    dt = np.array([1e3 * (r["natural_release"] - base["natural_release"]) for r in cases])
    fig, (a1, a2) = new_axes(ncols=2, width=10.0, height=4.4)
    y = np.arange(len(cases))
    a1.barh(y, dv, color=np.where(dv >= 0, PALETTE["teal"], PALETTE["accent"]))
    a1.set_yticks(y, names, fontsize=8)
    a1.axvline(0, color="black", lw=0.6)
    a1.set_xlabel(f"Change in impact speed (m/s; baseline {base['impact_speed']:.1f})")
    a1.set_title("Clubhead Speed")
    a2.barh(y, dt, color=PALETTE["gold"])
    a2.set_yticks(y, [""] * len(cases))
    a2.axvline(0, color="black", lw=0.6)
    a2.set_xlabel(f"Change in natural release (ms; baseline {1e3 * base['natural_release']:.0f})")
    a2.set_title("Natural Release Time")
    a1.invert_yaxis()
    a2.invert_yaxis()
    return save(fig, path)
