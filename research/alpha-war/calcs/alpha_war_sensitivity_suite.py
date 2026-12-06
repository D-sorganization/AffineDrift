"""Separate Study 6 model results from uncited shaft-rebound assumptions.

The opposed hand force 465 N, the wrist command of +10 N·m, and the lead
deflection of 11° are an independent hypothetical example. They are not outputs
of the matched flexible-shaft rollout, and this module does not report them as
model results.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from typing import Any

MODEL_RESULTS_KEY = "model_results"
ASSUMED_LOADS_KEY = "assumed_shaft_rebound_loads"

ASSUMED_OPPOSED_HAND_FORCE_N = 465.0
ASSUMED_WRIST_COMMAND_NM = 10.0
ASSUMED_LEAD_DEFLECTION_DEG = 11.0
ASSUMED_GRIP_SEPARATION_M = 0.0762

_ACTION_CONVENTION = (
    "Hypothetical opposed contact load. It is not the model interface wrench "
    "and is not added to that wrench."
)
_ASSUMED_LOAD_KEYS = frozenset(
    {
        "active_right_wrist_torque_nm",
        "active_right_wrist_torque_nm_assumed",
        "force_couple_from_assumed_opposed_forces_nm",
        "force_couple_from_shaft_rebound_nm",
        "lead_deflection_deg",
        "net_equivalent_grip_couple_nm",
        "net_scalar_sum_of_assumed_nm",
        "opposed_hand_force_magnitude_n",
        "opposed_hand_force_magnitude_n_assumed",
        "opposed_hand_force_n",
        "wrist_command_nm",
    }
)


def assumed_shaft_rebound_loads() -> dict[str, Any]:
    """Return the uncited shaft-rebound example, separate from model results.

    Preconditions: none. The three magnitudes are literals, not rollout outputs.
    Postcondition: ``reported_as_model_result`` is false, and the 11° lead
    deflection is not an input to the couple arithmetic.
    """
    couple_nm = -ASSUMED_GRIP_SEPARATION_M * ASSUMED_OPPOSED_HAND_FORCE_N
    return {
        "reported_as_model_result": False,
        "inputs_are_uncited": True,
        "classification": "hypothetical_independent_example",
        "action_convention": _ACTION_CONVENTION,
        "opposed_hand_force_n": ASSUMED_OPPOSED_HAND_FORCE_N,
        "wrist_command_nm": ASSUMED_WRIST_COMMAND_NM,
        "lead_deflection_deg": ASSUMED_LEAD_DEFLECTION_DEG,
        "lead_deflection_enters_couple": False,
        "grip_separation_m": ASSUMED_GRIP_SEPARATION_M,
        "force_couple_from_assumed_opposed_forces_nm": couple_nm,
        "net_scalar_sum_of_assumed_nm": couple_nm + ASSUMED_WRIST_COMMAND_NM,
        "bending_stiffness_ei_stated": False,
        "boundary_conditions_stated": False,
    }


def run_study_6_shaft_flex_contribution(model_results: Mapping[str, Any]) -> dict[str, Any]:
    """Return shaft model results and uncited rebound loads as separate reports.

    Preconditions: ``model_results`` is rollout output and does not already
    carry the uncited opposed-hand, wrist-command, or lead-deflection loads.
    Postcondition: those assumed loads are absent from ``model_results`` and
    appear only under ``assumed_shaft_rebound_loads``.
    """
    resolved = _copy_model_results(model_results)
    _require_model_results_exclude_assumed_loads(resolved)
    return {
        MODEL_RESULTS_KEY: resolved,
        ASSUMED_LOADS_KEY: assumed_shaft_rebound_loads(),
    }


def _copy_model_results(model_results: Mapping[str, Any]) -> dict[str, Any]:
    """Return a deep copy of rollout output, unchanged by the assumed loads."""
    if not isinstance(model_results, Mapping):
        raise TypeError("model_results must be a mapping of rollout outputs")
    return copy.deepcopy(dict(model_results))


def _require_model_results_exclude_assumed_loads(model_results: Mapping[str, Any]) -> None:
    """Reject uncited shaft-rebound loads presented inside model results."""
    found = _assumed_load_keys(model_results)
    if found:
        names = ", ".join(sorted(set(found)))
        raise ValueError(f"Assumed shaft-rebound loads are not model results: {names}")


def _assumed_load_keys(node: Any) -> list[str]:
    """Return assumed-load keys nested inside ``node``."""
    found: list[str] = []
    _collect_assumed_load_keys(node, found)
    return found


def _collect_assumed_load_keys(node: Any, found: list[str]) -> None:
    """Append assumed-load keys found under ``node`` into ``found``."""
    if isinstance(node, Mapping):
        for key, value in node.items():
            if key in _ASSUMED_LOAD_KEYS:
                found.append(str(key))
            _collect_assumed_load_keys(value, found)
        return
    if isinstance(node, (list, tuple)):
        for item in node:
            _collect_assumed_load_keys(item, found)
