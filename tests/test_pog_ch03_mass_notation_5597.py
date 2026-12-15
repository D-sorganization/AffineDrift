"""Chapter 3 link-mass and COM-distance glyphs (Refs #5597, finding pog-a F8).

``NOTATION.md``'s Physics of Golf multibody table fixes ``$r_i$`` as the COM
distance from the proximal hinge of link ``i``, and Chapters 4 onward write the
link masses ``m_i``. Chapter 3 alone still wrote its link masses ``M_1, M_2`` in
the same chapter that uses ``\\bm M`` for the mass matrix and ``M_{11}``,
``M_{22}`` for its entries, and wrote the COM distance twice over: ``r_i`` in
its own symbol table and ``L_{i,\\text{cm}}`` throughout the derivation.

That makes the load-bearing line ``M_{22} = M_2 L_{2,\\text{cm}}^2 + I_2`` read
as three objects whose only distinction is capitalisation and brace style -- an
implementer cannot tell the mass-matrix entry from the mass from the COM
distance by glyph. This module pins the harmonised form in both the Quarto web
and LaTeX print mirrors, and guards against over-renaming the mass matrix.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG = ROOT / "articles" / "The_Physics_of_Golf"
NOTATION = ROOT / "NOTATION.md"

CH03 = (
    POG / "quarto" / "ch03_double_pendulum.qmd",
    POG / "chapters" / "ch03_double_pendulum.tex",
)

# Link masses were spelled with the mass-matrix glyph. ``M_2L_1`` (implicit
# multiplication) is the form that a trailing-word-boundary check would miss.
UPPER_MASS = re.compile(r"(?<![A-Za-z_])M_[12](?![0-9_])")
# The COM distance was also spelled as a hinge-length subscript variant.
CM_DISTANCE = re.compile(r"L_\{[12],\\(?:text|mathrm)\{cm\}\}")


@pytest.mark.parametrize("path", CH03, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_ch03_writes_link_masses_with_the_reserved_lowercase_m(path: Path) -> None:
    """``M_1``/``M_2`` are gone, so ``M`` is only ever the mass matrix.

    Postcondition: the lowercase form appears in the setup sentence and in the
    coupled derivation that the Chapter 3 mass matrix is built from.
    """
    text = path.read_text(encoding="utf-8")
    assert not UPPER_MASS.findall(text), UPPER_MASS.findall(text)[:3]
    for expression in (
        r"masses $m_1,m_2$",
        r"K_1=I_1+m_1r_1^2,\qquad K_2=I_2+m_2r_2^2",
        r"Here $K_1=I_1+m_1r_1^2$",
        r"V &= m_1 g_0 h_1 + m_2 g_0 h_2",
        r"Define $b=m_2L_1r_2$",
        r"\bm K_g=g_0\begin{bmatrix}m_1r_1+m_2L_1+m_2r_2&m_2r_2\\m_2r_2&m_2r_2\end{bmatrix}",
        r"m\ (\mathrm{kg})&2.5&0.4",
        r"$V = m g_0 h$",
        r"uniform-rod example with $m=1.5$ kg",
        r"I_{\rm COM}=mL^2/12",
    ):
        assert expression in text, expression


@pytest.mark.parametrize("path", CH03, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_ch03_names_the_com_distance_r_i_everywhere(path: Path) -> None:
    """One glyph per quantity: ``r_i`` is the COM distance, never ``L_{i,cm}``.

    Ch. 3's own symbol table already declared ``r_1,r_2`` as the COM distances,
    so the ``L_{i,\\text{cm}}`` spellings in the derivation were the deviation.
    """
    text = path.read_text(encoding="utf-8")
    assert not CM_DISTANCE.findall(text), CM_DISTANCE.findall(text)[:3]
    for expression in (
        r"COM distances from each proximal hinge are $r_1,r_2$",
        r"at distance $r_2$ from the connecting hinge",
        r"h_1 = -r_1 \cos \theta_1",
        r"h_2 = -L_1 \cos \theta_1 - r_2 \cos(\theta_1 + \theta_2)",
        r"M_{22} &= m_2 r_2^2 + I_2",
    ):
        assert expression in text, expression


@pytest.mark.parametrize("path", CH03, ids=lambda p: f"{p.parent.name}/{p.name}")
def test_mass_matrix_glyph_is_preserved(path: Path) -> None:
    """Guard against over-renaming: the mass matrix keeps uppercase ``M``."""
    text = path.read_text(encoding="utf-8")
    for expression in (
        r"M_{11}(\theta_2) &= K_1 + m_2 L_1^2",
        r"M_{12}(\theta_2) &= M_{21}(\theta_2) = m_2 r_2^2 + I_2",
        r"\bm M_0\delta\ddot{\bm q}+\bm K_g\delta\bm q=0",
    ):
        assert expression in text, expression


def test_no_physics_of_golf_chapter_reintroduces_uppercase_link_masses() -> None:
    """Chapter 3 was the last chapter using ``M_1``/``M_2``; keep the corpus clean.

    A rename that leaves a stale ``M_2`` in another chapter would reintroduce
    the exact ambiguity this slice removes.
    """
    offenders = [
        path.relative_to(ROOT).as_posix()
        for path in sorted(POG.rglob("*"))
        if path.suffix in {".qmd", ".tex", ".md"}
        and UPPER_MASS.search(path.read_text(encoding="utf-8"))
    ]
    assert offenders == []


def test_notation_declares_the_link_mass_row() -> None:
    """The Part I table must state the mass glyph, not leave it implied.

    Finding pog-a F8 asks for one Part I table added to ``NOTATION.md``; without
    an ``m_i`` row the mass-vs-``M`` collision has no contract to be checked
    against.
    """
    text = NOTATION.read_text(encoding="utf-8")
    block = text.split("{#pog-multibody-symbols}", 1)[-1]
    assert re.search(r"\*\*\$m_i\$\*\*", block), "no m_i row in the POG multibody table"
    mass_row = next(line for line in block.splitlines() if "**$m_i$**" in line)
    assert "mass matrix" in mass_row, mass_row
