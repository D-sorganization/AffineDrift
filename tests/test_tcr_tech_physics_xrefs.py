"""Regression tests for PR #5931 / Wave B (#5932): ST-02/03/04/06, TP-02/03, INT-02/03."""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np
import pytest

from src.affine_control.programming_companion.catalog_generator import CatalogGenerator

ROOT = Path(__file__).resolve().parents[1]
PHYSICS_MODELS = ROOT / "articles/upstreamdrift-physics-models.qmd"
VALIDATION_ROADMAP = ROOT / "pages/validation-roadmap.qmd"
SCOPE_AND_LIMITS = ROOT / "pages/scope-and-limits.qmd"
CAPTURE_PIPELINE = ROOT / "pages/upstreamdrift-capture-to-model-pipeline.qmd"
NULL_SPACE_ARTICLE = ROOT / "articles/after-one-solution-null-space-exploration.qmd"
PROGRAMMING_INDEX = ROOT / "models/programming/index.qmd"
PROGRAMMING_PROGRAMS = ROOT / "models/programming/programs.qmd"
TOOLS_PAGE = ROOT / "repositories/tools.qmd"
FIXTURE_MANIFEST = ROOT / "tests/fixtures/companion/manifest_v1_0_0_authoritative.json"


def _balanced_tex_braces(expr: str) -> bool:
    depth, escaped = 0, False
    for ch in expr:
        if escaped:
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
    return depth == 0


@pytest.mark.unit
def test_st02_gear_effect_dimensional_analysis_and_doc() -> None:
    """ST-02: rad/m^2 * m * (m/s) == rad/s, and article declares 350/150 in rad m^-2."""
    dims = [(0, 0, 0), (0, 1, 0), (0, 1, -1), (1, -2, 0)]  # (rad, m, s)
    assert tuple(sum(x) for x in zip(*dims, strict=True)) == (1, 0, -1)
    wrong = [(0, 0, 0), (0, 1, 0), (0, 1, -1), (1, 0, -1)]
    assert tuple(sum(x) for x in zip(*wrong, strict=True)) == (1, 2, -2)

    text = PHYSICS_MODELS.read_text(encoding="utf-8")
    assert re.search(r"350\s*\\\s*\\mathrm\{rad\\,s\^\{-1\}\}", text) is None
    assert re.search(r"150\s*\\\s*\\mathrm\{rad\\,s\^\{-1\}\}", text) is None
    assert re.search(r"350[^\n]*rad[^\n]*m\^\{-2\}", text) is not None
    assert re.search(r"150[^\n]*rad[^\n]*m\^\{-2\}", text) is not None


@pytest.mark.unit
def test_st04_stimpmeter_equation_has_balanced_tex_braces() -> None:
    """ST-04: Stimpmeter display equation must have balanced TeX braces."""
    text = PHYSICS_MODELS.read_text(encoding="utf-8")
    match = re.search(r"### Stimpmeter Ramp Release.*?\$\$(.*?)\$\$", text, flags=re.DOTALL)
    assert match is not None
    eq = match.group(1)
    assert _balanced_tex_braces(eq), f"Unbalanced TeX braces: {eq!r}"
    assert r"\frac{2}{5}(R/r_{\mathrm{eff}})^2}}}" not in eq


@pytest.mark.unit
def test_st03_grip_wrench_threshold_units_and_doc() -> None:
    """ST-03: Unscaled [N, N*L] norm scales ~100x under m->mm; roadmap uses resultant force."""
    assert math.hypot(100.0, 10_000.0) / math.hypot(100.0, 10.0) > 99.0

    text = VALIDATION_ROADMAP.read_text(encoding="utf-8")
    assert "resultant wrench magnitude" not in text.lower()
    grip_row = next(line for line in text.splitlines() if "Grip Wrench Nullspace" in line)
    assert r"F_{\mathrm{res}}" in grip_row
    assert "reference point" in grip_row.lower() and "frame" in grip_row.lower()
    assert "pure squeeze" in grip_row.lower() or "near-zero" in grip_row.lower()

    passive_row = next(line for line in text.splitlines() if "Passive Torque Leakage" in line)
    assert "relative" in passive_row.lower() and "/" in passive_row


@pytest.mark.unit
def test_st06_nonlinear_chart_counterexample_and_doc() -> None:
    """ST-06: z=q^2 breaks M-weighted drift invariance; scope-and-limits qualifies weighting."""
    q, q_dot, m_q = 1.0, 1.0, 1.0
    norm_q = math.sqrt(m_q * 0.0**2)
    m_z, a_drift_z = m_q / (2.0 * q) ** 2, 2.0 * q_dot**2
    norm_z = math.sqrt(m_z * a_drift_z**2)
    assert norm_q == pytest.approx(0.0) and norm_z == pytest.approx(1.0)

    text = SCOPE_AND_LIMITS.read_text(encoding="utf-8")
    assert "unless weighted or written covariantly" not in text
    assert "mass-metric weighting alone" in text.lower()
    assert "covariant" in text.lower() and "drift-control-ratio.html" in text


