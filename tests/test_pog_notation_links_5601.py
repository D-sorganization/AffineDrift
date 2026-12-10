"""Regression guard: Physics of Golf chapters link the rendered notation page (#5601).

A link to the raw ``NOTATION.md`` source is dead in the published site because
Quarto does not copy the Markdown file; ``pages/notation.qmd`` renders as
``pages/notation.html``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
POG_QUARTO = ROOT / "articles" / "The_Physics_of_Golf" / "quarto"
RENDERED_NOTATION = "../../../pages/notation.html"
RAW_NOTATION_LINK = re.compile(r"\]\([^)\s]*NOTATION\.md[^)\s]*\)")
REPOINTED = (
    "ch04_forces_and_torques.qmd",
    "ch07_constraint_forces.qmd",
    "ch15_ground_reaction_forces.qmd",
    "ch31_swing_plane_launch.qmd",
)


def _chapters() -> list[Path]:
    return sorted(POG_QUARTO.glob("*.qmd"))


@pytest.mark.unit
def test_rendered_notation_page_exists() -> None:
    assert (ROOT / "pages" / "notation.qmd").is_file()


@pytest.mark.unit
@pytest.mark.parametrize("chapter", _chapters(), ids=lambda path: path.name)
def test_chapters_do_not_link_the_raw_notation_source(chapter: Path) -> None:
    offenders = RAW_NOTATION_LINK.findall(chapter.read_text(encoding="utf-8"))
    assert offenders == [], (
        f"{chapter.name} links the raw NOTATION.md source, which is not copied to the site; "
        f"link {RENDERED_NOTATION} instead: {offenders}"
    )


@pytest.mark.unit
@pytest.mark.parametrize("name", REPOINTED)
def test_repointed_chapters_link_the_rendered_notation_page(name: str) -> None:
    assert RENDERED_NOTATION in (POG_QUARTO / name).read_text(encoding="utf-8")
