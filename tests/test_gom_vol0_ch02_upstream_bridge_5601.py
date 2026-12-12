"""GOM Volume 0 ch02 must bridge to the UpstreamDrift state interface (#5601)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHAPTER = ROOT / "articles/The_Geometry_of_Motion/quarto/vol0_ch02_state_space.qmd"
INCLUDE = ROOT / "articles/_includes/upstream-implementation/gom-vol0-ch02.qmd"
PIN = "3dff1dde4106eff0014666a513768aaa1b49c901"


@pytest.mark.unit
def test_ch02_includes_upstream_bridge() -> None:
    text = CHAPTER.read_text(encoding="utf-8")
    assert "upstream-implementation/gom-vol0-ch02.qmd" in text


@pytest.mark.unit
def test_bridge_names_verified_upstream_entry_points() -> None:
    text = INCLUDE.read_text(encoding="utf-8")
    assert (
        f"UpstreamDrift/blob/{PIN}/src/shared/python/engine_core/_simulation_interface.py" in text
    )
    assert f"UpstreamDrift/blob/{PIN}/src/shared/python/engine_core/canonical_state_io.py" in text
    for symbol in ("SimulationInterface", "step", "get_state", "set_control"):
        assert symbol in text
    for symbol in ("read_canonical_state", "apply_canonical_state"):
        assert symbol in text


@pytest.mark.unit
def test_bridge_states_convention_honestly() -> None:
    text = INCLUDE.read_text(encoding="utf-8")
    assert "(q, v, a)" in text
    assert "state_space_examples" in text
    pins = re.findall(r"UpstreamDrift/(?:blob|tree)/([0-9a-fA-F]{7,40})/", text)
    assert pins and all(pin == PIN for pin in pins)
