"""Contract tests for the GRF observability and loop decoupling article (Epic #5968)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import jsonschema
import pytest

from src.tools.utils.frontmatter import split_frontmatter
from src.tools.utils.frontmatter_schema import (
    SCHEMA_PATH,
    load_article_frontmatter_schema,
    validate_article_frontmatter,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTICLE = "articles/grf-observability-and-loop-decoupling.qmd"
PANEL_ID = "th_a48f2b9c13c0"
INCLUDES = (
    "_includes/mechanics-inverse-dynamics.qmd",
    "_includes/mechanics-wrench-inference.qmd",
)
CROSS_LINKS = (
    "degrees-of-freedom-and-dimensionality.html",
    "The_Geometry_of_Motion/quarto/ch09_parallel_mechanisms_constrained_dynamics.html",
    "forward_dynamics_matching/04_measurements.html",
    "forward_dynamics_matching/05_inverse_methods.html",
    "forward_dynamics_matching/15_identifiability.html",
)
UPSTREAM_MODULES = (
    "lower_body_counts.py",
    "spatial_counts.py",
    "restriction_counts.py",
    "bilateral_wrench_identifiability.py",
    "two_arm_closed_loop.py",
    "grf_source_reconciliation.py",
)
# Rows of the headline table: setup, lower unknowns, upper unknowns, redundant equations.
HEADLINE_ROWS = (
    "| No force plate | 6 (3) | 6 (3) | 0 |",
    "| One plate under both feet (6D total) | 6 (3) | 6 (3) | 6 (3) |",
    "| One plate under one foot (6D) | 0 | 6 (3) | 0 |",
    "| Two plates, one per foot (12D) | 0 | 6 (3) | 6 (3) |",
)
# Rows reconciling the UpstreamDrift point-foot fixture: selector, reduction, nullity left.
FIXTURE_ROWS = (
    "| `net_wrench` | 0 | 7 | 0 | 12 |",
    "| `force_per_foot` | 1 | 6 | 3 | 9 |",
    "| `all_point_forces` | 1 | 6 | 6 | 6 |",
)
SUMMARY_WORD_LIMIT = 60
UD_BLOB = r"https://github\.com/D-sorganization/UpstreamDrift/blob/([^/)]+)/"
Parts = tuple[dict[str, Any], str]


@pytest.fixture(scope="module")
def parts() -> Parts:
    """Return (front matter, body) of the article."""
    return split_frontmatter((REPO_ROOT / ARTICLE).read_text(encoding="utf-8"))


def test_front_matter_satisfies_schema(parts: Parts) -> None:
    fm, _ = parts
    schema = load_article_frontmatter_schema(SCHEMA_PATH)
    assert not list(jsonschema.Draft202012Validator(schema).iter_errors(fm))
    cfg = {"core_pages": [ARTICLE], "allowlist": []}
    assert validate_article_frontmatter(fm, ARTICLE, allowlist_config=cfg) == []
    assert len(fm["summary-plain"].split()) <= SUMMARY_WORD_LIMIT
    assert 3 <= len(fm["key-takeaways"]) <= 5


@pytest.mark.parametrize("include", INCLUDES)
def test_shared_mechanics_includes_are_reused(parts: Parts, include: str) -> None:
    _, body = parts
    assert f"{{{{< include ../{include} >}}}}" in body
    assert (REPO_ROOT / include).is_file()


@pytest.mark.parametrize("target", CROSS_LINKS)
def test_cross_link_present_and_resolves(parts: Parts, target: str) -> None:
    _, body = parts
    assert f"]({target}" in body
    assert (REPO_ROOT / "articles" / target).with_suffix(".qmd").is_file()


@pytest.mark.parametrize("row", HEADLINE_ROWS + FIXTURE_ROWS)
def test_count_tables_pin_the_exact_rows(parts: Parts, row: str) -> None:
    _, body = parts
    assert row in body


def test_decoupling_is_stated_by_disjoint_support(parts: Parts) -> None:
    _, body = parts
    assert PANEL_ID in body
    assert "disjoint Jacobian column support" in body
    assert r"\mathcal N_{\mathrm{lower}}\oplus\mathcal N_{\mathrm{upper}}" in body
    assert r"\operatorname{im}J_k^{\mathsf T}\cap\operatorname{im}S_k^{\mathsf T}" in body
    for question in ("Question 1", "Question 2", "Question 3"):
        assert question in body


def test_upstream_modules_are_linked_by_commit(parts: Parts) -> None:
    _, body = parts
    refs = set(re.findall(UD_BLOB, body))
    assert refs, "article must link the UpstreamDrift derivations"
    assert all(re.fullmatch(r"[0-9a-f]{40}", ref) for ref in refs), refs
    for module in UPSTREAM_MODULES:
        assert f"/{module})" in body, module


def test_upstream_commits_are_companion_pins(parts: Parts) -> None:
    """Every full UpstreamDrift blob SHA cited here is a companion pin."""
    _, body = parts
    refs = set(re.findall(UD_BLOB, body))
    document = json.loads((REPO_ROOT / "data/companion/pins.json").read_text(encoding="utf-8"))
    pins = document.get("pins")
    assert isinstance(pins, list)
    pinned = {str(pin.get("commit")) for pin in pins if isinstance(pin, dict)}
    missing = sorted(refs - pinned)
    assert not missing, missing


def test_citations_resolve_in_bibliography(parts: Parts) -> None:
    _, body = parts
    keys = set(re.findall(r"@([A-Za-z][\w:-]*\d\w*)", body))
    bib = (REPO_ROOT / "references/affine-drift.bib").read_text(encoding="utf-8")
    assert keys, "article must cite references"
    missing = [k for k in keys if not re.search(r"@\w+\{" + re.escape(k) + ",", bib)]
    assert not missing, missing
