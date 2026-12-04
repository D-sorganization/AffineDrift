"""Regression tests for BIO-03 (rank-nullity) and BIO-04 (virtual-work sign) (#5932).

Verifies both the underlying mathematical identities (virtual work for muscle
moment arms, rigid-tendon pennation kinematics, and rank-nullity under fixed
actuator count) and the document contracts in
``articles/same-motion-different-muscles/same-motion-different-muscles.qmd``.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
ARTICLE = ROOT / "articles/same-motion-different-muscles/same-motion-different-muscles.qmd"


def _article_text() -> str:
    return ARTICLE.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# BIO-04: Virtual-work sign consistency & rigid-tendon pennation kinematics
# ---------------------------------------------------------------------------


def test_virtual_work_scalar_flexor_counterexample() -> None:
    """A flexor with l(q) = l0 - r*q (r > 0) shortens during positive flexion.

    Under tau = R * f_m with positive tension f_m > 0, virtual work requires
    R = -dl/dq = +r and ldot_mt = -R * qdot < 0 (shortening), so positive
    mechanical power P = tau * qdot = -f_m * ldot_mt > 0.
    """
    r = 0.04  # moment arm [m]
    f_m = 250.0  # positive tensile force [N]
    qdot = 3.0  # positive flexion angular velocity [rad/s]

    tau = r * f_m
    ldot_mt = -r * qdot

    # Shortening under positive tension delivers positive mechanical power.
    assert ldot_mt < 0.0
    assert tau * qdot == pytest.approx(-f_m * ldot_mt)
    assert tau * qdot > 0.0

    # The inverted sign (+r * qdot) predicts lengthening and flips power sign.
    ldot_wrong = +r * qdot
    assert ldot_wrong > 0.0
    assert -f_m * ldot_wrong == pytest.approx(-tau * qdot)


def test_virtual_work_multi_dof_identity() -> None:
    """For tau = R(q) @ f_m, virtual work enforces ldot_mt = -R(q).T @ qdot."""
    rng = np.random.default_rng(5932)
    n_q, m = 10, 90
    moment_arm_matrix = rng.normal(loc=0.0, scale=0.05, size=(n_q, m))
    f_m = rng.uniform(0.0, 500.0, size=m)
    qdot = rng.normal(loc=0.0, scale=2.0, size=n_q)

    tau = moment_arm_matrix @ f_m
    ldot_mt = -moment_arm_matrix.T @ qdot

    mechanical_power = float(tau @ qdot)
    muscle_work_rate = float(-f_m @ ldot_mt)
    assert mechanical_power == pytest.approx(muscle_work_rate, rel=1e-12, abs=1e-12)


def test_rigid_tendon_pennation_velocity_and_power_identity() -> None:
    """With a rigid tendon (ldot_t = 0), pennation angle couples ldot_mt and ldot_f.

    General derivative of l_mt = l_t + l_f * cos(alpha):
        ldot_mt = ldot_f * cos(alpha) - l_f * alphadot * sin(alpha).
    Under constant-thickness geometry h = l_f * sin(alpha) = const:
        ldot_mt = ldot_f / cos(alpha)  <=>  ldot_f = ldot_mt * cos(alpha),
    which strictly differs from ldot_mt whenever alpha != 0.
    """
    l_f0 = 0.10  # [m]
    h = 0.06  # constant muscle thickness [m] -> sin(alpha0) = 0.6, cos(alpha0) = 0.8
    ldot_f = -0.096  # shortening fiber velocity [m/s]
    dt = 1e-7

    def proj_length(l_f: float) -> float:
        return math.sqrt(l_f * l_f - h * h)

    alpha0 = math.asin(h / l_f0)
    cos_alpha = math.cos(alpha0)
    sin_alpha = math.sin(alpha0)

    # From d/dt(l_f * sin(alpha)) = 0 => l_f * alphadot = -ldot_f * tan(alpha).
    alphadot = -(ldot_f * sin_alpha) / (l_f0 * cos_alpha)

    ldot_mt_general = ldot_f * cos_alpha - l_f0 * alphadot * sin_alpha
    ldot_mt_const_height = ldot_f / cos_alpha
    ldot_mt_fd = (proj_length(l_f0 + ldot_f * dt) - proj_length(l_f0 - ldot_f * dt)) / (2.0 * dt)

    assert ldot_mt_general == pytest.approx(ldot_mt_const_height, rel=1e-12)
    assert ldot_mt_general == pytest.approx(ldot_mt_fd, rel=1e-7)
    # Rigid tendon does NOT make ldot_f == ldot_mt when alpha != 0.
    assert abs(ldot_mt_const_height - ldot_f) > 0.01

    # Power conservation with f_mt = f_f * cos(alpha) and rigid tendon (ldot_t = 0).
    f_f = 100.0
    f_mt = f_f * cos_alpha
    assert f_mt * ldot_mt_const_height == pytest.approx(f_f * ldot_f, rel=1e-12)


# ---------------------------------------------------------------------------
# BIO-03: Rank-nullity with fixed muscle count m = 90
# ---------------------------------------------------------------------------


def test_rank_nullity_adding_dof_rows_never_widens_null_space() -> None:
    """With fixed m = 90 muscles, adding DOF rows shrinks or preserves dim(ker R)."""
    rng = np.random.default_rng(5932)
    m = 90
    r_2d = rng.normal(size=(10, m))
    r_extra_indep = rng.normal(size=(11, m))
    r_3d = np.vstack([r_2d, r_extra_indep])

    rank_2d = int(np.linalg.matrix_rank(r_2d))
    rank_3d = int(np.linalg.matrix_rank(r_3d))
    nullity_2d = m - rank_2d
    nullity_3d = m - rank_3d

    assert rank_2d == 10
    assert rank_3d == 21
    assert nullity_2d == 80
    assert nullity_3d == 69
    assert nullity_3d < nullity_2d

    # Adding linearly dependent rows preserves nullity (never widens it).
    r_dep = np.vstack([r_2d, r_2d[:3] * 2.0])
    nullity_dep = m - int(np.linalg.matrix_rank(r_dep))
    assert nullity_dep == nullity_2d

    # ker(R_3d) is a subspace of ker(R_2d): every vector in ker(R_3d) is in ker(R_2d).
    _, _, vt_3d = np.linalg.svd(r_3d, full_matrices=True)
    null_basis_3d = vt_3d[rank_3d:].T
    assert null_basis_3d.shape == (m, nullity_3d)
    assert np.allclose(r_2d @ null_basis_3d, 0.0, atol=1e-12)


# ---------------------------------------------------------------------------
# Document-contract assertions on same-motion-different-muscles.qmd
# ---------------------------------------------------------------------------


def test_bio04_document_has_negative_length_velocity_sign_and_pennation_qualification() -> None:
    """Article must use ldot_mt = -R(q)^T qdot and qualify rigid-tendon pennation."""
    text = _article_text()

    # Correct negative-sign length-velocity map must be present.
    assert r"\dot{l}_{mt} = -R(q)^\top \dot{q}" in text

    # Inverted positive-sign form must be absent.
    assert not re.search(r"\\dot\{l\}_\{mt\}\s*=\s*\+?\s*R\(q\)\^\\top\s*\\dot\{q\}", text)

    # Virtual-work moment-arm sign convention must be stated.
    assert r"-\partial l_{mt,j}/\partial q_i" in text or r"-\partial l_{mt}" in text
    assert r"-f_m^\top \dot{l}_{mt}" in text

    # Rigid-tendon sentence must qualify pennation angle alpha rather than equating ldot_f == ldot_mt.
    assert (
        "forces the contractile element itself to undergo the full muscle-tendon velocity"
        not in text
    )
    assert r"\dot{l}_m \cos\alpha - l_m \dot{\alpha}\sin\alpha" in text
    assert r"\dot{l}_m / \cos\alpha" in text


def test_bio03_document_replaces_false_null_space_widening_claim() -> None:
    """Article must not claim adding DOFs with fixed m=90 widened the null space."""
    text = _article_text()

    # Inaccurate heading / causal claim must be removed.
    assert "widened the null space" not in text.lower()
    assert "Adding degrees of freedom did not improve muscle agreement" in text

    # Rank-nullity explanation for fixed m = 90 must be present.
    assert re.search(r"\\dim\s*\\ker\s*R\(q\)\s*=\s*m\s*-\s*\\operatorname\{rank\}\s*R\(q\)", text)
    assert re.search(r"m\s*=\s*90", text)
    assert re.search(r"search space|search-space", text, re.IGNORECASE)
    assert re.search(r"joint-coupling|multi-axis", text, re.IGNORECASE)
