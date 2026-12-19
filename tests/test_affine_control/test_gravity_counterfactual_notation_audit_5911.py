"""Failing-first zero-mock TDD/DbC suite for AffineDrift#5911 gravity sign & unit audit."""

from __future__ import annotations

import ast
import math
from dataclasses import replace
from pathlib import Path
from typing import Any, cast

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
    verify_gravity_sign_unit_report,
    verify_si_unit_scaling,
)

MODULE_PATH = (
    Path(__file__).parents[2] / "src/affine_control/gravity_counterfactual_notation_audit.py"
)


def _canonical_plant(g0_mps2: float = 9.80665) -> GravityAuditPlant:
    vec = np.array([0.0, 0.0, -g0_mps2], dtype=np.float64)
    return GravityAuditPlant("z_up_rh", 1.2, 0.6, 0.4, 1.0, g0_mps2, vec)


def _canonical_state(
    q: tuple[float, float] = (0.0, 0.0),
    v: tuple[float, float] = (1.5, -0.8),
    u: tuple[float, float] = (4.0, -1.2),
) -> GravityAuditState:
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
    plant = _canonical_plant()
    scaled = verify_si_unit_scaling(plant, state, alpha_m=2.5, alpha_l=1.5, alpha_t=0.5)
    assert scaled.ok is True
    assert scaled.max_rel_error <= 1e-12
    mass_only = verify_si_unit_scaling(plant, state, alpha_m=3.0, alpha_l=1.0, alpha_t=1.0)
    assert mass_only.a_grav_scale_ratio == pytest.approx(1.0, rel=0.0, abs=1e-12)
    bad_units = dict(CANONICAL_SI_UNITS)
    bad_units["a_grav_rad_s2"] = "deg/s^2"
    with pytest.raises(GravityUnitViolationError):
        audit_gravity_sign_and_units(_canonical_plant(), state, units=bad_units)
    good_md = (
        "Frame: `z_up_rh` (+Z up).\nScalar: `g_0 = 9.80665` m/s^2; `N*m`, `J`, `W`, `rad/s^2`.\n"
        "Canonical: `zvcf/2` (in `ztcf/1`, `zvbl/1`).\n"
    )
    md_rep = audit_notation_markdown_gravity(good_md)
    assert md_rep.ok is True
    with pytest.raises(NotationContractViolationError):
        audit_notation_markdown_gravity("Frame: z_up_rh. g_0 = -9.80665 m/s^2. Canonical zvcf/1.")


@pytest.mark.parametrize(
    "bad_val", [True, False, np.bool_(True), 1.0 + 2.0j, math.nan, math.inf, -math.inf, "1.2", None]
)
def test_ac05_precoercion_type_and_domain_guards(bad_val: object) -> None:
    with pytest.raises(GravityNotationAuditError):
        replace(_canonical_plant(), m1_kg=cast(Any, bad_val))
    q_in = np.array([0.2, -0.1], dtype=np.float64)
    q_copy = q_in.copy()
    audit_gravity_sign_and_units(
        _canonical_plant(),
        GravityAuditState(
            q_in, np.array([0.5, 0.3], dtype=np.float64), np.array([1.0, 0.0], dtype=np.float64)
        ),
    )
    assert np.array_equal(q_in, q_copy)


