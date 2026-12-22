"""Tests for Core Theory static figure generation and article embedding."""

from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path

import pytest
from packaging.version import Version

from scripts import build_core_theory_figures
from scripts.core_theory_figure_provenance_data import pinned_figures

ISSUE_5590_PINNED_FIGURES = pinned_figures()

REPO_ROOT = Path(__file__).resolve().parent.parent
FIGURES_DIR = REPO_ROOT / "articles/figures/core_theory"
REQUIREMENTS_PATH = REPO_ROOT / "requirements.txt"
PYPROJECT_PATH = REPO_ROOT / "pyproject.toml"


def _figure_embed_pattern(fig_name: str) -> re.Pattern[str]:
    escaped = re.escape(fig_name)
    return re.compile(
        rf"!\[([^\]]+)\]\([^\)]*{escaped}[^\)]*\)"
        rf"(?:\{{[^\}}]*fig-alt=\"(?P<alt>[^\"]+)\"[^\}}]*\}})?",
        re.DOTALL,
    )


def _iter_article_embeds(fig_name: str) -> list[tuple[str, str, str]]:
    """Return (article_path, caption, fig_alt) for every Quarto embed of one SVG."""
    pattern = _figure_embed_pattern(fig_name)
    embeds: list[tuple[str, str, str]] = []
    articles_dir = REPO_ROOT / "articles"
    for article_path in sorted(articles_dir.rglob("*.qmd")):
        content = article_path.read_text(encoding="utf-8")
        for match in pattern.finditer(content):
            rel = article_path.relative_to(REPO_ROOT).as_posix()
            embeds.append((rel, match.group(1), (match.group("alt") or "")))
    return embeds


def _declares_pin_provenance(caption: str, alt_text: str, pin_path: str) -> bool:
    wording = f"{caption} {alt_text}".lower()
    return pin_path.lower() in wording


def _declares_schematic_label(caption: str, alt_text: str) -> bool:
    return "schematic" in caption.lower() and "schematic" in alt_text.lower()


ARTICLE_FIGURE_MAP = {
    "articles/drift-control-ratio.qmd": [
        "fig_dcr_vector_decomposition.svg",
        "fig_dcr_swing_phases.svg",
        "fig_dcr_reachability_tubes.svg",
    ],
    "articles/zero-torque-counterfactual.qmd": [
        "fig_ztcf_trajectory_divergence.svg",
        "fig_ztcf_clubhead_speed_loss.svg",
        "fig_ztcf_passive_dynamics_attribution.svg",
    ],
    "articles/superposition.qmd": [
        "fig_superposition_decomposition.svg",
        "fig_superposition_modal_response.svg",
        "fig_superposition_breakdown_boundary.svg",
    ],
}


def test_all_expected_figures_exist_and_within_budget() -> None:
    """All 9 core theory figures must exist and remain well under the 500 KB budget."""
    assert FIGURES_DIR.is_dir(), f"Missing directory: {FIGURES_DIR}"

    for fig_name in build_core_theory_figures.FIGURE_NAMES:
        fig_path = FIGURES_DIR / fig_name
        assert fig_path.is_file(), f"Missing figure file: {fig_path}"
        size = fig_path.stat().st_size
        assert size > 0, f"Figure is empty: {fig_path}"
        # Assert within 500 KB budget (and specifically < 150 KB for our clean SVGs)
        assert size < 500 * 1024, f"Figure exceeds 500KB budget ({size} bytes): {fig_path}"
        assert size < 150 * 1024, f"SVG unexpectedly large ({size} bytes): {fig_path}"

        # Verify basic SVG structure
        content = fig_path.read_text(encoding="utf-8")
        assert "<svg" in content, f"Invalid SVG root tag in {fig_path}"
        assert "</svg>" in content, f"Missing closing </svg> tag in {fig_path}"


def test_build_core_theory_figures_check_passes() -> None:
    """The --check validation function must return True for the generated figures."""
    assert build_core_theory_figures.check_figures(FIGURES_DIR) is True


def test_committed_figures_are_fresh() -> None:
    """Every committed SVG must still match what its generator draws."""
    assert build_core_theory_figures.check_figures_fresh(FIGURES_DIR) == []


def _copy_figures(target: Path) -> Path:
    """Copy the nine committed SVGs into ``target`` and return a hand-edited one."""
    for fig_name in build_core_theory_figures.FIGURE_NAMES:
        (target / fig_name).write_bytes((FIGURES_DIR / fig_name).read_bytes())
    edited_path = target / "fig_superposition_breakdown_boundary.svg"
    text = edited_path.read_text(encoding="utf-8")
    edited, substitutions = re.subn(
        r'(<path d="M )(\d+(?:\.\d+)?)',
        lambda match: f"{match.group(1)}{float(match.group(2)) + 5.0}",
        text,
        count=1,
    )
    assert substitutions == 1 and edited != text
    edited_path.write_text(edited, encoding="utf-8")
    return edited_path


