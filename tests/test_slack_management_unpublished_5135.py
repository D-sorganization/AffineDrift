"""Tests that Slack in Linked Systems stays unpublished and excluded from render/nav (#5135)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.claim_audit_ids import APPLIED_ARTICLE_ROUTES
from src.tools.quarto_render_scope import (
    quarto_glob_matches,
    render_includes,
    render_patterns,
    sitemap_content_dirs,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
PAGE = REPO_ROOT / "research" / "slack-management" / "slack-management-linked-systems.md"
ARTICLE = REPO_ROOT / "articles" / "slack-management-linked-systems.qmd"
QUARTO_YML = REPO_ROOT / "_quarto.yml"
SITEMAP_SCRIPT = REPO_ROOT / "scripts" / "generate_sitemap.py"
CLAIM_AUDIT_FILES = (
    REPO_ROOT / "data" / "trust" / "claim_audit_inventory.json",
    REPO_ROOT / "data" / "trust" / "generated" / "claim_audit_report.json",
    REPO_ROOT / "reports" / "scientific-claim-audit.md",
)
CONTENT_INVENTORY_FILES = (
    REPO_ROOT / "data" / "content" / "inventory.json",
    REPO_ROOT / "data" / "content" / "inventory.csv",
    REPO_ROOT / "pages" / "content-inventory.qmd",
)
ARTICLE_ROUTE = "/articles/slack-management-linked-systems.html"
PAGE_REL = PAGE.relative_to(REPO_ROOT).as_posix()
ARTICLE_REL = ARTICLE.relative_to(REPO_ROOT).as_posix()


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
    assert "draft: true" in ARTICLE.read_text(encoding="utf-8")

    patterns = render_patterns(QUARTO_YML)
    assert "!articles/slack-management-linked-systems.qmd" in patterns
    assert render_includes(patterns, ARTICLE_REL) is False
    assert render_includes(patterns, PAGE_REL) is False

    quarto_text = QUARTO_YML.read_text(encoding="utf-8")
    assert "articles/slack-management-linked-systems.html" not in quarto_text

    dirs = sitemap_content_dirs(SITEMAP_SCRIPT)
    assert "research" not in dirs
    assert not any("slack-management" in d for d in dirs)


@pytest.mark.parametrize(
    "pattern",
    ["research/**/*.md", "research/**", "research/slack-management/**", "**/*.md", "research"],
)
def test_draft_including_patterns_would_publish_the_page(pattern: str) -> None:
    """Negative case: each of these globs selects the research page, so the check must see it."""
    assert quarto_glob_matches(pattern, PAGE_REL) is True
    assert render_includes([pattern], PAGE_REL) is True


@pytest.mark.parametrize("pattern", ["/*.md", "articles/**/*.qmd", "research/*.md", "articles"])
def test_non_matching_patterns_do_not_select_the_page(pattern: str) -> None:
    """A root-anchored ``/`` glob, a sibling glob and a literal other path miss the page."""
    assert quarto_glob_matches(pattern, PAGE_REL) is False


@pytest.mark.parametrize(
    "pattern",
    ["*.md", "slack-management-*.md", "slack-management-linked-systems.md", ".", "./", "/"],
)
def test_auto_mode_globs_and_root_includes_select_the_page(pattern: str) -> None:
    """Quarto auto mode prefixes a non-``/`` glob with ``**/``; ``.``/``/`` render everything.

    A literal name without glob characters stays root-anchored, so only the glob forms and
    the root include reach the nested research page.
    """
    expected = pattern != "slack-management-linked-systems.md"
    assert render_includes([pattern], PAGE_REL) is expected


def test_a_bare_name_exclude_removes_the_article_anywhere() -> None:
    """Quarto always smart-globs excludes, so a bare file name removes it in any directory."""
    patterns = ["**/*.qmd", "!slack-management-linked-systems.qmd"]
    assert render_includes(patterns, ARTICLE_REL) is False
    anchored = ["**/*.qmd", "!/slack-management-linked-systems.qmd"]
    assert render_includes(anchored, ARTICLE_REL) is True


@pytest.mark.parametrize(
    "pattern",
    [
        "research/@(slack-management)/**",
        "research/+(slack-management)/**",
        "research/{slack-management}/**",
        "research/slack-managemen[t]/**",
        "research/slack\\-management/**",
        "research//slack-management/**",
        "",
    ],
)
def test_unsupported_glob_syntax_fails_closed(pattern: str) -> None:
    """Brace, bracket, extglob, escape and doubled-separator globs raise instead of missing."""
    with pytest.raises(ValueError, match="glob"):
        render_includes([pattern], PAGE_REL)
    with pytest.raises(ValueError, match="glob"):
        render_includes(["**", f"!{pattern}"], PAGE_REL)


@pytest.mark.parametrize("patterns", ["*.md", [1], [None], ("*.md",), None])
def test_render_includes_rejects_non_list_patterns(patterns: Any) -> None:
    """A str would iterate its characters; non-str entries have no glob meaning."""
    with pytest.raises(TypeError, match="patterns"):
        render_includes(patterns, PAGE_REL)


@pytest.mark.parametrize("rel_path", [None, 1, PAGE, b"research/x.md", ""])
def test_rel_path_must_be_a_non_empty_str(rel_path: Any) -> None:
    """``rel_path`` is a POSIX relative path string; anything else is a TypeError or ValueError."""
    with pytest.raises((TypeError, ValueError), match="rel_path"):
        render_includes(["**"], rel_path)
    with pytest.raises((TypeError, ValueError), match="rel_path"):
        quarto_glob_matches("**", rel_path)


def test_config_readers_require_a_path() -> None:
    """A str path is a TypeError, not an AttributeError from ``.is_file``."""
    config: Any = str(QUARTO_YML)
    script: Any = str(SITEMAP_SCRIPT)
    with pytest.raises(TypeError, match="quarto_yml"):
        render_patterns(config)
    with pytest.raises(TypeError, match="sitemap_script"):
        sitemap_content_dirs(script)


def test_negation_removes_an_included_article() -> None:
    """A ``!`` pattern removes a path that an include glob selected."""
    assert render_includes(["articles/**/*.qmd"], ARTICLE_REL) is True
    assert render_includes(["articles/**/*.qmd", f"!{ARTICLE_REL}"], ARTICLE_REL) is False


def test_missing_render_section_names_the_problem(tmp_path: Path) -> None:
    """A _quarto.yml without ``project.render`` raises a clear ValueError."""
    config = tmp_path / "_quarto.yml"
    config.write_text("project:\n  type: website\n", encoding="utf-8")
    with pytest.raises(ValueError, match="project.render"):
        render_patterns(config)


def test_render_patterns_accept_any_quote_style_and_indent(tmp_path: Path) -> None:
    """Single, double and unquoted entries at any indent are read."""
    config = tmp_path / "_quarto.yml"
    config.write_text(
        'project:\n    render:\n        - \'*.qmd\'\n        - "a/**"\n        - "!b"\n',
        encoding="utf-8",
    )
    assert render_patterns(config) == ["*.qmd", "a/**", "!b"]


@pytest.mark.parametrize(
    "source",
    [
        'SITEMAP_CONTENT_DIRS = [".", "research"]\n',
        "SITEMAP_CONTENT_DIRS = ('.', 'research')\n",
        'SITEMAP_CONTENT_DIRS: list[str] = [\n    ".",\n    "research",\n]\n',
    ],
)
def test_sitemap_dirs_read_any_literal_spelling(tmp_path: Path, source: str) -> None:
    """The ``SITEMAP_CONTENT_DIRS`` literal is read however it is spelled."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text(source, encoding="utf-8")
    assert sitemap_content_dirs(script, root=tmp_path) == [".", "research"]