def test_validation_edge_cases_vectors_ranges_and_types() -> None:
    base, state = _canonical_plant(), _canonical_state()
    for bad_vec in ([True, 0.0], [0.0, np.bool_(False)], [math.nan, 0.0], [0.0, -math.inf], [0.0]):
        with pytest.raises(GravityNotationAuditError):
            GravityAuditState(
                cast(Any, bad_vec),
                np.zeros(2, dtype=np.float64),
                np.zeros(2, dtype=np.float64),
            )
    with pytest.raises(GravityNotationAuditError):
        replace(base, gravity_vec_mps2=cast(Any, [False, 0.0, -9.80665]))
    for bad_pos in (0.0, -1.0):
        with pytest.raises(GravityNotationAuditError):
            replace(base, m1_kg=bad_pos)
        with pytest.raises(GravityNotationAuditError):
            replace(base, l1_m=bad_pos)
        with pytest.raises(GravityNotationAuditError):
            replace(base, m2_kg=bad_pos)
        with pytest.raises(GravityNotationAuditError):
            replace(base, l2_m=bad_pos)
    bad_eps_vals: tuple[object, ...] = (0.0, -1e-6, 1e-2, True, math.nan)
    for bad_eps in bad_eps_vals:
        with pytest.raises(GravityNotationAuditError):
            audit_gravity_sign_and_units(base, state, grad_eps_rad=cast(Any, bad_eps))
    for kwargs in (
        dict(alpha_m=0.0, alpha_l=1.0, alpha_t=1.0),
        dict(alpha_m=1.0, alpha_l=-1.0, alpha_t=1.0),
        dict(alpha_m=1.0, alpha_l=1.0, alpha_t=1.0, rtol=-1e-12),
        dict(alpha_m=1.0, alpha_l=1.0, alpha_t=1.0, atol=-1e-12),
        dict(alpha_m=1.0, alpha_l=1.0, alpha_t=1.0, rtol=1e-6),
        dict(alpha_m=1.0, alpha_l=1.0, alpha_t=1.0, atol=1e300),
    ):
        with pytest.raises(GravityNotationAuditError):
            verify_si_unit_scaling(base, state, **kwargs)
    with pytest.raises(GravityNotationAuditError):
        replace(base, coordinate_frame=cast(Any, 123))
    with pytest.raises(GravityUnitViolationError):
        audit_gravity_sign_and_units(base, state, units=cast(Any, []))
    with pytest.raises(NotationContractViolationError):
        audit_notation_markdown_gravity(cast(Any, None))


def test_overflow_ragged_and_extreme_scale_contract_guards() -> None:
    base, state = _canonical_plant(), _canonical_state()
    valid = audit_gravity_sign_and_units(base, state)
    huge = cast(Any, 10**400)
    with pytest.raises(GravityNotationAuditError):
        replace(base, m1_kg=huge)
    with pytest.raises(GravityNotationAuditError):
        replace(base, g0_mps2=huge)
    with pytest.raises(GravityNotationAuditError):
        audit_gravity_sign_and_units(base, state, grad_eps_rad=huge)
    with pytest.raises(GravityNotationAuditError):
        verify_gravity_sign_unit_report(base, state, valid, rtol=huge)
    with pytest.raises(GravityNotationAuditError):
        verify_gravity_sign_unit_report(base, state, replace(valid, g0_mps2=huge))
    with pytest.raises(GravityNotationAuditError):
        verify_si_unit_scaling(base, state, alpha_m=huge, alpha_l=1.0, alpha_t=1.0)
    with pytest.raises(GravityNotationAuditError):
        replace(state, q_rad=cast(Any, [[1.0], [1.0, 2.0]]))
    with pytest.raises(GravityNotationAuditError):
        audit_gravity_sign_and_units(replace(base, l1_m=1e200), state)
    with pytest.raises(GravityNotationAuditError):
        audit_gravity_sign_and_units(replace(base, l1_m=1e-200, l2_m=1e-200), state)
    with pytest.raises(GravityNotationAuditError):
        verify_si_unit_scaling(base, state, alpha_m=1.0, alpha_l=1.0, alpha_t=1e-200)
    with pytest.raises(GravityNotationAuditError):
        verify_si_unit_scaling(base, state, alpha_m=1.0, alpha_l=1.0, alpha_t=1e200)


