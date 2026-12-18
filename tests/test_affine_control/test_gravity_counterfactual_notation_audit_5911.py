"""Failing-first zero-mock TDD/DbC suite for AffineDrift#5911 gravity sign & unit audit."""

from __future__ import annotations

import ast
import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from src.affine_control.gravity_counterfactual_notation_audit import (
    CANONICAL_OPERATOR_SIGNATURES,
    CANONICAL_SI_UNITS,
    GravityAuditPlant,
    GravityAuditState,
    GravityNotationAuditError,
    GravitySignViolationError,
    GravityUnitViolationError,
    NotationContractViolationError,
    audit_gravity_sign_and_units,
    audit_notation_markdown_gravity,
    verify_si_unit_scaling,
)

MODULE_PATH = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "affine_control"
    / "gravity_counterfactual_notation_audit.py"
)


def _canonical_plant(g0_mps2: float = 9.80665) -> GravityAuditPlant:
    return GravityAuditPlant(
        "z_up_rh", 1.2, 0.6, 0.4, 1.0, g0_mps2, np.array([0.0, 0.0, -g0_mps2], dtype=np.float64)
    )


def _canonical_state(q=(0.0, 0.0), v=(1.5, -0.8), u=(4.0, -1.2)) -> GravityAuditState:
    return GravityAuditState(
        np.array(q, dtype=np.float64), np.array(v, dtype=np.float64), np.array(u, dtype=np.float64)
    )


def test_ac01_z_up_rh_and_gravity_sign_gates() -> None:
    report = audit_gravity_sign_and_units(_canonical_plant(), _canonical_state())
    assert report.ok is True
    assert report.coordinate_frame == "z_up_rh"
    assert report.g0_mps2 == pytest.approx(9.80665, rel=0.0, abs=1e-14)
    base = _canonical_plant()
    with pytest.raises(GravitySignViolationError):
        replace(
            base,
            g0_mps2=-9.80665,
            gravity_vec_mps2=np.array([0.0, 0.0, -9.80665], dtype=np.float64),
        )
    with pytest.raises(GravitySignViolationError):
        replace(base, gravity_vec_mps2=np.array([0.0, 0.0, 9.80665], dtype=np.float64))
    with pytest.raises(GravitySignViolationError):
        replace(base, coordinate_frame="y_up_rh")


def test_ac02_potential_gradient_downward_accel_and_power_duality() -> None:
    rep_h = audit_gravity_sign_and_units(_canonical_plant(), _canonical_state(q=(0.0, 0.0)))
    assert rep_h.v_grav_J == pytest.approx(0.0, abs=1e-14)
    assert np.allclose(rep_h.g_torque_Nm, [7.84532, 1.96133], rtol=0.0, atol=1e-12)
    assert rep_h.grad_fd_residual_Nm <= 1e-11
    assert rep_h.a_grav_rad_s2[0] < 0.0
    assert rep_h.power_duality_residual_W <= 1e-12
    assert rep_h.p_grav_W == pytest.approx(-rep_h.v_grav_dot_W, rel=0.0, abs=1e-12)
    rep_up = audit_gravity_sign_and_units(
        _canonical_plant(), _canonical_state(q=(math.pi / 2.0, 0.0))
    )
    assert rep_up.v_grav_J == pytest.approx(7.84532, rel=0.0, abs=1e-12)
    assert np.linalg.norm(rep_up.g_torque_Nm, ord=np.inf) <= 1e-12
    assert rep_up.g_torque_Nm.flags.writeable is False
    assert rep_up.a_grav_rad_s2.flags.writeable is False


