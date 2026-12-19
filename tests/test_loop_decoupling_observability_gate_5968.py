"""Failing-first TDD & DbC suite for #5968 loop decoupling & conditioning gate."""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability.loop_decoupling_observability_gate import (
    BlockDecouplingViolationError,
    LoopDecouplingGateError,
    MatrixConditioningError,
    VelocityPartition,
    check_matrix_conditioning,
    verify_loop_decoupling_observability_gate,
)

IMPL_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "grf_observability"
    / "loop_decoupling_observability_gate.py"
)


def _valid_fixture() -> dict[str, object]:
    part = VelocityPartition(n_fb=6, n_lower=4, n_upper=6)
    n_v = part.n_v
    M_fb = np.zeros((6, n_v), dtype=np.float64)
    M_fb[:, :6] = np.diag([75.0, 75.0, 75.0, 8.0, 9.0, 6.0])
    M_fb[0, 6] = 1.5
    M_fb[2, 10] = -0.8
    dv = np.linspace(-0.2, 0.3, n_v, dtype=np.float64)
    h_fb = np.array([0.0, 0.0, 735.5, 1.2, -0.9, 0.4], dtype=np.float64)
    B = np.zeros((n_v, 10), dtype=np.float64)
    B[6:, :] = np.eye(10, dtype=np.float64)
    u = np.linspace(-5.0, 5.0, 10, dtype=np.float64)
    # Bilateral dual-plate (12x6): stacked identity blocks -> rank 6, cond 1.0
    J_grf_fb = np.vstack([np.eye(6, dtype=np.float64), np.eye(6, dtype=np.float64)])
    w_fb = M_fb @ dv + h_fb
    lambda_grf = np.concatenate([0.6 * w_fb, 0.4 * w_fb])
    # Purely internal upper-limb 6D bilateral hand-grip loop (6x16)
    J_grip = np.zeros((6, n_v), dtype=np.float64)
    J_grip[:, 10:] = np.diag([1.0, 1.2, 0.8, 1.5, 0.9, 1.1])
    lambda_grip = np.array([250.0, -180.0, 90.0, 12.0, -7.5, 4.0], dtype=np.float64)
    return dict(
        M_fb=M_fb,
        h_fb=h_fb,
        dv=dv,
        B=B,
        u=u,
        J_grf_fb=J_grf_fb,
        lambda_grf=lambda_grf,
        J_grip=J_grip,
        lambda_grip=lambda_grip,
        partition=part,
    )


def test_ac01_exact_block_decoupling_and_grip_invariance() -> None:
    fx = _valid_fixture()
    rep = verify_loop_decoupling_observability_gate(**fx)  # type: ignore[arg-type]
    assert rep.decoupled is True
    assert rep.n_v == 16
    assert rep.b_fb_max_abs == 0.0
    assert rep.j_grip_fb_max_abs == 0.0
    assert rep.fb_residual_inf <= 1e-12
    assert rep.grf_leak_inf <= 1e-12
    assert rep.grf_conditioning.rank == 6
    assert np.isclose(rep.grf_conditioning.cond, 1.0, atol=1e-12)
    assert rep.grip_conditioning.rank == 6
    assert np.isclose(rep.grip_conditioning.cond, 1.5 / 0.8, atol=1e-12)
    assert rep.grf_min_norm.flags.writeable is False
    # 100x internal grip squeeze leaves floating-base GRF reconstruction invariant
    fx["lambda_grip"] = np.asarray(fx["lambda_grip"], dtype=np.float64) * 100.0
    rep2 = verify_loop_decoupling_observability_gate(**fx)  # type: ignore[arg-type]
    assert np.allclose(rep2.grf_min_norm, rep.grf_min_norm, atol=1e-12, rtol=0.0)


def test_ac02_rejects_base_actuation_grip_leak_and_residual() -> None:
    fx = _valid_fixture()
    np.asarray(fx["B"])[2, 0] = 1e-6
    with pytest.raises(BlockDecouplingViolationError, match="B_fb"):
        verify_loop_decoupling_observability_gate(**fx)  # type: ignore[arg-type]

    fx2 = _valid_fixture()
    np.asarray(fx2["J_grip"])[0, 1] = 1e-6
    with pytest.raises(BlockDecouplingViolationError, match="J_grip,fb"):
        verify_loop_decoupling_observability_gate(**fx2)  # type: ignore[arg-type]

    fx3 = _valid_fixture()
    np.asarray(fx3["lambda_grf"])[0] += 1e-3
    with pytest.raises(BlockDecouplingViolationError, match="residual"):
        verify_loop_decoupling_observability_gate(**fx3)  # type: ignore[arg-type]


