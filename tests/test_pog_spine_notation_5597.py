"""Regression checks for Physics of Golf spine-chapter notation (Refs #5597).

The notation review found ch21 writing the velocity/gravity/elastic bias as
``c`` and the control as ``B tau``, so its equation of motion did not match
NOTATION.md's ``M qdd + h = B u + J_c^T lambda`` contract. It also reused ``N``
for the quaternion coordinate-rate map while NOTATION.md reserves ``N`` for a
null-space basis.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
CH21 = (
    POG / "quarto" / "ch21_spine_modeling.qmd",
    POG / "chapters" / "ch21_spine_modeling.tex",
)

CANONICAL_EOM = re.compile(
    r"M\(\\bm q\)\\ddot\{\\bm q\}\+\\bm h\(\\bm q,\\dot\{\\bm q\}\)\s*" r"=B\(\\bm q\)\\bm u"
)
CORIOLIS_USED_AS_BIAS = re.compile(r"\\bm c\(\\bm q,\\dot\{\\bm q\}\)")
TAU_USED_AS_CONTROL = re.compile(r"B\(\\bm q\)\\bm\\tau|G\(\\bm x\)\\bm\\tau")


@pytest.mark.parametrize("path", CH21)
def test_ch21_uses_canonical_bias_and_control_symbols(path: Path) -> None:
    """The bias is ``h`` and the control is ``u``, as NOTATION.md requires."""
    text = path.read_text(encoding="utf-8")
    assert CANONICAL_EOM.search(text) is not None
    assert CORIOLIS_USED_AS_BIAS.search(text) is None
    assert TAU_USED_AS_CONTROL.search(text) is None


@pytest.mark.parametrize("path", CH21)
def test_ch21_declares_that_n_is_not_a_null_space_basis(path: Path) -> None:
    """A local reuse of ``N`` is allowed only when the collision is declared."""
    text = path.read_text(encoding="utf-8")
    assert r"\dot{\bm q}=N(\bm q)\bm v" in text
    assert "not a null-space basis" in text
