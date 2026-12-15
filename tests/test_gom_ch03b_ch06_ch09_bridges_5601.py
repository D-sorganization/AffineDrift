"""GoM ch03b, ch06 and ch09 must bridge to pinned UpstreamDrift code (#5601)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
QUARTO = "articles/The_Geometry_of_Motion/quarto"
INCLUDES = "articles/_includes/upstream-implementation"

# bridge id -> (chapter stem, verified entry points, statements the bridge must make)
BRIDGES: dict[str, tuple[str, tuple[str, ...], tuple[str, ...]]] = {
    "gom-ch03b-induced-acceleration": (
        "ch03b_induced_acceleration_biomechanics",
        (
            "MuJoCoInducedAccelerationAnalyzer",
            "compute_components",
            "compute_task_space_components",
            "InducedAccelerationAnalyzer",
            "compute_counterfactuals",
            "IndexedAcceleration",
            "assert_closure",
            "AccelerationClosureError",
        ),
        ("frozen-state", "qfrc_constraint", "no constraint term"),
    ),
    "gom-ch06-duality": (
        "ch06_duality",
        ("LQRController", "_compute_gains", "KalmanFilter", "predict", "update"),
        ("solves no Riccati equation", "solve_continuous_are", "Joseph form"),
    ),
    "gom-ch09-parallel-mechanisms": (
        "ch09_parallel_mechanisms_constrained_dynamics",
        (
            "constraint_vector",
            "analytical_constraint_jacobian",
            "numerical_constraint_jacobian",
            "constrained_accelerations",
            "constraint_forces",
            "project_to_constraints",
            "ConstraintJacobianData",
            "is_overconstrained",
            "generate_stewart_platform_xml",
        ),
        ("Baumgarte", "opposite sign", "soft"),
    ),
}


def _ledger() -> dict[str, dict[str, Any]]:
    document: dict[str, Any] = json.loads(LEDGER.read_text(encoding="utf-8"))
    return {str(entry["id"]): entry for entry in document["bridges"]}


def _include_text(bridge_id: str) -> str:
    return (ROOT / INCLUDES / f"{bridge_id}.qmd").read_text(encoding="utf-8")


@pytest.mark.unit
@pytest.mark.parametrize("bridge_id", sorted(BRIDGES))
def test_chapter_ends_with_its_bridge(bridge_id: str) -> None:
    chapter = (ROOT / QUARTO / f"{BRIDGES[bridge_id][0]}.qmd").read_text(encoding="utf-8")
    include = f"{{{{< include ../../_includes/upstream-implementation/{bridge_id}.qmd >}}}}"
    assert chapter.rstrip().endswith(include)


@pytest.mark.unit
@pytest.mark.parametrize("bridge_id", sorted(BRIDGES))
def test_ledger_registers_bridge_at_the_pin(bridge_id: str) -> None:
    entry = _ledger()[bridge_id]
    assert entry["chapter"] == f"{QUARTO}/{BRIDGES[bridge_id][0]}.qmd"
    assert entry["include"] == f"{INCLUDES}/{bridge_id}.qmd"
    assert entry["commit"] == PIN
    assert entry["paths"]


@pytest.mark.unit
@pytest.mark.parametrize("bridge_id", sorted(BRIDGES))
def test_every_link_is_pinned_and_every_ledger_path_is_linked(bridge_id: str) -> None:
    text = _include_text(bridge_id)
    pins = re.findall(r"UpstreamDrift/(?:blob|tree|commit)/([0-9a-fA-F]{7,40})", text)
    assert pins
    assert set(pins) == {PIN}
    linked = re.findall(rf"UpstreamDrift/blob/{PIN}/([^\s)]+)", text)
    assert sorted(set(linked)) == sorted(_ledger()[bridge_id]["paths"])


@pytest.mark.unit
@pytest.mark.parametrize("bridge_id", sorted(BRIDGES))
def test_bridge_names_entry_points_and_states_its_limits(bridge_id: str) -> None:
    text = _include_text(bridge_id)
    _, symbols, statements = BRIDGES[bridge_id]
    for symbol in symbols:
        pattern = rf"`(?:\w+\.)?{re.escape(symbol)}\b"
        assert re.search(pattern, text), f"missing {symbol}"
    for statement in statements:
        assert statement in text, f"missing limitation: {statement}"
    chapter_key = "-".join(bridge_id.split("-")[:2])
    assert f"{{#sec-upstream-implementation-{chapter_key}}}" in text
