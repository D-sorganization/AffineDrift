"""PoG ch03 and ch09 must bridge to UpstreamDrift implementations (#5601)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"

BRIDGES = {
    "pog-ch03-double-pendulum": (
        "articles/The_Physics_of_Golf/quarto/ch03_double_pendulum.qmd",
        "articles/_includes/upstream-implementation/pog-ch03.qmd",
        "src/engines/pendulum_models/python/double_pendulum_model/physics/double_pendulum.py",
    ),
    "pog-ch09-parallel-mechanisms": (
        "articles/The_Physics_of_Golf/quarto/ch09_parallel_mechanisms.qmd",
        "articles/_includes/upstream-implementation/pog-ch09.qmd",
        "src/shared/python/pendulum_simulator/constraint_solver.py",
    ),
}

ENTRY_POINTS = {
    "pog-ch03": (
        "DoublePendulumDynamics",
        "mass_matrix",
        "coriolis_vector",
        "gravity_vector",
        "control_affine",
        "inverse_dynamics",
        "rk4_step",
        "jacobian_double",
        "ellipsoids_double",
    ),
    "pog-ch09": (
        "constraint_vector",
        "analytical_constraint_jacobian",
        "numerical_constraint_jacobian",
        "equations_of_motion",
        "constrained_accelerations",
        "constraint_forces",
        "project_to_constraints",
        "project_velocity",
        "constraint_violation",
        "AdvancedKinematicsAnalyzer",
        "ConstraintJacobianData",
        "ManipulabilityMetrics",
    ),
}


def _ledger_entries() -> dict[str, dict[str, Any]]:
    document = json.loads(LEDGER.read_text(encoding="utf-8"))
    return {entry["id"]: entry for entry in document["bridges"]}


@pytest.mark.unit
def test_chapters_include_their_upstream_bridges() -> None:
    for _, (chapter, include, _) in BRIDGES.items():
        text = (ROOT / chapter).read_text(encoding="utf-8")
        assert include.split("upstream-implementation/")[-1] in text


@pytest.mark.unit
def test_ledger_registers_each_bridge_at_the_pin() -> None:
    entries = _ledger_entries()
    for bridge_id, (chapter, include, path) in BRIDGES.items():
        entry = entries[bridge_id]
        assert entry["chapter"] == chapter
        assert entry["include"] == include
        assert entry["commit"] == PIN
        assert path in entry["paths"]


@pytest.mark.unit
def test_bridge_includes_pin_every_blob_link() -> None:
    for bridge_id, (_, include, _) in BRIDGES.items():
        text = (ROOT / include).read_text(encoding="utf-8")
        pins = re.findall(r"UpstreamDrift/(?:blob|tree)/([0-9a-fA-F]{7,40})/", text)
        assert pins, bridge_id
        assert all(pin == PIN for pin in pins), bridge_id


@pytest.mark.unit
def test_bridge_pages_pass_the_site_gate_path_style_check() -> None:
    """Bridge includes render into chapter pages, so their links obey the path-style gate."""
    from src.tools.site_link_gate import check_path_style

    for _, (chapter, include, _) in BRIDGES.items():
        errors = check_path_style(ROOT, [ROOT / chapter])
        assert not errors, f"{include}: {errors}"


@pytest.mark.unit
def test_bridges_name_verified_entry_points() -> None:
    for bridge, symbols in ENTRY_POINTS.items():
        text = (ROOT / f"articles/_includes/upstream-implementation/{bridge}.qmd").read_text(
            encoding="utf-8"
        )
        for symbol in symbols:
            assert symbol in text, f"{bridge} missing {symbol}"
