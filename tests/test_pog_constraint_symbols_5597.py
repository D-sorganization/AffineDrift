"""Physics of Golf Ch. 30/30b use NOTATION.md's constraint symbols (#5597 pog-d F2).

NOTATION.md ("Constrained Acceleration and Projectors") fixes ``J_c`` for the
constraint Jacobian, ``K_c = J_c M^{-1} J_c^T`` for the constraint inverse
inertia and ``\\mathcal H_M`` for the constrained acceleration operator, and says
induced-acceleration ledgers must not call that operator ``P``. The output-point
Jacobian is written ``J_p`` so ``J`` no longer means two things across Ch. 30 and
Ch. 30b. Web (Quarto) and print (LaTeX) sources are checked together.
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


@pytest.mark.parametrize("path", _both("ch30_kinetic_chain"), ids=lambda p: p.suffix)
def test_ch30_constraint_jacobian_is_j_c(path: Path) -> None:
    text = _read(path)
    assert r"B(q)u+J_c(q)^T\lambda,\qquad J_c(q)v=0." in text
    assert r"J(q)^T\lambda" not in text


@pytest.mark.parametrize("path", _both("ch30b_induced_acceleration"), ids=lambda p: p.suffix)
def test_ch30b_constrained_operators_follow_notation(path: Path) -> None:
    text = _read(path)
    for canonical in (
        r"J_c\ddot q=b",
        r"M\ddot q&=Q+J_c^{\mathsf T}\lambda",
        r"K_c=J_cM^{-1}J_c^{\mathsf T}",
        r"\lambda&=K_c^{-1}(b-J_cM^{-1}Q)",
        r"\mathcal H_M&=M^{-1}-M^{-1}J_c^{\mathsf T}K_c^{-1}J_cM^{-1}",
        r"a_c&=M^{-1}J_c^{\mathsf T}K_c^{-1}b",
        r"\ddot q&=\mathcal H_MQ+a_c",
        r"J_c(\mathcal H_MQ_k)=0",
        r"\begin{bmatrix}0\\\mathcal H_MB\end{bmatrix}",
    ):
        assert canonical in text, canonical
    for legacy in (
        r"A\ddot q",
        r"A^{\mathsf T}",
        r"W=AM^{-1}",
        r"W^{-1}",
        r"P&=M^{-1}",
        r"PQ_k",
        r"Aa_c",
    ):
        assert legacy not in text, legacy


@pytest.mark.parametrize("path", _both("ch30b_induced_acceleration"), ids=lambda p: p.suffix)
def test_ch30b_output_point_jacobian_is_j_p(path: Path) -> None:
    text = _read(path)
    assert r"J_p=\partial p/\partial q" in text
    assert r"\sum_k J_p\mathcal H_MQ_k+J_pa_c+\dot J_pv" in text
    assert r"\Delta\ddot p=J_p\mathcal H_M\Delta Q" in text
    assert r"J=\partial p/\partial q" not in text
    assert "JPB" not in text
