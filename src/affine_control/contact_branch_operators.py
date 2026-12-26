"""Contact-branch operator recomputation for the #5911 shaft-flex ledger verifier."""

from __future__ import annotations

from typing import Final

import numpy as np
from numpy.typing import NDArray

from src.affine_control.shaft_flex_counterfactuals import (
    ContactConvention,
    PlanarShaftFlexPlant,
    contact_multiplier_N,
    evaluate_sample_operators,
    preload_angle_rad,
    tip_position,
)
from src.affine_control.shaft_flex_plant import Float64Array

_DOF: Final[int] = 2
_TOL: Final[float] = 1e-12
_CONVENTIONS: Final[tuple[str, str]] = ("frozen_reaction", "resolved_contact")
_CHANNELS: Final[tuple[str, ...]] = ("ztcf", "zvcf", "zvbl", "zvcp", "a_total", "a_zv_full")


class MixedBooleanNumericError(ValueError):
    """Raised when a numeric matrix contains boolean elements."""


def _finite_matrix(name: str, value: object) -> Float64Array:
    """Return *value* as a finite float64 ``(N >= 2, 2)`` matrix (DbC precondition)."""
    raw = np.asarray(value)
    elements = np.asarray(value, dtype=object)
    if any(isinstance(item, (bool, np.bool_)) for item in elements.flat):
        raise MixedBooleanNumericError(f"{name} must be real numeric data, not bool")
    if raw.dtype.kind not in "fiu":
        raise ValueError(f"{name} must be real numeric data")
    array = np.asarray(raw, dtype=np.float64)
    if array.ndim != 2 or array.shape[0] < 2 or array.shape[1] != _DOF:
        raise ValueError(f"{name} must have shape (N >= 2, {_DOF})")
    if not bool(np.all(np.isfinite(array))):
        raise ValueError(f"{name} must be finite")
    return array


def _reconstruct_contact_state(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    initial_preload_J: float,
    switch_index: int,
    contact_convention: ContactConvention,
) -> tuple[Float64Array, NDArray[np.bool_]]:
    """Rebuild per-sample wall multipliers and active mask matching kernel integration."""
    count = len(q)
    multipliers, active = np.zeros(count, dtype=np.float64), np.zeros(count, dtype=np.bool_)
    if switch_index >= count - 1:
        return multipliers, active
    wall_x = tip_position(plant, q[switch_index])
    if contact_convention == "frozen_reaction":
        multipliers[switch_index:] = contact_multiplier_N(
            plant, q[switch_index], v[switch_index], u[switch_index], initial_preload_J, wall_x
        )
        return multipliers, active
    for k in range(switch_index, count - 1):
        multipliers[k] = contact_multiplier_N(plant, q[k], v[k], u[k], initial_preload_J, wall_x)
        active[k] = multipliers[k] > _TOL
    multipliers[-1], active[-1] = multipliers[-2], active[-2]
    return multipliers, active


def recompute_rollout_operators(
    plant: PlanarShaftFlexPlant,
    q: Float64Array,
    v: Float64Array,
    u: Float64Array,
    *,
    initial_preload_J: float,
    switch_index: int,
    contact_convention: ContactConvention,
) -> dict[str, Float64Array]:
    """Recompute all six operator channels across wall-free and contact-branch samples."""
    if not isinstance(plant, PlanarShaftFlexPlant):
        raise ValueError("plant must be a PlanarShaftFlexPlant")
    if contact_convention not in _CONVENTIONS:
        raise ValueError(f"contact_convention must be one of {_CONVENTIONS}")
    q_arr, v_arr, u_arr = _finite_matrix("q", q), _finite_matrix("v", v), _finite_matrix("u", u)
    if not (q_arr.shape == v_arr.shape == u_arr.shape):
        raise ValueError("q, v and u must share the same shape")
    count = len(q_arr)
    if isinstance(switch_index, bool) or not isinstance(switch_index, int):
        raise ValueError("switch_index must be an int")
    if not 0 <= switch_index < count:
        raise ValueError(f"switch_index must lie in [0, {count - 1}]")
    theta_preload = preload_angle_rad(plant, initial_preload_J)
    multipliers, active = _reconstruct_contact_state(
        plant, q_arr, v_arr, u_arr, initial_preload_J, switch_index, contact_convention
    )
    channels = evaluate_sample_operators(
        plant, q_arr, v_arr, u_arr, multipliers, active, theta_preload, contact_convention
    )
    return {name: channels[name] for name in _CHANNELS}


__all__ = ["recompute_rollout_operators"]
