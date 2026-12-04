"""Chapter 6: clubhead lag, the flat-left-wrist 'same RPM' claim, and wrist torque.

All results use the double-pendulum model in dp_model with its stated parameters. Wrist
torque levels are magnitudes in N m applied by the hands on the club after natural release,
positive in the uncocking (release) direction; the levels are assumptions spanning the range
explored by Sprigings and Neal (2000).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from . import dp_model as dp
from ._contracts import require
from ._style import PALETTE, new_axes, png_path, save

TORQUE_LEVELS = (-10.0, -5.0, 0.0, 5.0, 10.0, 15.0, 20.0)  # N m
HOLD_EXTRA = 0.11  # s beyond natural release for the 'held lag' case


def _natural() -> dict[str, Any]:
    """Baseline downswing with natural release."""
    return dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE)


def angular_speed_ratio() -> float:
    """Club angular speed divided by arm angular speed at impact."""
    r = _natural()
    return float(r["omega2"][-1] / r["omega1"][-1])


def plot_angular_speeds(path: Path) -> Path:
    """Plot arm and club angular speeds over the baseline downswing; returns the PNG path."""
    path = png_path(path)
    r = _natural()
    t_ms = 1e3 * r["t"]
    fig, ax = new_axes(width=7.0, height=4.2)
    ax.plot(t_ms, -r["omega1"], color=PALETTE["teal"], label="Arm (lead-arm segment)")
    ax.plot(t_ms, -r["omega2"], color=PALETTE["accent"], label="Club (shaft)")
    ax.axvline(1e3 * r["release_time"], color=PALETTE["grey"], ls=":", lw=0.9)
    ax.text(1e3 * r["release_time"] + 3, 5, "Natural release", fontsize=8, color=PALETTE["grey"])
    ax.set_xlabel("Time from start of downswing (ms)")
    ax.set_ylabel("Angular speed in the swing plane (rad/s)")
    ax.set_title("Arm and Club Angular Speeds: The Club Overtakes the Arm")
    ax.legend(fontsize=8, loc="upper left")
    return save(fig, path)


def wrist_torque_sweep() -> tuple[Any, ...]:
    """Return (levels, impact_speeds) for constant post-release wrist torques."""
    p = dp.DPParams()
    speeds = [
        dp.simulate(p, dp.BASELINE_TORQUE, dp.Controls(wrist_torque=lv))["impact_speed"]
        for lv in TORQUE_LEVELS
    ]
    return TORQUE_LEVELS, np.array(speeds)


def plot_wrist_torque(path: Path) -> Path:
    """Plot impact speed against a constant wrist torque; returns the PNG path."""
    path = png_path(path)
    levels, speeds = wrist_torque_sweep()
    fig, ax = new_axes(width=7.0, height=4.0)
    ax.plot(levels, speeds, "o-", color=PALETTE["ink"])
    ax.axvline(0.0, color=PALETTE["grey"], ls=":", lw=0.9)
    ax.text(
        0.4, speeds.min(), "Hands as pure clamps (zero torque)", fontsize=8, color=PALETTE["grey"]
    )
    ax.set_xlabel("Constant wrist torque after release (N m, + = uncocking)")
    ax.set_ylabel("Clubhead speed at impact (m/s)")
    ax.set_title("Clubhead Speed Versus Post-Release Wrist Torque")
    return save(fig, path)


def held_lag_comparison() -> tuple[Any, ...]:
    """Return (natural_speed, held_speed) where the angle is held HOLD_EXTRA s past natural."""
    nat = _natural()
    held = dp.simulate(
        dp.DPParams(),
        dp.BASELINE_TORQUE,
        dp.Controls(release_time=nat["release_time"] + HOLD_EXTRA),
    )
    return float(nat["impact_speed"]), float(held["impact_speed"])


CASE_TORQUE = 10.0  # N m of post-release wrist torque for the third history (assumption)


def _cock_history(run: dict[str, Any]) -> dict[str, Any]:
    """Wrist-cock angle (deg) and clubhead speed over a run."""
    return {
        "t": run["t"],
        "cock_deg": np.degrees(run["theta2"] - run["theta1"]),
        "speed": np.hypot(*run["v_head"]),
        "release_time": run["release_time"],
    }


def cock_histories() -> dict[str, Any]:
    """Wrist-cock angle and clubhead speed for natural release, held lag and a 10 N m hit."""
    nat = _natural()
    held = dp.simulate(
        dp.DPParams(),
        dp.BASELINE_TORQUE,
        dp.Controls(release_time=nat["release_time"] + HOLD_EXTRA),
    )
    hit = dp.simulate(dp.DPParams(), dp.BASELINE_TORQUE, dp.Controls(wrist_torque=CASE_TORQUE))
    return {
        "natural": _cock_history(nat),
        "held": _cock_history(held),
        "wrist_torque": _cock_history(hit),
    }


def plot_cock_angle(path: Path) -> Path:
    """(a) wrist-cock angle and (b) clubhead speed through the downswing, three cases."""
    path = png_path(path)
    h = cock_histories()
    styles = (
        ("natural", PALETTE["ink"], "Natural release"),
        ("held", PALETTE["accent"], f"Lag held {1e3 * HOLD_EXTRA:.0f} ms longer"),
        ("wrist_torque", PALETTE["teal"], f"Natural release + {CASE_TORQUE:.0f} N m hit"),
    )
    fig, (a1, a2) = new_axes(ncols=2, width=9.5, height=3.9)
    for key, col, lab in styles:
        c = h[key]
        a1.plot(1e3 * c["t"], c["cock_deg"], color=col, label=lab)
        a2.plot(1e3 * c["t"], c["speed"], color=col, label=lab)
    a1.set_xlabel("Time from start of downswing (ms)")
    a1.set_ylabel("Wrist cock angle (deg)")
    a1.set_title("Lag Angle")
    a1.legend(fontsize=7.5, loc="lower left")
    a2.set_xlabel("Time from start of downswing (ms)")
    a2.set_ylabel("Clubhead speed (m/s)")
    a2.set_title("Clubhead Speed")
    return save(fig, path)


def holding_torque_terms(t: float) -> dict[str, Any]:
    """The three terms of eq-ch06-hold (N m) at time t of the baseline run, before release.

    Signs are flipped from the model convention so that positive means pushing the club in the
    downswing direction. Precondition: 0 <= t <= natural release time.
    """
    nat = _natural()
    require(0.0 <= t <= nat["release_time"], "t must lie before natural release", t)
    return _hold_terms(nat, dp.DPParams(), t)


def _hold_terms(run: dict[str, Any], p: dp.DPParams, t: float) -> dict[str, Any]:
    """Terms of the wrist holding torque (N m) at time t of a run with the wrist held."""
    m2, c2, i2 = p.club
    th1, th2, w1, a1 = (
        np.interp(t, run["t"], run[k]) for k in ("theta1", "theta2", "omega1", "alpha1")
    )
    m21 = m2 * p.arm_length * c2 * np.cos(th1 - th2)
    m22 = i2 + m2 * c2**2
    terms = {
        "inertial": -(m21 + m22) * a1,
        "velocity": m2 * p.arm_length * c2 * np.sin(th1 - th2) * w1**2,
        "gravity": -m2 * c2 * p.g_plane * np.sin(th2),
    }
    terms = {k: float(v) for k, v in terms.items()}
    terms["total"] = terms["inertial"] + terms["velocity"] + terms["gravity"]
    terms["alpha1"] = float(a1)
    terms["m21_plus_m22"] = float(m21 + m22)
    return terms


RAMP_RISE = 0.05  # s, rise time of the shoulder torque in the ramp sensitivity case (assumption)


def holding_torque_peak(rise_time: float = RAMP_RISE) -> dict[str, Any]:
    """Peak holding torque (N m) when the shoulder torque builds up linearly over rise_time.

    rise_time = 0 is the baseline step. Precondition: 0 <= rise_time < 0.3 s.
    """
    require(0.0 <= rise_time < 0.3, "rise_time must lie in [0, 0.3) s", rise_time)

    def torque(t: float) -> float:
        """Shoulder torque ramped up over rise_time."""
        scale = 1.0 if rise_time == 0.0 else min(1.0, t / rise_time)
        return scale * dp.BASELINE_TORQUE(t)

    p = dp.DPParams()
    run = dp.simulate(p, torque)
    times = np.linspace(0.0, run["release_time"], 200)
    totals = np.array([_hold_terms(run, p, t)["total"] for t in times])
    k = int(np.argmax(totals))
    return {
        "peak": float(totals[k]),
        "peak_time": float(times[k]),
        "release_time": float(run["release_time"]),
        "impact_speed": float(run["impact_speed"]),
    }


def _case_metrics(name: str, overrides: dict[str, Any], torque_scale: float) -> dict[str, Any]:
    """Impact metrics for one robustness case (natural, held and hit downswings)."""
    p = dp.DPParams(**overrides)

    def torque(t: float) -> float:
        """Baseline shoulder torque scaled for this case."""
        return torque_scale * dp.BASELINE_TORQUE(t)

    nat = dp.simulate(p, torque)
    held = dp.simulate(p, torque, dp.Controls(release_time=nat["release_time"] + HOLD_EXTRA))
    hit = dp.simulate(p, torque, dp.Controls(wrist_torque=CASE_TORQUE))
    return {
        "case": name,
        "omega_ratio": float(nat["omega2"][-1] / nat["omega1"][-1]),
        "held_penalty": nat["impact_speed"] - held["impact_speed"],
        "torque_gain": hit["impact_speed"] - nat["impact_speed"],
        "impact_speed": nat["impact_speed"],
    }


def verdict_sensitivity() -> list[Any]:
    """For each chapter 5 sensitivity case: angular-speed ratio, held-lag penalty, torque gain."""
    from .ch05_accumulators import SENSITIVITY_CASES

    return [_case_metrics(*case) for case in SENSITIVITY_CASES]


ZC_COCK0_DEG = (60.0, 75.0, 90.0, 105.0)  # initial wrist cock (deg), assumptions
ZC_SCALES = (0.5, 1.0, 1.5, 2.0)  # multiples of the baseline shoulder-torque peak
ZC_RAMPS = (0.15, 0.30, 0.60)  # s, time for the shoulder torque to ramp to zero


def zero_couple_counterfactual() -> dict[str, Any]:
    """Search for a downswing that reaches impact with no wrist couple at all.

    The wrist is free from the top (release_time = 0) and no muscular torque acts. A run counts
    as feasible only if it reaches impact without driving the wrist into its passive end stop,
    which would itself be a couple (from tissue, not muscle) and in this model means cocking
    beyond the assumed 115-degree anatomical limit.
    """
    runs = []
    for cock0 in ZC_COCK0_DEG:
        p = dp.DPParams(wrist_cock_0=np.radians(cock0))
        for scale in ZC_SCALES:
            for ramp in ZC_RAMPS:

                def torque(t: float, s: float = scale, rp: float = ramp) -> float:
                    """Shoulder torque ramping linearly from s times the peak to zero."""
                    return s * dp.BASELINE_PEAK * max(0.0, 1.0 - t / rp)

                r = dp.simulate(p, torque, dp.Controls(release_time=0.0, t_max=1.0))
                cock = np.degrees(r["theta2"] - r["theta1"])
                impact = bool(r["theta1"][-1] <= 1e-3)
                stop = float(np.abs(r["wrist_torque_on_club"]).max())
                runs.append(
                    {
                        "cock0": cock0,
                        "scale": scale,
                        "ramp": ramp,
                        "impact": impact,
                        "max_cock": float(cock.max()),
                        "stop_torque": stop,
                        "feasible": impact and stop == 0.0,
                    }
                )
    base = next(x for x in runs if x["cock0"] == 90.0 and x["scale"] == 1.0 and x["ramp"] == 0.30)
    return {"runs": runs, "n_feasible": sum(x["feasible"] for x in runs), "baseline": base}
