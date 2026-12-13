"""Chapter 3 notation harmonised with NOTATION.md for #5602.

Chapter 3 is the reference chapter for the configuration manifold ``\\mathcal Q``,
but it reused ``\\varphi`` for the rolling angle of the upright wheel, ``R`` for a
joint weight while ``R(q)`` is an orientation, ``\\lambda`` for both the mobility
dimension and a Tikhonov weight, and a bare ``A`` for the Pfaffian constraint rows.
These checks read the web (Quarto) and print (LaTeX) sources together so the two
editions cannot drift apart.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.content_lint

REPO_ROOT = Path(__file__).resolve().parents[1]
GOM = REPO_ROOT / "articles" / "The_Geometry_of_Motion"
PAIR = [
    GOM / "quarto" / "vol0_ch03_configuration.qmd",
    GOM / "Volume_0" / "chapters" / "ch03_configuration.tex",
]

NOTE_WINDOW = 2000


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def _note(text: str) -> str:
    assert "Notation Note." in text, "chapter has no Notation Note"
    return text[text.index("Notation Note.") :][:NOTE_WINDOW]


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_notation_note_declares_chapter_local_glyphs(path: Path) -> None:
    """The note names the canonical bindings before the chapter reuses them."""
    note = _note(_read(path))
    for declared in (r"\mathcal Q", "forward-kinematics", "contact point", "chart"):
        assert declared in note


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_rolling_angle_is_not_the_chart(path: Path) -> None:
    """The upright wheel uses ``\\vartheta``; ``\\varphi`` stays the chart map."""
    text = _read(path)
    assert r"(x,y,\theta,\vartheta)" in text
    assert r"signed rolling angle $\vartheta$" in text
    assert r"\dot x=r\dot\vartheta\cos\theta" in text
    assert r"(x,y,\theta,\varphi)" not in text
    assert r"\dot x=r\dot\varphi\cos\theta" not in text


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_ik_weights_are_named_and_damping_is_not_lambda(path: Path) -> None:
    """``R`` is an orientation in this chapter, so the joint weight is ``W_q``."""
    text = _read(path)
    assert r"W_y^{1/2}(J\delta q-e)" in text
    assert r"\mu^2\|W_q^{1/2}\delta q\|^2" in text
    assert r"\lambda^2\|R^{1/2}\delta q\|^2" not in text
    assert "task weight" in text
    assert "joint weight" in text
    assert "damping" in text


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_pfaffian_rows_are_the_constraint_jacobian(path: Path) -> None:
    """NOTATION.md names the constraint rows ``J_c``, not a bare ``A``."""
    text = _read(path)
    assert r"$J_c(q)\dot q=0$" in text
    assert r"\ker J_c" in text
    assert r"$J_c=(-\sin\theta,\cos\theta,0)$" in text
    assert r"$A(q)\dot q=0$" not in text
    assert r"$\ker A$" not in text
