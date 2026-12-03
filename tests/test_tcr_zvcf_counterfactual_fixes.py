"""TDD verification for Wave B TCR ZVCF v2 & counterfactual-mechanics fixes (#5932).

Covers five disjoint technical-content-review findings:
- TH-05 + residual TH-04 (articles/drift-is-the-past-control-is-the-present.qmd)
- PBC-01 (articles/The_Physics_of_Golf/{quarto,chapters}/ch15_ground_reaction_forces.{qmd,tex})
- LC-P01 (articles/proximal_distal_companion/chapters/ch11_counterfactual_scissors.qmd)
- PD-01 (articles/proximal_distal_energy_transfer/chapters/_ch05_two_hand_wrench.qmd)
- CQ-02 (critiques/static_fallacy_zvcf.md)
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DRIFT_PAST = REPO_ROOT / "articles" / "drift-is-the-past-control-is-the-present.qmd"
GRF_QMD = (
    REPO_ROOT / "articles" / "The_Physics_of_Golf" / "quarto" / "ch15_ground_reaction_forces.qmd"
)
GRF_TEX = (
    REPO_ROOT / "articles" / "The_Physics_of_Golf" / "chapters" / "ch15_ground_reaction_forces.tex"
)
CH11_SCISSORS = (
    REPO_ROOT
    / "articles"
    / "proximal_distal_companion"
    / "chapters"
    / "ch11_counterfactual_scissors.qmd"
)
CH05_WRENCH = (
    REPO_ROOT
    / "articles"
    / "proximal_distal_energy_transfer"
    / "chapters"
    / "_ch05_two_hand_wrench.qmd"
)
STATIC_FALLACY = REPO_ROOT / "critiques" / "static_fallacy_zvcf.md"


def _flat(path: Path) -> str:
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# TH-04 (residual) + TH-05: elastic 1-DOF mechanics & lay-guide prose contract
# ---------------------------------------------------------------------------


def test_th04_elastic_spring_same_state_difference_vs_zero_vel_no_gravity() -> None:
    """In m*qdd + k*q = u, zvcf/2 = a(q,0,u) - a(q,0,0) = u/m != a(q,0,u) when k*q != 0."""
    m, k, q, u = 1.0, 10.0, 1.0, 3.0

    def accel(pos: float, vel: float, ctrl: float) -> float:
        del vel
        return (ctrl - k * pos) / m

    a_zvcp = accel(q, 0.0, u)  # zero velocity, no gravity, control retained: -7.0 m/s^2
    a_zvbl = accel(q, 0.0, 0.0)  # zero velocity, no gravity, control zeroed: -10.0 m/s^2
    a_zvcf_v2 = a_zvcp - a_zvbl

    assert a_zvcp == pytest.approx(-7.0)
    assert a_zvbl == pytest.approx(-10.0)
    assert a_zvcf_v2 == pytest.approx(u / m)
    assert not math.isclose(a_zvcp, u / m)


def test_th05_and_th04_drift_is_the_past_contract() -> None:
    """Lay guide reframes Table 1 as model-level split, adds co-contraction caveat, fixes zvcf/2."""
    text = DRIFT_PAST.read_text(encoding="utf-8")
    flat = _flat(DRIFT_PAST)

    # TH-05 forbidden physiological-equivalence claims
    assert "arrive at the identical mathematical division" not in flat
    assert "Passive (no muscle effort now)" not in flat
    assert "captures all active terms added by current muscular effort" not in flat

    # TH-05 required mnemonic framing & adjacent co-contraction caveat
    assert "mnemonic" in flat.lower()
    assert "autonomous baseline" in flat.lower()
    assert "declared net" in flat.lower()
    tbl_idx = text.index("{#tbl-two-lenses}")
    nearby = text[tbl_idx : tbl_idx + 1200].lower()
    assert "co-contraction" in nearby
    assert "stiffness" in nearby
    assert "net joint torque" in nearby

    # TH-04 residual L132/L61: canonical zvcf/2 rather than "velocity and gravity switched off"
    assert "with velocity and gravity switched off" not in flat
    assert "zero out all velocity, switch off gravity" not in flat
    assert "zvcf/2" in flat
    assert "a(x, u) - a(x, 0) = H B \\tau" in flat
    assert "preload" in flat.lower()
    assert "elastic" in flat.lower()


# ---------------------------------------------------------------------------
# PBC-01: GRF chapter zero-velocity reaction evaluation (.qmd and .tex parity)
# ---------------------------------------------------------------------------


def test_pbc01_coupled_reaction_zvcp_differs_from_zvbl() -> None:
    """In the chapter's coupled model, retaining control (ZVCP) gives 2 N while zeroing gives 0."""
    mass = np.array([[2.0, 1.0], [1.0, 2.0]])
    jac = np.array([[1.0, 0.0]])
    act = np.array([[0.0], [1.0]])
    u = np.array([4.0])

    m_inv = np.linalg.inv(mass)
    a_mat = jac @ m_inv @ jac.T
    lambda_u = (-np.linalg.inv(a_mat) @ jac @ m_inv @ act @ u).item()
    lambda_0 = 0.0
    lambda_e = 0.0

    lambda_zvcp = lambda_0 + lambda_u + lambda_e
    lambda_zvbl = lambda_0 + lambda_e

    assert lambda_zvcp == pytest.approx(2.0)
    assert lambda_zvbl == pytest.approx(0.0)
    assert not math.isclose(lambda_zvcp, lambda_zvbl)


