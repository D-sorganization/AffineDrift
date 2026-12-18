# Refs #5550
from __future__ import annotations

import ast
import inspect
import math
from typing import Any, cast

import numpy as np
import pytest

from src.affine_control.option_a_amendment_contract import check_task_coordinate
from src.option_a.ic_grid_a4_thresholds import (
    A4ThresholdContractError,
    CanonicalICGrid,
    ICGridBoundsError,
    PlanarTwoLinkKinematics,
    SpaceTransferError,
    _scalar,
    build_canonical_ic_grid,
    compute_space_disagreement_rate,
    evaluate_a4_thresholds,
    export_ic_fk_manifest,
)

pytestmark = pytest.mark.unit


def _kin() -> PlanarTwoLinkKinematics:
    return PlanarTwoLinkKinematics(link1_m=0.45, link2_m=0.55)


def _eval(
    x_k: np.ndarray,
    x_next: np.ndarray,
    u_k: np.ndarray,
    mode: str,
    cert: bool,
    board: str,
    rem: float | None = None,
    t_flag_s: float = 0.120,
    t_failure_s: float = 0.185,
) -> Any:
    a_k = np.broadcast_to(np.eye(4), (2, 4, 4)).copy()
    b_k = np.broadcast_to(np.array([[0.0], [0.0], [1.0], [-1.0]]), (2, 4, 1)).copy()
    return evaluate_a4_thresholds(
        fixture_id="fixture_opt_a_01",
        kinematics=_kin(),
        x_k=x_k,
        x_next_fixture=x_next,
        a_k=a_k,
        b_k=b_k,
        u_k=u_k,
        q_ref_rad=np.zeros((2, 2)),
        t_flag_s=t_flag_s,
        t_failure_s=t_failure_s,
        recovery_threshold_rad=0.05,
        readout_threshold_m=0.04,
        space_transfer_mode=mode,
        metre_bound_certified=cert,
        adr0003_board_status=board,
        remainder_bound_m=rem,
    )


def test_ic_grid_canonical_sorting_and_sha256_invariance() -> None:
    amps = np.linspace(-0.09, 0.09, 12, dtype=np.float64)
    kw: dict[str, Any] = {
        "fixture_id": "f1",
        "x_nominal": np.array([0.10, -0.10, 0.0, 0.0]),
        "unit_direction": np.array([0.6, 0.8, 0.0, 0.0]),
        "recovery_threshold_rad": 0.15,
        "lower_bounds": np.array([-0.30, -0.30, -0.50, -0.50]),
        "upper_bounds": np.array([0.30, 0.30, 0.50, 0.50]),
    }
    grid_a = build_canonical_ic_grid(**kw, amplitudes_rad=amps)
    grid_b = build_canonical_ic_grid(**kw, amplitudes_rad=amps[::-1].copy())
    assert grid_a.n_ic == 12 and grid_a.state_dim == 4
    assert grid_a.single_fixture_only is True and grid_a.rng_used is False
    assert np.array_equal(grid_a.amplitudes_rad, amps)
    assert np.array_equal(grid_a.states, grid_b.states)

    kin = _kin()
    man_a = export_ic_fk_manifest(grid=grid_a, kinematics=kin, amendment_sha256="a" * 64)
    man_b = export_ic_fk_manifest(grid=grid_b, kinematics=kin, amendment_sha256="a" * 64)
    assert man_a["schema_version"] == "affinedrift.option-a-ic-fk-grid/v1"
    assert man_a["units"] == "m" and man_a["state_dim"] == 4
    assert (
        man_a["manifest_sha256"] == man_b["manifest_sha256"] and len(man_a["manifest_sha256"]) == 64
    )


@pytest.mark.parametrize(
    "bad_amps",
    [
        np.linspace(-0.05, 0.05, 9),
        np.linspace(-0.05, 0.05, 21),
        np.array([0.0] * 10),
        np.array([True] * 10),
        np.array([np.nan] + [0.01 * i for i in range(9)]),
    ],
)
def test_ic_grid_rejects_cardinality_duplicates_bool_and_nan(bad_amps: np.ndarray) -> None:
    z, e, lo, hi = np.zeros(4), np.array([1.0, 0.0, 0.0, 0.0]), np.full(4, -0.5), np.full(4, 0.5)
    with pytest.raises((ICGridBoundsError, A4ThresholdContractError)):
        build_canonical_ic_grid(
            fixture_id="f1",
            x_nominal=z,
            unit_direction=e,
            amplitudes_rad=bad_amps,
            lower_bounds=lo,
            upper_bounds=hi,
            recovery_threshold_rad=0.20,
        )


