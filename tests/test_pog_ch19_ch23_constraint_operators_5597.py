"""Physics of Golf Ch. 19/22/23 use NOTATION.md's constraint operators (#5597 pog-c F2 d/e).

Chapter 23 wrote the constraint Jacobian as ``A``, the constraint inverse inertia
as ``K`` and the projected inverse inertia as ``W``; Chapter 19 called that same
projected inverse inertia ``K``. NOTATION.md ("Constrained Acceleration and
Projectors") fixes ``J_c``, ``K_c = J_c M^{-1} J_c^T`` and
``\\mathcal H_M = \\Pi_M M^{-1}`` instead, and reserves ``W`` for a weight/metric.
Chapter 23 also wrote the quaternion coordinate-rate map as ``E``, which the rest
of the book writes and declares as ``N(q)``. Chapter 22 then reused the same
reserved ``W`` for its two-coordinate universal-joint rate map, so both editions
declare that map as the task Jacobian ``J_\\omega(\\alpha)``. Web (Quarto) and
print (LaTeX) sources are checked together.
"""

from __future__ import annotations

from pathlib import Path

import pytest

POG = Path(__file__).resolve().parents[1] / "articles" / "The_Physics_of_Golf"

CH23_CANONICAL = (
    r"J_c(q)v=0",
    r"\operatorname{rank}J_c(q)",
    r"\dot q=N(q)v",
    r"J_c=D\phi\,N",
    r"\ker J_c(q)",
    r"[J_c^T\ J^T]^T",
    r"M\dot v+h=Bu+J_c^T\lambda,\qquad J_c\dot v+\dot J_c v=0.",
    r"K_c&=J_cM^{-1}J_c^T",
    r"\mathcal H_M&=M^{-1}-M^{-1}J_c^TK_c^{-1}J_cM^{-1}",
    r"J\mathcal H_MB",
    r"(J_c^T\lambda)^Tv=\lambda^TJ_cv=0",
)
CH23_RETIRED = (
    r"A(q)v=0",
    r"\operatorname{rank}A(q)",
    r"A=D\phi",
    r"\dot q=E(q)v",
    r"J_c=D\phi\,E",
    r"\ker A(q)",
    r"[A^T\ J^T]^T",
    r"Bu+A^T\lambda",
    r"K&=AM^{-1}A^T",
    r"W&=M^{-1}",
    r"$AW=0$",
    r"$JWB$",
    r"\lambda^TAv=0",
)
CH19_CANONICAL = (
    r"\mathcal H_M=M^{-1}-M^{-1}J_c^T(J_cM^{-1}J_c^T)^{-1}J_cM^{-1}",
    r"a=f_a+\mathcal H_MB u",
    r"\mathcal H_MQ_{\rm aero}",
)
CH19_RETIRED = (
    r"K=M^{-1}-M^{-1}J_c^T",
    r"$KQ_{\rm aero}$",
    r"$KB$",
    r"f_a+KB u",
)
CH22_CANONICAL = (
    r"\omega=J_\omega(\alpha)\dot q",
    r"J_\omega(\alpha)=\begin{bmatrix}1&0\\0&\cos\alpha\\0&\sin\alpha\end{bmatrix}",
    r"J_\omega(\alpha)^T J_\omega(\alpha)=I_2",
    r"Q=J_\omega^T m",
    "is the universal-joint rate map from the two coordinates to the angular "
    "velocity; it is a task Jacobian, not the DCR weighting",
)
CH22_RETIRED = (
    r"\omega=W(\alpha)\dot q",
    r"W(\alpha)=\begin{bmatrix}1&0\\0&\cos\alpha\\0&\sin\alpha\end{bmatrix}",
    r"W(\alpha)^T W(\alpha)=I_2",
    r"Q=W^T m",
)


def _both(stem: str) -> list[Path]:
    return [POG / "quarto" / f"{stem}.qmd", POG / "chapters" / f"{stem}.tex"]


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def _assert_symbols(path: Path, canonical: tuple[str, ...], retired: tuple[str, ...]) -> None:
    text = _read(path)
    missing = [token for token in canonical if token not in text]
    stale = [token for token in retired if token in text]
    assert not missing, f"{path.name} lacks canonical constraint symbols: {missing}"
    assert not stale, f"{path.name} still uses retired constraint symbols: {stale}"


@pytest.mark.parametrize("path", _both("ch23_dof_urdf_models"), ids=lambda p: p.suffix)
def test_ch23_constraint_jacobian_and_operators_follow_notation(path: Path) -> None:
    """``A``/``K``/``W`` become ``J_c``/``K_c``/``\\mathcal H_M`` in Chapter 23."""
    _assert_symbols(path, CH23_CANONICAL, CH23_RETIRED)


@pytest.mark.parametrize("path", _both("ch19_aerodynamic_drag"), ids=lambda p: p.suffix)
def test_ch19_projected_inverse_inertia_is_h_m(path: Path) -> None:
    """Chapter 19's ``K`` is the same operator Chapter 23 now writes ``\\mathcal H_M``."""
    _assert_symbols(path, CH19_CANONICAL, CH19_RETIRED)


@pytest.mark.parametrize("path", _both("ch22_anatomy_joint_modeling"), ids=lambda p: p.suffix)
def test_ch22_universal_joint_rate_map_is_not_the_reserved_w(path: Path) -> None:
    """Chapter 22's rate map is a declared task Jacobian, not the reserved ``W``."""
    _assert_symbols(path, CH22_CANONICAL, CH22_RETIRED)
