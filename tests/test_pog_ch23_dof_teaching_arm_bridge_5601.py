"""PoG ch23 callout names the UpstreamDrift 20/14-DOF modules at the pin (#5601, pog-c)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
INCLUDE = ROOT / "articles/_includes/upstream-implementation/pog-ch23.qmd"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
MODULES = (
    "scripts/research/proximal_distal_energy/spatial_full_body.py",
    "scripts/research/proximal_distal_energy/subject_scaled_closed_contact.py",
)
SYMBOLS = (
    "build_spatial_model",
    "club_dof_indices",
    "engineering_joint_bounds",
    "solve_closed_contact_configuration",
)


@pytest.mark.unit
def test_callout_links_each_dof_module_at_the_pin() -> None:
    text = INCLUDE.read_text(encoding="utf-8")
    for module in MODULES:
        assert f"UpstreamDrift/blob/{PIN}/{module}" in text, module


@pytest.mark.unit
def test_callout_names_entry_points_and_the_dof_counts() -> None:
    text = INCLUDE.read_text(encoding="utf-8")
    for symbol in SYMBOLS:
        assert symbol in text, symbol
    assert "20-DOF" in text and "14" in text


@pytest.mark.unit
def test_callout_states_the_count_is_not_the_chapters_nine_body_model() -> None:
    text = INCLUDE.read_text(encoding="utf-8")
    assert "not the same" in text or "does not reproduce" in text


@pytest.mark.unit
def test_every_blob_link_stays_on_the_single_pin() -> None:
    text = INCLUDE.read_text(encoding="utf-8")
    pins = re.findall(r"UpstreamDrift/(?:blob|tree)/([0-9a-fA-F]{7,40})/", text)
    assert pins and all(pin == PIN for pin in pins)


@pytest.mark.unit
def test_ledger_registers_the_modules_for_ch23() -> None:
    document = json.loads(LEDGER.read_text(encoding="utf-8"))
    entry = {e["id"]: e for e in document["bridges"]}["pog-ch23-urdf"]
    assert entry["commit"] == PIN
    for module in MODULES:
        assert module in entry["paths"]
