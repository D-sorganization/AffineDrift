"""Regression checks for Ch. 18 and Ch. 30b gravitational-acceleration notation (Refs #5597).

``NOTATION.md`` reserves bare ``g`` for the gravity generalized-force vector
``g(q)`` and requires ``g_0`` for the scalar gravitational-acceleration
magnitude. The inverse-dynamics chapter (body-weight scale in sec. instrumented
clubs and ground loads, plus the RNEA base-acceleration vector) and the
induced-acceleration chapter (worked two-link example) still wrote that scalar
as bare ``g``, so the notation gate carried all four files (web and print) in
its baseline. This module pins the harmonised form and the tightened baseline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
BASELINE = ROOT / "config" / "notation-baseline.json"
# Scalar gravitational acceleration as both chapters print it.
GRAVITY_M_S2 = 9.81
G0_LITERAL = f"g_0={GRAVITY_M_S2}"

CH18 = (
    POG / "quarto" / "ch18_inverse_dynamics_parallel.qmd",
    POG / "chapters" / "ch18_inverse_dynamics_parallel.tex",
)
CH30B = (
    POG / "quarto" / "ch30b_induced_acceleration.qmd",
    POG / "chapters" / "ch30b_induced_acceleration.tex",
)

# The registry rule the notation gate fails on (data/agent/symbol_registry.json).
SCALAR_GRAVITY = re.compile(r"(?<![A-Za-z_\\])g\s*=\s*9\.8(?:1|0665)?")

# Gravity enters the RNEA recursion through the base acceleration, where the
# scalar magnitude is a vector component and must carry the reserved subscript.
BASE_ACCELERATION_BARE_G = "a_0=[0;-g]"
BASE_ACCELERATION_G0 = r"a_0=[0;-\bm g_0]"

# The COM-acceleration gravity term appears twice per Ch. 18 source:
# eq-club_inverse_wrench and eq-distal_proximal_balance.
COM_ACCELERATION_BARE_G = re.compile(r"a_C-g\)")
COM_ACCELERATION_G0 = "a_C-g_0)"
COM_ACCELERATION_G0_COUNT = 2


def _text(path: Path) -> str:
    """Return a chapter source, failing loudly when it is missing.

    Precondition: ``path`` names a chapter source tracked in this repository.
    """
    if not path.is_file():
        raise FileNotFoundError(f"chapter source missing: {path}")
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", CH18 + CH30B, ids=lambda p: p.name)
def test_no_scalar_gravity_written_as_bare_g(path: Path) -> None:
    """Neither chapter carries a bare-g gravity constant any more."""
    text = _text(path)
    assert SCALAR_GRAVITY.search(text) is None
    assert G0_LITERAL in text


@pytest.mark.parametrize("path", CH18, ids=lambda p: p.name)
def test_ch18_base_acceleration_uses_the_g0_vector(path: Path) -> None:
    """The RNEA base acceleration carries the reserved g_0 vector, not bare g."""
    text = _text(path)
    assert BASE_ACCELERATION_BARE_G not in text
    assert BASE_ACCELERATION_G0 in text


@pytest.mark.parametrize("path", CH18, ids=lambda p: p.name)
def test_ch18_com_acceleration_gravity_uses_g0(path: Path) -> None:
    """Every COM-acceleration gravity term is g_0, never the reserved bare g."""
    text = _text(path)
    assert COM_ACCELERATION_BARE_G.search(text) is None
    assert text.count(COM_ACCELERATION_G0) == COM_ACCELERATION_G0_COUNT


@pytest.mark.parametrize("path", CH30B, ids=lambda p: p.name)
def test_ch30b_gravity_term_uses_g0_not_the_reserved_symbol(path: Path) -> None:
    """The worked example's gravity term is the scalar g_0, not bare g."""
    text = _text(path)
    assert r"Q_g&=-g_0\begin{bmatrix}" in text
    assert r"Q_g&=-g\begin{bmatrix}" not in text
    assert r"Q_g=-g(q)" in text


def test_notation_baseline_no_longer_permits_scalar_g_in_ch18_ch30b() -> None:
    """Fixing the chapters must tighten the gate, not leave stale permits."""
    entries = json.loads(BASELINE.read_text(encoding="utf-8"))
    stale = [
        entry
        for entry in entries
        for path in CH18 + CH30B
        if entry.startswith(f"{path.relative_to(ROOT).as_posix()}::")
    ]
    assert stale == []
