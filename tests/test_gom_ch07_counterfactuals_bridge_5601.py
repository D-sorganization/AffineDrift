"""GoM ch07 counterfactuals must bridge to UpstreamDrift implementations (#5601)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"

BRIDGE_ID = "gom-ch07-counterfactuals"
CHAPTER = "articles/The_Geometry_of_Motion/quarto/ch07_counterfactuals.qmd"
INCLUDE = "articles/_includes/upstream-implementation/gom-ch07-counterfactuals.qmd"
PATHS = (
    "src/shared/python/simulation_backends/ztcf_zvcf.py",
    "src/engines/physics_engines/mujoco/python/mujoco_humanoid_golf/counterfactuals.py",
    "src/shared/python/analysis/affine_drift_coupling.py",
)
ENTRY_POINTS = (
    "ztcf_acceleration",
    "zvcf_acceleration",
    "drift_and_control_split",
    "CounterfactualAnalyzer",
    "AffineDriftCouplingResult",
    "couple_trace_to_affine_drift",
)


def _ledger_entry() -> dict[str, Any]:
    document: dict[str, Any] = json.loads(LEDGER.read_text(encoding="utf-8"))
    bridges: list[dict[str, Any]] = document["bridges"]
    entries = {str(entry["id"]): entry for entry in bridges}
    return entries[BRIDGE_ID]


@pytest.mark.unit
def test_chapter_includes_its_upstream_bridge() -> None:
    text = (ROOT / CHAPTER).read_text(encoding="utf-8")
    assert INCLUDE.split("upstream-implementation/")[-1] in text


@pytest.mark.unit
def test_ledger_registers_bridge_at_the_pin() -> None:
    entry = _ledger_entry()
    assert entry["chapter"] == CHAPTER
    assert entry["include"] == INCLUDE
    assert entry["commit"] == PIN
    for path in PATHS:
        assert path in entry["paths"]


@pytest.mark.unit
def test_bridge_include_pins_every_blob_link() -> None:
    text = (ROOT / INCLUDE).read_text(encoding="utf-8")
    pins = re.findall(r"UpstreamDrift/(?:blob|tree)/([0-9a-fA-F]{7,40})/", text)
    assert pins
    assert all(pin == PIN for pin in pins)


@pytest.mark.unit
def test_bridge_names_verified_entry_points() -> None:
    text = (ROOT / INCLUDE).read_text(encoding="utf-8")
    for symbol in ENTRY_POINTS:
        assert symbol in text, f"bridge missing {symbol}"
