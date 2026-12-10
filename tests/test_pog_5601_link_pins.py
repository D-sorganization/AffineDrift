"""Pin the already-landed pog-a F9 software-reference fixes for #5601.

Each check reads the live source so a future edit cannot silently revert to a
raw-Markdown link, an unnamed companion calculation, or an unpinned external
script reference.
"""

from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
POG = REPO_ROOT / "articles" / "The_Physics_of_Golf"


def _read(path: Path) -> str:
    assert path.is_file(), f"missing source {path}"
    return path.read_text(encoding="utf-8")


def test_ch06_links_the_rendered_notation_page_not_raw_markdown() -> None:
    text = _read(POG / "quarto/ch06_zero_torque_counterfactual.qmd")
    assert "../../../pages/notation.html" in text
    assert "../../../NOTATION.md" not in text


def test_ch07_names_the_newton_euler_cross_check_test() -> None:
    text = _read(POG / "quarto/ch07_constraint_forces.qmd")
    assert "test_complete_dynamics_against_independent_newton_euler" in text
    pinned = _read(REPO_ROOT / "tests/test_affine_structure_rigor.py")
    assert "def test_complete_dynamics_against_independent_newton_euler" in pinned
    assert "tests/test_constraint_forces_rigor.py" in text
    assert (REPO_ROOT / "tests/test_constraint_forces_rigor.py").is_file()


def test_notation_pins_the_upstream_zvcf_generator_script() -> None:
    text = _read(REPO_ROOT / "NOTATION.md")
    assert "SCRIPT_ZVCF_GENERATOR.m" in text
    assert "UpstreamDrift/blob/b700e58941205af6f673f13ebbffcd30f8cca9d8/" in text