def test_freshness_check_detects_a_hand_edited_svg(tmp_path: Path) -> None:
    """Changing a committed path coordinate without changing the generator is stale."""
    edited_path = _copy_figures(tmp_path)
    errors = build_core_theory_figures.check_figures_fresh(tmp_path)
    assert len(errors) == 1, errors
    assert edited_path.name in errors[0]


@pytest.mark.parametrize(
    "pattern,replacement",
    [
        pytest.param(r"(<text\b[^>]*>)[^<]+(</text>)", r"\g<1>999\g<2>", id="text-content"),
        pytest.param(r'(<use\b[^>]*? x=")[\d.]+', r"\g<1>40", id="marker-moved"),
        pytest.param(r"<use\b[^>]*/>", "", id="marker-removed"),
        pytest.param(r'(<path id="m[^>]*? d="M )[\d.-]+', r"\g<1>40", id="marker-shape"),
        pytest.param(r'(<g id="legend_1">.*?<path d="M )[\d.]+', r"\g<1>40", id="legend-geometry"),
    ],
)
def test_freshness_check_detects_edits_beyond_data_paths(
    tmp_path: Path, pattern: str, replacement: str
) -> None:
    """Labels, markers and legends are part of the figure, so editing them is stale."""
    name = "fig_ztcf_clubhead_speed_loss.svg"
    text = (FIGURES_DIR / name).read_text(encoding="utf-8")
    edited, substitutions = re.subn(pattern, replacement, text, count=1, flags=re.DOTALL)
    assert substitutions == 1 and edited != text
    canonical = build_core_theory_figures._canonical_svg
    assert canonical(edited) != canonical(text)


def test_check_mode_exits_nonzero_on_a_stale_figure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``--check`` is a gate: stale content must exit non-zero, a clean tree zero."""
    _copy_figures(tmp_path)
    monkeypatch.setattr(
        sys, "argv", ["build_core_theory_figures", "--check", "--output-dir", str(tmp_path)]
    )
    assert build_core_theory_figures.main() == 1


def test_check_mode_exits_zero_on_a_clean_tree(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        sys, "argv", ["build_core_theory_figures", "--check", "--output-dir", str(FIGURES_DIR)]
    )
    assert build_core_theory_figures.main() == 0


def _requirement_pin(name: str) -> str:
    """Return the exact version ``name`` is pinned to in requirements.txt."""
    for line in REQUIREMENTS_PATH.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(rf"{re.escape(name)}\s*==\s*([^\s;#]+)", line.strip())
        if match:
            return str(match.group(1))
    raise AssertionError(f"{name} is not exactly pinned in requirements.txt")


def _pyproject_requirement(name: str) -> str:
    """Return the dependency specifier ``name`` is declared with in pyproject.toml."""
    project = tomllib.loads(PYPROJECT_PATH.read_text(encoding="utf-8"))["project"]
    for entry in project["dependencies"]:
        if re.match(rf"{re.escape(name)}\s*(?:[<>=!~]|$)", entry):
            return entry
    raise AssertionError(f"{name} is not declared in pyproject.toml")


def test_supported_matplotlib_matches_the_requirements_pin() -> None:
    """The gate's declared build is the one requirements.txt installs, so the two cannot drift."""
    assert build_core_theory_figures.SUPPORTED_MATPLOTLIB == _requirement_pin("matplotlib")


def test_pyproject_matplotlib_floor_admits_no_older_build_than_the_pin() -> None:
    """A floor below the pinned build lets pip install a matplotlib the gate cannot compare."""
    entry = _pyproject_requirement("matplotlib")
    floors = [Version(value) for value in re.findall(r">=\s*([0-9][0-9A-Za-z.]*)", entry)]
    assert floors, f"pyproject declares no lower bound for matplotlib: {entry}"
    pinned = Version(_requirement_pin("matplotlib"))
    assert min(floors) >= pinned, (
        f"pyproject floor {min(floors)} admits matplotlib builds older than the pinned {pinned}; "
        "the figure freshness gate is only reproducible at the pinned build"
    )


def test_freshness_check_explains_an_unsupported_matplotlib_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """On another matplotlib the differences are attributed to the build before the figures."""
    edited_path = _copy_figures(tmp_path)
    monkeypatch.setattr(
        build_core_theory_figures, "_matplotlib_version", lambda: "3.10.9", raising=False
    )
    errors = build_core_theory_figures.check_figures_fresh(tmp_path)
    assert errors, "a hand-edited figure must still be reported on an unsupported build"
    assert errors[0].startswith("Unsupported matplotlib 3.10.9"), errors
    assert any(edited_path.name in error for error in errors[1:]), errors


@pytest.mark.parametrize("article_rel_path,expected_figures", list(ARTICLE_FIGURE_MAP.items()))
def test_articles_reference_at_least_three_figures(
    article_rel_path: str,
    expected_figures: list[str],
) -> None:
    """Each core theory article must reference at least 3 distinct figures."""
    article_path = REPO_ROOT / article_rel_path
    assert article_path.is_file(), f"Article missing: {article_path}"
    content = article_path.read_text(encoding="utf-8")

    for fig_name in expected_figures:
        assert fig_name in content, f"Article {article_rel_path} does not reference {fig_name}"

    # Verify at least 3 figure references exist in total
    total_fig_refs = [fig for fig in build_core_theory_figures.FIGURE_NAMES if fig in content]
    assert (
        len(total_fig_refs) >= 3
    ), f"Expected >= 3 figures in {article_rel_path}, found {len(total_fig_refs)}"


