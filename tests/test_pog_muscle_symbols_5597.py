"""Physics of Golf Ch. 12-18 use one muscle and activation notation (#5597 pog-b F5).

NOTATION.md fixes ``u`` for neural excitation and ``T_a`` for the first-order
activation time constant (``tau`` is joint torque). The moment-arm matrix is
``r_ij`` with row ``i`` a coordinate and column ``j`` a muscle, as Chapter 16
writes it; Chapter 18's ``R(q)`` is the same map and must say so. Web (Quarto)
and print (LaTeX) sources are checked together.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
NOTATION = ROOT / "NOTATION.md"


def _both(stem: str) -> list[Path]:
    return [POG / "quarto" / f"{stem}.qmd", POG / "chapters" / f"{stem}.tex"]


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", _both("ch12_fascia"), ids=lambda p: p.suffix)
def test_ch12_activation_time_constant_is_t_a(path: Path) -> None:
    text = _read(path)
    assert r"\tau_a" not in text
    assert r"\dot a=(u-a)/T_a" in text


@pytest.mark.parametrize("path", _both("ch14_complete_swing"), ids=lambda p: p.suffix)
def test_ch14_excitation_is_u(path: Path) -> None:
    text = _read(path)
    assert r"\dot a=(e-a)/T_a" not in text
    assert r"\dot a=(u-a)/T_a" in text


@pytest.mark.parametrize("path", _both("ch17_muscle_force_generation"), ids=lambda p: p.suffix)
def test_ch17_activation_time_constant_is_t_a(path: Path) -> None:
    text = _read(path)
    assert r"\tau_a" not in text
    assert r"\dot a=\frac{u-a}{T_a}" in text
    assert r"a(t)=u+(a_0-u)e^{-t/T_a}" in text


@pytest.mark.parametrize("path", _both("ch17_muscle_force_generation"), ids=lambda p: p.suffix)
def test_ch17_moment_arm_indices_match_ch16(path: Path) -> None:
    text = _read(path)
    assert r"r_{ij}(q)=-\frac{\partial\ell_j^{MT}}{\partial q_i}" in text
    assert r"r_{ji}(q)" not in text


@pytest.mark.parametrize("path", _both("ch18_inverse_dynamics_parallel"), ids=lambda p: p.suffix)
def test_ch18_excitation_is_u_and_time_constant_t_a(path: Path) -> None:
    text = _read(path)
    assert r"\dot a=\frac{u-a}{T_a(u,a)}" in text
    assert r"\frac{e-a}{\tau(e,a)}" not in text


@pytest.mark.parametrize("path", _both("ch18_inverse_dynamics_parallel"), ids=lambda p: p.suffix)
def test_ch18_bridges_moment_arm_map_to_ch17(path: Path) -> None:
    text = _read(path)
    assert "moment-arm matrix" in text


def test_notation_documents_muscle_moment_arm_symbols() -> None:
    text = NOTATION.read_text(encoding="utf-8")
    assert "Physics of Golf Muscle Moment-Arm Matrix" in text
    assert r"r_{ij}=-\partial\ell_j^{MT}/\partial q_i" in text
    assert "scalar or diagonal matrix" in text
