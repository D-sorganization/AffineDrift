"""GoM ch08 applications must bridge to UpstreamDrift implementations (#5601)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

ROOT = Path(__file__).resolve().parents[1]
LEDGER = ROOT / "data/companion/upstream_implementation_links.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"

BRIDGE_ID = "gom-ch08-applications"
CHAPTER = "articles/The_Geometry_of_Motion/quarto/ch08_applications.qmd"
INCLUDE = "articles/_includes/upstream-implementation/gom-ch08-applications.qmd"
PATHS = (
    "src/engines/physics_engines/mujoco/python/mujoco_humanoid_golf/rigid_body_dynamics/crba.py",
    "src/engines/physics_engines/mujoco/python/mujoco_humanoid_golf/rigid_body_dynamics/rnea.py",
    "src/engines/physics_engines/mujoco/python/mujoco_humanoid_golf/rigid_body_dynamics/common.py",
    "src/shared/python/spatial_algebra/manipulability.py",
    "src/shared/python/physics/flexible_shaft.py",
    "src/research/mpc/controller.py",
    "scripts/research/proximal_distal_energy/moving_base_modal_shaft.py",
)
ENTRY_POINTS = (
    "crba",
    "rnea",
    "NEG_DEFAULT_GRAVITY",
    "compute_manipulability_index",
    "compute_manipulability_ellipsoid",
    "ModalShaftBasis",
    "mass_matrix",
    "ModelPredictiveController",
)
# Finding gom-b F5: the chapter's non-golf domains have no UpstreamDrift counterpart at
# this pin, and the bridge is required to say so rather than imply full coverage.
UNIMPLEMENTED = (
    "Riccati",
    "Clohessy",
    "bicycle",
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
def test_bridge_links_every_ledger_path() -> None:
    entry = _ledger_entry()
    text = (ROOT / INCLUDE).read_text(encoding="utf-8")
    for path in entry["paths"]:
        assert f"UpstreamDrift/blob/{PIN}/{path}" in text, f"bridge does not link {path}"


@pytest.mark.unit
def test_bridge_names_verified_entry_points() -> None:
    text = (ROOT / INCLUDE).read_text(encoding="utf-8")
    for symbol in ENTRY_POINTS:
        assert symbol in text, f"bridge missing {symbol}"


@pytest.mark.unit
def test_bridge_declares_domains_without_an_upstream_counterpart() -> None:
    text = (ROOT / INCLUDE).read_text(encoding="utf-8")
    for domain in UNIMPLEMENTED:
        assert domain in text, f"bridge omits the unimplemented {domain} domain"


@pytest.mark.unit
def test_bridge_states_the_six_vector_ordering_convention() -> None:
    text = (ROOT / INCLUDE).read_text(encoding="utf-8")
    assert "angular-first" in text
