"""PoG ch15 and ch32 must bridge to UpstreamDrift implementations (#5601)."""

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
    "pog-ch15-ground-reaction": (
        "articles/The_Physics_of_Golf/quarto/ch15_ground_reaction_forces.qmd",
        "articles/_includes/upstream-implementation/pog-ch15.qmd",
        "src/shared/python/physics/ground_reaction_forces.py",
    ),
    "pog-ch32-putting": (
        "articles/The_Physics_of_Golf/quarto/ch32_putting.qmd",
        "articles/_includes/upstream-implementation/pog-ch32.qmd",
        "src/engines/physics_engines/putting_green/python/ball_roll_physics.py",
    ),
}

ENTRY_POINTS = {
    "pog-ch15": ("GRFAnalyzer", "compute_cop_from_grf", "GRFMetricsMixin"),
    "pog-ch32": (
        "TurfProperties",
        "BallRollPhysics",
        "require_roll_model",
        "PutterStroke",
        "PuttingGreenSimulator",
    ),
}


def _ledger_entries() -> dict[str, dict[str, Any]]:
    document: dict[str, Any] = json.loads(LEDGER.read_text(encoding="utf-8"))
    bridges: list[dict[str, Any]] = document["bridges"]
    return {entry["id"]: entry for entry in bridges}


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
def test_bridges_name_verified_entry_points() -> None:
    for bridge, symbols in ENTRY_POINTS.items():
        text = (ROOT / f"articles/_includes/upstream-implementation/{bridge}.qmd").read_text(
            encoding="utf-8"
        )
        for symbol in symbols:
            assert symbol in text, f"{bridge} missing {symbol}"
