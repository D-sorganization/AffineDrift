"""Contracts for the wrist universal-joint numerical companion integration (#6084).

Covers: shipped sweep figures, insertion-anchor ordering, figure-path rewrite to
content/wrist-as-universal-joint/, the ZTCF regime-bounds subsection, the
panel presentational guards, and the verified primary-citation ledger fixes
(Nesbit PMID 24627665, Sweeney 2012 ISBS in place of the 2013 club-head paper).
"""

from __future__ import annotations

import fnmatch
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "articles" / "wrist-universal-joint.qmd"
CONTENT_DIR = ROOT / "content" / "wrist-as-universal-joint"
BIB_JSON = ROOT / "data" / "bibliography.json"
BIB_FILE = ROOT / "references" / "affine-drift.bib"
EXEMPTIONS = ROOT / "evidence" / "projections" / "figure_exemptions.json"

COMPANION_FIGURES = (
    "fig_pin_triad.png",
    "fig_scaling_laws.png",
    "fig_dynamics_and_ledger.png",
    "fig_ztcf_golf_comparison.png",
)

GRAVITY_M_S2 = 9.81  # standard gravitational acceleration, m/s^2
# data/agent/symbol_registry.json rule gravity-g: bare g is reserved for g(q).
SCALAR_GRAVITY = re.compile(r"(?<![A-Za-z_\\])g\s*=\s*9\.8(?:1|0665)?")


def _article_text() -> str:
    return ARTICLE.read_text(encoding="utf-8")


@pytest.mark.content_lint
@pytest.mark.parametrize("figure", COMPANION_FIGURES)
def test_companion_figure_ships_in_content_dir(figure: str) -> None:
    path = CONTENT_DIR / figure
    assert path.is_file(), f"missing companion figure: {path}"
    assert path.stat().st_size > 10_000, f"{figure} looks truncated or placeholder-sized"


@pytest.mark.content_lint
@pytest.mark.parametrize("figure", COMPANION_FIGURES)
def test_companion_figure_has_projection_exemption(figure: str) -> None:
    data = json.loads(EXEMPTIONS.read_text(encoding="utf-8"))
    relative = f"content/wrist-as-universal-joint/{figure}"
    covered = any(
        pattern.count("/") == relative.count("/") and fnmatch.fnmatch(relative, pattern)
        for pattern in (entry.get("pattern", "") for entry in data["exemptions"])
    )
    assert covered, f"{relative} needs an entry in figure_exemptions.json (#5421)"


@pytest.mark.content_lint
def test_companion_section_sits_between_jig_and_cardan() -> None:
    text = _article_text()
    jig = text.index("### Physical Demonstration of Constraint Torque Generation")
    companion = text.index("### Can a Zero-Work Joint Torque Turn the Swing Plane?")
    cardan = text.index("## The Cardan Driveshaft Analogy")
    assert jig < companion < cardan, "companion must follow the jig section, before Cardan"


@pytest.mark.content_lint
def test_companion_figures_use_content_paths_not_sweep_dir() -> None:
    text = _article_text()
    for figure in COMPANION_FIGURES:
        assert f"(../content/wrist-as-universal-joint/{figure})" in text, figure
    assert "ujoint_pendulum_sweep/" not in text, "draft-local figure path leaked into the article"


@pytest.mark.content_lint
def test_companion_figures_carry_alt_text() -> None:
    text = _article_text()
    for figure in COMPANION_FIGURES:
        line = next(line for line in text.splitlines() if figure in line)
        assert '{fig-alt="' in line, f"{figure} lacks a fig-alt description"


@pytest.mark.content_lint
def test_ztcf_regime_bounds_subsection_present() -> None:
    text = _article_text()
    assert "#### Zero-Torque Counterfactual Regime Bounds" in text
    companion = text[text.index("### Can a Zero-Work Joint Torque") :]
    assert "projected grip moment" in companion
    assert "model sensitivity" in companion, "ZTCF numbers must be framed as regime bounds"
    assert "(zero-torque-counterfactual.html)" in companion


@pytest.mark.content_lint
def test_companion_states_scalar_gravity_as_g0() -> None:
    """NOTATION.md reserves bare g for g(q), so the sweep parameter is g_0."""
    text = _article_text()
    offenders = [
        f"line {index}: {line.strip()}"
        for index, line in enumerate(text.splitlines(), start=1)
        if SCALAR_GRAVITY.search(line)
    ]
    assert not offenders, f"bare g used for scalar gravitational acceleration: {offenders}"
    assert (
        f"g_0 = {GRAVITY_M_S2}" in text
    ), "the scalar gravitational acceleration must appear as g_0"


@pytest.mark.content_lint
def test_presentational_guards_applied() -> None:
    text = _article_text()
    assert "kinematic reduction" in text, "wrist UJ must be framed as a reduction, not anatomy"
    assert "migrating" in text and "skew" in text, "axes must be qualified as migrating and skew"
    assert "dart-thrower's arc" in text, "DTM absorbed as the rotated-axes case"
    assert "zero work, not control-independence" in text, "lambda must never be control-independent"
    assert "without independent published sourcing" in text, "forced-spin/slender-rod labeling"


@pytest.mark.content_lint
def test_sweeney_2012_cited_for_two_axis_wrist_motion() -> None:
    text = _article_text()
    assert "Sweeney et al., 2012" in text
    assert "https://ojs.ub.uni-konstanz.de/cpa/article/view/5195/4770" in text


@pytest.mark.content_lint
def test_nesbit_cited_with_verified_pmids() -> None:
    text = _article_text()
    assert "https://pubmed.ncbi.nlm.nih.gov/24627665/" in text
    assert "24453479" not in text, "wrong PMID (2014 acromegaly paper) must not appear"


@pytest.mark.content_lint
def test_article_has_no_qmd_extension_internal_links() -> None:
    text = _article_text()
    offenders = re.findall(r"\]\((?!https?:|#)[^)]*\.qmd[^)]*\)", text)
    assert not offenders, f"site gate rejects .qmd-extension links: {offenders}"


@pytest.mark.content_lint
def test_bibliography_ledger_has_sweeney_2012_not_2013() -> None:
    entries = json.loads(BIB_JSON.read_text(encoding="utf-8"))
    by_id = {entry["id"]: entry for entry in entries}
    assert "sweeney2012wrist" in by_id, "sweeney2012wrist (ISBS 2012) must be registered"
    assert "sweeney2013influence" not in by_id, "2013 club-head paper is not a wrist citation"
    sweeney = by_id["sweeney2012wrist"]
    assert "ISBS" in sweeney["venue"]
    assert sweeney["year"] == 2012
    assert sweeney["pages"] == "92--95"
    assert sweeney["url"].startswith("https://")


@pytest.mark.content_lint
def test_bibliography_ledger_nesbit_identifiers_corrected() -> None:
    raw = BIB_JSON.read_text(encoding="utf-8")
    assert "24453479" not in raw, "wrong PMID must not appear in the bibliography ledger"
    entries = json.loads(raw)
    nesbit = next(entry for entry in entries if entry["id"] == "nesbit2005three")
    assert nesbit["pages"] == "499--519"
    assert nesbit["volume"] == "4"
    assert "PMC3899667" in nesbit["url"]
    assert "24627665" in nesbit["note"]


@pytest.mark.content_lint
def test_generated_bib_carries_verified_entries() -> None:
    bib = BIB_FILE.read_text(encoding="utf-8")
    assert "@inproceedings{sweeney2012wrist," in bib
    assert "24627665" in bib
    assert "24453479" not in bib
