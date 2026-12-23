"""Book page chapter read links must name their targets and match chapter topics (#5183)."""

from __future__ import annotations

import re
from pathlib import Path

from src.tools.site_page_scan import parse_front_matter

REPO_ROOT = Path(__file__).resolve().parents[1]
BOOK_PAGE = REPO_ROOT / "books" / "tangent-space-methods.qmd"

_CHAPTER_SECTION = re.compile(
    r"^## Chapter (\d+):[^\n]*\n(.*?)(?=^## |\Z)", re.MULTILINE | re.DOTALL
)
_RESOURCE_LINK = re.compile(r"\[([^\]]+)\]\(([^)]+)\)\{\.resource-link\}")

_PINNED_NOTEBOOK_URL = re.compile(
    r"https://(?:github\.com|colab\.research\.google\.com/github)"
    r"/D-sorganization/AffineDrift/blob/([^/]+)/([^)\s]+\.ipynb)"
)
_CH3_NOTEBOOK = (
    "notebooks/geometry_of_motion/vol1_ch3_superposition_in_control_affine_systems.ipynb"
)
# Main merge commit of PR #6252, which replaced the fabricated error curve.
_CH3_NOTEBOOK_COMMIT = "ba9c68544d376f31a5186a3d0bb2baa2807103c5"

_SERIES_PART_TITLES: dict[str, str] = {
    Path(part)
    .with_suffix(".html")
    .name: parse_front_matter(
        (REPO_ROOT / "articles/tangent-hyperplanes-series" / part).read_text(encoding="utf-8")
    )["title"]
    for part in (
        "part-1-geometry.qmd",
        "part-2-dynamics.qmd",
        "part-3-control.qmd",
        "part-4-residuals-curvature.qmd",
        "part-5-contraction.qmd",
        "part-6-hybrid.qmd",
        "part-7-residual-aware.qmd",
    )
}

_MANUSCRIPT_TITLE = parse_front_matter(
    (
        REPO_ROOT / "articles/tangent-hyperplane-articles/Tangent_Hyperplanes_Unified_Thesis.qmd"
    ).read_text(encoding="utf-8")
)["title"]


def _chapter_blocks() -> dict[int, str]:
    text = BOOK_PAGE.read_text(encoding="utf-8")
    return {int(match.group(1)): match.group(2) for match in _CHAPTER_SECTION.finditer(text)}


def _local_read_links(block: str) -> list[tuple[str, str]]:
    links: list[tuple[str, str]] = []
    for link_text, href in _RESOURCE_LINK.findall(block):
        if href.startswith("http"):
            continue
        if "Source" in link_text or "Notebook" in link_text:
            continue
        if link_text.strip().lower().startswith("read") or link_text.lower().startswith(
            "shorter route"
        ):
            links.append((link_text, href))
    if not links:
        raise AssertionError(f"No local read link found in chapter block:\n{block[:200]}...")
    return links


def _first_local_read_link(block: str) -> tuple[str, str]:
    return _local_read_links(block)[0]


def _href_basename(href: str) -> str:
    return Path(href.split("#", 1)[0]).name


