"""Unit tests for Alpha War v1 roll projection, bases, and sign conventions (#5461)."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest

from src.alpha_war.roll_projection import (
    ILLUSTRATIVE_M_IN_PLANE_NM,
    ILLUSTRATIVE_M_OUT_OF_PLANE_NM,
    ILLUSTRATIVE_M_SHAFT_NM,
    alpha_couple_in_club_frame,
    convention_reversal_transform,
    couple_spatial_norm_nm,
    couple_vector_club_to_fsp,
    couple_vector_fsp_to_club,
    fsp_basis_from_shaft_and_plane_normal,
    illustrative_alpha_zero_crossing_deg,
    rotation_club_to_fsp_about_shaft,
    rotation_fsp_to_club_about_shaft,
    velocity_tangent_basis,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
CONVENTIONS_DOC = REPO_ROOT / "research" / "alpha-war" / "work" / "roll-projection-conventions.md"


def test_fsp_basis_is_right_handed_orthonormal_and_separates_from_velocity_frame() -> None:
    """FSP (e_t, e_p, e_n) is right-handed orthonormal and distinct from velocity-tangent."""
    shaft_dir = np.array([1.0, 0.0, 0.0])
    plane_normal = np.array([0.0, 0.0, 1.0])
    fsp = fsp_basis_from_shaft_and_plane_normal(shaft_dir, plane_normal)
    assert fsp.shape == (3, 3)
    np.testing.assert_allclose(fsp.T @ fsp, np.eye(3), atol=1e-12)
    assert float(np.linalg.det(fsp)) == pytest.approx(1.0, abs=1e-12)

    grip_velocity = np.array([1.0, 1.0, 0.0])
    vel = velocity_tangent_basis(grip_velocity, shaft_dir)
    np.testing.assert_allclose(vel.T @ vel, np.eye(3), atol=1e-12)
    assert float(np.linalg.det(vel)) == pytest.approx(1.0, abs=1e-12)
    assert not np.allclose(fsp[:, 0], vel[:, 0])


@pytest.mark.parametrize(
    ("shaft_dir", "plane_normal"),
    [
        (np.zeros(3), np.array([0.0, 0.0, 1.0])),
        (np.array([1.0, 0.0, 0.0]), np.zeros(3)),
        (np.array([1.0, 0.0, 0.0]), np.array([2.0, 0.0, 0.0])),
        (np.array([1.0, np.nan, 0.0]), np.array([0.0, 0.0, 1.0])),
    ],
)
def test_fsp_basis_rejects_degenerate_or_nonfinite_inputs(
    shaft_dir: np.ndarray, plane_normal: np.ndarray
) -> None:
    """Zero or collinear vectors fail closed rather than silently producing a singular basis."""
    with pytest.raises(ValueError):
        fsp_basis_from_shaft_and_plane_normal(shaft_dir, plane_normal)


def test_velocity_tangent_basis_rejects_collinear_or_zero_velocity() -> None:
    """Velocity-tangent frame fails closed when grip velocity is zero or parallel to shaft."""
    with pytest.raises(ValueError):
        velocity_tangent_basis(np.zeros(3), np.array([1.0, 0.0, 0.0]))
    with pytest.raises(ValueError):
        velocity_tangent_basis(np.array([3.0, 0.0, 0.0]), np.array([1.0, 0.0, 0.0]))


def test_rotation_matrix_and_inverse_across_roll_angles() -> None:
    """R_club<-FSP(phi) is proper orthonormal and its transpose is the exact inverse."""
    for phi_deg in (0.0, 45.0, 61.93, 90.0, -90.0, 180.0):
        phi = math.radians(phi_deg)
        rot = rotation_fsp_to_club_about_shaft(phi)
        inv = rotation_club_to_fsp_about_shaft(phi)
        np.testing.assert_allclose(rot @ inv, np.eye(3), atol=1e-12)
        np.testing.assert_allclose(inv, rot.T, atol=1e-12)
        assert float(np.linalg.det(rot)) == pytest.approx(1.0, abs=1e-12)


def test_round_trip_and_norm_invariance() -> None:
    """Spatial couple norm is invariant and FSP <-> club round-trips exactly."""
    norm_fsp = couple_spatial_norm_nm(
        ILLUSTRATIVE_M_SHAFT_NM,
        ILLUSTRATIVE_M_OUT_OF_PLANE_NM,
        ILLUSTRATIVE_M_IN_PLANE_NM,
    )
    for phi_deg in (0.0, 30.0, 45.0, 61.93, 90.0, -90.0, 120.0):
        phi = math.radians(phi_deg)
        club = couple_vector_fsp_to_club(
            ILLUSTRATIVE_M_SHAFT_NM,
            ILLUSTRATIVE_M_OUT_OF_PLANE_NM,
            ILLUSTRATIVE_M_IN_PLANE_NM,
            phi,
        )
        assert math.sqrt(sum(c * c for c in club)) == pytest.approx(norm_fsp, abs=1e-9)
        recovered = couple_vector_club_to_fsp(*club, phi)
        np.testing.assert_allclose(
            recovered,
            (
                ILLUSTRATIVE_M_SHAFT_NM,
                ILLUSTRATIVE_M_OUT_OF_PLANE_NM,
                ILLUSTRATIVE_M_IN_PLANE_NM,
            ),
            atol=1e-9,
        )


def test_zero_and_ninety_degree_roll_and_signed_zero_crossing() -> None:
    """Zero roll -> M_in, +/-90 deg -> +/-M_out, and zero crossing at +61.93 deg."""
    assert alpha_couple_in_club_frame(
        ILLUSTRATIVE_M_IN_PLANE_NM, ILLUSTRATIVE_M_OUT_OF_PLANE_NM, 0.0
    ) == pytest.approx(ILLUSTRATIVE_M_IN_PLANE_NM, abs=1e-12)
    assert alpha_couple_in_club_frame(
        ILLUSTRATIVE_M_IN_PLANE_NM, ILLUSTRATIVE_M_OUT_OF_PLANE_NM, math.pi / 2.0
    ) == pytest.approx(ILLUSTRATIVE_M_OUT_OF_PLANE_NM, abs=1e-12)
    assert alpha_couple_in_club_frame(
        ILLUSTRATIVE_M_IN_PLANE_NM, ILLUSTRATIVE_M_OUT_OF_PLANE_NM, -math.pi / 2.0
    ) == pytest.approx(-ILLUSTRATIVE_M_OUT_OF_PLANE_NM, abs=1e-12)

    phi_star_deg = illustrative_alpha_zero_crossing_deg(
        ILLUSTRATIVE_M_IN_PLANE_NM, ILLUSTRATIVE_M_OUT_OF_PLANE_NM
    )
    assert phi_star_deg == pytest.approx(61.927513, abs=1e-5)
    assert alpha_couple_in_club_frame(
        ILLUSTRATIVE_M_IN_PLANE_NM,
        ILLUSTRATIVE_M_OUT_OF_PLANE_NM,
        math.radians(phi_star_deg),
    ) == pytest.approx(0.0, abs=1e-12)


def test_explicit_convention_reversal_transform() -> None:
    """Convention reversals are represented by explicit diagonal sign matrices."""
    c_mat = convention_reversal_transform(
        flip_shaft=False, flip_out_of_plane=True, flip_in_plane=True
    )
    np.testing.assert_allclose(c_mat, np.diag([1.0, -1.0, -1.0]))
    assert float(np.linalg.det(c_mat)) == pytest.approx(1.0, abs=1e-12)
    m_fsp = np.array(
        [ILLUSTRATIVE_M_SHAFT_NM, ILLUSTRATIVE_M_OUT_OF_PLANE_NM, ILLUSTRATIVE_M_IN_PLANE_NM]
    )
    m_rev = c_mat @ m_fsp
    assert m_rev[1] == pytest.approx(-ILLUSTRATIVE_M_OUT_OF_PLANE_NM)
    assert m_rev[2] == pytest.approx(-ILLUSTRATIVE_M_IN_PLANE_NM)


def test_conventions_reconciliation_doc_covers_all_required_distinctions() -> None:
    """Reconciliation note separates FSP vs velocity, valid body projections, and unverified pipelines."""
    text = " ".join(CONVENTIONS_DOC.read_text(encoding="utf-8").split())
    assert "e_t" in text and "v_M" in text
    assert "M_in * cos(phi) + M_out * sin(phi)" in text
    assert "61.93" in text
    assert "valid" in text and "mismatched definitions" in text
    for name in ("Nesbit", "Jacobs", "Kwon"):
        assert name in text
    assert "unverified" in text.lower()


def _rodrigues(axis: np.ndarray, angle_rad: float) -> np.ndarray:
    """Independent active right-hand rotation about a unit ``axis``."""
    k_x = np.cross(np.eye(3), axis)
    return np.eye(3) + math.sin(angle_rad) * k_x + (1 - math.cos(angle_rad)) * k_x @ k_x


@pytest.mark.parametrize("phi_deg", [-135.0, -61.93, 0.0, 30.0, 61.93, 90.0, 150.0])
def test_matrix_path_is_sign_sensitive(phi_deg: float) -> None:
    """Matrix row 3 equals the scalar M_alpha formula; club axes roll +phi about -e_t."""
    phi = math.radians(phi_deg)
    m_fsp = (ILLUSTRATIVE_M_SHAFT_NM, ILLUSTRATIVE_M_OUT_OF_PLANE_NM, ILLUSTRATIVE_M_IN_PLANE_NM)
    m_in, m_out = ILLUSTRATIVE_M_IN_PLANE_NM, ILLUSTRATIVE_M_OUT_OF_PLANE_NM
    m_alpha = couple_vector_fsp_to_club(*m_fsp, phi)[2]
    assert m_alpha == pytest.approx(m_in * math.cos(phi) + m_out * math.sin(phi), abs=1e-12)
    assert m_alpha == pytest.approx(alpha_couple_in_club_frame(m_in, m_out, phi), abs=1e-12)
    fsp = fsp_basis_from_shaft_and_plane_normal(np.array([0.3, -0.2, 0.9]), np.array([0, 1, 0.2]))
    club_axes = fsp @ rotation_fsp_to_club_about_shaft(phi).T
    np.testing.assert_allclose(club_axes, _rodrigues(-fsp[:, 0], phi) @ fsp, atol=1e-12)


def test_matrix_path_zero_crossing_and_ninety_degree_pin() -> None:
    """Matrix M_alpha is 0 at +phi* (not at -phi*); phi=+90 deg gives (M_s, -M_in, +M_out)."""
    phi_star = math.radians(illustrative_alpha_zero_crossing_deg(-15.0, 8.0))
    assert couple_vector_fsp_to_club(4.5, 8.0, -15.0, phi_star)[2] == pytest.approx(0, abs=1e-12)
    assert abs(couple_vector_fsp_to_club(4.5, 8.0, -15.0, -phi_star)[2]) > 1.0
    club = couple_vector_fsp_to_club(1.0, 2.0, 3.0, math.pi / 2.0)
    np.testing.assert_allclose(club, (1.0, -3.0, 2.0), atol=1e-12)


def test_basis_component_axes_are_pinned() -> None:
    """M_out lies on e_p = n x t, M_in on e_n; e_b = e_t x e_v and e_k = e_v x e_b."""
    fsp = fsp_basis_from_shaft_and_plane_normal(np.array([1.0, 0, 0]), np.array([0, 0, 3.0]))
    np.testing.assert_allclose(fsp, np.eye(3), atol=1e-12)
    vel = velocity_tangent_basis(np.array([0, 2.0, 0]), np.array([1.0, 0, 0]))
    np.testing.assert_allclose(vel, [[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]], atol=1e-12)


@pytest.mark.parametrize("flips", [(True, False, False), (False, False, True), (True, True, True)])
def test_convention_reversal_rejects_undeclared_improper_flip(flips: tuple[bool, ...]) -> None:
    """An odd number of flips (det -1) changes handedness and must be declared."""
    kwargs = dict(zip(("flip_shaft", "flip_out_of_plane", "flip_in_plane"), flips, strict=True))
    with pytest.raises(ValueError, match="improper"):
        convention_reversal_transform(**kwargs)
    c_mat = convention_reversal_transform(**kwargs, allow_improper=True)
    assert float(np.linalg.det(c_mat)) == pytest.approx(-1.0)


def test_conventions_doc_states_roll_sense_and_handedness() -> None:
    """The doc states the passive sense, roll handedness, component axes and det -1 rule."""
    text = " ".join(CONVENTIONS_DOC.read_text(encoding="utf-8").split())
    for phrase in ("passive", "about -e_t", "(M_s, -M_in, +M_out)", "e_k = e_v x e_b", "det -1"):
        assert phrase in text, phrase