def test_a4_three_frozen_inputs_and_sci_fourth_clause() -> None:
    x_k = np.array([[0.0, 0.0, 0.1, -0.1], [0.02, -0.01, 0.1, -0.1]])
    x_next = np.array([[0.021, -0.009, 0.105, -0.095], [0.042, -0.018, 0.11, -0.09]])
    u_k = np.array([[0.005], [0.010]])
    with pytest.raises(SpaceTransferError):
        _eval(x_k, x_next, u_k, "rad_space_only", True, "PENDING")
    res = _eval(x_k, x_next, u_k, "rad_space_only", False, "PENDING")
    b0 = np.array([[0.0], [0.0], [1.0], [-1.0]])
    np.testing.assert_allclose(res.p_k_m[0], np.array([0.0, 1.0, 0.0]), atol=1e-12, rtol=0.0)
    np.testing.assert_allclose(res.d_k[0], x_next[0] - (x_k[0] + b0 @ u_k[0]), atol=1e-12, rtol=0.0)
    assert math.isclose(res.lead_time_s, 0.065, rel_tol=0.0, abs_tol=1e-12)
    assert res.flag_precedes_failure is True and res.is_measured_residual is True
    assert res.single_fixture_only is True
    assert res.generalizable_claim_allowed is False and res.public_claim_unlocked is False
    with pytest.raises(SpaceTransferError):
        _eval(x_k, x_next, u_k, "jacobian_linearized_metre", True, "PENDING", 1e-9)
    res_j = _eval(x_k, x_next, u_k, "jacobian_linearized_metre", True, "APPROVED", 1e-2)
    assert res_j.metre_bound_certified is True and res_j.public_claim_unlocked is True


def test_honest_joint_vs_distal_tip_disagreement_rate() -> None:
    kin = _kin()
    rad_pass = np.array([True] * 10, dtype=bool)
    metre_pass = np.array([True] * 6 + [False] * 4, dtype=bool)
    report = compute_space_disagreement_rate(rad_space_pass=rad_pass, metre_readout_pass=metre_pass)
    assert report.n_ic == 10 and report.disagreement_count == 4
    assert report.rad_pass_metre_fail_count == 4 and report.rad_fail_metre_pass_count == 0
    assert math.isclose(report.disagreement_rate, 0.40, rel_tol=0.0, abs_tol=1e-12)
    assert np.array_equal(report.rad_space_pass, rad_pass) and np.array_equal(
        report.metre_readout_pass, metre_pass
    )
    dq_s = np.linalg.norm(kin.forward([0.10, 0.0]) - kin.forward([0.0, 0.0]))
    dq_f = np.linalg.norm(kin.forward([0.10, 2.5]) - kin.forward([0.0, 2.6]))
    assert dq_s > 0.09 and dq_f < 0.06


def test_ast_hygiene_no_bare_assert_print_or_rng_in_module() -> None:
    import src.option_a.ic_grid_a4_thresholds as mod

    nodes = list(ast.walk(ast.parse(inspect.getsource(mod))))
    assert not any(isinstance(n, ast.Assert) for n in nodes)
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in nodes
    )
    assert not any(
        isinstance(n, ast.Import) and any(a.name.split(".")[0] == "random" for a in n.names)
        for n in nodes
    )
    assert not any(isinstance(n, ast.Attribute) and n.attr == "random" for n in nodes)


def test_public_claim_stays_locked_when_thresholds_fail_despite_board_approval() -> None:
    x_k = np.array([[2.0, 2.0, 0.0, 0.0], [2.0, 2.0, 0.0, 0.0]])
    res = _eval(x_k, x_k.copy(), np.zeros((2, 1)), "rad_space_only", False, "APPROVED")
    assert res.rad_space_pass is False and res.metre_readout_pass is False
    assert res.public_claim_unlocked is False