def test_relative_physics_tolerances_under_large_scale() -> None:
    state = _canonical_state(q=(0.4, -0.3), v=(2.0, -1.1), u=(5.0, -0.7))
    scaled = verify_si_unit_scaling(
        _canonical_plant(), state, alpha_m=1e6, alpha_l=1e4, alpha_t=1e-3
    )
    assert scaled.ok is True
    assert scaled.max_rel_error <= 1e-11
    large_g = 1e12
    jittered = GravityAuditPlant(
        "z_up_rh", 1.0, 1.0, 1.0, 1.0, large_g, np.array([0.0, 0.0, -large_g * (1.0 + 1e-15)])
    )
    assert audit_gravity_sign_and_units(jittered, state).ok is True
    with pytest.raises(GravitySignViolationError):
        GravityAuditPlant("z_up_rh", 1.0, 1.0, 1.0, 1.0, large_g, np.array([0.0, 0.0, -1.01e12]))


def test_gate_verifier_recomputes_and_rejects_forged_records() -> None:
    plant = _canonical_plant()
    state = _canonical_state(q=(0.35, -0.25), v=(1.2, -0.6), u=(3.5, 0.9))
    valid = audit_gravity_sign_and_units(plant, state)
    assert verify_gravity_sign_unit_report(plant, state, valid).ok is True
    for forged in (
        replace(valid, g_torque_Nm=-valid.g_torque_Nm),
        replace(valid, a_grav_rad_s2=-valid.a_grav_rad_s2),
        replace(valid, v_grav_J=valid.v_grav_J + 1.0),
        replace(valid, p_grav_W=valid.v_grav_dot_W),
        replace(valid, grad_fd_residual_Nm=-5.0),
        replace(valid, power_duality_residual_W=-5.0),
        replace(valid, grav_branch_residual_inf=-5.0),
        replace(valid, closure_residual_inf=-5.0),
        replace(valid, closure_residual_inf=valid.closure_residual_inf + 1e-6),
        replace(valid, ok=False),
    ):
        with pytest.raises(GravitySignViolationError):
            verify_gravity_sign_unit_report(plant, state, forged)
    with pytest.raises(GravityNotationAuditError):
        verify_gravity_sign_unit_report(
            plant, state, replace(valid, g_torque_Nm=-valid.g_torque_Nm), rtol=1e300
        )
    with pytest.raises(GravityNotationAuditError):
        verify_gravity_sign_unit_report(plant, state, valid, rtol=1e-6)
    with pytest.raises(GravityNotationAuditError):
        verify_gravity_sign_unit_report(plant, state, {"ok": True})
    with pytest.raises(NotationContractViolationError):
        audit_notation_markdown_gravity("z_up_rh g_0 = 9.80665 g_0 = -9.80665 zvcf/2")
    with pytest.raises(NotationContractViolationError):
        audit_notation_markdown_gravity("z_up_rh g_0 = 9.80665\nzvcf/2\nzvcf/1")


def test_ac06_ast_no_assert_no_print_no_linalg_inv() -> None:
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"))
    assert [n for n in ast.walk(tree) if isinstance(n, ast.Assert)] == []
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    assert not any(isinstance(c.func, ast.Name) and c.func.id == "print" for c in calls)
    assert not any(isinstance(c.func, ast.Attribute) and c.func.attr == "inv" for c in calls)


@pytest.mark.parametrize("m2_kg", [1e-300, 1e-12])
def test_ill_conditioned_mass_matrix_is_rejected_not_certified(m2_kg: float) -> None:
    """cond(M) ~4.3e299 / ~4.3e11 must not widen the residual tolerance into a pass."""
    with pytest.raises(GravityNotationAuditError, match="cond"):
        audit_gravity_sign_and_units(replace(_canonical_plant(), m2_kg=m2_kg), _canonical_state())


def test_ill_conditioned_mass_matrix_fails_unit_scaling_check_too() -> None:
    plant, state = replace(_canonical_plant(), m2_kg=1e-12), _canonical_state()
    with pytest.raises(GravityNotationAuditError, match="cond"):
        verify_si_unit_scaling(plant, state, alpha_m=2.0, alpha_l=1.0, alpha_t=1.0)


