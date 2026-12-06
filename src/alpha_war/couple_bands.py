"""First-order grip-force envelope for the Alpha War Figure 2 bands.

Each per-axis force is perturbed by max(8 N, 2.5% of the peak grip force). The
reported sigma is the larger of that couple change and a 1.5 N·m free-torque floor.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from itertools import product

import numpy as np
from numpy.typing import NDArray

PROPAGATION_METHOD = "first_order_independent_per_axis_grip_force_perturbation"
ID_FORCE_SIGMA_SCALE = 0.025
ID_FORCE_SIGMA_FLOOR_N = 8.0
ID_FREE_TORQUE_SIGMA_NM = 1.5
OUT_OF_PLANE_AXIS = np.array([0.0, -1.0, 1.0]) / np.sqrt(2.0)
VECTORS_PER_SAMPLE = 3

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class GripSample:
    """Lead and trail grip kinematics and loads, each shaped (n, 3)."""

    lead_pos: FloatArray
    trail_pos: FloatArray
    lead_force: FloatArray
    trail_force: FloatArray
    lead_torque: FloatArray
    trail_torque: FloatArray


def _as_vectors(name: str, values: FloatArray) -> FloatArray:
    """Require a non-empty (n, 3) array."""
    if values.ndim != 2 or values.shape[1] != VECTORS_PER_SAMPLE or values.shape[0] < 1:
        raise ValueError(f"{name} must have shape (n, 3)")
    return np.asarray(values, dtype=float)


def _validated(grip: GripSample) -> GripSample:
    """Return the grip with float arrays that share one sample count."""
    arrays = {
        "lead_pos": _as_vectors("lead_pos", grip.lead_pos),
        "trail_pos": _as_vectors("trail_pos", grip.trail_pos),
        "lead_force": _as_vectors("lead_force", grip.lead_force),
        "trail_force": _as_vectors("trail_force", grip.trail_force),
        "lead_torque": _as_vectors("lead_torque", grip.lead_torque),
        "trail_torque": _as_vectors("trail_torque", grip.trail_torque),
    }
    lengths = {array.shape[0] for array in arrays.values()}
    if len(lengths) != 1:
        raise ValueError("grip arrays must share one sample count")
    return GripSample(**arrays)


def force_sigma_per_axis(forces: FloatArray) -> float:
    """Per-axis grip-force perturbation from the fixed inverse-dynamics residual scale."""
    checked = _as_vectors("forces", forces)
    peak = float(np.max(np.abs(checked)))
    return max(ID_FORCE_SIGMA_FLOOR_N, ID_FORCE_SIGMA_SCALE * max(peak, 1.0))


def midhand_couple_nm(grip: GripSample) -> FloatArray:
    """Out-of-plane hand couple about the mid-hand point, in N·m."""
    checked = _validated(grip)
    midpoint = 0.5 * (checked.lead_pos + checked.trail_pos)
    force_couple = np.cross(checked.lead_pos - midpoint, checked.lead_force)
    force_couple = force_couple + np.cross(checked.trail_pos - midpoint, checked.trail_force)
    total = force_couple + checked.lead_torque + checked.trail_torque
    return np.asarray(total @ OUT_OF_PLANE_AXIS, dtype=float)


def _perturbed(grip: GripSample, sigma_n: float) -> list[GripSample]:
    """Independent sign, hand, and axis force perturbations of one grip sample."""
    cases: list[GripSample] = []
    for sign, hand_index, axis in product((-1.0, 1.0), (0, 1), range(VECTORS_PER_SAMPLE)):
        lead = np.array(grip.lead_force, copy=True)
        trail = np.array(grip.trail_force, copy=True)
        target = lead if hand_index == 0 else trail
        target[:, axis] = target[:, axis] + sign * sigma_n
        cases.append(replace(grip, lead_force=lead, trail_force=trail))
    return cases


def propagate_couple_sigma_nm(grip: GripSample) -> FloatArray:
    """Largest |ΔC| under the stated per-axis force perturbations, floored at 1.5 N·m."""
    checked = _validated(grip)
    base = midhand_couple_nm(checked)
    sigma = np.full_like(base, ID_FREE_TORQUE_SIGMA_NM)
    sigma_n = max(
        force_sigma_per_axis(checked.lead_force),
        force_sigma_per_axis(checked.trail_force),
    )
    for perturbed in _perturbed(checked, sigma_n):
        sigma = np.maximum(sigma, np.abs(midhand_couple_nm(perturbed) - base))
    return sigma
