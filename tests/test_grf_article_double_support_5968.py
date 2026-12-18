"""The GRF article documents the double-support gate it ships (Epic #5968).

``support_hull.py`` (#6154) and ``wrench_split.py`` (#6155) landed after the
article's CoP-bounds subsection was written. These tests hold the article to
both modules and recompute its worked double-support example from the code.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.affinedrift.grf.wrench_split import check_wrench_split

pytestmark = pytest.mark.unit

ARTICLE = (
    Path(__file__).resolve().parent.parent
    / "articles"
    / "grf-observability-and-loop-decoupling.qmd"
)
SECTION_ANCHOR = "{#sec-grf-double-support}"
NAMED_SYMBOLS = (
    "src/affinedrift/grf/support_hull.py",
    "two_foot_support_polygon",
    "src/affinedrift/grf/wrench_split.py",
    "check_wrench_split",
)
# Worked example published in the article: forces in N, moments in N*m.
LEFT_WRENCH = (10.0, -5.0, 400.0, 20.0, -8.0, 1.0)
RIGHT_WRENCH = (-4.0, 2.0, 300.0, -15.0, 6.0, -0.5)
FRACTION_DIGITS = 3


def _section() -> str:
    text = ARTICLE.read_text(encoding="utf-8")
    start = text.index(SECTION_ANCHOR)
    end = text.find("\n#", start + len(SECTION_ANCHOR))
    return text[start : end if end != -1 else len(text)]


def test_article_has_double_support_subsection() -> None:
    assert SECTION_ANCHOR in ARTICLE.read_text(encoding="utf-8")


@pytest.mark.parametrize("symbol", NAMED_SYMBOLS)
def test_double_support_subsection_names_shipped_code(symbol: str) -> None:
    assert symbol in _section()


def test_worked_example_fractions_match_check_wrench_split() -> None:
    total = tuple(a + b for a, b in zip(LEFT_WRENCH, RIGHT_WRENCH, strict=True))
    split = check_wrench_split(total, LEFT_WRENCH, RIGHT_WRENCH)
    section = _section()
    for fraction in (split.left_fz_fraction, split.right_fz_fraction):
        assert f"{fraction:.{FRACTION_DIGITS}f}" in section
    assert f"{total[2]:.0f}" in section