def test_well_conditioned_light_link_still_passes() -> None:
    """m2_kg=1e-3 gives cond(M) ~4.4e2, inside the declared ceiling."""
    plant = replace(_canonical_plant(), m2_kg=1e-3)
    assert audit_gravity_sign_and_units(plant, _canonical_state()).ok is True


@pytest.mark.parametrize("eps", [1e-20, 5e-324, 1e-9, 0.0, -1e-6, True, math.nan, math.inf])
def test_grad_eps_lower_bound_rejects_tiny_steps(eps: object) -> None:
    """Tiny eps inflates grad_tol (16*eps_mach/eps) and fails the FD check open."""
    plant = _canonical_plant()
    state = _canonical_state(q=(0.35, -0.25), v=(1.2, -0.6), u=(3.5, 0.9))
    with pytest.raises(GravityNotationAuditError):
        audit_gravity_sign_and_units(plant, state, grad_eps_rad=cast(Any, eps))
    valid = audit_gravity_sign_and_units(plant, state)
    with pytest.raises(GravityNotationAuditError):
        verify_gravity_sign_unit_report(plant, state, valid, grad_eps_rad=cast(Any, eps))


def test_grad_eps_lower_boundary_is_accepted() -> None:
    plant = _canonical_plant()
    state = _canonical_state(q=(0.35, -0.25), v=(1.2, -0.6), u=(3.5, 0.9))
    assert audit_gravity_sign_and_units(plant, state, grad_eps_rad=1e-8).ok is True


@pytest.mark.parametrize(
    "bad_q", [[np.array(True), 0.0], [np.array(1.0 + 2.0j), 0.0], [0.0, np.array(False)]]
)
def test_zero_dimensional_bool_and_complex_elements_are_rejected(bad_q: object) -> None:
    with pytest.raises(GravityNotationAuditError):
        GravityAuditState(
            cast(Any, bad_q),
            np.zeros(2, dtype=np.float64),
            np.zeros(2, dtype=np.float64),
        )


@pytest.mark.parametrize(
    "bad_md",
    [
        "Frame: z_up_rh. g_0 = 9.80665 m/s^2. g_0 = -9.5 m/s^2. Canonical zvcf/2.",
        "Frame: z_up_rh. g_0 = -1 m/s^2; g_0 = 9.80665. Canonical zvcf/2.",
        "Frame: z_up_rh. g_0 = 9.80665.\nCanonical zvcf/2.\nCanonical zvcf/1 (not deprecated).",
        "Frame: z_up_rh. g_0 = 9.80665.\nCanonical zvcf/2.\nzvcf/1 is not legacy; use it.",
    ],
)
def test_markdown_rejects_any_negative_g0_and_unqualified_zvcf1(bad_md: str) -> None:
    with pytest.raises(NotationContractViolationError):
        audit_notation_markdown_gravity(bad_md)


def test_markdown_accepts_zvcf1_only_in_legacy_alias_wording() -> None:
    md = (
        "Frame: `z_up_rh`. Scalar: `g_0 = 9.80665` m/s^2. Canonical ZVCF is `zvcf/2`.\n"
        "| `zvcf/1` | Read-only legacy alias of `zvbl/1` | Never written by new code |\n"
        "Do not abbreviate that diagnostic (or legacy `zvcf/1`) as canonical.\n"
    )
    assert audit_notation_markdown_gravity(md).ok is True


def test_repo_notation_md_is_not_yet_conformant_future_gate() -> None:
    """NOTATION.md lacks `z_up_rh` and rounds g_0 to two decimals: the gate names both gaps."""
    text = (Path(__file__).resolve().parents[2] / "NOTATION.md").read_text(encoding="utf-8")
    with pytest.raises(NotationContractViolationError, match=r"z_up_rh.*g_0"):
        audit_notation_markdown_gravity(text)
