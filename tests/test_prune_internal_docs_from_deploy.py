"""Tests for scripts/prune_internal_docs_from_deploy.py."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.prune_internal_docs_from_deploy import (
    prune_internal_deploy_artifacts,
    strip_legacy_math_polyfill,
)


def test_prune_internal_deploy_artifacts_leaves_markdown_alone(tmp_path: Path) -> None:
    """Issue #4597: Quarto no longer renders into the tracked docs/ directory,
    so raw markdown never lands in the deploy artifact. Pruning it is no
    longer this script's job.
    """
    docs = tmp_path / "_site"
    docs.mkdir()
    (docs / "index.html").write_text("<h1>Home</h1>", encoding="utf-8")
    (docs / "GOVERNANCE.md").write_text("# Governance", encoding="utf-8")

    deleted = prune_internal_deploy_artifacts(docs)

    assert (docs / "GOVERNANCE.md").exists()
    assert (docs / "index.html").exists()
    assert deleted == []


def test_prune_internal_deploy_artifacts_removes_excluded_html_trees(tmp_path: Path) -> None:
    docs = tmp_path / "_site"
    public = docs / "articles/theory-part1.html"
    draft = docs / "articles/tangent-hyperplane-articles/Drafts_Original_Articles/draft.html"
    retired = docs / "articles/tangent-hyperplane-contraction/index.html"
    dev_critique = docs / "docs/development/motion-measurement/critiques/mm5-panel-review.html"
    research_critique = docs / "research/motion-measurement/critiques/mm5-panel-review.html"
    wrist_claude = docs / "content/wrist-as-universal-joint/Wrist_Universal_Claude.html"
    for path in (public, draft, retired, dev_critique, research_critique, wrist_claude):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("<h1>Page</h1>", encoding="utf-8")
    sitemap = docs / "sitemap.xml"
    sitemap.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://affinedrift.com/articles/theory-part1.html</loc>
  </url>
  <url>
    <loc>https://affinedrift.com/docs/development/motion-measurement/critiques/mm5-panel-review.html</loc>
  </url>
  <url>
    <loc>https://affinedrift.com/research/motion-measurement/critiques/mm5-panel-review.html</loc>
  </url>
</urlset>
""",
        encoding="utf-8",
    )

    deleted = prune_internal_deploy_artifacts(docs)

    assert public.is_file()
    assert not draft.exists()
    assert not retired.exists()
    assert not dev_critique.exists()
    assert not research_critique.exists()
    assert not wrist_claude.exists()
    sitemap_xml = sitemap.read_text(encoding="utf-8")
    assert "articles/theory-part1.html" in sitemap_xml
    assert "docs/development/motion-measurement" not in sitemap_xml
    assert "research/motion-measurement" not in sitemap_xml
    assert {path.name for path in deleted} == {
        "draft.html",
        "index.html",
        "mm5-panel-review.html",
        "Wrist_Universal_Claude.html",
    }


def test_strip_legacy_math_polyfill_preserves_local_runtime_gate(tmp_path: Path) -> None:
    docs = tmp_path / "docs"
    page = docs / "article.html"
    docs.mkdir()
    page.write_text(
        """<script src=\"https://cdnjs.cloudflare.com/polyfill/v3/polyfill.min.js?features=es6\"></script>
<script src=\"js/equation-runtime-gate.js\"></script>
<main><h1>Article</h1></main>
""",
        encoding="utf-8",
    )

    changed = strip_legacy_math_polyfill(docs)

    rendered = page.read_text(encoding="utf-8")
    assert changed == [page]
    assert "cdnjs.cloudflare.com/polyfill" not in rendered
    assert "equation-runtime-gate.js" in rendered


@pytest.mark.parametrize(
    "index",
    [
        '[{"listing":"/index.html","items":["/research/alpha-war/draft/alpha-war-v1.html"]}]',
        '[{"listing":"../research/alpha-war/draft/alpha-war-v0.html","items":[]}]',
        '[{"listing":"/","items":["/research/%61lpha-war/draft/a.html?query=1#sec"]}]',
        '[{"listing":"/","items":["/research/alpha-war/draft/a.html"],"items":[]}]',
        '["incomplete"',
        "[" * 2000 + "]" * 2000,
    ],
    ids=["item", "listing", "encoded", "repeated-key", "truncated", "too-deep"],
)
def test_prune_rejects_alpha_war_in_rendered_listings(tmp_path: Path, index: str) -> None:
    (tmp_path / "listings.json").write_text(index, encoding="utf-8")
    with pytest.raises(ValueError, match="listings.json"):
        prune_internal_deploy_artifacts(tmp_path)


def test_prune_rejects_draft_left_in_namespaced_sitemap(tmp_path: Path) -> None:
    (tmp_path / "sitemap.xml").write_text(
        '<s:urlset xmlns:s="http://www.sitemaps.org/schemas/sitemap/0.9">'
        "<s:url><s:loc>https://affinedrift.com/research/alpha-war/draft/v1.html</s:loc>"
        "</s:url></s:urlset>",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="sitemap.xml"):
        prune_internal_deploy_artifacts(tmp_path)


def test_prune_allows_public_listings_and_removes_standard_draft_url(tmp_path: Path) -> None:
    public = "/articles/research-methods.html"
    listings = tmp_path / "listings.json"
    payload = json.dumps([{"listing": "/index.html", "items": [public]}])
    listings.write_text(payload, encoding="utf-8")
    sitemap = tmp_path / "sitemap.xml"
    sitemap.write_text(
        f"<urlset><url><loc>https://affinedrift.com{public}</loc></url>"
        "<url><loc>https://affinedrift.com/research/alpha-war/draft/v1.html</loc></url></urlset>",
        encoding="utf-8",
    )
    prune_internal_deploy_artifacts(tmp_path)
    assert listings.read_text(encoding="utf-8") == payload
    assert public in sitemap.read_text(encoding="utf-8")
    assert "alpha-war" not in sitemap.read_text(encoding="utf-8")
