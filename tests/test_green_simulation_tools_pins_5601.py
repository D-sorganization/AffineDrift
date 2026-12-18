"""Line-anchored Tools permalinks for green-simulation.qmd (AffineDrift#5601, `ball` F7).

Rechecked 2026-12-16 by opening Tools at 96ab281e: ``green.py`` fixes ``_DT_S = 0.002`` (L96),
``_STOP_SPEED_MPS = 0.005`` (L99), ``_MAX_TIME_S = 60.0`` (L102) and adds ``g_par`` without a
``1/(1+alpha)`` factor (L210-L211); its loop also exits on capture (L309-L316). ``roll.py`` sets
``_GROOVE_CONTACT_FRACTION = 0.87`` (L100) and ``capture.py`` sets ``HOLE_RADIUS_M = 0.054`` (L60).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
QMD = ROOT / "articles/green-simulation.qmd"
PIN = "96ab281ef0af185640e93571dd4bf2b94ff761a5"
BASE = f"https://github.com/D-sorganization/Tools/blob/{PIN}/src/shared/python/swing_sim/putting/"


def _row(label: str) -> str:
    for line in QMD.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"| {label} |"):
            return line
    raise AssertionError(f"no table row starting with {label!r}")


@pytest.mark.unit
@pytest.mark.parametrize(
    ("row", "anchor"),
    [
        ("Motion and transitions", "green.py#L96"),
        ("Slope term", "green.py#L210-L211"),
        ("Level resistance", "roll.py#L100"),
        ("Stopping", "green.py#L99"),
        ("Stopping", "green.py#L102"),
    ],
)
def test_each_tools_claim_row_links_its_line_at_the_pinned_commit(row: str, anchor: str) -> None:
    assert f"({BASE}{anchor})" in _row(row)


@pytest.mark.unit
def test_capture_radius_sentence_links_the_hole_radius_constant() -> None:
    text = QMD.read_text(encoding="utf-8")
    assert f"({BASE}capture.py#L60)" in text


@pytest.mark.unit
def test_stopping_row_names_the_capture_exit() -> None:
    assert "captured" in _row("Stopping").lower()
    assert f"({BASE}green.py#L309-L316)" in _row("Stopping")


@pytest.mark.unit
def test_every_new_permalink_uses_only_the_audit_pin() -> None:
    text = QMD.read_text(encoding="utf-8")
    commits = set(re.findall(r"D-sorganization/Tools/blob/([0-9a-f]{40})/", text))
    assert commits == {PIN}


@pytest.mark.unit
def test_explorer_pin_is_disclosed_as_not_reopened() -> None:
    text = QMD.read_text(encoding="utf-8")
    assert "2026-12-16" in text
    assert "could not be opened" in text and "af7f2682" in text