def test_volume_i_chapter_read_links_name_targets_and_match_topics() -> None:
    """Ch.1–Ch.8 primary read links open canonical GoM HTML; shorter routes stay on-topic."""
    blocks = _chapter_blocks()
    canonical_html: dict[int, str] = {
        1: "ch01_foundations.html",
        2: "ch02_variational.html",
        3: "ch03_superposition.html",
        4: "ch04_contraction.html",
        5: "ch05_optimal_control.html",
        6: "ch06_duality.html",
        7: "ch07_counterfactuals.html",
        8: "ch08_applications.html",
    }
    shorter_routes: dict[int, dict[str, object]] = {
        1: {
            "href_name": "part-1-geometry.html",
            "text_tokens": ("Part 1",),
            "forbidden_hrefs": (),
        },
        2: {
            "href_name": "part-2-dynamics.html",
            "text_tokens": ("Part 2",),
            "forbidden_hrefs": (),
        },
        4: {
            "href_name": "part-5-contraction.html",
            "text_tokens": ("Part 5",),
            "forbidden_hrefs": ("part-4-residuals-curvature.html",),
        },
        5: {
            "href_name": "part-3-control.html",
            "text_tokens": ("Part 3",),
            "forbidden_hrefs": (),
        },
        6: {
            "href_name": "Contraction_Tangent_Unification.html",
            "fragment": "riccati-value-functions-and-contraction",
            "text_tokens": ("Riccati",),
            "forbidden_hrefs": ("part-4-residuals-curvature.html",),
        },
        7: {
            "href_name": "Tangent_Hyperplanes_Unified_Thesis.html",
            "fragment": "counterfactual-decomposition",
            "text_tokens": ("counterfactual",),
            "forbidden_hrefs": (),
        },
        8: {
            "href_name": "part-7-residual-aware.html",
            "text_tokens": ("Part 7",),
            "forbidden_hrefs": (),
        },
    }

    for chapter, html_name in canonical_html.items():
        links = _local_read_links(blocks[chapter])
        primary_text, primary_href = links[0]
        assert (
            html_name in primary_href
        ), f"Ch.{chapter} primary href {primary_href!r} missing {html_name!r}"
        assert f"Chapter {chapter}" in primary_text or "on the web" in primary_text

    for chapter, rules in shorter_routes.items():
        block = blocks[chapter]
        links = _local_read_links(block)
        assert (
            len(links) >= 2
        ), f"Ch.{chapter} should list a shorter-route link after the canonical chapter"
        shorter_text, shorter_href = links[1]
        assert (
            rules["href_name"] in shorter_href
        ), f"Ch.{chapter} shorter route {shorter_href!r} missing {rules['href_name']!r}"
        fragment = rules.get("fragment")
        if fragment:
            assert f"#{fragment}" in shorter_href, f"Ch.{chapter} should anchor #{fragment}"
        for token in rules["text_tokens"]:
            assert (
                token.lower() in shorter_text.lower()
            ), f"Ch.{chapter} shorter link {shorter_text!r} missing {token!r}"
        for forbidden in rules["forbidden_hrefs"]:
            assert forbidden not in block, f"Ch.{chapter} still points at {forbidden!r}"

        basename = _href_basename(shorter_href)
        if basename in _SERIES_PART_TITLES:
            title = _SERIES_PART_TITLES[basename]
            topic_words = [word for word in title.split(":", 1)[-1].split() if len(word) > 3]
            href_slug = basename.replace(".html", "").replace("-", " ")
            assert any(
                word in shorter_text
                or word.lower() in href_slug
                or word.lower().replace("-", " ") in href_slug
                for word in topic_words
            ), f"Ch.{chapter} shorter link should reflect target title {title!r}"
        elif basename == "Tangent_Hyperplanes_Unified_Thesis.html":
            assert "counterfactual" in shorter_text.lower()
            assert _MANUSCRIPT_TITLE  # referenced for future extensions

    ch7_block = blocks[7]
    assert "part-6-hybrid.html" in ch7_block, "Ch.7 should include a secondary Part 6 hybrid link"


def test_volume_i_chapter_link_explainer_precedes_chapter_one() -> None:
    """The book page must explain chapter vs shorter-route links before any chapter section."""
    text = BOOK_PAGE.read_text(encoding="utf-8")
    explainer = text.index("## Reading the Chapter Links")
    chapter_one = text.index("## Chapter 1:")
    assert explainer < chapter_one
    assert "No Volume I chapter has its own web page yet" not in text
    assert "Read chapter" in text
    assert "Shorter route" in text


def test_tangent_summaries_do_not_overstate_linear_superposition() -> None:
    """Hub and book summaries must not claim a linear map or exact finite superposition (#5181)."""
    book = BOOK_PAGE.read_text(encoding="utf-8")
    hub = (REPO_ROOT / "pages/tangent-hyperplanes.qmd").read_text(encoding="utf-8")

    forbidden = (
        "preserve exact linear superposition",
        "fixed-state linear force-to-acceleration map",
        "the mapping from applied generalized forces to instantaneous generalized "
        "acceleration is linear",
    )
    for phrase in forbidden:
        assert phrase not in book, f"books/tangent-space-methods.qmd still contains {phrase!r}"
        assert phrase not in hub, f"pages/tangent-hyperplanes.qmd still contains {phrase!r}"

    core_claim = (
        "at fixed state, time, and mode, perturbations map linearly to the first variation "
        "of the state rate"
    )
    disclaimer = "do not establish biological intent"
    for text, label in ((book, "book Ch.1"), (hub, "hub intro")):
        assert "for a differentiable model" in text, f"{label} must name differentiability"
        assert core_claim in text, f"{label} must state the first-variation claim verbatim"
        assert disclaimer in text, f"{label} must carry the manuscript intent disclaimer"
        assert "control-affine" in text.lower(), f"{label} must name the control-affine assumption"
        assert "affine" in text.lower(), f"{label} must describe the map as affine"
        assert (
            "perturbations map linearly to rate increments" not in text
        ), f"{label} must not drop 'first variation' from the rate-increment claim"

    assert "first variations also propagate linearly" in hub


def test_chapter_three_notebook_links_pin_the_measured_superposition_notebook() -> None:
    """Colab and GitHub links must both open the notebook corrected by PR #6252 (#6282)."""
    links = {
        text: _PINNED_NOTEBOOK_URL.findall(href)
        for text, href in re.findall(r"\[([^\]]+)\]\(([^)]+)\)", _chapter_blocks()[3])
        if "Notebook" in text
    }
    expected = [(_CH3_NOTEBOOK_COMMIT, _CH3_NOTEBOOK)]
    assert links == {
        "Open Notebook in Colab": expected,
        "View Notebook on GitHub": expected,
    }