def test_ac03_grf_rank_and_conditioning_guards() -> None:
    bad_rank = np.diag([1.0, 1.0, 1.0, 1.0, 1.0, 0.0])
    with pytest.raises(MatrixConditioningError, match="rank"):
        check_matrix_conditioning(bad_rank, expected_rank=6, max_cond=1e8)
    ill_cond = np.diag([1.0, 1.0, 1.0, 1.0, 1.0, 1e-10])
    with pytest.raises(MatrixConditioningError, match="cond"):
        check_matrix_conditioning(ill_cond, expected_rank=6, max_cond=1e8)


def test_ac04_bilateral_grip_matrix_conditioning_guard() -> None:
    fx = _valid_fixture()
    np.asarray(fx["J_grip"])[5, 15] = 1e-11  # cond > 1e10 > default 1e8
    with pytest.raises(MatrixConditioningError, match="J_grip_U"):
        verify_loop_decoupling_observability_gate(**fx)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad_val",
    [True, np.bool_(True), 1.0 + 0.0j, float("nan"), float("inf"), -float("inf"), "1.0", None],
)
def test_ac05_pre_coercion_hygiene_and_domain_bounds(bad_val: object) -> None:
    fx = _valid_fixture()
    with pytest.raises(LoopDecouplingGateError):
        verify_loop_decoupling_observability_gate(
            **fx, max_grf_cond=bad_val  # type: ignore[arg-type]
        )
    if not isinstance(bad_val, (str, type(None))):
        bad_h = np.array([bad_val, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=object)
        fx2 = _valid_fixture()
        fx2["h_fb"] = bad_h
        with pytest.raises(LoopDecouplingGateError):
            verify_loop_decoupling_observability_gate(**fx2)  # type: ignore[arg-type]
    for kwargs in (
        {"max_grf_cond": 0.5},
        {"max_grip_cond": 0.0},
        {"rcond": 0.0},
        {"rcond": 1.0},
        {"zero_tol": -1e-12},
        {"residual_tol": -1.0},
    ):
        with pytest.raises(LoopDecouplingGateError):
            verify_loop_decoupling_observability_gate(
                **_valid_fixture(), **kwargs  # type: ignore[arg-type]
            )
    with pytest.raises(LoopDecouplingGateError):
        VelocityPartition(n_fb=3, n_lower=4, n_upper=6)
    with pytest.raises(LoopDecouplingGateError):
        VelocityPartition(n_fb=True, n_lower=4, n_upper=6)


def test_ac06_ast_no_assert_no_print() -> None:
    tree = ast.parse(IMPL_PATH.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    prints = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
    ]
    assert prints == []


def test_ac07_oversized_int_preconditions_raise_gate_error() -> None:
    huge = 10**400
    for kwargs in (
        {"max_grf_cond": huge},
        {"max_grip_cond": huge},
        {"rcond": huge},
        {"zero_tol": huge},
        {"residual_tol": huge},
    ):
        with pytest.raises(LoopDecouplingGateError, match="must be finite"):
            verify_loop_decoupling_observability_gate(
                **_valid_fixture(), **kwargs  # type: ignore[arg-type]
            )
    with pytest.raises(LoopDecouplingGateError, match="must be finite"):
        check_matrix_conditioning(np.eye(6), expected_rank=6, max_cond=huge)
    fx = _valid_fixture()
    fx["h_fb"] = np.array([huge, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=object)
    with pytest.raises(LoopDecouplingGateError, match="must be finite"):
        verify_loop_decoupling_observability_gate(**fx)  # type: ignore[arg-type]


def test_ac08_ragged_nested_sequence_raises_gate_error() -> None:
    fx = _valid_fixture()
    fx["M_fb"] = [[1.0, 2.0], [3.0]]
    with pytest.raises(LoopDecouplingGateError, match="rectangular"):
        verify_loop_decoupling_observability_gate(**fx)  # type: ignore[arg-type]


def test_ens01_report_is_frozen_and_rejects_forged_fields() -> None:
    rep = verify_loop_decoupling_observability_gate(**_valid_fixture())  # type: ignore[arg-type]
    with pytest.raises(ValueError):
        rep.grf_min_norm[0] = 1.0
    with pytest.raises(LoopDecouplingGateError):
        replace(rep, fb_residual_inf=float("nan"))
    with pytest.raises(LoopDecouplingGateError):
        replace(rep, grf_leak_inf=True)
    with pytest.raises(LoopDecouplingGateError):
        replace(rep, decoupled=1)  # type: ignore[arg-type]
    with pytest.raises(LoopDecouplingGateError):
        replace(rep, n_v=16.0)  # type: ignore[arg-type]
    # Caller-supplied arrays are defensively re-frozen at construction.
    forged = replace(rep, grf_min_norm=np.zeros(12, dtype=np.float64))
    assert forged.grf_min_norm.flags.writeable is False
    with pytest.raises(ValueError):
        forged.grf_min_norm[0] = 1.0
