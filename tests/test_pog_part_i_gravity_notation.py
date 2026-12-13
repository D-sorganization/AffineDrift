"""Regression checks for Part I gravitational-acceleration notation (Refs #5597).

``NOTATION.md`` reserves bare ``g`` for the gravity generalized-force vector
``g(q)`` and requires ``g_0`` for the scalar gravitational acceleration
magnitude. Chapters 1, 3 and 4 mixed both meanings in one chapter, so the
notation gate carried those files in its baseline. This module pins the
harmonised form and the tightened baseline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
BASELINE = ROOT / "config" / "notation-baseline.json"

# The gravitational acceleration literal written in the Part I chapters (m/s^2).
GRAVITY_M_S2 = 9.81

CH01 = (
    POG / "quarto" / "ch01_why_physics.qmd",
    POG / "chapters" / "ch01_why_physics.tex",
)
CH03 = (
    POG / "quarto" / "ch03_double_pendulum.qmd",
    POG / "chapters" / "ch03_double_pendulum.tex",
)
CH04 = (
    POG / "quarto" / "ch04_forces_and_torques.qmd",
    POG / "chapters" / "ch04_forces_and_torques.tex",
)

SCALAR_GRAVITY = re.compile(r"(?<![A-Za-z_\\])g\s*=\s*9\.81")


@pytest.mark.parametrize("path", CH01)
def test_ch01_uses_g0_for_gravitational_acceleration(path: Path) -> None:
    """The tethered-mass and free-fall examples use g_0, not bare g.

    Precondition: the chapter still derives the gravity load as ``-g`` from
    ``g = grad V``; that bare g is the NOTATION.md meaning and must remain.
    """
    text = path.read_text(encoding="utf-8")
    assert SCALAR_GRAVITY.search(text) is None
    for expression in (
        rf"g_0={GRAVITY_M_S2}",
        r"130.48g_0",
        r"T-mg_0=m\frac{v^2}{L}",
        r"m g_0 h",
        r"\sqrt{2g_0h}",
        r"-\frac{g_0}{L}\sin\theta",
        r"\tfrac12g_0t^2",  # released-mass parabola
        r"h=g_0t^2/2",
        r"\sqrt{2h/g_0}",
        r"g_0t=4.429",
    ):
        assert expression in text, expression
    assert r"g=\nabla_q V" in text
    assert r"-M^{-1}(c+g)" in text


@pytest.mark.parametrize("path", CH03)
def test_ch03_uses_g0_for_gravitational_acceleration(path: Path) -> None:
    """Potential energy, gravity moments and the linearized stiffness use g_0."""
    text = path.read_text(encoding="utf-8")
    assert SCALAR_GRAVITY.search(text) is None
    for expression in (
        rf"g_0={GRAVITY_M_S2}",
        r"M_1 g_0 h_1",
        r"M_2 g_0 h_2",
        r"M_2 g_0 L_{2,\text{cm}}",
        r"\bm K_g=g_0\begin{bmatrix}",
        r"15.085444954 $g_0$",
    ):
        assert expression in text, expression
    assert r"\bm{g}(\bm{q})" in text
    assert r"-\bm g" in text


@pytest.mark.parametrize("path", CH04)
def test_ch04_uses_g0_for_gravitational_acceleration(path: Path) -> None:
    """The generalized gravity vector is g(q); its magnitude is g_0."""
    text = path.read_text(encoding="utf-8")
    assert SCALAR_GRAVITY.search(text) is None
    assert r"\bm g(\bm q)=g_0\begin{bmatrix}" in text
    assert rf"\bm g_0=(0,-{GRAVITY_M_S2})" in text
    assert r"\bm g=\nabla V" in text


def test_notation_baseline_no_longer_permits_scalar_g_in_part_i() -> None:
    """Fixing the chapters must tighten the gate, not leave stale permits."""
    entries = json.loads(BASELINE.read_text(encoding="utf-8"))
    stale = [
        entry
        for entry in entries
        for path in CH01 + CH03 + CH04
        if entry.startswith(f"{path.relative_to(ROOT).as_posix()}::")
    ]
    assert stale == []