def test_public_claim_stays_locked_when_flag_does_not_precede_failure() -> None:
    x_k = np.array([[0.0, 0.0, 0.1, -0.1], [0.02, -0.01, 0.1, -0.1]])
    res = _eval(
        x_k,
        x_k.copy(),
        np.zeros((2, 1)),
        "rad_space_only",
        False,
        "APPROVED",
        t_flag_s=0.185,
        t_failure_s=0.120,
    )
    assert res.flag_precedes_failure is False
    assert res.public_claim_unlocked is False


def test_transfer_mode_and_certification_require_strict_types() -> None:
    x_k = np.array([[0.0, 0.0, 0.1, -0.1], [0.02, -0.01, 0.1, -0.1]])
    u_k = np.zeros((2, 1))
    with pytest.raises(SpaceTransferError):
        _eval(x_k, x_k.copy(), u_k, "jacobian_linearized_metre", cast(Any, 1), "APPROVED", 1e-2)
    with pytest.raises(SpaceTransferError):
        _eval(x_k, x_k.copy(), u_k, cast(Any, ["rad_space_only"]), False, "APPROVED")


def test_non_string_board_status_fails_closed() -> None:
    """A non-str board status must not unlock the claim via array truthiness."""
    x_k = np.array([[0.0, 0.0, 0.1, -0.1], [0.02, -0.01, 0.1, -0.1]])
    u_k = np.zeros((2, 1))
    for bad_status in (np.array(["APPROVED"]), ["APPROVED"]):
        with pytest.raises(A4ThresholdContractError):
            _eval(x_k, x_k.copy(), u_k, "rad_space_only", False, cast(Any, bad_status))


def test_fk_matches_the_option_a_amendment_task_coordinate() -> None:
    kin = PlanarTwoLinkKinematics(link1_m=1.0, link2_m=1.0)
    assert check_task_coordinate(lambda q: kin.forward(q)[:2]) == ()
    q, h = np.array([0.3, -0.7]), 1e-6
    fd = np.column_stack(
        [(kin.forward(q + h * e) - kin.forward(q - h * e)) / (2 * h) for e in np.eye(2)]
    )
    np.testing.assert_allclose(kin.jacobian(q), fd, atol=1e-8, rtol=0.0)


def test_jacobian_transfer_needs_two_steps_to_certify() -> None:
    with pytest.raises(SpaceTransferError):
        evaluate_a4_thresholds(
            fixture_id="f",
            kinematics=_kin(),
            x_k=[[0.1, 0.2, 0.0, 0.0]],
            x_next_fixture=[[0.1, 0.2, 0.0, 0.0]],
            a_k=np.eye(4)[None],
            b_k=np.zeros((1, 4, 1)),
            u_k=[[0.0]],
            q_ref_rad=[[0.1, 0.2]],
            t_flag_s=0.0,
            t_failure_s=1.0,
            recovery_threshold_rad=0.1,
            readout_threshold_m=0.1,
            space_transfer_mode="jacobian_linearized_metre",
            metre_bound_certified=True,
            adr0003_board_status="APPROVED",
            remainder_bound_m=1e-30,
        )


@pytest.mark.parametrize("field", ["t_flag_s", "t_failure_s"])
def test_frozen_scalars_reject_numeric_strings(field: str) -> None:
    x_k = np.array([[0.0, 0.0, 0.1, -0.1], [0.02, -0.01, 0.1, -0.1]])
    with pytest.raises(A4ThresholdContractError):
        _eval(
            x_k,
            x_k.copy(),
            np.zeros((2, 1)),
            "rad_space_only",
            False,
            "APPROVED",
            **{field: cast(Any, "1e3")},
        )
    with pytest.raises(A4ThresholdContractError):
        PlanarTwoLinkKinematics(link1_m=cast(Any, "0.45"), link2_m=0.55)


def test_hand_built_grid_cannot_reach_the_manifest() -> None:
    amps = np.array([0.3, 0.1, 0.2])
    with pytest.raises(ICGridBoundsError):
        CanonicalICGrid("f", 3, 4, 0.1, False, True, amps, np.zeros((3, 4)))
    with pytest.raises(A4ThresholdContractError):
        export_ic_fk_manifest(grid=cast(Any, "x"), kinematics=_kin(), amendment_sha256="a" * 64)