def test_missing_sitemap_constant_names_the_problem(tmp_path: Path) -> None:
    """A script without the constant raises a clear ValueError, not an IndexError."""
    script = tmp_path / "generate_sitemap.py"
    script.write_text("OTHER = []\n", encoding="utf-8")
    with pytest.raises(ValueError, match="SITEMAP_CONTENT_DIRS"):
        sitemap_content_dirs(script, root=tmp_path)


def test_missing_files_are_reported(tmp_path: Path) -> None:
    """A missing config or script raises FileNotFoundError naming the path."""
    with pytest.raises(FileNotFoundError, match="_quarto.yml"):
        render_patterns(tmp_path / "_quarto.yml")
    with pytest.raises(FileNotFoundError, match="generate_sitemap.py"):
        sitemap_content_dirs(tmp_path / "generate_sitemap.py", root=tmp_path)


def test_unpublished_article_has_no_claim_audit_record() -> None:
    """An unrendered route must leave the claim audit, which must match the rendered site 1:1."""
    for path in CLAIM_AUDIT_FILES:
        assert ARTICLE_ROUTE not in path.read_text(encoding="utf-8"), path
    assert ARTICLE_ROUTE not in APPLIED_ARTICLE_ROUTES


def test_unpublished_article_has_no_content_inventory_record() -> None:
    """The content-inventory snapshot must stop booking a page the site no longer renders (#5135)."""
    for path in CONTENT_INVENTORY_FILES:
        assert ARTICLE_ROUTE not in path.read_text(encoding="utf-8"), path
    for path in CONTENT_INVENTORY_FILES[:2]:
        assert ARTICLE_REL not in path.read_text(encoding="utf-8"), path
    payload = json.loads(CONTENT_INVENTORY_FILES[0].read_text(encoding="utf-8"))
    assert ARTICLE_ROUTE not in {page["route"] for page in payload["pages"]}
    assert payload["page_count"] == len(payload["pages"])
