"""Failing-first test for unpublished Managing Slack in Linked Systems page (#5135)."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PAGE = REPO_ROOT / "research" / "slack-management" / "slack-management-linked-systems.md"
QUARTO_YML = REPO_ROOT / "_quarto.yml"
SITEMAP_SCRIPT = REPO_ROOT / "scripts" / "generate_sitemap.py"


def _render_patterns() -> list[str]:
    block = QUARTO_YML.read_text(encoding="utf-8").split("\n  render:\n", 1)[1]
    block = block.split("\n  resources:", 1)[0]
    return re.findall(r'^\s+- "([^"!][^"]*)"', block, re.M)


def _sitemap_dirs() -> list[str]:
    text = SITEMAP_SCRIPT.read_text(encoding="utf-8")
    body = text.split("SITEMAP_CONTENT_DIRS = [", 1)[1].split("]", 1)[0]
    return re.findall(r'"([^"]*)"', body)


def test_unpublished_page_exists_under_200_lines_and_states_decision_rule() -> None:
    """Page must exist, be < 200 lines, stay unpublished, and state leave-out vs keep rules."""
    assert PAGE.is_file(), f"missing unpublished page: {PAGE}"
    text = PAGE.read_text(encoding="utf-8")
    lines = text.splitlines()
    assert len(lines) < 200, f"expected < 200 lines, got {len(lines)}"
    assert "draft: true" in text
    assert "listing: false" in text
    assert "status: do-not-publish" in text

    lowered = text.lower()
    assert "when linked slack can be left out" in lowered
    assert "when linked slack must stay" in lowered
    assert "bosch" not in lowered


def test_unpublished_page_is_excluded_from_site_listing_and_sitemap() -> None:
    """_quarto.yml and generate_sitemap.py must not include the unpublished page."""
    rel = PAGE.relative_to(REPO_ROOT)
    patterns = _render_patterns()
    assert len(patterns) >= 5
    matched = [pat for pat in patterns if rel.match(pat)]
    assert matched == [], f"page matched _quarto.yml render patterns: {matched}"

    dirs = _sitemap_dirs()
    assert "articles" in dirs
    assert "research" not in dirs
    assert not any("slack-management" in d for d in dirs)
    assert PAGE.suffix == ".md"
