"""Contracts for the biological credit-assignment article (PR #5920).

Locks the exact-head objections that survived at 14c0644c: bibliography
container fields, title-case captions, citation rendering, and an uncited
practice-volume result on a mathematical-identity page.
"""

from __future__ import annotations

import re
from pathlib import Path

from src.tools.utils.frontmatter import split_frontmatter

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTICLE = "articles/biological-credit-assignment-golf-swing-retraining.qmd"
BIB = "articles/biological-credit-assignment-golf-swing-retraining.bib"
FRAGMENT = "changes/4021-biological-credit-assignment-article.md"
DESCRIPTION_MIN_CHARS = 70
DESCRIPTION_MAX_CHARS = 160
CONTAINER_FIELDS = ("journal", "booktitle", "publisher")
ENTRY_RE = re.compile(r"@\w+\{([^,]+),(.*?)\n\}", re.S)
DOUBLED_AUTHOR_CITE = re.compile(r"[A-Za-z.]\[@")
CITE_KEY = re.compile(r"@([A-Za-z][\w:-]*\d\w*)")
CAPTIONS = {
    "fig-architecture": (
        "Closed-Loop Biological Credit Assignment Coupled to the Control-Affine Golf Swing Plant"
    ),
    "fig-continual-learning": "Continual-Learning View of Golf Swing Retraining",
    "fig-temporal-windows": (
        "Timescales of Biological Credit Assignment Across a 1.2 s Golf Swing"
    ),
}
TABLE_CAPTION = (
    "Comparison of Artificial and Biologically Plausible Credit-Assignment "
    "Mechanisms and Their Motor-Learning Analogies in Golf"
)


def _article() -> tuple[dict, str]:
    """Return front matter and body of the swing-retraining article."""
    return split_frontmatter((REPO_ROOT / ARTICLE).read_text(encoding="utf-8"))


def _bib_entries() -> list[tuple[str, str]]:
    """Return (key, body) pairs from the article's page-local bibliography."""
    text = (REPO_ROOT / BIB).read_text(encoding="utf-8")
    return ENTRY_RE.findall(text)


def _has_container(body: str) -> bool:
    """True when the entry names a journal, booktitle, or publisher."""
    return any(re.search(rf"(?m)^\s*{name}\s*=", body) for name in CONTAINER_FIELDS)


def test_description_stays_inside_meta_bounds() -> None:
    """The published-page gate rejects descriptions outside 70–160 characters."""
    front_matter, _ = _article()
    description = front_matter["description"]
    assert DESCRIPTION_MIN_CHARS <= len(description) <= DESCRIPTION_MAX_CHARS


def test_bibliography_entries_name_a_container_without_markdown_notes() -> None:
    """Chicago author-date needs a container field, not an IEEE blob in note."""
    entries = _bib_entries()
    assert len(entries) >= 32
    bare = [key for key, body in entries if not _has_container(body)]
    markdown = [key for key, body in entries if "*" in body or r"\href" in body]
    assert bare == []
    assert markdown == []


def test_citations_resolve_without_repeating_the_author() -> None:
    """Narrative prose must not sit immediately against a parenthetical cite."""
    _, body = _article()
    keys = set(CITE_KEY.findall(body))
    defined = {key for key, _ in _bib_entries()}
    assert keys
    assert keys <= defined
    assert DOUBLED_AUTHOR_CITE.search(body) is None


def test_figure_and_table_captions_are_the_title_case_forms() -> None:
    """Diagram and table captions are titles, matching the authoring rule."""
    _, body = _article()
    for label, caption in CAPTIONS.items():
        assert f"%%| label: {label}" in body
        assert f'%%| fig-cap: "{caption}"' in body
    assert f": {TABLE_CAPTION} {{#tbl-comparison}}" in body


def test_percent_math_crossref_and_display_annotations_render() -> None:
    """A bare percent in math comments out the rest of the span."""
    _, body = _article()
    assert "$50%$" not in body
    assert r"$50\%$" in body
    assert "Equation (@eq-" not in body
    assert r"\text{(vector-valued, immediate)}" in body
    assert r"\text{(scalar, delayed)}" in body


def test_session_length_comparison_is_a_prediction() -> None:
    """The mathematical-identity page must not state an uncited outcome."""
    _, body = _article()
    assert "consistently outperform" not in body
    assert "not a measured result" in body


def test_change_fragment_records_the_article() -> None:
    """The article is recorded in its change fragment or, once collated, in DL/SPEC."""
    fragment_path = REPO_ROOT / FRAGMENT
    if fragment_path.is_file():
        text = fragment_path.read_text(encoding="utf-8")
        assert "issue: 4021" in text
        assert "summary:" in text
        return
    dev_log = (REPO_ROOT / "docs/development/DEVELOPMENT_LOG.md").read_text(encoding="utf-8")
    spec = (REPO_ROOT / "SPEC.md").read_text(encoding="utf-8")
    assert "### DL-#4021 " in dev_log
    assert "| #5920 |" in spec
