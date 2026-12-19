"""Failing-first physics & DbC audit tests for AffineDrift#5550 A-4 disagreement."""

from __future__ import annotations

import ast
import math
from pathlib import Path

import numpy as np
import pytest

from src.affine_control.option_a_a4_disagreement_audit import (
    A4AuditContractError,
    ADR0003GateError,
    ICDisagreementSample,
    PlanarTwoLinkFK,
    SingleFixtureScopeError,
    SpaceTransferError,
    audit_ic_family_disagreement,
    audit_one_step_residual,
    compute_jacobian_remainder_m,
    compute_lead_time_s,
)

SRC_FILE = Path(__file__).resolve().parents[2] / "src/affine_control/option_a_a4_disagreement_audit.py"


def test_clause1_fk_metres_jacobian_and_exact_remainder() -> None:
    fk = PlanarTwoLinkFK(link1_m=0.5, link2_m=0.4)
    q0 = np.array([0.0, 0.0], dtype=np.float64)
    np.testing.assert_allclose(fk.forward(q0), [0.9, 0.0, 0.0], atol=1e-12)
    np.testing.assert_allclose(fk.jacobian(q0), [[0.0, 0.0], [0.9, 0.4], [0.0, 0.0]], atol=1e-12)

    q_test, eps = np.array([0.35, -0.60], dtype=np.float64), 1e-6
    j_fd = np.column_stack([
        (fk.forward(q_test + [eps, 0.0]) - fk.forward(q_test - [eps, 0.0])) / (2.0 * eps),
        (fk.forward(q_test + [0.0, eps]) - fk.forward(q_test - [0.0, eps])) / (2.0 * eps),
    ])
    np.testing.assert_allclose(fk.jacobian(q_test), j_fd, atol=1e-7)

    rem = compute_jacobian_remainder_m(fk, q0, np.array([0.2, 0.0], dtype=np.float64))
    expected = 0.9 * math.hypot(math.cos(0.2) - 1.0, math.sin(0.2) - 0.2)
    assert math.isclose(rem, expected, abs_tol=1e-12)


def test_clause2_one_step_residual_and_clause3_lead_time_sign() -> None:
    x_k = np.array([0.1, -0.2, 0.5, -0.3], dtype=np.float64)
    a_k = np.eye(4, dtype=np.float64)
    a_k[0, 2] = a_k[1, 3] = 0.01
    b_k = np.array([[0.0, 0.0], [0.0, 0.0], [0.01, 0.0], [0.0, 0.01]], dtype=np.float64)
    u_k = np.array([2.0, -1.0], dtype=np.float64)
    x_next = np.array([0.106, -0.203, 0.525, -0.312], dtype=np.float64)
    d_exp = np.array([0.001, 0.0, 0.005, -0.002], dtype=np.float64)

    res = audit_one_step_residual(x_k, x_next, a_k, b_k, u_k, reported_d_k=d_exp)
    assert res.state_dim == 4 and res.residual_source == "measured_one_step_residual"
    np.testing.assert_allclose(res.d_k, d_exp, atol=1e-12)
    with pytest.raises(A4AuditContractError):
        audit_one_step_residual(x_k[:3], x_next, a_k, b_k, u_k)

    pos = compute_lead_time_s(t_failure_s=0.85, t_flag_s=0.70)
    neg = compute_lead_time_s(t_failure_s=0.85, t_flag_s=0.90)
    assert math.isclose(pos.lead_time_s, 0.15, abs_tol=1e-12) and pos.flag_precedes_failure is True
    assert math.isclose(neg.lead_time_s, -0.05, abs_tol=1e-12) and neg.flag_precedes_failure is False


def test_clause4_disagreement_rate_and_remainder_gate_over_10_ics() -> None:
    fk = PlanarTwoLinkFK(link1_m=1.0, link2_m=0.5)
    dq = np.array([0.09, 0.0], dtype=np.float64)  # ||dq||_2=0.09 <= 0.10 rad (rad PASS)
    samples = [ICDisagreementSample("fix-1", np.array([0.0, 0.0]), dq, 0.85, 0.70) for _ in range(4)]
    samples += [ICDisagreementSample("fix-1", np.array([0.0, math.pi]), dq, 0.85, 0.70) for _ in range(6)]
    report = audit_ic_family_disagreement(
        samples, fk, 0.10, 0.12, proof_mode="rad_space_only", metre_readout_guaranteed=False
    )
    assert report.n_ic == 10 and report.disagreement_count == 4
    assert math.isclose(report.disagreement_rate, 0.4, abs_tol=1e-12)
    assert report.single_fixture_only is True and report.cross_fixture_generalization_claimed is False

    with pytest.raises(SpaceTransferError):
        audit_ic_family_disagreement(
            samples, fk, 0.10, 0.12, proof_mode="jacobian_linearized_metre",
            metre_readout_guaranteed=True, remainder_bound_m=0.001,
        )
    with pytest.raises(SpaceTransferError):
        audit_ic_family_disagreement(
            samples, fk, 0.10, 0.12, proof_mode="rad_space_only", metre_readout_guaranteed=True
        )


def test_single_fixture_board_gate_type_guards_and_ast_hygiene() -> None:
    fk = PlanarTwoLinkFK(link1_m=1.0, link2_m=0.5)
    dq = np.array([0.01, 0.0], dtype=np.float64)
    mixed = [ICDisagreementSample("fix-1" if i < 9 else "fix-2", np.zeros(2), dq, 0.8, 0.7) for i in range(10)]
    with pytest.raises(SingleFixtureScopeError):
        audit_ic_family_disagreement(
            mixed, fk, 0.1, 0.12, proof_mode="rad_space_only", metre_readout_guaranteed=False
        )

    good = [ICDisagreementSample("fix-1", np.zeros(2), dq, 0.8, 0.7) for _ in range(10)]
    with pytest.raises(ADR0003GateError):
        audit_ic_family_disagreement(
            good, fk, 0.1, 0.12, proof_mode="rad_space_only", metre_readout_guaranteed=False,
            public_claim_requested=True, board_status="PENDING",
        )
    for bad in (True, np.bool_(True), float("nan"), float("inf"), 1.0 + 0.0j):
        with pytest.raises(A4AuditContractError):
            compute_lead_time_s(bad, 0.5)  # type: ignore[arg-type]

    tree = ast.parse(SRC_FILE.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in ast.walk(tree)
    )
