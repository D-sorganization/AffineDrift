"""TDD verification for Wave B TCR ZVCF v2 & counterfactual-mechanics fixes (#5932)."""

from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pytest

from src.core.constants import GRAVITY_M_S2

ROOT = Path(__file__).resolve().parents[1]
DRIFT_PAST = ROOT / "articles/drift-is-the-past-control-is-the-present.qmd"
GRF_QMD = ROOT / "articles/The_Physics_of_Golf/quarto/ch15_ground_reaction_forces.qmd"
GRF_TEX = ROOT / "articles/The_Physics_of_Golf/chapters/ch15_ground_reaction_forces.tex"
CH11_SCISSORS = (
    ROOT / "articles/proximal_distal_companion/chapters/ch11_counterfactual_scissors.qmd"
)
CH05_WRENCH = ROOT / "articles/proximal_distal_energy_transfer/chapters/_ch05_two_hand_wrench.qmd"
STATIC_FALLACY = ROOT / "critiques/static_fallacy_zvcf.md"


def _flat(path: Path) -> str:
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


def test_th04_elastic_spring_same_state_difference_vs_zero_vel_no_gravity() -> None:
    """In m*qdd + k*q = u, zvcf/2 = a(q,0,u) - a(q,0,0) = u/m != a(q,0,u) when k*q != 0."""
    m, k, q, u = 1.0, 10.0, 1.0, 3.0
    a_zvcp = (u - k * q) / m
    a_zvbl = -k * q / m
    assert a_zvcp == pytest.approx(-7.0) and a_zvbl == pytest.approx(-10.0)
    assert (a_zvcp - a_zvbl) == pytest.approx(u / m) and not math.isclose(a_zvcp, u / m)


def test_th05_and_th04_drift_is_the_past_contract() -> None:
    """Lay guide reframes Table 1 as model-level split, adds co-contraction caveat, fixes zvcf/2."""
    text = DRIFT_PAST.read_text(encoding="utf-8")
    flat = _flat(DRIFT_PAST)
    for banned in (
        "arrive at the identical mathematical division",
        "Passive (no muscle effort now)",
        "captures all active terms added by current muscular effort",
        "with velocity and gravity switched off",
        "zero out all velocity, switch off gravity",
    ):
        assert banned not in flat
    low = flat.lower()
    for token in ("mnemonic", "autonomous baseline", "declared net", "preload", "elastic"):
        assert token in low
    assert "zvcf/2" in flat and "a(x, u) - a(x, 0) = H B \\tau" in flat
    tbl_idx = text.index("{#tbl-two-lenses}")
    nearby = text[tbl_idx : tbl_idx + 1200].lower()
    assert "co-contraction" in nearby and "stiffness" in nearby and "net joint torque" in nearby


def test_pbc01_coupled_reaction_zvcp_differs_from_zvbl() -> None:
    """In the chapter's coupled model, retaining control (ZVCP) gives 2 N while zeroing gives 0."""
    mass = np.array([[2.0, 1.0], [1.0, 2.0]])
    jac, act, u = np.array([[1.0, 0.0]]), np.array([[0.0], [1.0]]), np.array([4.0])
    m_inv = np.linalg.inv(mass)
    lambda_u = (-np.linalg.inv(jac @ m_inv @ jac.T) @ jac @ m_inv @ act @ u).item()
    assert lambda_u == pytest.approx(2.0) and not math.isclose(lambda_u, 0.0)


@pytest.mark.parametrize("path", [GRF_QMD, GRF_TEX], ids=["qmd", "tex"])
def test_pbc01_grf_chapter_prose_matches_algebra_and_canonical_names(path: Path) -> None:
    """Both .qmd and .tex reconcile velocity-reset prose with lambda_0 + lambda_u + lambda_e."""
    flat = _flat(path)
    assert "zeros velocity and declared control" not in flat.lower()
    for banned in ("compact ZVCF", "ZTCF and ZVCF", "ZTCF plus ZVCF", r"\lambda_{\mathrm{ZVCF}}"):
        assert banned not in flat
    for req in (
        "ZVCP",
        "zvcp/1",
        "ZVBL",
        "zvbl/1",
        "zvcf/2",
        r"\lambda_{\mathrm{ZV0}}",
        r"\lambda_0+\lambda_u+\lambda_e",
    ):
        assert req in flat


