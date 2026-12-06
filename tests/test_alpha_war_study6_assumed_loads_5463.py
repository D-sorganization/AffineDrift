"""Study 6 must not report uncited shaft-rebound loads as model results (#5463)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_SUITE_PATH = (
    Path(__file__).resolve().parents[1]
    / "research"
    / "alpha-war"
    / "calcs"
    / "alpha_war_sensitivity_suite.py"
)
_OPPOSED_HAND_FORCE_N = 465.0
_WRIST_COMMAND_NM = 10.0
_LEAD_DEFLECTION_DEG = 11.0
_ASSUMED_VALUES = (_OPPOSED_HAND_FORCE_N, _WRIST_COMMAND_NM, _LEAD_DEFLECTION_DEG)

_MATCHED_ROLLOUT = {
    "shaft_deflection_deg": -3.579,
    "shaft_elastic_moment_nm": 4.997,
    "shaft_interface_force_norm_n": 56.371,
}


def _load_suite() -> ModuleType:
    """Load the sensitivity suite from its research path."""
    spec = importlib.util.spec_from_file_location(
        "alpha_war_sensitivity_suite_5463",
        _SUITE_PATH,
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load {_SUITE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _numeric_leaves(node: Any) -> list[float]:
    """Return finite numeric leaves, ignoring booleans."""
    if isinstance(node, bool):
        return []
    if isinstance(node, (int, float)):
        return [float(node)]
    if isinstance(node, dict):
        leaves: list[float] = []
        for value in node.values():
            leaves.extend(_numeric_leaves(value))
        return leaves
    if isinstance(node, (list, tuple)):
        leaves = []
        for item in node:
            leaves.extend(_numeric_leaves(item))
        return leaves
    return []


@pytest.mark.unit
def test_assumed_shaft_rebound_loads_are_not_model_results() -> None:
    """465 N, +10 N·m, and 11° stay out of the model-result report."""
    suite = _load_suite()
    report = suite.run_study_6_shaft_flex_contribution(model_results=_MATCHED_ROLLOUT)
    model_results = report["model_results"]
    assumed = report["assumed_shaft_rebound_loads"]

    assert "two_hand_beam_rebound_wrench_model" not in report
    assert model_results == _MATCHED_ROLLOUT
    assert assumed["reported_as_model_result"] is False
    assert assumed["opposed_hand_force_n"] == _OPPOSED_HAND_FORCE_N
    assert assumed["wrist_command_nm"] == _WRIST_COMMAND_NM
    assert assumed["lead_deflection_deg"] == _LEAD_DEFLECTION_DEG
    model_values = _numeric_leaves(model_results)
    for assumed_value in _ASSUMED_VALUES:
        assert assumed_value not in model_values


@pytest.mark.unit
def test_assumed_loads_cannot_be_passed_in_as_model_results() -> None:
    """A rollout dict that already carries the uncited loads is rejected."""
    suite = _load_suite()
    tainted = {
        **_MATCHED_ROLLOUT,
        "lead_deflection_deg": _LEAD_DEFLECTION_DEG,
        "opposed_hand_force_magnitude_n": _OPPOSED_HAND_FORCE_N,
        "active_right_wrist_torque_nm": _WRIST_COMMAND_NM,
    }
    with pytest.raises(ValueError, match="not model results"):
        suite.run_study_6_shaft_flex_contribution(model_results=tainted)
