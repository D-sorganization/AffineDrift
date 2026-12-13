"""Physics of Golf Ch. 9b uses NOTATION.md's constraint Jacobian ``J_c`` (#5597).

``NOTATION.md`` reserves ``J_c`` for the constraint Jacobian and accepts ``A``
only when a chapter-local note states that meaning. Chapter 9b used bare ``A``
for the object Chapters 7 and 9 call ``J_c``, while ``A`` is also the state
matrix of a linear control-affine model. The Quarto source and both maintained
print copies are checked together.
"""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "articles/The_Physics_of_Golf/quarto/ch09b_passive_stabilization.qmd",
    "articles/The_Physics_of_Golf/chapters/ch09b_passive_stabilization.tex",
    "articles/bosch_integration/golf_chapter/ch09b_passive_stabilization.tex",
)


@pytest.mark.parametrize("relative_path", SOURCES, ids=lambda path: path.split("/")[-2])
def test_ch09b_constraint_jacobian_is_j_c(relative_path: str) -> None:
    """One constraint Jacobian, one symbol, in every maintained source."""
    raw = (ROOT / relative_path).read_text(encoding="utf-8")
    text = " ".join(raw.replace("&", "").split())
    for canonical in (
        r"J_c=\partial\phi/\partial q$ be the constraint Jacobian",
        r"Bu+J_c^T\lambda",
        r"J_c\dot q=0",
        r"J_c\ddot q+\dot J_c\dot q=0",
        r"\dot q^TJ_c^T\lambda=0",
        r"with $J_c$ of full row rank",
        r"\nabla U(q_*)=J_c(q_*)^T\lambda_*",
        r"\ker J_c(q_*)",
        r"J_cq''+\{q'^T\phi_{i,qq}q'\}_i=0",
        r"\nabla U=J_c^T\lambda_*",
    ):
        assert canonical in text, canonical
    for legacy in (
        r"$A=\partial\phi/\partial q$",
        r"Bu+A^T\lambda",
        r"A\dot q=0",
        r"A\ddot q+\dot A\dot q=0",
        r"\dot q^TA^T\lambda=0",
        r"with $A$ of full row rank",
        r"\nabla U(q_*)=A(q_*)^T\lambda_*",
        r"\ker A(q_*)",
        r"Aq''+",
        r"\nabla U=A^T\lambda_*",
    ):
        assert legacy not in text, legacy