def test_huge_python_integers_raise_the_contract_error_not_overflow() -> None:
    """A 10**400 scalar must fail closed with the declared contract error."""
    with pytest.raises(A4ThresholdContractError):
        PlanarTwoLinkKinematics(10**400, 1.0)
    with pytest.raises(A4ThresholdContractError):
        PlanarTwoLinkKinematics(1.0, -(10**400))
    with pytest.raises(ICGridBoundsError):
        _scalar(10**400, "recovery_threshold_rad", ICGridBoundsError, True)
    x_k = np.array([[0.0, 0.0, 0.1, -0.1], [0.02, -0.01, 0.1, -0.1]])
    with pytest.raises(A4ThresholdContractError):
        _eval(
            x_k,
            x_k,
            np.zeros((2, 1)),
            mode="rad_space_only",
            cert=False,
            board="APPROVED",
            t_failure_s=10**400,
        )


def _hand_built_grid(states: np.ndarray) -> CanonicalICGrid:
    amps = np.linspace(0.01, 0.12, 12)
    return CanonicalICGrid("f", 12, 4, 0.1, True, False, amps, states)


def test_hand_built_grid_with_duplicate_states_is_rejected() -> None:
    """Duplicate states break the grid separation invariant build_canonical_ic_grid enforces."""
    with pytest.raises(ICGridBoundsError):
        _hand_built_grid(np.zeros((12, 4)))
    near = np.zeros((12, 4))
    near[:, 0] = np.linspace(0.0, 1e-13, 12)
    with pytest.raises(ICGridBoundsError):
        _hand_built_grid(near)


def test_hand_built_grid_stores_read_only_copies() -> None:
    """Mutating the caller's arrays after construction must not change the grid."""
    amps = np.linspace(0.01, 0.12, 12)
    states = np.zeros((12, 4))
    states[:, 0] = np.linspace(0.0, 1.1, 12)
    grid = CanonicalICGrid("f", 12, 4, 0.1, True, False, amps, states)
    amps[0] = 99.0
    states[0, 0] = 99.0
    assert float(grid.amplitudes_rad[0]) != 99.0
    assert float(grid.states[0, 0]) != 99.0
    with pytest.raises(ValueError, match="read-only"):
        grid.amplitudes_rad[0] = 99.0


def test_hand_built_grid_with_numpy_state_dim_is_rejected() -> None:
    """A numpy-integer state_dim must fail closed, not escape as a JSON TypeError."""
    states = np.zeros((12, 4))
    states[:, 0] = np.linspace(0.01, 0.12, 12)
    with pytest.raises(ICGridBoundsError):
        CanonicalICGrid(
            "f",
            12,
            cast(Any, np.int64(4)),
            0.1,
            True,
            False,
            np.linspace(0.01, 0.12, 12),
            states,
        )


def test_evaluate_rejects_a_non_kinematics_with_the_contract_error() -> None:
    """A wrong-typed kinematics must fail closed, not escape as AttributeError."""
    x_k = np.array([[0.0, 0.0, 0.1, -0.1], [0.02, -0.01, 0.1, -0.1]])
    with pytest.raises(A4ThresholdContractError):
        evaluate_a4_thresholds(
            fixture_id="fixture_opt_a_01",
            kinematics=cast(Any, object()),
            x_k=x_k,
            x_next_fixture=x_k,
            a_k=np.broadcast_to(np.eye(4), (2, 4, 4)).copy(),
            b_k=np.zeros((2, 4, 1)),
            u_k=np.zeros((2, 1)),
            q_ref_rad=np.zeros((2, 2)),
            t_flag_s=0.0,
            t_failure_s=1.0,
            recovery_threshold_rad=0.1,
            readout_threshold_m=0.1,
            space_transfer_mode="rad_space_only",
            metre_bound_certified=False,
            adr0003_board_status="APPROVED",
        )


def test_ragged_array_inputs_raise_the_contract_error_not_numpy_value_error() -> None:
    """Ragged sequences must fail closed with the declared contract error."""
    with pytest.raises(A4ThresholdContractError):
        compute_space_disagreement_rate(
            rad_space_pass=cast(Any, [[True], [True, False]]),
            metre_readout_pass=cast(Any, [True] * 10),
        )
    with pytest.raises(A4ThresholdContractError):
        _eval(
            cast(Any, [[0.0, 0.0, 0.0], [0.0, 0.0, 0.0, 0.0]]),
            np.zeros((2, 4)),
            np.zeros((2, 1)),
            "rad_space_only",
            False,
            "APPROVED",
        )
