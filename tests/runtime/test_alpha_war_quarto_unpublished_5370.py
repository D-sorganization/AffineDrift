"""Runtime contract: Alpha War drafts stay out of the Quarto render and sitemap (#5370).

Lives beside the VIS-SITE-4 draft-page contract (#5426): both pin that a draft
stays unpublished and unlisted until the owner signs off on publication.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from src.alpha_war.quarto_unpublished import (
    DEFAULT_V0_DRAFT_REL,
    DEFAULT_V1_DRAFT_REL,
    check_unpublished_render_contract,
    extract_quarto_render_patterns,
    extract_sitemap_content_dirs,
    parse_frontmatter_flags,
    validate_unpublished_frontmatter,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def test_quarto_yml_excludes_alpha_war_drafts_from_site_render() -> None:
    """No project.render include pattern in _quarto.yml may match v0 or v1 drafts."""
    patterns = extract_quarto_render_patterns(REPO_ROOT / "_quarto.yml")
    assert len(patterns) >= 5
    for rel in (DEFAULT_V0_DRAFT_REL, DEFAULT_V1_DRAFT_REL):
        matched = [pat for pat in patterns if rel.match(pat)]
        assert matched == [], f"{rel} unexpectedly matched _quarto.yml render patterns: {matched}"


def test_sitemap_excludes_research_and_alpha_war() -> None:
    """Sitemap content directories must exclude research/ and alpha-war."""
    sitemap_py = REPO_ROOT / "scripts" / "generate_sitemap.py"
    dirs = extract_sitemap_content_dirs(sitemap_py)
    assert "articles" in dirs
    assert "research" not in dirs
    assert not any("alpha-war" in d for d in dirs)
    assert "collect_qmd_files" in sitemap_py.read_text(encoding="utf-8")


def test_frontmatter_validator_requires_unpublished_flags() -> None:
    """Frontmatter must enforce draft: true, listing: false, and status: do-not-publish."""
    good = "---\ntitle: Alpha War\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n"
    flags = parse_frontmatter_flags(good)
    assert flags["draft"] == "true"
    validate_unpublished_frontmatter(good)

    bad = "---\ntitle: Alpha War\ndraft: false\nlisting: false\nstatus: do-not-publish\n---\n"
    with pytest.raises(ValueError, match="draft"):
        validate_unpublished_frontmatter(bad)


def test_unpublished_render_contract_passes_on_repo_and_checks_math_callouts() -> None:
    """Contract check passes against _quarto.yml, generate_sitemap.py, and references.bib."""
    report = check_unpublished_render_contract(
        repo_root=REPO_ROOT,
        sample_markdown=(
            "---\ntitle: Alpha War v0\ndraft: true\nlisting: false\nstatus: do-not-publish\n---\n\n"
            "::: {.callout-warning}\nUnpublished draft.\n:::\n\n"
            "$$C_{\\alpha,\\text{net}} = C_{\\text{rebound}} + \\tau_{\\text{wrist}}$$\n\n"
            "| Term | Value |\n| --- | --- |\n| Rebound | -35.4 |\n"
        ),
    )
    assert report.site_render_excluded is True
    assert report.sitemap_excluded is True
    assert report.frontmatter_unpublished is True
    assert report.has_display_math is True
    assert report.has_callout is True
    assert report.has_markdown_table is True
    assert report.bib_entry_count > 0
