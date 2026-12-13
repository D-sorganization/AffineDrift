"""PoG ch08, ch10 and ch11 must bridge to UpstreamDrift implementations (#5601)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PIN = "5ac08e9d7d7e0338d5b091338e159433ed3cd5c9"

BRIDGES = {
    "pog-ch08-triple-pendulum": (
        "articles/The_Physics_of_Golf/quarto/ch08_triple_pendulum.qmd",
        "articles/_includes/upstream-implementation/pog-ch08.qmd",
        "src/engines/pendulum_models/python/double_pendulum_model/physics/triple_pendulum.py",
    ),
    "pog-ch10-energy-ledger": (
        "articles/The_Physics_of_Golf/quarto/ch10_energy_transfer.qmd",
        "articles/_includes/upstream-implementation/pog-ch10.qmd",
        "src/shared/python/physics/energy_ledger_contract.py",
    ),
    "pog-ch11-flexible-shaft": (
        "articles/The_Physics_of_Golf/quarto/ch11_flexible_shaft.qmd",
        "articles/_includes/upstream-implementation/pog-ch11.qmd",
        "src/shared/python/physics/flexible_shaft.py",
    ),
}

ENTRY_POINTS = {
    "pog-ch08": (
        "TriplePendulumDynamics",
        "mass_matrix",
        "forward_dynamics",
        "rk4_step",
    ),
    "pog-ch10": (
        "EnergyLedgerSeries",
        "audit_energy_ledger",
        "TolerancePolicy",
        "evaluate_segment_and_system_balance",
    ),
    "pog-ch11": (
        "FiniteElementShaftModel",
        "create_standard_shaft",
        "ModalShaftModel",
        "BeamReferenceConfig",
    ),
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
