"""Failing-first gate for the Chapter 7 RNE cross-check code box (AffineDrift#5601).

Chapter 7 names the pinned UpstreamDrift implementations that cross-check the
operator code. The box must name every entry point and link each one to the one
pinned commit the chapter already cites, with a line anchor for the definition.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHAPTER = ROOT / "articles/The_Physics_of_Golf/quarto/ch07_constraint_forces.qmd"
PIN = "27b6eeadbbd970bebb8926a3c83aeaea1f6ee4da"
BASE = f"https://github.com/D-sorganization/UpstreamDrift/blob/{PIN}/"
RIGID = "src/engines/physics_engines/mujoco/python/mujoco_humanoid_golf/rigid_body_dynamics/"
SPATIAL = "src/shared/python/spatial_algebra/spatial_vectors.py"
EXPECTED = {
    "rnea": f"{BASE}{RIGID}rnea.py#L179",
    "aba": f"{BASE}{RIGID}aba.py#L452",
    "skew": f"{BASE}{SPATIAL}#L16",
    "crm": f"{BASE}{SPATIAL}#L39",
    "crf": f"{BASE}{SPATIAL}#L75",
}


def _box() -> str:
    text = CHAPTER.read_text(encoding="utf-8")
    match = re.search(r"^::: \{#rne-crosscheck-box[^\n]*\}\n(.*?)^:::\n", text, re.M | re.S)
    assert match, "ch07 has no #rne-crosscheck-box block"
    return match.group(1)


@pytest.mark.unit
def test_box_has_title_case_heading() -> None:
    first = _box().strip().splitlines()[0]
    assert first == "**RNE Cross-Check: Where This Lives in the Code**"


@pytest.mark.unit
@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_box_links_each_entry_point_to_the_pinned_definition(name: str) -> None:
    assert f"[`{name}`]({EXPECTED[name]})" in _box()


@pytest.mark.unit
def test_box_uses_only_the_chapter_pin() -> None:
    commits = set(re.findall(r"UpstreamDrift/blob/([0-9a-f]{40})/", _box()))
    assert commits == {PIN}
    assert PIN in CHAPTER.read_text(encoding="utf-8").split("#rne-crosscheck-box")[0]


@pytest.mark.unit
def test_box_states_the_convention_note() -> None:
    box = _box()
    assert "tests/test_affine_structure_rigor.py" in box
    assert "spatial" in box.lower()
