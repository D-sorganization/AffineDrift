"""Post-processing of double-pendulum runs: kinematics, grip force, energies and powers."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np

from ._contracts import require
from .dp_dynamics import DPParams, Drive, _mass_matrix, passive_wrist, rhs_free, rhs_locked


def stitch(segs: list[Any]) -> tuple[Any, ...]:
    """Concatenate (phase, solution) segments into t, y and a per-sample phase label.

    Precondition: every phase label is "locked" or "free".
    """
    require(all(k in ("locked", "free") for k, _ in segs), "unknown phase label")
    t = np.concatenate([s.t if i == 0 else s.t[1:] for i, (_, s) in enumerate(segs)])
    y = np.concatenate([s.y if i == 0 else s.y[:, 1:] for i, (_, s) in enumerate(segs)], axis=1)
    counts = [len(s.t) if i == 0 else len(s.t) - 1 for i, (_, s) in enumerate(segs)]
    phase = np.concatenate([[k] * n for (k, _), n in zip(segs, counts, strict=True)])
    return t, y, phase


def _accelerations(p: DPParams, drive: Drive, run: tuple[Any, ...]) -> np.ndarray:
    """Angular accelerations at each sample, using the phase's right-hand side."""
    t, y, phase = run
    locked, free = rhs_locked(p, drive), rhs_free(p, drive)
    rows = [
        (locked if ph == "locked" else free)(tt, yy)[2:]
        for tt, yy, ph in zip(t, y.T, phase, strict=True)
    ]
    return np.array(rows).T


def _hub_kinematics(hub_accel: Callable[..., Any] | None, t: np.ndarray) -> tuple[Any, ...]:
    """Hub velocity and acceleration components over the time samples (zeros if fixed)."""
    if hub_accel is None:
        z = np.zeros_like(t)
        return z, z, z, z
    a = np.array([hub_accel(tt) for tt in t])
    vx = np.concatenate([[0.0], np.cumsum(0.5 * (a[1:, 0] + a[:-1, 0]) * np.diff(t))])
    vy = np.concatenate([[0.0], np.cumsum(0.5 * (a[1:, 1] + a[:-1, 1]) * np.diff(t))])
    return vx, vy, a[:, 0], a[:, 1]


def _unit(th: Any) -> np.ndarray:
    """Unit vector perpendicular to a segment at absolute angle th (direction of d/dth)."""
    return np.array([np.cos(th), np.sin(th)])


def _kinematics(
    p: DPParams, y: np.ndarray, acc: np.ndarray, hub: tuple[Any, ...]
) -> dict[str, Any]:
    """Segment centre-of-mass and clubhead velocities and accelerations over a run."""
    th1, th2, w1, w2 = y
    a1, a2 = acc
    hvx, hvy, hax, hay = hub
    c2 = p.club[1]
    L1, L2 = p.arm_length, p.club_length
    hv = np.array([hvx, hvy])
    vw = L1 * w1 * _unit(th1) + hv
    vh_rel = L1 * w1 * _unit(th1) + L2 * w2 * _unit(th2)
    aw = np.array(
        [
            L1 * (a1 * np.cos(th1) - w1**2 * np.sin(th1)) + hax,
            L1 * (a1 * np.sin(th1) + w1**2 * np.cos(th1)) + hay,
        ]
    )
    ac2 = aw + c2 * np.array(
        [a2 * np.cos(th2) - w2**2 * np.sin(th2), a2 * np.sin(th2) + w2**2 * np.cos(th2)]
    )
    vc1 = p.arm_com * w1 * _unit(th1) + hv
    vc2 = vw + c2 * w2 * _unit(th2)
    return {"vw": vw, "vh_rel": vh_rel, "vh": vh_rel + hv, "ac2": ac2, "vc1": vc1, "vc2": vc2}


def _grip(p: DPParams, y: np.ndarray, ac2: np.ndarray) -> dict[str, Any]:
    """Force the arm exerts on the club at the grip, split along and across the shaft."""
    th2 = y[1]
    n = th2.shape[0]
    grip = p.club[0] * (ac2 - np.array([np.zeros(n), -p.g_plane * np.ones(n)]))
    e_r = np.array([np.sin(th2), -np.cos(th2)])  # from wrist toward clubhead
    e_t = np.array([np.cos(th2), np.sin(th2)])
    return {
        "grip_force": grip,
        "e_r": e_r,
        "e_t": e_t,
        "grip_radial": (grip * e_r).sum(0),
        "grip_tangential": (grip * e_t).sum(0),
    }


def _energies(p: DPParams, y: np.ndarray, kin: dict[str, Any], hub_free: bool) -> dict[str, Any]:
    """Kinetic and potential energies of arm and club over a run."""
    th1, th2, w1, w2 = y
    m2, c2, i2 = p.club
    ke_arm = 0.5 * p.arm_mass * (kin["vc1"] ** 2).sum(0) + 0.5 * p.arm_inertia_com * w1**2
    ke_club = 0.5 * m2 * (kin["vc2"] ** 2).sum(0) + 0.5 * i2 * w2**2
    k1 = p.arm_mass * p.arm_com + m2 * p.arm_length
    pot = p.g_plane * (-k1 * np.cos(th1) - m2 * c2 * np.cos(th2))
    if hub_free:
        quad = [
            _mass_matrix(p, a, b) @ np.array([u, v]) @ np.array([u, v]) * 0.5
            for a, b, u, v in zip(th1, th2, w1, w2, strict=True)
        ]
        kinetic = np.array(quad)
    else:
        kinetic = ke_arm + ke_club
    return {"kinetic": kinetic, "potential": pot, "ke_arm": ke_arm, "ke_club": ke_club}


def _powers(drive: Drive, run: tuple[Any, ...]) -> dict[str, Any]:
    """Shoulder and wrist torques over a run and the power each delivers."""
    t, y, phase = run
    ts = np.array([drive.tau_s(tt) for tt in t])
    tw = np.array(
        [
            0.0 if ph == "locked" else drive.tau_w(tt, yy) + passive_wrist(yy[1] - yy[0])
            for tt, yy, ph in zip(t, y.T, phase, strict=True)
        ]
    )
    return {
        "shoulder_power": ts * y[2],
        "wrist_power": tw * (y[3] - y[2]),
        "wrist_torque_on_club": tw,
    }


def postprocess(p: DPParams, drive: Drive, segs: list[Any]) -> dict[str, Any]:
    """Turn integrator segments into the result dictionary used by every chapter module.

    Precondition: at least one segment.
    """
    require(len(segs) > 0, "no integrator segments", len(segs))
    run = stitch(segs)
    t, y, phase = run
    acc = _accelerations(p, drive, run)
    kin = _kinematics(p, y, acc, _hub_kinematics(drive.hub_accel, t))
    free = phase == "free"
    out = {"t": t, "theta1": y[0], "theta2": y[1], "omega1": y[2], "omega2": y[3]}
    out |= {"alpha1": acc[0], "alpha2": acc[1], "phase": phase}
    out |= _energies(p, y, kin, drive.hub_accel is None)
    out |= _powers(drive, run) | _grip(p, y, kin["ac2"])
    out |= {"v_wrist": kin["vw"], "v_head": kin["vh"]}
    out["impact_speed"] = float(np.hypot(*kin["vh"][:, -1]))
    out["impact_speed_rel_hub"] = float(np.hypot(*kin["vh_rel"][:, -1]))
    out["release_time"] = float(t[free][0]) if free.any() else None
    return out
