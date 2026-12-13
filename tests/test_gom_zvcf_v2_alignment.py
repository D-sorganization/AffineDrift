"""Regression guard for the Geometry of Motion ZVCF v2 alignment (GOM-02).

Locks the ADR-0062 counterfactual identifiers in the three Geometry of Motion
glossaries, Chapter 7 (print and web), and the pinned Chapter 7 erratum so the
pre-#5939 legacy ZVCF wording cannot return.
"""

from __future__ import annotations

from pathlib import Path

import pytest

pytestmark = pytest.mark.content_lint

REPO_ROOT = Path(__file__).resolve().parents[1]
GOM_ROOT = REPO_ROOT / "articles" / "The_Geometry_of_Motion"
GLOSSARIES = tuple(
    GOM_ROOT / volume / "chapters" / "glossary.tex"
    for volume in ("Volume_0", "Volume_I", "Volume_II")
)
CH07_PRINT = GOM_ROOT / "Volume_I" / "chapters" / "ch07_counterfactuals.tex"
CH07_WEB = GOM_ROOT / "quarto" / "ch07_counterfactuals.qmd"
PINNED_ERRATUM = REPO_ROOT / "books" / "tangent-space-methods.qmd"

CANONICAL_IDS = ("zvcf/2", "zvbl/1", "zvcp/1")
LEGACY_ID = "zvcf/1"


def _glossary_entry(text: str, heading: str) -> str:
    """Return one glossary entry body, from its heading to the next heading."""
    marker = f"\\item[{heading}]"
    assert marker in text, f"glossary entry {heading!r} is missing"
    return text.split(marker, 1)[1].split("\\item[", 1)[0]


@pytest.mark.parametrize(
    "glossary", GLOSSARIES, ids=[path.parent.parent.name for path in GLOSSARIES]
)
def test_glossary_separates_canonical_zvcf_from_velocity_resets(glossary: Path) -> None:
    """Each volume names zvcf/2 as canonical ZVCF and v1 only as a ZVBL alias."""
    text = glossary.read_text(encoding="utf-8")
    baseline = _glossary_entry(text, "Zero-Velocity Baseline (ZVBL)")
    preserved = _glossary_entry(text, "Zero-Velocity Control-Preserved (ZVCP)")
    canonical = _glossary_entry(text, "Zero-Velocity Counterfactual (ZVCF)")

    assert "zvbl/1" in baseline
    assert f"legacy alias \\texttt{{{LEGACY_ID}}}" in baseline
    assert "zvcp/1" in preserved
    assert "zvcf/2" in canonical
    assert "canonical" in canonical
    assert LEGACY_ID not in canonical, "legacy zvcf/1 must not label canonical ZVCF"


@pytest.mark.parametrize("chapter", (CH07_PRINT, CH07_WEB), ids=("print-tex", "web-qmd"))
def test_chapter_seven_distinguishes_the_three_pointwise_quantities(chapter: Path) -> None:
    """Chapter 7 names all three identifiers and denies canonical status to resets."""
    text = chapter.read_text(encoding="utf-8")

    for identifier in CANONICAL_IDS:
        assert identifier in text, f"Chapter 7 is missing {identifier}"
    assert "Neither velocity reset is canonical" in text


def test_pinned_chapter_seven_erratum_names_the_canonical_identifier() -> None:
    """The pinned .tex snapshot erratum keeps zvcf/2 canonical and v1 a ZVBL alias."""
    text = PINNED_ERRATUM.read_text(encoding="utf-8")

    assert "Erratum (Ch. 7 ZVCF v2 / ADR-0062)" in text
    assert f"`{LEGACY_ID}`, read-only alias of `zvbl/1`" in text
    assert "`zvcf/2`" in text
    assert "`zvcp/1 = zvbl/1 + zvcf/2`" in text