@pytest.mark.unit
@pytest.mark.parametrize("weight", [1.0, 100.0])
def test_tp02_finite_weight_reserve_counterexample(weight: float) -> None:
    """TP-02: J(a) = a^2 + w*(tau-a)^2 yields r* = tau/(1+w) > 0 when r=0 is feasible."""
    tau = 0.5
    a_star = weight * tau / (1.0 + weight)
    r_star = tau - a_star
    assert 0.0 <= a_star <= 1.0 and r_star == pytest.approx(tau / (1.0 + weight))
    assert r_star > 0.0 and (a_star**2 + weight * r_star**2) < tau**2


@pytest.mark.unit
def test_tp02_capture_pipeline_doc() -> None:
    """TP-02: Capture pipeline describes finite-weight penalized residual, not infeasibility."""
    flat = " ".join(CAPTURE_PIPELINE.read_text(encoding="utf-8").split())
    assert "their RMS measures what muscles cannot reproduce" not in flat
    assert "100" in flat and "tradeoff" in flat.lower()
    assert "feasibility" in flat.lower() and "lexicographic" in flat.lower()


@pytest.mark.unit
def test_tp03_anisotropic_scaling_and_doc() -> None:
    """TP-03: Separate physical N, normalized Z of ker(AD), and scaled N_s = D Z."""
    a_mat, s_x, c_vec = np.array([[1.0, 0.0]]), np.array([1.0, 0.1]), np.array([0.0, 1.0])
    d_mat = np.diag(s_x)
    n_phys = np.array([[0.0], [1.0]])
    z_norm = np.array([[0.0], [1.0]])
    n_scaled = d_mat @ z_norm
    assert np.allclose(a_mat @ n_phys, 0.0) and np.allclose((a_mat @ d_mat) @ z_norm, 0.0)

    # Reusing physical N with ||s_x * c|| exceeds 1; Z / N_s stays in [0, 1]
    assert float(np.linalg.norm(n_phys.T @ c_vec) / np.linalg.norm(s_x * c_vec)) == pytest.approx(
        10.0
    )
    rho = float(np.linalg.norm(z_norm.T @ (d_mat.T @ c_vec)) / np.linalg.norm(d_mat.T @ c_vec))
    assert 0.0 <= rho <= 1.0 and rho == pytest.approx(1.0)
    assert float(np.linalg.norm(n_scaled.T @ c_vec) / np.linalg.norm(s_x * c_vec)) == pytest.approx(
        rho
    )

    # Substituting N_s with physical R=1 understates actual variation 1.0; matched radii hold
    x_delta = np.array([0.0, 1.0])
    actual = abs(float(c_vec @ x_delta))
    r_phys, r_norm = float(np.linalg.norm(x_delta)), float(
        np.linalg.norm(np.linalg.inv(d_mat) @ x_delta)
    )
    bad_bound = float(np.linalg.norm(n_scaled.T @ c_vec)) * r_phys
    assert bad_bound == pytest.approx(0.1) and bad_bound < actual
    assert float(np.linalg.norm(n_phys.T @ c_vec)) * r_phys == pytest.approx(actual)
    assert float(np.linalg.norm(n_scaled.T @ c_vec)) * r_norm == pytest.approx(actual)

    text = NULL_SPACE_ARTICLE.read_text(encoding="utf-8")
    assert "The basis $N$ already carries `variable_scale`" not in text
    assert r"\rho=\frac{\lVert N^\top c\rVert}{\lVert s_x\odot c\rVert}" not in text
    assert r"Z^\top D^\top c" in text and r"N_s=DZ" in text
    assert r"\ker(AD)" in text and "c=0" in text


@pytest.mark.unit
def test_int02_programming_index_digests_not_signatures() -> None:
    """INT-02: SHA-256 digests are not called signatures in index.qmd or CatalogGenerator."""
    manifest = json.loads(FIXTURE_MANIFEST.read_text(encoding="utf-8"))
    for text in (
        PROGRAMMING_INDEX.read_text(encoding="utf-8"),
        CatalogGenerator(manifest).generate_index(),
    ):
        assert "SHA-256 signatures" not in text
        assert "SHA-256 digests" in text and "build-attestation provenance" in text


@pytest.mark.unit
def test_int03_tools_program_anchors_exist_in_programs_catalog() -> None:
    """INT-03: Every #program-<slug> in repositories/tools.qmd exists in programs.qmd."""
    tools_text = TOOLS_PAGE.read_text(encoding="utf-8")
    fragments = sorted(set(re.findall(r"programs\.html#(program-[A-Za-z0-9_-]+)", tools_text)))
    assert "program-rate_of_closure" in fragments

    programs_text = PROGRAMMING_PROGRAMS.read_text(encoding="utf-8")
    for frag in fragments:
        assert f'id="{frag}"' in programs_text, f"Missing anchor id={frag!r}"

    manifest = json.loads(FIXTURE_MANIFEST.read_text(encoding="utf-8"))
    assert 'id="program-aip"' in CatalogGenerator(manifest).generate_programs()

    # Unsafe, empty, or None IDs must not inject raw HTML attributes.
    unsafe_manifest = {
        **manifest,
        "programs": [
            {"id": 'bad" onclick="x()', "name": "Unsafe", "type": "program", "maturity": "alpha"},
            {"id": "", "name": "Empty", "type": "program", "maturity": "alpha"},
            {"id": None, "name": "Missing", "type": "program", "maturity": "alpha"},
        ],
    }
    rendered = CatalogGenerator(unsafe_manifest).generate_programs()
    assert '<span id="program-' not in rendered
    assert 'id="program-' not in rendered
