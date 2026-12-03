"""Physics of Golf Ch. 24-27 use NOTATION.md's motor-control symbols (#5597 pog-d F4/F5).

NOTATION.md fixes ``d`` for the sensorimotor delay and ``T_a`` for the activation
time constant (``tau`` is torque). Chapter 24's temporal-difference error must use
the same convention as Chapter 25. Web (Quarto) and print (LaTeX) sources are
checked together.
"""

from __future__ import annotations

from pathlib import Path

import pytest

POG = Path(__file__).resolve().parents[1] / "articles" / "The_Physics_of_Golf"


def _both(stem: str) -> list[Path]:
    return [POG / "quarto" / f"{stem}.qmd", POG / "chapters" / f"{stem}.tex"]


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


@pytest.mark.parametrize("path", _both("ch24_motor_control_brain"), ids=lambda p: p.suffix)
def test_ch24_activation_time_constant_is_t_a(path: Path) -> None:
    text = _read(path)
    assert r"\tau_a" not in text
    assert r"\dot a=(1-a)/T_a" in text
    assert r"h-T_a(1-e^{-h/T_a})" in text


@pytest.mark.parametrize("path", _both("ch24_motor_control_brain"), ids=lambda p: p.suffix)
def test_ch24_td_error_matches_ch25_convention(path: Path) -> None:
    text = _read(path)
    assert r"\delta_t=R_{t+1}+\gamma V(\chi_{t+1})-V(\chi_t),\qquad 0\leq\gamma\leq1." in text
    assert r"V(s_{k+1})" not in text
    assert "reward-index convention" in text


@pytest.mark.parametrize("path", _both("ch26_remarkable_brain"), ids=lambda p: p.suffix)
def test_ch26_delay_is_d(path: Path) -> None:
    text = _read(path)
    for canonical in (
        "let $d$ be the total delay",
        r"U\,H(t-t_p-d)",
        r"\frac{e^{-i\omega d}}{1+i\omega T_a}",
        r"\arg H=-\omega d-\arctan(\omega T_a)",
        "$d=0.060$",
    ):
        assert canonical in text
    for legacy in ("let $L$ be the total delay", "t_p-L", r"\omega L", "$L=0.06"):
        assert legacy not in text


@pytest.mark.parametrize("path", _both("ch27_passive_distributed_control"), ids=lambda p: p.suffix)
def test_ch27_delay_is_d_and_disturbance_is_w(path: Path) -> None:
    text = _read(path)
    assert r"\tau_r=-k_r e(t-d)" in text
    assert r"\sin(\omega d)" in text
    assert r"I\ddot e+D\dot e+Ke=w" in text
    assert r"\dot V_e=-D\dot e^2+w\dot e" in text
    assert r"I\ddot q=\tau+w" in text
    for legacy in (r"e(t-\Delta)", r"\omega\Delta", "Ke=d,", "For $d=0$", r"\tau+d$"):
        assert legacy not in text
