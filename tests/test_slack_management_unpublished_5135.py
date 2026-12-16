"""Tests that Slack in Linked Systems stays unpublished and excluded from render/nav (#5135)."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PAGE = REPO_ROOT / "research" / "slack-management" / "slack-management-linked-systems.md"
ARTICLE = REPO_ROOT / "articles" / "slack-management-linked-systems.qmd"
QUARTO_YML = REPO_ROOT / "_quarto.yml"
SITEMAP_SCRIPT = REPO_ROOT / "scripts" / "generate_sitemap.py"


def _render_lines() -> list[str]:
    block = QUARTO_YML.read_text(encoding="utf-8").split("\n  render:\n", 1)[1]
    block = block.split("\n  resources:", 1)[0]
    return re.findall(r'^\s+- "([^"]*)"', block, re.M)


def _sitemap_dirs() -> list[str]:
    text = SITEMAP_SCRIPT.read_text(encoding="utf-8")
    body = text.split("SITEMAP_CONTENT_DIRS = [", 1)[1].split("]", 1)[0]
    return re.findall(r'"([^"]*)"', body)


def test_unpublished_page_exists_under_200_lines_and_states_decision_rule() -> None:
    """Page must exist, be < 200 lines, stay unpublished, and state leave-out vs keep rules."""
    assert PAGE.is_file(), f"missing unpublished page: {PAGE}"
    text = PAGE.read_text(encoding="utf-8")
    assert len(text.splitlines()) < 200
    assert "draft: true" in text
    assert "listing: false" in text
    assert "status: do-not-publish" in text

    lowered = text.lower()
    assert "when linked slack can be left out" in lowered
    assert "when linked slack must stay" in lowered
    assert "bosch" not in lowered


def test_live_article_is_draft_and_excluded_from_quarto_render_and_nav() -> None:
    """Live article must carry draft: true and be excluded from _quarto.yml render and nav."""
    article_text = ARTICLE.read_text(encoding="utf-8")
    assert "draft: true" in article_text

    render_entries = _render_lines()
    assert "!articles/slack-management-linked-systems.qmd" in render_entries

    quarto_text = QUARTO_YML.read_text(encoding="utf-8")
    assert "articles/slack-management-linked-systems.html" not in quarto_text

    rel = PAGE.relative_to(REPO_ROOT)
    include_patterns = [p for p in render_entries if not p.startswith("!")]
    assert [p for p in include_patterns if rel.match(p)] == []

    dirs = _sitemap_dirs()
    assert "research" not in dirs
    assert not any("slack-management" in d for d in dirs)
