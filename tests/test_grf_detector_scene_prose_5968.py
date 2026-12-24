"""The article's detector-scene numbers are the constants the detectors run on (#5968).

The prose quotes the injected residuals, the two foot loads, the friction
coefficient and the foot patch. Only the 3-of-3 and 0-of-3 verdicts were
pinned, so retuning the scene in ``constants.py`` would leave the quoted
numbers stale without failing anything.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import sympy as sp

from scripts.grf_observability.constants import (
    FRICTION_MU,
    HALF_LENGTH_M,
    HALF_WIDTH_M,
    LEAD_WRENCH,
    RESIDUALS,
    TRAIL_WRENCH,
)

ARTICLE = Path(__file__).resolve().parents[1] / "articles/grf-observability-and-loop-decoupling.qmd"
NUMBER = r"(\d+(?:\.\d+)?)"
RESIDUAL_RE = re.compile(
    rf"three whole-body residuals \({NUMBER} N vertical, {NUMBER} N shear, {NUMBER} N·m moment\)"
)
SCENE_RE = re.compile(
    rf"{NUMBER} N under the lead foot and {NUMBER} N under the trail foot, "
    rf"with a friction coefficient of {NUMBER} and a {NUMBER} m by {NUMBER} m foot patch"
)
# Wrench order is (Fx, Fy, Fz, Mx, My, Mz).
RESIDUAL_SLOTS = {"vertical": (2,), "shear": (0, 1), "moment": (3, 4, 5)}


def _quoted(pattern: re.Pattern[str], text: str) -> tuple[sp.Rational, ...]:
    matches = pattern.findall(text)
    assert len(matches) == 1, f"expected the sentence exactly once, found {len(matches)}"
    return tuple(sp.Rational(value) for value in matches[0])


def _magnitude(name: str) -> sp.Expr:
    """The single non-zero component of a residual, which must sit in its named slot."""
    nonzero = {index: value for index, value in enumerate(RESIDUALS[name]) if value != 0}
    assert len(nonzero) == 1, f"{name} residual must have one non-zero component"
    (index, value), *_ = nonzero.items()
    assert index in RESIDUAL_SLOTS[name], f"{name} residual sits in wrench slot {index}"
    return sp.Abs(value)


def test_quoted_residuals_are_the_injected_residuals() -> None:
    quoted = _quoted(RESIDUAL_RE, ARTICLE.read_text(encoding="utf-8"))
    assert tuple(RESIDUALS) == ("vertical", "shear", "moment")
    assert quoted == tuple(_magnitude(name) for name in RESIDUALS)


def test_quoted_scene_is_the_detector_scene() -> None:
    quoted = _quoted(SCENE_RE, ARTICLE.read_text(encoding="utf-8"))
    scene = (LEAD_WRENCH[2], TRAIL_WRENCH[2], FRICTION_MU, 2 * HALF_LENGTH_M, 2 * HALF_WIDTH_M)
    assert quoted == scene


def test_trail_foot_carries_the_light_load_as_the_prose_says() -> None:
    assert "the trail foot carries the light load" in ARTICLE.read_text(encoding="utf-8")
    assert 0 < TRAIL_WRENCH[2] < LEAD_WRENCH[2]


@pytest.mark.parametrize(
    ("pattern", "old", "new"),
    [(RESIDUAL_RE, "200 N vertical", "250 N vertical"), (SCENE_RE, "of 0.3 and", "of 0.35 and")],
)
def test_a_retuned_sentence_is_read_as_different_numbers(
    pattern: re.Pattern[str], old: str, new: str
) -> None:
    text = ARTICLE.read_text(encoding="utf-8")
    assert text.count(old) == 1
    assert _quoted(pattern, text.replace(old, new)) != _quoted(pattern, text)
