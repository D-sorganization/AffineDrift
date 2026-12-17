"""PoG ch06 code box binds ztcf/1 and zvcf/2 to pinned code and the v2.0 fixture (#5601)."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CH06 = ROOT / "articles/The_Physics_of_Golf/quarto/ch06_zero_torque_counterfactual.qmd"
BOX = ROOT / "articles/_includes/upstream-implementation/pog-ch06.qmd"
FIXTURE = ROOT / "data/ztcf/planar_golf_forward_fixture_v2.json"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
BLOB = f"UpstreamDrift/blob/{PIN}/src/"
FILES = {
    "ztcf.py": ("shared/python/biomechanics/ztcf.py", ("compute_ztcf_accelerations",)),
    "ztcf_zvcf.py": (
        "shared/python/simulation_backends/ztcf_zvcf.py",
        ("ztcf_acceleration", "zvcf_acceleration", "drift_and_control_split"),
    ),
    "counterfactuals.py": (
        "engines/physics_engines/mujoco/python/mujoco_humanoid_golf/counterfactuals.py",
        ("CounterfactualAnalyzer.ztcf", "CounterfactualAnalyzer.zvcf"),
    ),
}


def _box() -> str:
    return " ".join(BOX.read_text(encoding="utf-8").split())


def test_box_names_both_contract_labels() -> None:
    text = _box()
    assert "`ztcf/1`" in text
    assert "`zvcf/2`" in text


def test_box_links_each_module_at_the_pin_with_its_entry_points() -> None:
    text = _box()
    for name, (path, symbols) in FILES.items():
        assert f"{BLOB}{path}" in text, f"no pinned link to {name}"
        for symbol in symbols:
            assert f"`{symbol}`" in text or f"`.{symbol.split('.')[-1]}`" in text, symbol
    assert all(
        pin == PIN for pin in re.findall(r"UpstreamDrift/(?:blob|commit)/([0-9a-f]{40})", text)
    )


def test_box_does_not_claim_upstream_zvcf_is_the_zvcf2_control_operand() -> None:
    """UpstreamDrift's zvcf_acceleration zeroes velocity AND control: that is zvbl/1."""
    text = _box()
    assert "`zvbl/1`" in text
    assert "zeroes both velocity and the applied control" in text
    assert "no pinned function returns the constrained operand" in text


def test_box_binds_the_planar_golf_fixture_at_model_version_2() -> None:
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert fixture["model"]["version"] == "2.0"
    text = _box()
    assert "data/ztcf/planar_golf_forward_fixture_v2.json" in text
    assert "model version 2.0" in text


def test_box_and_chapter_use_the_rendered_notation_page_not_the_raw_markdown() -> None:
    chapter, box = CH06.read_text(encoding="utf-8"), BOX.read_text(encoding="utf-8")
    assert "NOTATION.md" not in chapter and "NOTATION.md" not in box
    assert "pages/notation.html" in box
    assert (ROOT / "pages/notation.qmd").is_file()
