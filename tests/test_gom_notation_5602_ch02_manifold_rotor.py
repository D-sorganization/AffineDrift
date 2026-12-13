"""Chapter 2 manifold and rotor-inertia symbols for #5602 (gom-a F3).

The configuration manifold was written ``Q`` in Chapter 2 but ``\\mathcal Q``
in Chapter 3, so the same object had two glyphs one chapter apart. The rotor
inertia was also ``J``, the letter the same chapter uses for the task Jacobian
``J(q)``. These checks read the web (Quarto) and print (LaTeX) sources together
so the two editions cannot drift apart.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.content_lint

REPO_ROOT = Path(__file__).resolve().parents[1]
GOM = REPO_ROOT / "articles" / "The_Geometry_of_Motion"
PAIR = [
    GOM / "quarto" / "vol0_ch02_state_space.qmd",
    GOM / "Volume_0" / "chapters" / "ch02_state_space.tex",
]

NOTE_WINDOW = 1200


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def _note(text: str) -> str:
    assert "Notation Note." in text, "chapter has no Notation Note"
    return text[text.index("Notation Note.") :][:NOTE_WINDOW]


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_configuration_manifold_uses_the_chapter_three_symbol(path: Path) -> None:
    """The pendulum manifold is ``\\mathcal Q``, as in Chapter 3."""
    text = _read(path)
    assert r"\mathcal Q=S^1" in text
    assert r"T\mathcal Q" in text
    assert "$Q=S^1$" not in text
    assert "$TQ$" not in text
    assert r"\mathcal Q" in _note(text)


@pytest.mark.parametrize("path", PAIR, ids=lambda p: p.suffix)
def test_rotor_inertia_is_not_the_task_jacobian(path: Path) -> None:
    """``J_m`` is the motor inertia; ``J(q)`` stays the task Jacobian."""
    text = _read(path)
    assert r"J_m\dot\omega" in text
    assert r"K_t/J_m" in text
    assert r"-b/J_m" in text
    assert r"$J_m=.001$" in text
    assert r"J\dot\omega" not in text
    assert r"K_t/J&" not in text
    assert r"-b/J\end{bmatrix}" not in text
    note = _note(text)
    assert "rotor inertia" in note
    assert r"$J_m$" in note
