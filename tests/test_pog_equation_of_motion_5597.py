"""PoG Ch. 9, 10, 14 and 30b write loads and constraints as NOTATION.md does (Refs #5597).

NOTATION.md fixes the second-order form ``M qdd + h = B u + Q_p + J_c^T lambda``:
``h`` is the bias load on the left, ``u`` the control, ``J_c`` the constraint
Jacobian, and ``p`` the declared parameter set, never a passive load. Ch. 9 wrote
its passive loads as ``p``; Ch. 14 wrote the bias as a right-hand ``r``, the control
as ``tau`` and the constraint Jacobian as ``J``. Web and print are checked together.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts.check_notation import REPO_ROOT, scan

pytestmark = pytest.mark.content_lint

POG = REPO_ROOT / "articles" / "The_Physics_of_Golf"


def _both(stem: str) -> list[Path]:
    return [POG / "quarto" / f"{stem}.qmd", POG / "chapters" / f"{stem}.tex"]


def _assert_forms(path: Path, canonical: tuple[str, ...], legacy: tuple[str, ...]) -> None:
    text = path.read_text(encoding="utf-8")
    assert [form for form in canonical if form not in text] == []
    assert [form for form in legacy if form in text] == []


@pytest.mark.parametrize("path", _both("ch09_parallel_mechanisms"), ids=lambda p: p.suffix)
def test_ch09_passive_loads_are_q_p(path: Path) -> None:
    _assert_forms(
        path,
        canonical=(
            r"M\ddot q+h=Bu+Q_{\mathrm{p}}+J_c^T\lambda.",
            r"$a_0=M^{-1}(Bu+Q_{\mathrm{p}}-h)$",
            r"=M\ddot q+h-Q_{\mathrm{p}}.",
            r"$h=Q_{\mathrm{p}}=0$",
            r"m_c\bm g_0+f_{\mathrm{other}}",
        ),
        legacy=("Bu+p", "+h-p", "h=p=0", r"$p(q,\dot q,z)$", "+m_c g+"),
    )


@pytest.mark.parametrize("path", _both("ch10_energy_transfer"), ids=lambda p: p.suffix)
def test_ch10_scalar_gravity_and_vertical_axis_are_declared(path: Path) -> None:
    _assert_forms(
        path,
        canonical=(
            r"V_g=\sum_i m_i g_0 y_i",
            r"$\mathbf g_0=(0,-g_0)^T$",
            r"\mathbf F=m_2(\mathbf a_{C_2}-\mathbf g_0)",
            "planar chapter takes $y$ upward",
        ),
        legacy=("of magnitude $g$", "(0,-g)", r"-\mathbf g)"),
    )


@pytest.mark.parametrize("path", _both("ch14_complete_swing"), ids=lambda p: p.suffix)
def test_ch14_uses_the_canonical_equation_of_motion(path: Path) -> None:
    _assert_forms(
        path,
        canonical=(
            r"M(q)\dot v+h(q,v,z)=B(q)u+J_c(q)^T\lambda",
            r"\qquad J_cv=0.",
            r"K_c&=J_cM^{-1}J_c^T",
            r"\mathcal H_M&=M^{-1}-M^{-1}J_c^TK_c^{-1}J_cM^{-1}",
            r"a_0&=-\mathcal H_Mh-M^{-1}J_c^TK_c^{-1}\dot J_cv",
            r"B_c&=\mathcal H_MB,\qquad \dot v=a_0+B_cu.",
            r"\lambda=-K_c^{-1}\{J_cM^{-1}(Bu-h)+\dot J_cv\}.",
            r"c(x)=\sup_{u\in\mathcal U(x)}\|B_c(x)u\|_W",
            r"\frac{\partial\dot v}{\partial u}=B_c(q).",
            "$u$ is at torque level",
        ),
        legacy=(r"r(q,v,z)", r"B(q)\tau", r"B\tau", "A_c", "D_c", r"J(q)^T", r"\dot Jv"),
    )


@pytest.mark.parametrize("path", _both("ch30b_induced_acceleration"), ids=lambda p: p.suffix)
def test_ch30b_transformed_constraint_jacobian_is_j_c(path: Path) -> None:
    _assert_forms(
        path,
        canonical=("$J_{c,z}=J_{c,q}T$",) if path.suffix == ".qmd" else (r"\(J_{c,z}=J_{c,q}T\)",),
        legacy=("A_z=A_qT",),
    )


@pytest.mark.parametrize(
    ("line", "flagged"),
    [
        (r"M\ddot q+h=Bu+p+J_c^T\lambda", True),
        (r"=M\ddot q+h-p.", True),
        (r"M\ddot q+h=Bu+Q_{\mathrm{p}}+J_c^T\lambda", False),
        (r"$\mathbf g=(0,-g)^T$", True),
        (r"$\mathbf g_0=(0,-g_0)^T$", False),
    ],
)
def test_lint_rejects_reserved_p_and_g_as_loads(tmp_path: Path, line: str, flagged: bool) -> None:
    chapter = tmp_path / "articles/The_Physics_of_Golf/quarto/ch99_x.qmd"
    chapter.parent.mkdir(parents=True)
    chapter.write_text(line + "\n", encoding="utf-8")
    assert bool(scan(tmp_path)) is flagged
