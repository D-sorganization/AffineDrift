"""Failing-first suite: two-order resultant parity and null-space ZTCF invariance (#5122)."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest

from src.affine_control.ztcf_zvcf_order_parity_5122 import (
    OrderParityContractError,
    OrderParityMismatchError,
    ProvenanceContractError,
    validate_ud_swing_provenance,
    verify_nullspace_ztcf_invariance,
    verify_two_order_resultant_parity,
)


def _valid_ud_meta() -> dict[str, object]:
    return {
        "source_repository": "D-sorganization/UpstreamDrift",
        "upstream_issue": "UpstreamDrift#13624",
        "upstream_commit": "a" * 40,
        "tree_dirty": False,
        "evaluation_mode": "instantaneous_pointwise",
        "zvcf_mode": "control_only",
        "zvcf_excludes_preload": True,
        "additive_rollout_allowed": False,
        "coordinate_frame": "z_up_rh",
    }


def _planar_2dof_fixture() -> dict[str, np.ndarray]:
    # M = 2 I, J = [[1, 1]], B = I, h = [4, 0], u = [8, 0]
    # P_N^T = [[0.5, -0.5], [-0.5, 0.5]] => a_ztcf = [-1, 1], a_zvcf_ctrl = [2, -2]
    return {
        "M": np.diag([2.0, 2.0]),
        "J": np.array([[1.0, 1.0]]),
        "B": np.eye(2),
        "h": np.array([4.0, 0.0]),
        "u": np.array([8.0, 0.0]),
        "delta_u_null": np.array([5.0, 5.0]),  # in im(J^T)
        "delta_u_act": np.array([4.0, -4.0]),  # motion space
    }


def _realistic_swing_load_fixture() -> dict[str, np.ndarray]:
    """AD-A-02 concrete_cases load: |h| ~ 192 N m, |u| ~ 71 N m, accelerations ~ 2.5e2."""
    return {
        "M": np.array([[2.8, 0.95], [0.95, 0.95]]),
        "J": np.array([[0.7, 0.3]]),
        "B": np.eye(2),
        "h": np.array([170.0, -90.0]),
        "u": np.array([61.0, -37.0]),
        "delta_u_null": np.array([0.7, 0.3]),  # in im(J^T)
        "delta_u_act": np.array([3.3, -1.1]),  # motion space
    }


def _call_invariance(fx: dict[str, np.ndarray], **kwargs: float) -> object:
    return verify_nullspace_ztcf_invariance(
        fx["M"],
        fx["J"],
        fx["B"],
        fx["h"],
        fx["u"],
        fx["delta_u_null"],
        fx["delta_u_act"],
        **kwargs,
    )


def test_ud13624_provenance_accepts_clean_pointwise_export() -> None:
    t = np.array([0.0, 0.005, 0.010])
    rep = validate_ud_swing_provenance(_valid_ud_meta(), t)
    assert rep.ok is True
    assert rep.frame_count == 3
    assert rep.upstream_commit == "a" * 40
    assert rep.duration_s == pytest.approx(0.010)


@pytest.mark.parametrize(
    "field,bad_value",
    [
        ("source_repository", "D-sorganization/AffineDrift"),
        ("upstream_issue", "UpstreamDrift#1"),
        ("upstream_commit", "deadbeef"),
        ("upstream_commit", "A" * 40),
        ("tree_dirty", True),
        ("tree_dirty", 0),
        ("evaluation_mode", "integrated_rollout"),
        ("zvcf_mode", "raw_with_gravity"),
        ("zvcf_excludes_preload", False),
        ("additive_rollout_allowed", True),
        ("coordinate_frame", "y_up"),
    ],
)
def test_ud13624_provenance_fails_closed(field: str, bad_value: object) -> None:
    meta = _valid_ud_meta()
    meta[field] = bad_value
    with pytest.raises(ProvenanceContractError):
        validate_ud_swing_provenance(meta, np.array([0.0, 0.01]))


def test_ud13624_provenance_rejects_missing_key() -> None:
    meta = _valid_ud_meta()
    del meta["zvcf_mode"]
    with pytest.raises(ProvenanceContractError):
        validate_ud_swing_provenance(meta, np.array([0.0, 0.01]))


@pytest.mark.parametrize(
    "bad_time",
    [
        np.array([0.0]),
        np.array([0.0, 0.0]),
        np.array([0.0, 0.02, 0.01]),
        np.array([0.0, np.nan]),
        np.array([[0.0, 0.01]]),
        np.array([True, False]),
    ],
)
def test_ud13624_provenance_rejects_bad_time_axis(bad_time: np.ndarray) -> None:
    with pytest.raises(ProvenanceContractError):
        validate_ud_swing_provenance(_valid_ud_meta(), bad_time)


def test_two_order_tip_to_tail_resultant_parity_exact_and_batch() -> None:
    a_ztcf = np.array([[-1.0, 1.0], [-0.5, 0.5]])
    a_zvcf = np.array([[2.0, -2.0], [1.25, -1.25]])
    a_tot = np.array([[1.0, -1.0], [0.75, -0.75]])
    rep = verify_two_order_resultant_parity(a_ztcf, a_zvcf, a_tot)
    assert rep.ok is True
    assert rep.order_parity_inf <= 1e-14
    assert rep.closure_residual_inf <= 1e-12
    np.testing.assert_allclose(rep.resultant_ztcf_first, a_tot, atol=1e-14, rtol=0.0)
    np.testing.assert_allclose(rep.resultant_zvcf_first, a_tot, atol=1e-14, rtol=0.0)


def test_two_order_parity_rejects_double_counted_gravity_closure_drift() -> None:
    a_ztcf = np.array([-1.0, 1.0])
    a_zvcf_double_grav = np.array([1.25, -1.25])
    a_tot = np.array([1.0, -1.0])
    with pytest.raises(OrderParityMismatchError):
        verify_two_order_resultant_parity(a_ztcf, a_zvcf_double_grav, a_tot)


def test_two_order_parity_rejects_shape_mismatch_and_negative_tolerance() -> None:
    ok = np.array([1.0, -1.0])
    with pytest.raises(OrderParityContractError):
        verify_two_order_resultant_parity(ok, np.array([1.0, -1.0, 0.0]), ok)
    with pytest.raises(OrderParityContractError):
        verify_two_order_resultant_parity(ok, ok, 2 * ok, closure_atol=-1.0)
    with pytest.raises(OrderParityContractError):
        verify_two_order_resultant_parity(ok, ok, 2 * ok, parity_atol=True)


@pytest.mark.parametrize(
    "bad_vec",
    [
        np.array([True, False]),
        np.array([np.nan, 0.0]),
        np.array([np.inf, 0.0]),
        np.array([1.0 + 1.0j, 0.0]),
    ],
)
def test_pre_coercion_dbc_rejects_bool_nan_inf_complex(bad_vec: np.ndarray) -> None:
    ok = np.array([1.0, -1.0])
    with pytest.raises(OrderParityContractError):
        verify_two_order_resultant_parity(bad_vec, ok, ok)


def test_nullspace_torque_perturbation_and_ztcf_invariance() -> None:
    rep = _call_invariance(_planar_2dof_fixture())
    assert rep.ok is True
    assert rep.ztcf_invariance_inf <= 1e-14
    assert rep.null_torque_accel_leak_inf <= 1e-12
    assert rep.act_delta_closure_inf <= 1e-12
    assert rep.constraint_tangency_inf <= 1e-12
    np.testing.assert_allclose(rep.a_ztcf, [-1.0, 1.0], atol=1e-12, rtol=0.0)
    np.testing.assert_allclose(rep.a_zvcf_ctrl, [2.0, -2.0], atol=1e-12, rtol=0.0)


def test_nullspace_invariance_rejects_non_constraint_range_null_perturbation() -> None:
    fx = _planar_2dof_fixture()
    fx["delta_u_null"] = np.array([5.0, 0.0])
    with pytest.raises(OrderParityMismatchError):
        _call_invariance(fx)


def test_invariance_accepts_realistic_loads() -> None:
    rep = _call_invariance(_realistic_swing_load_fixture())
    assert rep.ok is True
    # Measured drift is 5.684e-14 at these accelerations, above the retired
    # absolute 1e-14 bound, so a pass only happens because the bound is relative.
    assert rep.ztcf_invariance_inf > 1e-14


def test_invariance_rejects_constraint_range_leak_at_realistic_loads() -> None:
    fx = _realistic_swing_load_fixture()
    fx["delta_u_null"] = np.array([0.7, -0.3])
    with pytest.raises(OrderParityMismatchError, match="null leak"):
        _call_invariance(fx)


@pytest.mark.parametrize(
    "key,bad",
    [
        ("M", np.array([[2.0, 1.0], [0.0, 2.0]])),
        ("M", np.array([[1.0, 0.0], [0.0, -1.0]])),
        ("J", np.array([[1.0, 1.0, 1.0]])),
        ("h", np.array([4.0, 0.0, 0.0])),
        ("u", np.array([8.0])),
        ("delta_u_act", np.array([np.inf, 0.0])),
    ],
)
def test_nullspace_invariance_rejects_bad_inputs(key: str, bad: np.ndarray) -> None:
    fx = _planar_2dof_fixture()
    fx[key] = bad
    with pytest.raises(OrderParityContractError):
        _call_invariance(fx)


@pytest.mark.parametrize("eps", [-1e-3, True, float("nan")])
def test_nullspace_invariance_rejects_bad_eps(eps: float) -> None:
    with pytest.raises(OrderParityContractError):
        _call_invariance(_planar_2dof_fixture(), eps=eps)


def test_reports_are_frozen_and_inputs_unmutated() -> None:
    fx = _planar_2dof_fixture()
    snapshot = {key: value.copy() for key, value in fx.items()}
    meta = _valid_ud_meta()
    meta_before = dict(meta)
    reports = [
        _call_invariance(fx),
        verify_two_order_resultant_parity(
            np.array([-1.0, 1.0]), np.array([2.0, -2.0]), np.array([1.0, -1.0])
        ),
        validate_ud_swing_provenance(meta, np.array([0.0, 0.01])),
    ]
    for rep in reports:
        with pytest.raises(dataclasses.FrozenInstanceError):
            rep.ok = False  # type: ignore[misc]
    for key, value in snapshot.items():
        np.testing.assert_array_equal(fx[key], value)
    assert meta == meta_before