@pytest.mark.parametrize("path", [GRF_QMD, GRF_TEX], ids=["qmd", "tex"])
def test_pbc01_grf_chapter_prose_matches_algebra_and_canonical_names(path: Path) -> None:
    """Both .qmd and .tex reconcile velocity-reset prose with lambda_0 + lambda_u + lambda_e."""
    flat = _flat(path)

    # Prose must not claim declared control is zeroed for lambda_0 + lambda_u + lambda_e
    assert "zeros velocity and declared control" not in flat.lower()

    # Legacy ZVCF baseline/reset shorthand must be replaced
    assert "compact ZVCF" not in flat
    assert "ZTCF and ZVCF" not in flat
    assert "ZTCF plus ZVCF" not in flat
    assert r"\lambda_{\mathrm{ZVCF}}" not in flat

    # Canonical ZVCP / ZVBL / zvcf/2 distinctions present in both sources
    assert "ZVCP" in flat
    assert "zvcp/1" in flat
    assert "ZVBL" in flat
    assert "zvbl/1" in flat
    assert "zvcf/2" in flat
    assert r"\lambda_{\mathrm{ZV0}}" in flat
    assert r"\lambda_0+\lambda_u+\lambda_e" in flat


# ---------------------------------------------------------------------------
# LC-P01: ch11 counterfactual taxonomy discloses retained static loads (ZVBL)
# ---------------------------------------------------------------------------


def test_lc_p01_vertical_spring_zvbl_differs_from_gravity_only() -> None:
    """With m=1 kg, g=9.81 m/s^2, k=100 N/m, q-q0=0.1 m, ZVBL is -0.19 m/s^2, not +9.81."""
    m, g, k, dq = 1.0, 9.81, 100.0, 0.1
    a_zvbl = (m * g - k * dq) / m
    a_gravity_only = g
    assert a_zvbl == pytest.approx(-0.19)
    assert not math.isclose(a_zvbl, a_gravity_only)


def test_lc_p01_ch11_taxonomy_row_discloses_retained_static_loads() -> None:
    """Taxonomy row names ZVBL / zvbl/1 (not ZVCF) and discloses retained static loads."""
    text = CH11_SCISSORS.read_text(encoding="utf-8")
    assert "| Gravity-only static acceleration (not ZVCF) |" not in text
    flat = _flat(CH11_SCISSORS)
    assert "ZVBL" in flat
    assert "zvbl/1" in flat
    assert "static elastic, preload" in flat.lower()


# ---------------------------------------------------------------------------
# PD-01: _ch05_two_hand_wrench negative ZTCF couple straddles peak speed
# ---------------------------------------------------------------------------


def test_pd01_negative_couple_interval_split_around_peak_speed() -> None:
    """Negative ZTCF couple interval [0.181894, 0.270016] s straddles peak speed at 0.1933 s."""
    start, peak, end = 0.181894, 0.1933, 0.270016
    total_ms = (end - start) * 1000.0
    pre_ms = (peak - start) * 1000.0
    post_ms = (end - peak) * 1000.0
    pre_pct = 100.0 * (peak - start) / (end - start)
    post_pct = 100.0 * (end - peak) / (end - start)

    assert total_ms == pytest.approx(88.122, abs=1e-6)
    assert pre_ms == pytest.approx(11.406, abs=1e-6)
    assert post_ms == pytest.approx(76.716, abs=1e-6)
    assert pre_pct == pytest.approx(12.94341935, rel=1e-6)
    assert post_pct == pytest.approx(87.05658065, rel=1e-6)


def test_pd01_ch05_two_hand_wrench_straddles_peak_speed_contract() -> None:
    """_ch05_two_hand_wrench states interval straddles peak speed with exact pre/post split."""
    flat = _flat(CH05_WRENCH)
    assert "entirely **after peak clubhead speed**" not in flat
    assert "entirely after peak clubhead speed" not in flat
    assert "inside a follow-through window" not in flat

    assert "straddles" in flat
    assert "11.406 ms" in flat
    assert "12.94%" in flat
    assert "76.716 ms" in flat
    assert "87.06%" in flat
    assert "no registered ball-impact or delivery-crossing event" in flat


# ---------------------------------------------------------------------------
# CQ-02: static_fallacy_zvcf withdraws "noise floor" concurrence, keeps Sec 2
# ---------------------------------------------------------------------------


def test_cq02_pendulum_tangential_gravity_persists_at_large_radial_acceleration() -> None:
    """Large radial centripetal acceleration does not make tangential gravity vanish."""
    length, g, theta, omega = 1.0, 9.81, math.pi / 6.0, 100.0
    a_radial = length * omega**2
    alpha_tangential = -g * math.sin(theta) / length
    assert a_radial > 1000.0 * g
    assert alpha_tangential == pytest.approx(-4.905)


def test_cq02_static_fallacy_response_withdraws_noise_floor_and_keeps_sec2() -> None:
    """Section 1 withdraws unsupported noise-floor concurrence while Section 2 stays intact."""
    text = STATIC_FALLACY.read_text(encoding="utf-8")
    _, response = text.split("## Framework Response & Resolution", maxsplit=1)
    flat_response = re.sub(r"\s+", " ", response)

    assert "noise floor of the dynamics" not in flat_response.lower()
    assert "matched generalized" in flat_response.lower()
    assert "uncertainty" in flat_response.lower()
    assert "noise budget" in flat_response.lower()

    # Preserve PR #5937 Section 2 canonical zvcf/2 vs zvbl/1 definitions
    assert "### 2. Restoration of Canonical ZVCF (`zvcf/2` = Control Component)" in text
    assert "a(q, v, \\tau) - a(q, v, 0) = H B \\tau" in flat_response
    assert "`zvbl/1`" in flat_response
    assert "`zvcp/1`" in flat_response
