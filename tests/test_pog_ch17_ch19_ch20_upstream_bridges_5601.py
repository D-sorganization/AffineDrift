"""PoG ch17, ch19 and ch20 must bridge to UpstreamDrift implementations (#5601)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"

BRIDGES = {
    "pog-ch17-muscle-force": (
        "articles/The_Physics_of_Golf/quarto/ch17_muscle_force_generation.qmd",
        "articles/_includes/upstream-implementation/pog-ch17.qmd",
        "src/shared/python/biomechanics/activation_dynamics.py",
    ),
    "pog-ch19-aerodynamics": (
        "articles/The_Physics_of_Golf/quarto/ch19_aerodynamic_drag.qmd",
        "articles/_includes/upstream-implementation/pog-ch19.qmd",
        "src/shared/python/physics/aerodynamics/_models.py",
    ),
    "pog-ch20-soft-tissue": (
        "articles/The_Physics_of_Golf/quarto/ch20_soft_tissue_pliable.qmd",
        "articles/_includes/upstream-implementation/pog-ch20.qmd",
        "src/shared/python/biomechanics/dynamic_com.py",
    ),
}

ENTRY_POINTS = {
    "pog-ch17": ("ActivationDynamics", "HillMuscleModel", "activation_step", "muscle_force_batch"),
    "pog-ch19": (
        "DragModel",
        "MagnusModel",
        "EnvironmentRandomizer",
        "cd_dimpled_sphere",
        "FlightModelRegistry",
        "compare_models",
    ),
    "pog-ch20": ("BiomechanicalModel", "SpringDamperImpactModel", "MuJoCoPhysicsEngine"),
}


def _ledger_entries() -> dict[str, dict[str, object]]:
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
def test_bridges_name_verified_entry_points() -> None:
    for bridge, symbols in ENTRY_POINTS.items():
        text = (ROOT / f"articles/_includes/upstream-implementation/{bridge}.qmd").read_text(
            encoding="utf-8"
        )
        for symbol in symbols:
            assert symbol in text, f"{bridge} missing {symbol}"
