"""Reserved-glyph harmonization across Physics of Golf chapters (Refs #5597).

``NOTATION.md`` reserves lowercase ``g`` for the gravity generalized force
(``g_0`` is gravitational acceleration), ``r_i`` for a COM distance (``c`` is
the velocity-bias vector), and ``N`` for a null-space basis. Chapters 10, 14,
15 and 23 are checked against those rows, and the symbol registry gate must
enforce the COM-distance rule so a later edit cannot reintroduce ``c_i``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from scripts.check_notation import BANNED, scan
from src.core.constants import GRAVITY_M_S2
from src.tools.code_quality.pattern_checker import check_magic_numbers
from src.tools.notation_symbol_registry import SYMBOL_REGISTRY_PATH, load_symbol_registry

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
NOTATION = ROOT / "NOTATION.md"

COM_DISTANCE_AS_C = re.compile(r"c_i=L_i/2|m_\dc_\d|c_\d\^2")
BARE_GRAVITY_ACCELERATION = re.compile(r"m\\bm g(?!_0)|(?<![_a-zA-Z])g=9\.81|\$mg\$|>mg<|<mg\$")


def both(stem: str) -> tuple[Path, Path]:
    """The Quarto and LaTeX mirrors of one chapter."""
    return POG / "quarto" / f"{stem}.qmd", POG / "chapters" / f"{stem}.tex"


CH10 = both("ch10_energy_transfer")
CH14 = both("ch14_complete_swing")
CH15 = both("ch15_ground_reaction_forces")
CH23 = both("ch23_dof_urdf_models")


@pytest.mark.parametrize("path", CH10 + CH23, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_com_distance_is_r_i_not_the_velocity_bias_c_i(path: Path) -> None:
    """NOTATION.md: "Lowercase $r_i$, not $c_i$" for a COM distance."""
    text = path.read_text(encoding="utf-8")
    assert "r_i=L_i/2" in text
    assert COM_DISTANCE_AS_C.search(text) is None


@pytest.mark.parametrize("path", CH15, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_gravity_acceleration_is_g_0_not_bare_g(path: Path) -> None:
    """NOTATION.md reserves lowercase g for the gravity generalized force."""
    text = path.read_text(encoding="utf-8")
    assert r"\bm{g}_0" in text
    assert f"g_0={GRAVITY_M_S2}" in text
    assert BARE_GRAVITY_ACCELERATION.search(text) is None


@pytest.mark.parametrize("path", CH14, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_ch14_declares_n_is_the_coordinate_rate_map(path: Path) -> None:
    """A local reuse of N must be declared, as Chapter 21 already does."""
    text = path.read_text(encoding="utf-8")
    assert r"\dot q=N(q)v" in text
    assert "not a null-space basis" in text


def test_registry_enforces_com_distance_not_c_i() -> None:
    registry = load_symbol_registry(SYMBOL_REGISTRY_PATH.read_text(encoding="utf-8"))
    rules = {rule.pattern: rule for rule in registry.forbidden_patterns()}
    rule = rules["c_i=L_i/2"]
    assert "COM distance" in rule.rule
    assert "r_i" in rule.fix
    assert "c_i=L_i/2" in {pattern for pattern, _, _ in BANNED}
    assert "com-distance" in registry.reserved("c").forbidden_roles
    assert "velocity-bias" in registry.reserved("r").forbidden_roles


def test_gate_flags_com_distance_written_as_c_i(tmp_path: Path) -> None:
    source = tmp_path / "articles" / "ch.qmd"
    source.parent.mkdir(parents=True)
    source.write_text("Let $c_i=L_i/2$.\n", encoding="utf-8")
    findings = scan(tmp_path)
    assert len(findings) == 1
    assert "COM distance" in str(findings[0]["rule"])


def test_this_file_passes_the_magic_number_gate() -> None:
    """Static checks (code_quality_check) must pass on this file.

    Regression for PR #6037: a raw gravity literal inside a document-text
    assertion was flagged as a magic number.
    """
    path = Path(__file__)
    lines = path.read_text(encoding="utf-8").splitlines()
    assert check_magic_numbers(lines, path) == []


def test_notation_documents_the_glyph_rules() -> None:
    text = NOTATION.read_text(encoding="utf-8")
    assert "not only Ch. 3" in text
    assert "In force or momentum equations write $g_0$" in text
    assert "coordinate-rate map, not a null-space basis" in text
