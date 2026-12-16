"""Float64 oracle for upper/lower closed-loop multiplier decoupling (Epic #5968).

Pins ``scripts/grf_observability/upper_lower_decoupling_oracle.py``: the
direct-sum split of ker(J_total^T), zero GRF and lower-torque leakage from an
upper-loop squeeze at fixed kinematics, and the two falsifiable breakdowns
(a forward-dynamics kinematic shift and a shared base-wrench direction).
Every expected number below is derived by hand in the test comments.
"""

from __future__ import annotations

import numpy as np
import pytest

from scripts.grf_observability.upper_lower_decoupling_oracle import (
    DecouplingOracleError,
    PartitionDims,
    probe_kinematic_shift_grf,
    probe_upper_squeeze_leakage,
    verify_upper_lower_decoupling,
)


def _planar_decoupled_fixture() -> tuple[PartitionDims, np.ndarray, np.ndarray]:
    """2D (d=3, n_L=4, n_U=4) bilateral contact (m_L=6) + internal grip loop (m_U=3)."""
    dims = PartitionDims(d=3, n_lower=4, n_upper=4)
    j_lb = np.array(
        [
            [1.0, 0.0, -1.0],
            [0.0, 1.0, -0.5],
            [0.0, 0.0, 1.0],
            [1.0, 0.0, -1.0],
            [0.0, 1.0, 0.5],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float64,
    )
    leg = np.array([[1.0, 0.0], [0.0, 1.0], [0.0, 0.0]], dtype=np.float64)
    j_lq = np.block([[leg, np.zeros((3, 2))], [np.zeros((3, 2)), leg]])
    j_lower = np.hstack([j_lb, j_lq, np.zeros((6, 4), dtype=np.float64)])

    j_ub = np.zeros((3, 3), dtype=np.float64)
    j_uq = np.array(
        [
            [1.0, 0.0, -1.0, 0.0],
            [0.0, 1.0, 0.0, -1.0],
            [1.0, 0.0, -1.0, 0.0],
        ],
        dtype=np.float64,
    )
    j_upper = np.hstack([j_ub, np.zeros((3, 4), dtype=np.float64), j_uq])
    return dims, j_lower, j_upper


def test_planar_direct_sum_nullspace_decoupling_exact() -> None:
    # N_lower: forces zeroed by J_L,q^T, the two foot moments cancel -> dim 1.
    # N_upper: rows 0 and 2 coincide -> lambda = (1, 0, -1) -> dim 1.
    dims, j_lower, j_upper = _planar_decoupled_fixture()
    res = verify_upper_lower_decoupling(j_lower, j_upper, dims)
    assert res.dim_lower == 1
    assert res.dim_upper == 1
    assert res.dim_total == 2
    assert res.coupling_defect == 0
    assert res.direct_sum_holds is True
    assert res.projector_residual <= 1e-12


def test_upper_null_squeeze_and_active_grip_zero_grf_leakage() -> None:
    dims, j_lower, j_upper = _planar_decoupled_fixture()
    delta_null = np.array([25.0, 0.0, -25.0], dtype=np.float64)
    r_null = probe_upper_squeeze_leakage(j_lower, j_upper, dims, delta_null)
    assert r_null.base_wrench_leak_inf <= 1e-13
    assert r_null.grf_leak_inf <= 1e-13
    assert r_null.lower_torque_leak_inf <= 1e-13
    assert r_null.upper_torque_delta_inf <= 1e-13

    # J_U,q^T (10, -5, 10) = (20, -5, -20, 5): only the upper torques move.
    delta_act = np.array([10.0, -5.0, 10.0], dtype=np.float64)
    r_act = probe_upper_squeeze_leakage(j_lower, j_upper, dims, delta_act)
    assert r_act.base_wrench_leak_inf <= 1e-13
    assert r_act.grf_leak_inf <= 1e-13
    assert r_act.lower_torque_leak_inf <= 1e-13
    assert np.isclose(r_act.upper_torque_delta_inf, 20.0, atol=1e-12)


def test_kinematic_shift_breaks_grf_invariance_finding5() -> None:
    dims, j_lower, _ = _planar_decoupled_fixture()
    mass = 10.0 * np.eye(11, dtype=np.float64)
    mass[0, 7] = mass[7, 0] = 2.0  # SPD inertial coupling M_{b,U}[0,0] = 2.0
    dv_upper = np.array([3.0, 0.0, 0.0, 0.0], dtype=np.float64)

    rep = probe_kinematic_shift_grf(j_lower, mass, dims, dv_upper)
    np.testing.assert_allclose(rep.delta_base_wrench, [6.0, 0.0, 0.0], atol=1e-12)
    # Minimum-norm solution 5.4 c0 + 2.4 c2 has norm sqrt(32.4).
    assert np.isclose(rep.grf_shift_norm, np.sqrt(32.4), atol=1e-12)
    assert rep.wrench_closure_inf <= 1e-12


def test_nontrivial_base_wrench_intersection_breaks_direct_sum() -> None:
    dims, j_lower, j_upper = _planar_decoupled_fixture()
    j_upper_coupled = j_upper.copy()
    # Maps ker(J_U,q^T) = span{[1,0,-1]} to [0,0,2]^T, colliding with J_L,b^T(ker J_L,q^T)
    j_upper_coupled[:, :3] = np.array(
        [[0.0, 0.0, 1.0], [0.0, 0.0, 0.0], [0.0, 0.0, -1.0]], dtype=np.float64
    )
    res = verify_upper_lower_decoupling(j_lower, j_upper_coupled, dims)
    assert res.dim_lower == 1
    assert res.dim_upper == 0
    assert res.dim_total == 2
    assert res.coupling_defect == 1
    assert res.direct_sum_holds is False
    assert res.projector_residual > 1e-3


def test_spatial_3d_d6_direct_sum_and_zero_leakage() -> None:
    dims = PartitionDims(d=6, n_lower=6, n_upper=6)
    j_lb = np.vstack([np.eye(6, dtype=np.float64), np.eye(6, dtype=np.float64)])
    leg3 = np.vstack([np.eye(3, dtype=np.float64), np.zeros((3, 3), dtype=np.float64)])
    j_lq = np.block([[leg3, np.zeros((6, 3))], [np.zeros((6, 3)), leg3]])
    j_lower = np.hstack([j_lb, j_lq, np.zeros((12, 6), dtype=np.float64)])

    j_uq = np.zeros((6, 6), dtype=np.float64)
    j_uq[:5, :5] = np.eye(5, dtype=np.float64)
    j_uq[5, 0] = 1.0  # Row 5 == Row 0 => dim(N_upper) == 1
    j_upper = np.hstack([np.zeros((6, 6)), np.zeros((6, 6)), j_uq])

    res = verify_upper_lower_decoupling(j_lower, j_upper, dims)
    assert res.dim_lower == 3  # 6 unactuated foot moment rows minus 3 base moment eqs
    assert res.dim_upper == 1
    assert res.dim_total == 4
    assert res.direct_sum_holds is True
    assert res.projector_residual <= 1e-12

    squeeze = np.array([12.0, 0.0, 0.0, 0.0, 0.0, -12.0], dtype=np.float64)
    leak = probe_upper_squeeze_leakage(j_lower, j_upper, dims, squeeze)
    assert leak.grf_leak_inf <= 1e-13
    assert leak.lower_torque_leak_inf <= 1e-13


def test_reports_do_not_mutate_caller_arrays() -> None:
    dims, j_lower, j_upper = _planar_decoupled_fixture()
    before = (j_lower.copy(), j_upper.copy())
    verify_upper_lower_decoupling(j_lower, j_upper, dims)
    np.testing.assert_array_equal(j_lower, before[0])
    np.testing.assert_array_equal(j_upper, before[1])
    mass = 10.0 * np.eye(11, dtype=np.float64)
    rep = probe_kinematic_shift_grf(j_lower, mass, dims, np.ones(4, dtype=np.float64))
    assert rep.delta_base_wrench.flags.writeable is False
    assert rep.grf_shift_norm == 0.0


@pytest.mark.parametrize("bad_val", [np.nan, np.inf, -np.inf])
def test_dbc_rejects_nonfinite_and_bool_and_non_spd(bad_val: float) -> None:
    dims, j_lower, j_upper = _planar_decoupled_fixture()
    j_bad = j_lower.copy()
    j_bad[0, 0] = bad_val
    with pytest.raises(DecouplingOracleError):
        verify_upper_lower_decoupling(j_bad, j_upper, dims)

    with pytest.raises(DecouplingOracleError):
        verify_upper_lower_decoupling(j_lower.astype(bool), j_upper, dims)

    # Cross-support violation: non-zero upper-joint column inside J_lower
    j_cross = j_lower.copy()
    j_cross[0, 7] = 1.0
    with pytest.raises(DecouplingOracleError):
        verify_upper_lower_decoupling(j_cross, j_upper, dims)

    # Non-SPD mass matrix rejected
    mass_bad = np.eye(11, dtype=np.float64)
    mass_bad[0, 0] = -1.0
    with pytest.raises(DecouplingOracleError):
        probe_kinematic_shift_grf(j_lower, mass_bad, dims, np.ones(4, dtype=np.float64))


def test_dbc_rejects_bad_dims_complex_shape_and_asymmetric_mass() -> None:
    for bad_dims in [(2, 4, 4), (3, 0, 4), (3, 4, 0), (True, 4, 4), (3, 4.0, 4)]:
        with pytest.raises(DecouplingOracleError):
            PartitionDims(*bad_dims)  # type: ignore[arg-type]
    dims, j_lower, j_upper = _planar_decoupled_fixture()
    with pytest.raises(DecouplingOracleError):
        verify_upper_lower_decoupling(j_lower.astype(complex), j_upper, dims)
    with pytest.raises(DecouplingOracleError):
        verify_upper_lower_decoupling(j_lower[:, :10], j_upper, dims)
    with pytest.raises(DecouplingOracleError):
        probe_upper_squeeze_leakage(j_lower, j_upper, dims, np.ones(2, dtype=np.float64))
    asym = 10.0 * np.eye(11, dtype=np.float64)
    asym[0, 7] = 1.0
    with pytest.raises(DecouplingOracleError):
        probe_kinematic_shift_grf(j_lower, asym, dims, np.ones(4, dtype=np.float64))