@pytest.mark.parametrize("article_rel_path,expected_figures", list(ARTICLE_FIGURE_MAP.items()))
def test_figures_have_accessible_alt_text_and_captions(
    article_rel_path: str,
    expected_figures: list[str],
) -> None:
    """All figures must include non-empty captions and accessible fig-alt descriptions."""
    article_path = REPO_ROOT / article_rel_path
    content = article_path.read_text(encoding="utf-8")

    for fig_name in expected_figures:
        # Pattern matching: ![Caption](...fig_name...){...fig-alt="..."...}
        # or <img ... src="...fig_name..." alt="..." ...>
        escaped_name = re.escape(fig_name)
        md_pattern = re.compile(
            r"!\[([^\]]+)\]\([^\)]*" + escaped_name + r"[^\)]*\)\{[^\}]*fig-alt=\"([^\"]+)\"",
            re.DOTALL,
        )
        html_pattern = re.compile(
            r"<img[^>]*src=\"[^\"]*" + escaped_name + r"\"[^>]*alt=\"([^\"]+)\"",
            re.DOTALL,
        )

        md_match = md_pattern.search(content)
        html_match = html_pattern.search(content)

        assert (
            md_match is not None or html_match is not None
        ), f"Figure {fig_name} in {article_rel_path} lacks proper caption or fig-alt attribute."

        if md_match:
            caption, alt_text = md_match.groups()
            assert len(caption.strip()) > 10, f"Caption too short for {fig_name}"
            assert len(alt_text.strip()) > 20, f"fig-alt too short for {fig_name}"
        elif html_match:
            alt_text = html_match.group(1)
            assert len(alt_text.strip()) > 20, f"alt text too short for {fig_name}"


def test_issue_5590_pin_records_exist_on_disk() -> None:
    """Pinned core-theory figure runs referenced in articles must be committed."""
    for pin_rel in set(ISSUE_5590_PINNED_FIGURES.values()):
        pin_path = REPO_ROOT / pin_rel
        assert pin_path.is_file(), f"Missing provenance record: {pin_rel}"
        assert pin_path.suffix == ".json", pin_rel


@pytest.mark.parametrize("fig_name,pin_path", list(ISSUE_5590_PINNED_FIGURES.items()))
def test_issue_5590_figure_embeds_declare_pin_provenance(fig_name: str, pin_path: str) -> None:
    """Each #5590 figure embed must cite its pin or be explicitly labelled schematic."""
    embeds = _iter_article_embeds(fig_name)
    assert embeds, f"No Quarto embed found for {fig_name}"
    for article, caption, alt_text in embeds:
        has_pin = _declares_pin_provenance(caption, alt_text, pin_path)
        has_schematic = _declares_schematic_label(caption, alt_text)
        assert has_pin or has_schematic, (
            f"{fig_name} in {article} must cite {pin_path} in caption or fig-alt, "
            "or declare schematic in both caption and fig-alt"
        )


_UD_REPLACEMENT = (
    "Replace with a pinned UpstreamDrift simulation output and provenance record "
    "once an admitted two-handed export exists."
)


@pytest.mark.parametrize("fig_name", list(ISSUE_5590_PINNED_FIGURES))
def test_issue_5590_simulation_embeds_name_the_upstream_replacement(fig_name: str) -> None:
    """Local integrations stay labelled as such until an admitted UD export exists."""
    embeds = _iter_article_embeds(fig_name)
    assert embeds, fig_name
    for article, _caption, alt_text in embeds:
        assert _UD_REPLACEMENT in alt_text, f"{fig_name} in {article} alt lacks the UD replacement"
        assert (
            "not simulation output" not in alt_text.lower()
        ), f"{fig_name} in {article} is integrator output; do not call it a non-simulation"


def test_ztcf_path_title_is_teaching_model_not_a_false_schematic() -> None:
    """The committed path figure must not call an RK4 trace a schematic."""
    title = "Teaching-Model ZTCF Branch Paths, Not an UpstreamDrift Export"
    svg = (FIGURES_DIR / "fig_ztcf_trajectory_divergence.svg").read_text(encoding="utf-8")
    source = (REPO_ROOT / "scripts/core_theory_figures/ztcf.py").read_text(encoding="utf-8")
    assert title in svg
    assert title in source
    assert "Schematic: ZTCF" not in svg


def test_canonical_svg_refuses_entity_declarations() -> None:
    from defusedxml import EntitiesForbidden

    from scripts.build_core_theory_figures import _canonical_svg

    hostile = '<!DOCTYPE svg [<!ENTITY a "aa">]><svg>&a;</svg>'
    with pytest.raises(EntitiesForbidden):
        _canonical_svg(hostile)
