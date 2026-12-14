"""PoG ch04 and ch05 must bridge to UpstreamDrift implementations (#5601)."""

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
    "pog-ch04-forces": (
        "articles/The_Physics_of_Golf/quarto/ch04_forces_and_torques.qmd",
        "articles/_includes/upstream-implementation/pog-ch04.qmd",
        "src/shared/python/spatial_algebra/spatial_vectors.py",
    ),
    "pog-ch05-affine": (
        "articles/The_Physics_of_Golf/quarto/ch05_affine_structure.qmd",
        "articles/_includes/upstream-implementation/pog-ch05.qmd",
        "src/engines/pendulum_models/python/double_pendulum_model/physics/double_pendulum.py",
    ),
}

ENTRY_POINTS = {
    "pog-ch04": ("crm", "crf", "SPATIAL_JACOBIAN_ORDER", "mcI", "rnea", "constraint_forces"),
    "pog-ch05": ("control_affine", "derivatives", "joint_torque_breakdown", "DriftControlAnalyzer"),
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