def test_lc_p01_vertical_spring_zvbl_differs_from_gravity_only() -> None:
    """With m=1 kg, standard gravity, k=100 N/m, q-q0=0.1 m, ZVBL is -0.19 m/s^2, not +g."""
    m, g, k, dq = 1.0, GRAVITY_M_S2, 100.0, 0.1
    a_zvbl = (m * g - k * dq) / m
    assert a_zvbl == pytest.approx(GRAVITY_M_S2 - 10.0) and not math.isclose(a_zvbl, g)


def test_lc_p01_ch11_taxonomy_row_discloses_retained_static_loads() -> None:
    """Taxonomy row names ZVBL / zvbl/1 (not ZVCF) and discloses retained static loads."""
    assert "| Gravity-only static acceleration (not ZVCF) |" not in CH11_SCISSORS.read_text("utf-8")
    flat = _flat(CH11_SCISSORS)
    assert "ZVBL" in flat and "zvbl/1" in flat and "static elastic, preload" in flat.lower()


def test_pd01_negative_couple_interval_split_around_peak_speed() -> None:
    """Negative ZTCF couple interval [0.181894, 0.270016] s straddles peak speed at 0.1933 s."""
    start, peak, end = 0.181894, 0.1933, 0.270016
    assert (end - start) * 1000.0 == pytest.approx(88.122, abs=1e-6)
    assert (peak - start) * 1000.0 == pytest.approx(11.406, abs=1e-6)
    assert (end - peak) * 1000.0 == pytest.approx(76.716, abs=1e-6)
    assert 100.0 * (peak - start) / (end - start) == pytest.approx(12.94341935, rel=1e-6)
    assert 100.0 * (end - peak) / (end - start) == pytest.approx(87.05658065, rel=1e-6)


def test_pd01_ch05_two_hand_wrench_straddles_peak_speed_contract() -> None:
    """_ch05_two_hand_wrench states interval straddles peak speed with exact pre/post split."""
    flat = _flat(CH05_WRENCH)
    for banned in (
        "entirely **after peak clubhead speed**",
        "entirely after peak clubhead speed",
        "inside a follow-through window",
    ):
        assert banned not in flat
    for req in (
        "straddles",
        "11.406 ms",
        "12.94%",
        "76.716 ms",
        "87.06%",
        "no registered ball-impact or delivery-crossing event",
    ):
        assert req in flat


def test_cq02_pendulum_tangential_gravity_persists_at_large_radial_acceleration() -> None:
    """Large radial centripetal acceleration does not make tangential gravity vanish."""
    length, g, theta, omega = 1.0, GRAVITY_M_S2, math.pi / 6.0, 100.0
    assert length * omega**2 > 1000.0 * g
    assert -g * math.sin(theta) / length == pytest.approx(-0.5 * GRAVITY_M_S2)


def test_cq02_static_fallacy_response_withdraws_noise_floor_and_keeps_sec2() -> None:
    """Section 1 withdraws unsupported noise-floor concurrence while Section 2 stays intact."""
    text = STATIC_FALLACY.read_text(encoding="utf-8")
    _, response = text.split("## Framework Response & Resolution", maxsplit=1)
    flat = re.sub(r"\s+", " ", response)
    low = flat.lower()
    assert "noise floor of the dynamics" not in low
    assert "matched generalized" in low and "uncertainty" in low and "noise budget" in low
    assert "### 2. Restoration of Canonical ZVCF (`zvcf/2` = Control Component)" in text
    assert "a(q, v, \\tau) - a(q, v, 0) = H B \\tau" in flat
    assert "`zvbl/1`" in flat and "`zvcp/1`" in flat
