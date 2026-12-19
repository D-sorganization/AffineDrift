"""Regression checks for Physics of Golf Chapters 5-7 notation (Refs #5597).

``NOTATION.md`` reserves bare ``g`` for the gravity generalized-force vector
``g(q)`` and requires ``g_0`` for the scalar gravitational acceleration. It
reserves ``J`` for a constraint or task Jacobian and ``I`` for a moment of
inertia. Chapters 5-7 mixed those meanings, so the notation gate carried the
Chapter 6 and 7 sources in its baseline. This module pins the harmonised form
and the tightened baseline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
BASELINE = ROOT / "config" / "notation-baseline.json"

CH05 = (
    POG / "quarto" / "ch05_affine_structure.qmd",
    POG / "chapters" / "ch05_affine_structure.tex",
)
CH06 = (
    POG / "quarto" / "ch06_zero_torque_counterfactual.qmd",
    POG / "chapters" / "ch06_zero_torque_counterfactual.tex",
)
CH07 = (
    POG / "quarto" / "ch07_constraint_forces.qmd",
    POG / "chapters" / "ch07_constraint_forces.tex",
)

GRAVITY_M_S2 = 9.81  # standard gravitational acceleration, m/s^2

SCALAR_GRAVITY = re.compile(rf"(?<![A-Za-z_\\])g\s*=\s*{re.escape(str(GRAVITY_M_S2))}")
GRAVITY_IN_POTENTIAL = re.compile(r"V\s*=\s*-?g(?!_0)\s*[\[(]")
COM_INERTIA_J = re.compile(r"(?<![A-Za-z_\\])J_i(?![0-9A-Za-z_])")


@pytest.mark.parametrize("path", CH06 + CH07)
def test_no_bare_g_for_gravitational_acceleration(path: Path) -> None:
    """The scalar gravitational acceleration is g_0, never bare g."""
    text = path.read_text(encoding="utf-8")
    assert SCALAR_GRAVITY.search(text) is None
    assert GRAVITY_IN_POTENTIAL.search(text) is None


@pytest.mark.parametrize("path", CH06)
def test_ch06_uses_g0_for_gravitational_acceleration(path: Path) -> None:
    """Potential energy, gravity bias and the rod exercise use g_0."""
    text = path.read_text(encoding="utf-8")
    for expression in (
        f"g_0={GRAVITY_M_S2}",
        r"V=g_0[",
        r"h_g&=g_0\begin{bmatrix}",
        r"-3g_0\sin\theta",
    ):
        assert expression in text, expression


@pytest.mark.parametrize("path", CH07)
def test_ch07_uses_g0_for_gravitational_acceleration(path: Path) -> None:
    """The manufactured-model potential uses g_0 while g(q) stays the vector."""
    text = path.read_text(encoding="utf-8")
    for expression in (
        f"g_0={GRAVITY_M_S2}",
        r"V=-g_0[h_1\cos q_1+h_2\cos(q_1+q_2)]",
        r"\bm g=\nabla V",
    ):
        assert expression in text, expression


@pytest.mark.parametrize("path", CH06)
def test_ch06_com_inertia_uses_I_not_J(path: Path) -> None:
    """J is the constraint Jacobian, so a COM inertia is I_i as in Chapter 7."""
    text = path.read_text(encoding="utf-8")
    assert COM_INERTIA_J.search(text) is None
    assert r"I_i=m_iL_i^2/12" in text
    assert r"M_{22}&=I_2+m_2r_2^2" in text


@pytest.mark.parametrize("path", CH05)
def test_ch05_inertia_constants_use_lowercase(path: Path) -> None:
    """The affine inertia constants are a, d as in Chapter 7, not A, D."""
    text = path.read_text(encoding="utf-8")
    assert r"A=I_1+m_1r_1^2+m_2l_1^2" not in text
    assert r"a=I_1+m_1r_1^2+m_2l_1^2" in text
    assert r"(a+d+2b)\ddot q_1" in text


@pytest.mark.parametrize("path", CH05)
def test_ch05_free_effective_inertia_does_not_use_A(path: Path) -> None:
    """Free effective inertia in Ch. 5 uses K_{11}^{-1}, not overloaded A."""
    text = path.read_text(encoding="utf-8")
    assert r"A=0.1505625" not in text
    assert r"K_{11}^{-1}=0.1505625" in text


def test_notation_baseline_no_longer_permits_ch06_ch07() -> None:
    """Fixing the chapters must tighten the gate, not leave stale permits."""
    entries = json.loads(BASELINE.read_text(encoding="utf-8"))
    stale = [
        entry
        for entry in entries
        for path in CH06 + CH07
        if entry.startswith(f"{path.relative_to(ROOT).as_posix()}::")
    ]
    assert stale == []
