"""Guard tests for Geometry of Motion pedagogy gaps (#5604)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
VOL0_CH02 = REPO_ROOT / "articles/The_Geometry_of_Motion/quarto/vol0_ch02_state_space.qmd"
VOL0_CH04 = REPO_ROOT / "articles/The_Geometry_of_Motion/quarto/vol0_ch04_rotations_se3.qmd"
VOL0_CH01 = REPO_ROOT / "articles/The_Geometry_of_Motion/quarto/vol0_ch01_linear_algebra.qmd"
ROADMAP = REPO_ROOT / "books/roadmap.qmd"
GOM_QUARTO = REPO_ROOT / "articles/The_Geometry_of_Motion/quarto"

QUARTO_EQ_LABEL = re.compile(r"\$\$\s*\{#(eq-[A-Za-z0-9_:-]+)\}")
EMPTY_SPAN_EQ = re.compile(r"\[\]\{#(eq-[A-Za-z0-9_:-]+)\}")


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_5604_roadmap_lists_volume0_for_volumes_i_and_ii_prerequisites() -> None:
    text = _read(ROADMAP)
    assert "Volume 0" in text or "Mathematical Primer" in text
    table_rows = [line for line in text.splitlines() if line.startswith("| I —")]
    assert table_rows, "Volume I row missing from roadmap table"
    assert "Volume 0" in table_rows[0] or "Lie" in table_rows[0] or "rigid-body" in table_rows[0]
    table_ii = [line for line in text.splitlines() if line.startswith("| II —")]
    assert table_ii
    assert "Volume 0" in table_ii[0] or "SO(3)" in table_ii[0] or "rigid-body" in table_ii[0]


def test_5604_roadmap_control_and_cross_volume_paths_mention_volume0() -> None:
    text = _read(ROADMAP)
    control_block = text.split("### Control Theory and Robotics")[1].split("###")[0]
    cross_block = text.split("### Cross-Volume Study")[1].split("##")[0]
    assert "Volume 0" in control_block or "Mathematical Primer" in control_block
    assert "Volume 0" in cross_block


def test_5604_vol0_ch02_stability_observability_use_quarto_equation_labels() -> None:
    text = _read(VOL0_CH02)
    required = {
        "eq-state-jordan-example",
        "eq-state-pbh",
        "eq-observability-matrix",
    }
    found = set(QUARTO_EQ_LABEL.findall(text))
    missing = required - found
    assert not missing, f"Missing Quarto equation labels in ch02: {missing}"
    assert "[]{#eq-state_pbh}" not in text
    assert "[]{#eq-observability_matrix}" not in text


def test_5604_vol0_ch02_stability_theorem_is_numbered_callout() -> None:
    text = _read(VOL0_CH02)
    assert "::: {#thm-stability-classification}" in text
    chapter_one = _read(VOL0_CH01)
    assert "vol0_ch02_state_space.html#thm-stability-classification" in chapter_one
    assert "@thm-stability-classification" not in chapter_one


def test_5604_vol0_ch02_references_resolved_equations_in_prose() -> None:
    text = _read(VOL0_CH02)
    assert "@eq-state-pbh" in text
    assert "@eq-observability-matrix" in text


def test_5604_vol0_ch01_prose_worked_rank_eigen_svd_examples() -> None:
    text = _read(VOL0_CH01)
    assert "Worked Examples: Rank, Spectrum, and SVD" in text
    assert r"\operatorname{rank}M=2" in text
    assert r"(\lambda+2)(\lambda+3)" in text
    assert r"(1+\sqrt5)/2" in text


@pytest.mark.parametrize(
    "rel,forbidden_span",
    [
        (VOL0_CH02, "[]{#eq-state_pbh}"),
        (VOL0_CH02, "[]{#thm-stability}"),
    ],
)
def test_5604_vol0_no_stray_empty_span_anchors(rel: Path, forbidden_span: str) -> None:
    assert forbidden_span not in _read(rel)


def test_5604_volume_i_chapter_prose_uses_html_links_not_bare_numbers() -> None:
    paths = [
        GOM_QUARTO / "ch02_variational.qmd",
        GOM_QUARTO / "ch03_superposition.qmd",
        GOM_QUARTO / "ch04_contraction.qmd",
        GOM_QUARTO / "ch06_duality.qmd",
        GOM_QUARTO / "ch08_applications.qmd",
    ]
    required_links = {
        "ch02_variational.qmd": ("ch01_foundations.html", "ch03_superposition.html"),
        "ch03_superposition.qmd": ("ch01_foundations.html", "ch02_variational.html"),
        "ch04_contraction.qmd": ("ch02_variational.html", "ch03_superposition.html"),
        "ch06_duality.qmd": ("ch05_optimal_control.html",),
        "ch08_applications.qmd": ("ch07_counterfactuals.html",),
    }
    forbidden_phrases = (
        "used in Chapters 1",
        "in Chapter 1;",
        "in Chapter 2 equals",
        "in Chapters 2 and 3",
        "called $W$ in Chapter 3.",
        "Chapter 5 instead",
        "see Chapter 7 definition",
        "ledgers (Chapter 3b)",
    )
    for path in paths:
        text = _read(path)
        for phrase in forbidden_phrases:
            assert phrase not in text, f"{path.name} still contains {phrase!r}"
        for link in required_links[path.name]:
            assert link in text, f"{path.name} should link to {link}"


def test_5604_vol0_ch04_euler_and_quaternion_labels_use_quarto_equation_ids() -> None:
    text = _read(VOL0_CH04)
    required = {
        "eq-euler-zyx",
        "eq-euler-zyx-full",
        "eq-euler-spatial-rate-map",
        "eq-hamilton-product",
        "eq-slerp",
    }
    found = set(QUARTO_EQ_LABEL.findall(text))
    missing = required - found
    assert not missing, f"Missing Quarto equation labels in ch04: {missing}"
    assert "@eq-euler-zyx" in text
    assert "@eq-euler-spatial-rate-map" in text
    assert "[]{#eq-euler_zyx}" not in text
    assert "[]{#eq-hamilton_product}" not in text
    assert "eq:hamilton_product" not in text


@pytest.mark.integration
def test_5604_positive_metric_certificate_is_present_in_both_book_formats() -> None:
    base = REPO_ROOT / "articles/The_Geometry_of_Motion"
    web = _read(base / "quarto/ch04_contraction.qmd")
    manuscript = _read(base / "Volume_I/chapters/ch04_contraction.tex")
    heading = "Worked Example: A State-Dependent Metric"
    for text in (web, manuscript):
        assert heading in text
        assert r"\dot M+2MA=-2M" in text
    assert "$$ {#eq-ch4-pullback-certificate}" in web
    assert "@sec-ch4-pullback-certificate" in web
    assert r"\label{sec:ch4-pullback-certificate}" in manuscript
    assert r"\ref{sec:ch4-pullback-certificate}" in manuscript


QUATERNION_DEMO = REPO_ROOT / "articles/The_Geometry_of_Motion/Volume_0/code/quaternion_demo.py"
NUMBERED_MATRIX_DISPLAY = "eq-quat-to-matrix"


def test_5604_vol0_ch04_embedded_quaternion_demo_matches_source_file() -> None:
    """The listing typeset in the chapter must be byte-identical to the tested file."""
    if not QUATERNION_DEMO.is_file():
        raise AssertionError(f"quaternion demo missing: {QUATERNION_DEMO}")
    match = re.search(r"```python\n(\"\"\"Quaternion operations.*?)\n```", _read(VOL0_CH04), re.S)
    assert match, "quaternion demo listing missing from vol0 ch04"
    assert match.group(1) + "\n" == QUATERNION_DEMO.read_bytes().decode("utf-8")


def test_5604_vol0_ch04_demo_cites_numbered_matrix_display() -> None:
    """The demo names the numbered matrix display, not the old unnumbered token."""
    if not QUATERNION_DEMO.is_file():
        raise AssertionError(f"quaternion demo missing: {QUATERNION_DEMO}")
    demo = QUATERNION_DEMO.read_text(encoding="utf-8")
    if "eq:quat_to_matrix" in demo:
        raise AssertionError("demo still cites the unnumbered token eq:quat_to_matrix")
    if NUMBERED_MATRIX_DISPLAY not in demo:
        raise AssertionError(f"demo must cite {NUMBERED_MATRIX_DISPLAY}")
    if f"$$ {{#{NUMBERED_MATRIX_DISPLAY}}}" not in _read(VOL0_CH04):
        raise AssertionError("chapter 4 does not number the quaternion matrix display")


FULLY_LABELLED_VOL0_CHAPTERS = (
    "vol0_ch03_configuration.qmd",
    "vol0_ch04_rotations_se3.qmd",
    "vol0_ch05_screw_axes.qmd",
    "vol0_ch06_exponential_coordinates.qmd",
)
PROSE_EQ_REF = re.compile(r"@(eq-[A-Za-z0-9_:-]*[A-Za-z0-9])")


@pytest.mark.parametrize("name", FULLY_LABELLED_VOL0_CHAPTERS)
def test_5604_vol0_chapter_has_no_unnumbered_equation_spans(name: str) -> None:
    """Every equation anchor is a numbered Quarto label, not a bare HTML span (gom-a F7)."""
    text = _read(GOM_QUARTO / name)
    spans = EMPTY_SPAN_EQ.findall(text)
    assert not spans, f"{name} still has unnumbered equation spans: {spans}"
    labels = QUARTO_EQ_LABEL.findall(text)
    assert labels, f"{name} has no numbered equation labels"
    assert all("_" not in label for label in labels), f"{name} labels must use hyphens"


@pytest.mark.parametrize("name", FULLY_LABELLED_VOL0_CHAPTERS)
def test_5604_vol0_chapter_prose_cites_its_own_numbered_equations(name: str) -> None:
    """Prose must cite equations by resolvable reference, and every reference must resolve."""
    text = _read(GOM_QUARTO / name)
    labels = set(QUARTO_EQ_LABEL.findall(text))
    refs = set(PROSE_EQ_REF.findall(text))
    assert refs, f"{name} never cites a numbered equation with @eq-"
    unresolved = refs - labels
    assert not unresolved, f"{name} cites equations it does not define: {unresolved}"


def test_5604_vol0_numbered_equation_labels_are_unique_across_volume() -> None:
    """Quarto book cross-references require each eq- id to be unique across chapters."""
    seen: dict[str, str] = {}
    duplicates = []
    for path in sorted(GOM_QUARTO.glob("vol0_ch*.qmd")):
        text = _read(path)
        for label in QUARTO_EQ_LABEL.findall(text) + EMPTY_SPAN_EQ.findall(text):
            if label in seen and seen[label] != path.name:
                duplicates.append((label, seen[label], path.name))
            seen.setdefault(label, path.name)
    assert not duplicates, f"duplicate equation ids across Volume 0: {duplicates}"
