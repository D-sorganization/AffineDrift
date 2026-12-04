"""Planar two-segment (double-pendulum) golf swing model: public simulation entry point.

The equations of motion live in ``dp_dynamics`` and the post-processing in ``dp_post``; this
module wires them together and re-exports the public names used by the chapter modules.

Model lineage: Williams (1967); Jorgensen (1970, 1999); Pickering and Vickers (1999); Sprigings
and Mackenzie (2002). Parameter values are modelling assumptions of the same order as those
papers, not measurements; results are qualitative.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy.integrate import solve_ivp

from ._contracts import require
from ._events import Event
from .dp_dynamics import (
    WRIST_STOP_HI,
    WRIST_STOP_K,
    WRIST_STOP_LO,
    DPParams,
    Drive,
    locked_wrist_torque,
    passive_wrist,
    rhs_free,
    rhs_locked,
)
from .dp_post import postprocess

BASELINE_PEAK = 170.0  # N m
BASELINE_RAMP = 0.30  # s

__all__ = [
    "BASELINE_TORQUE",
    "WRIST_STOP_HI",
    "WRIST_STOP_K",
    "WRIST_STOP_LO",
    "Controls",
    "DPParams",
    "baseline_torque",
    "locked_wrist_torque",
    "passive_wrist",
    "simulate",
    "signed_drive",
]


def baseline_torque(t: float) -> float:
    """Shoulder torque that starts at 170 N m and ramps linearly to zero at 0.30 s.

    A decaying proximal torque is a modelling assumption chosen so that the arm leads the shaft
    by roughly 15 degrees at impact and the downswing lasts about 0.25 s. Precondition: t >= 0.
    """
    require(t >= 0.0, "time must be non-negative", t)
    return BASELINE_PEAK * max(0.0, 1.0 - t / BASELINE_RAMP)


BASELINE_TORQUE = baseline_torque


@dataclass(frozen=True)
class Controls:
    """How a downswing is driven, apart from the shoulder torque.

    wrist_torque: constant (N m) or callable (t, y) applied after release, positive driving
    the downswing. release_time: None for natural release, 0.0 for a wrist free from the start,
    or a time (s) at which a held wrist is freed. hub_accel: optional callable t -> (ax, ay).
    """

    wrist_torque: float | Callable[..., Any] = 0.0
    release_time: float | None = None
    hub_accel: Callable[..., Any] | None = None
    t_max: float = 0.6
    stop_at_impact: bool = True

    def __post_init__(self) -> None:
        """Check the invariant."""
        require(self.t_max > 0.0, "t_max must be positive", self.t_max)
        rt = self.release_time
        require(rt is None or rt >= 0.0, "release_time must be None or non-negative", rt)


def _as_fn(val: float | Callable[..., Any]) -> Callable[..., Any]:
    """Return *val* if it is callable, otherwise a constant function of time."""
    if callable(val):
        return val
    const = float(val)
    return lambda t: const


def signed_drive(shoulder_torque: float | Callable[..., Any], c: Controls | None = None) -> Drive:
    """Drive functions in the model's sign convention (downswing = negative rotation).

    Precondition: shoulder_torque is a number or a callable of time.
    """
    require(callable(shoulder_torque) or np.isscalar(shoulder_torque), "bad shoulder_torque")
    c = c or Controls()
    tau_s = _as_fn(shoulder_torque)
    wt = c.wrist_torque
    if callable(wt):
        tau_w = wt
    else:
        wt_const = float(wt)
        tau_w = lambda t, y: wt_const  # noqa: E731
    # The downswing is negative rotation, so both magnitudes enter with a minus sign.
    return Drive(lambda t: -tau_s(t), lambda t, y: -tau_w(t, y), c.hub_accel)


def _impact_angle(t: float, y: Any, *args: Any) -> float:
    """Arm angle; it crosses zero downward at impact."""
    return float(y[1])


_impact_event = Event(_impact_angle, direction=-1.0)


def _locked_segment(p: DPParams, drive: Drive, c: Controls, y0: list[Any]) -> Any:
    """Integrate with the wrist held until natural release, the set release time or impact."""

    def natural(t: float, y: Any) -> float:
        """Holding torque the wrist needs; release is natural when it reaches zero."""
        return locked_wrist_torque(p, t, y, drive)

    events = [Event(natural)] if c.release_time is None else []
    t_end = c.t_max if c.release_time is None else min(c.release_time, c.t_max)
    return solve_ivp(
        rhs_locked(p, drive),
        (0.0, t_end),
        y0,
        events=[*events, _impact_event],
        max_step=1e-3,
        rtol=1e-9,
        atol=1e-11,
    )


def _free_segment(p: DPParams, drive: Drive, c: Controls, start: tuple[Any, ...]) -> Any:
    """Integrate the free-wrist phase from *start* = (t0, y0) to impact or t_max."""
    t0, y0 = start
    return solve_ivp(
        rhs_free(p, drive),
        (t0, c.t_max),
        y0,
        events=[_impact_event] if c.stop_at_impact else [],
        max_step=5e-4,
        rtol=1e-10,
        atol=1e-12,
    )


_LEGACY_ORDER = ("wrist_torque", "release_time", "hub_accel", "t_max", "stop_at_impact")


def _controls_from(args: tuple[Any, ...], kwargs: dict[str, Any]) -> Controls:
    """Accept ``controls=Controls(...)`` or the pre-refactor argument list (deprecated).

    The old signature was simulate(p, shoulder_torque, wrist_torque, release_time, hub_accel,
    t_max, stop_at_impact). It is still accepted so that other chapters keep working while they
    migrate to ``Controls``.
    """
    if args and isinstance(args[0], Controls):
        require(len(args) == 1 and not kwargs, "pass Controls alone")
        return args[0]
    if "controls" in kwargs:
        require(len(kwargs) == 1 and not args, "pass Controls alone")
        return kwargs["controls"] or Controls()
    require(len(args) <= len(_LEGACY_ORDER), "too many positional arguments", len(args))
    named = dict(zip(_LEGACY_ORDER, args, strict=False))
    clash = set(named) & set(kwargs)
    require(not clash, "argument given twice", sorted(clash))
    unknown = set(kwargs) - set(_LEGACY_ORDER)
    require(not unknown, "unknown simulate() argument", sorted(unknown))
    return Controls(**named, **kwargs)


def simulate(
    p: DPParams,
    shoulder_torque: float | Callable[..., Any] = BASELINE_TORQUE,
    *args: Any,
    **kwargs: Any,
) -> dict[str, Any]:
    """Integrate a downswing and return the result dictionary (see ``dp_post.postprocess``).

    Call as ``simulate(p, shoulder_torque, Controls(...))``. The shoulder torque is a magnitude
    (N m) or a callable t -> magnitude driving the downswing. Preconditions: p is a DPParams;
    shoulder_torque is a number or callable. Postcondition: time samples are non-decreasing.
    """
    require(isinstance(p, DPParams), "p must be a DPParams", type(p).__name__)
    require(callable(shoulder_torque) or np.isscalar(shoulder_torque), "bad shoulder_torque")
    c = _controls_from(args, kwargs)
    drive = signed_drive(shoulder_torque, c)
    y0 = [p.theta1_0, p.theta1_0 + p.wrist_cock_0, 0.0, 0.0]
    segs, t0, impacted = [], 0.0, False
    if c.release_time is None or c.release_time > 0:
        s = _locked_segment(p, drive, c, y0)
        segs.append(("locked", s))
        y0, t0 = s.y[:, -1].copy(), s.t[-1]
        impacted = len(s.t_events[-1]) > 0 and c.stop_at_impact
    if t0 < c.t_max and not impacted:
        segs.append(("free", _free_segment(p, drive, c, (t0, y0))))
    out = postprocess(p, drive, segs)
    assert np.all(np.diff(out["t"]) >= 0.0)  # noqa: S101  internal invariant (house DbC rule)
    return out
