"""Cross-link invariants between the GRF article and its verification module (Epic #5968).

The article and the symbolic package must agree on the numbers they publish and
must point at each other: the article links the module and its generated
artifacts, and each core module cites the article anchor it implements.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from scripts.grf_observability import (
    contact_table,
    decoupling_report,
    grip_table,
    nullspace_table,
    published_closure_families,
    write_artifacts,
)
from scripts.grf_observability.grip import WELD
from scripts.grf_observability.lower_loop import full_model_report

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTICLE = REPO_ROOT / "articles" / "grf-observability-and-loop-decoupling.qmd"
MODULE_DIR = REPO_ROOT / "scripts" / "grf_observability"
ARTIFACT_DIR = REPO_ROOT / "docs" / "development" / "grf-observability"
BLOB = "https://github.com/D-sorganization/AffineDrift/blob/main/"
ANCHOR = re.compile(r"@((?:sec|eq|tbl)-[\w-]+)")
DEFINITION = re.compile(r"\{#((?:sec|eq|tbl)-[\w-]+)\}")
LINKED_MODULES = ("contacts.py", "counts.py", "decoupling.py", "grip.py", "leak.py", "schematic.py")
CITING_MODULES = ("contacts.py", "counts.py", "decoupling.py", "grip.py", "leak.py")
ARTIFACTS = ("nullspace-counts.json", "plate-schematic.svg")
# Article headline-table row label -> verification configuration.
HEADLINE_ROWS = {
    "No force plate": "no_grf",
    "One plate under both feet (6D total)": "single_plate",
    "One plate under one foot (6D)": "one_foot_plate",
    "Two plates, one per foot (12D)": "dual_plate",
}
# Article foot-model row label -> verification (frame, model).
FOOT_MODEL_ROWS = {
    "Full wrench per foot, 3D": ("3d", "full_wrench"),
    "Two contact points per foot, 3D": ("3d", "two_point"),
    "One contact point per foot, 3D": ("3d", "one_point"),
    "Full wrench per foot, planar": ("planar", "full_wrench"),
    "One contact point per foot, planar": ("planar", "one_point"),
}


@pytest.fixture(scope="module")
def article() -> str:
    """Article source text."""
    return ARTICLE.read_text(encoding="utf-8")


def _row(body: str, label: str) -> list[str]:
    """Cells of the markdown table row whose first cell is ``label``."""
    for line in body.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells[0] == label:
            return cells
    raise AssertionError(f"row not found: {label}")


def _paired(cell: str) -> tuple[int, int]:
    """3D count and planar count; a word in parentheses repeats the 3D count."""
    leading = re.match(r"(\d+)", cell)
    assert leading is not None, cell
    three = int(leading.group(1))
    planar = re.search(r"\((\d+)\)", cell)
    return three, three if planar is None else int(planar.group(1))


@pytest.mark.parametrize("module", LINKED_MODULES)
def test_article_links_each_verification_module(article: str, module: str) -> None:
    assert f"{BLOB}scripts/grf_observability/{module}" in article


def test_article_links_the_generated_counts_artifact(article: str) -> None:
    assert f"{BLOB}docs/development/grf-observability/nullspace-counts.json" in article


def test_article_embeds_the_schematic_with_alt_text(article: str) -> None:
    assert "](../docs/development/grf-observability/plate-schematic.svg)" in article
    line = next(line for line in article.splitlines() if "plate-schematic.svg" in line)
    assert "fig-alt=" in line


@pytest.mark.parametrize("module", CITING_MODULES)
def test_module_cites_only_defined_article_anchors(article: str, module: str) -> None:
    defined = set(DEFINITION.findall(article))
    cited = set(ANCHOR.findall((MODULE_DIR / module).read_text(encoding="utf-8")))
    assert cited, f"{module} must cite the article anchor it implements"
    assert cited <= defined, sorted(cited - defined)


@pytest.mark.parametrize("label", tuple(HEADLINE_ROWS))
def test_headline_table_rows_match_the_module_table(article: str, label: str) -> None:
    rows = {(row.frame, row.configuration): row for row in nullspace_table()}
    cells = _row(article, label)
    three_d = rows[("3d", HEADLINE_ROWS[label])]
    planar = rows[("planar", HEADLINE_ROWS[label])]
    assert _paired(cells[1]) == (three_d.nullity, planar.nullity)
    assert _paired(cells[3]) == (three_d.redundant_checks, planar.redundant_checks)


@pytest.mark.parametrize("label", tuple(HEADLINE_ROWS))
def test_headline_upper_loop_column_is_the_full_model_count(article: str, label: str) -> None:
    """No plate layout reaches the grip loop, so every row carries the same exact count."""
    reports = [full_model_report(frame) for frame in ("3d", "planar")]
    assert all(report.upper_reactions_zero and report.direct_sum for report in reports)
    upper = (reports[0].upper_nullity, reports[1].upper_nullity)
    assert _paired(_row(article, label)[2]) == upper
    assert upper[0] == published_closure_families()[WELD]


def test_a_changed_upper_loop_cell_is_read_as_a_different_count(article: str) -> None:
    label = "Two plates, one per foot (12D)"
    line = "| " + " | ".join(_row(article, label)) + " |"
    assert article.count(line) == 1
    cells = _row(
        article.replace(line, line.replace("| 6 (3) | 6 (3) |", "| 5 (3) | 6 (3) |")), label
    )
    assert _paired(cells[2]) == (5, 3)


@pytest.mark.parametrize("label", tuple(FOOT_MODEL_ROWS))
def test_foot_model_rows_match_the_module_table(article: str, label: str) -> None:
    rows = {(row.frame, row.model): row for row in contact_table()}
    row = rows[FOOT_MODEL_ROWS[label]]
    cells = _row(article, label)
    assert int(cells[1]) == row.lead_components + row.trail_components
    assert int(cells[2]) == row.balance_rank
    assert int(cells[3]) == row.nullity


def test_article_names_the_grip_ladder_and_families_built_by_the_module(article: str) -> None:
    assert published_closure_families() == {"weld": 6, "shaft_free": 5, "ball": 3}
    assert [(r.frame, r.model, r.internal_nullity) for r in grip_table()] == [
        ("3d", "full_wrench", 6),
        ("3d", "one_point", 1),
        ("planar", "full_wrench", 3),
        ("planar", "one_point", 1),
    ]
    assert "internal families of 6 and 1 in space and 3 and 1 in the plane" in article
    assert "6 (weld), 5 (shaft-free twist) then 3 (ball)" in article


def test_committed_artifacts_match_the_generator(tmp_path: Path) -> None:
    destination = write_artifacts(tmp_path)
    for name in ARTIFACTS:
        generated = (destination / name).read_text(encoding="utf-8")
        committed = (ARTIFACT_DIR / name).read_text(encoding="utf-8")
        assert generated == committed, f"stale artifact: {name}"


def test_decoupling_artifact_and_article_agree_on_the_direct_sum(article: str) -> None:
    report = decoupling_report()
    artifact = json.loads((ARTIFACT_DIR / "nullspace-counts.json").read_text(encoding="utf-8"))
    decoupling = artifact["decoupling"]
    assert report.direct_sum is True
    assert report.intersection_dimension == 0
    assert report.combined_nullity == report.lower_nullity + report.upper_nullity
    assert decoupling["direct_sum"] is True
    assert (
        decoupling["combined_nullity"] == decoupling["lower_nullity"] + decoupling["upper_nullity"]
    )
    assert r"\mathcal N_{\mathrm{lower}}\oplus\mathcal N_{\mathrm{upper}}" in article