def test_ac03_single_gravity_attribution_and_zero_gravity_canon() -> None:
    state = _canonical_state(q=(0.35, -0.25), v=(1.2, -0.6), u=(3.5, 0.9))
    rep_1g = audit_gravity_sign_and_units(_canonical_plant(9.80665), state)
    rep_0g = audit_gravity_sign_and_units(_canonical_plant(0.0), state)
    assert rep_1g.closure_residual_inf <= 1e-12
    assert rep_1g.grav_branch_residual_inf <= 1e-12
    assert np.linalg.norm(rep_1g.zvcf_rad_s2 - rep_0g.zvcf_rad_s2, ord=np.inf) <= 1e-14
    assert rep_0g.v_grav_J == 0.0 and not math.copysign(1.0, rep_0g.v_grav_J) < 0.0
    assert rep_0g.p_grav_W == 0.0 and not math.copysign(1.0, rep_0g.p_grav_W) < 0.0
    assert np.all(rep_0g.g_torque_Nm == 0.0) and not np.any(np.signbit(rep_0g.g_torque_Nm))
    assert np.all(rep_0g.a_grav_rad_s2 == 0.0) and not np.any(np.signbit(rep_0g.a_grav_rad_s2))
    bad_sigs = dict(CANONICAL_OPERATOR_SIGNATURES)
    bad_sigs["zvcf"] = "zvcf/1"
    with pytest.raises(NotationContractViolationError):
        audit_gravity_sign_and_units(_canonical_plant(), state, operator_signatures=bad_sigs)


def test_ac04_si_units_buckingham_pi_and_notation_markdown_audit() -> None:
    state = _canonical_state(q=(0.4, -0.3), v=(2.0, -1.1), u=(5.0, -0.7))
    scaled = verify_si_unit_scaling(
        _canonical_plant(), state, alpha_m=2.5, alpha_l=1.5, alpha_t=0.5
    )
    assert scaled.ok is True
    assert scaled.max_rel_error <= 1e-12
    mass_only = verify_si_unit_scaling(
        _canonical_plant(), state, alpha_m=3.0, alpha_l=1.0, alpha_t=1.0
    )
    assert mass_only.a_grav_scale_ratio == pytest.approx(1.0, rel=0.0, abs=1e-12)
    bad_units = dict(CANONICAL_SI_UNITS)
    bad_units["a_grav_rad_s2"] = "deg/s^2"
    with pytest.raises(GravityUnitViolationError):
        audit_gravity_sign_and_units(_canonical_plant(), state, units=bad_units)
    good_md = (
        "Frame: `z_up_rh` (+Z up, gravity along -Z).\n"
        "Scalar gravity: `g_0 = 9.80665` m/s^2; units: `N*m`, `J`, `W`, `rad/s^2`.\n"
        "Canonical control operator: `zvcf/2` (gravity stays in `ztcf/1` and `zvbl/1`).\n"
    )
    md_rep = audit_notation_markdown_gravity(good_md)
    assert md_rep.ok is True
    with pytest.raises(NotationContractViolationError):
        audit_notation_markdown_gravity("Frame: z_up_rh. g_0 = -9.80665 m/s^2. Canonical zvcf/1.")


@pytest.mark.parametrize("bad_val", [True, False, np.bool_(True), 1.0 + 2.0j, math.nan, math.inf])
def test_ac05_precoercion_type_and_domain_guards(bad_val: object) -> None:
    with pytest.raises(GravityNotationAuditError):
        replace(_canonical_plant(), m1_kg=bad_val)  # type: ignore[arg-type]
    q_in = np.array([0.2, -0.1], dtype=np.float64)
    q_copy = q_in.copy()
    audit_gravity_sign_and_units(
        _canonical_plant(),
        GravityAuditState(
            q_in, np.array([0.5, 0.3], dtype=np.float64), np.array([1.0, 0.0], dtype=np.float64)
        ),
    )
    assert np.array_equal(q_in, q_copy)


def test_ac06_ast_no_assert_no_print_no_linalg_inv() -> None:
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    assert [n for n in ast.walk(tree) if isinstance(n, ast.Assert)] == []
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    assert not any(isinstance(c.func, ast.Name) and c.func.id == "print" for c in calls)
    assert not any(isinstance(c.func, ast.Attribute) and c.func.attr == "inv" for c in calls)
