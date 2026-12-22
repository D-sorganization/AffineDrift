"""Failing-first TDD suite for AffineDrift#5122."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from scripts.figures.plot_ztcf_zvcf_nullspace_5122 import render_decomposition_figure
from src.affine_control.ztcf_zvcf_nullspace import (
    DynamicsStateInputs,
    compute_nullspace_projector,
    verify_additive_decomposition,
    ztcf,
    zvbl,
    zvcf,
)

GRAVITY_M_S2 = 9.81


@pytest.fixture
def planar_two_link_constrained_system() -> dict[str, np.ndarray]:
    q = np.array([0.45, -0.85], dtype=np.float64)
    v = np.array([1.80, -1.10], dtype=np.float64)
    u = np.array([12.5, -4.2], dtype=np.float64)
    c2 = np.cos(q[1])
    M = np.array(
        [[2.40 + 0.60 * c2, 0.75 + 0.30 * c2], [0.75 + 0.30 * c2, 0.95]],
        dtype=np.float64,
    )
    J = np.array([[1.20 * np.cos(q[0]), 0.65 * np.cos(q[0] + q[1])]], dtype=np.float64)
    f = lambda xs: np.array(xs, dtype=np.float64)  # noqa: E731 -- concise fixture array alias
    return {
        "q": q,
        "v": v,
        "u": u,
        "M": M,
        "B": np.eye(2, dtype=np.float64),
        "J": J,
        "J_dot_v": f([-0.42]),
        "C_v": f([-0.55, 0.38]),
        "g": f([GRAVITY_M_S2 * 1.4, GRAVITY_M_S2 * 0.45]),
        "k": f([1.25, -0.60]),
        "D_v": f([0.32, -0.18]),
        "p": f([2.10, 0.85]),
    }


def test_nullspace_projector_orthogonality_and_idempotence(
    planar_two_link_constrained_system: dict[str, np.ndarray],
) -> None:
    sys = planar_two_link_constrained_system
    M, J = sys["M"], sys["J"]
    P_N = compute_nullspace_projector(M=M, J=J, eps=0.0)
    assert P_N.dtype == np.float64 and P_N.shape == (2, 2)
    assert np.all(np.isfinite(P_N))
    norms = [
        np.linalg.norm(P_N.T @ J.T, ord=np.inf),
        np.linalg.norm(P_N @ np.linalg.solve(M, J.T), ord=np.inf),
        np.linalg.norm(J @ P_N, ord=np.inf),
        np.linalg.norm(P_N @ P_N - P_N, ord=np.inf),
        np.linalg.norm(M @ P_N - P_N.T @ M, ord=np.inf),
    ]
    assert max(norms) <= 1e-12


def test_ztcf_zvcf_additive_decomposition_identity_and_single_gravity_count(
    planar_two_link_constrained_system: dict[str, np.ndarray],
) -> None:
    sys = planar_two_link_constrained_system
    inputs = DynamicsStateInputs(**sys, eps=0.0)
    x = np.concatenate([sys["q"], sys["v"]])
    a_ztcf = ztcf(x, inputs)
    a_zvcf_u = zvcf(sys["q"], sys["u"], inputs)
    a_zvcf_0 = zvcf(sys["q"], np.zeros_like(sys["u"]), inputs)
    a_zvbl = zvbl(sys["q"], inputs)
    P_N = compute_nullspace_projector(M=sys["M"], J=sys["J"], eps=0.0)
    expected_preload_shift = np.linalg.solve(sys["M"], P_N.T @ sys["p"])
    assert np.allclose(a_zvbl - a_zvcf_0, expected_preload_shift, rtol=0.0, atol=1e-12)
    report = verify_additive_decomposition(inputs, atol=1e-10)
    assert report.ok is True and report.residual_inf <= 1e-10
    assert np.all(np.isfinite(report.a_total))
    assert np.allclose(report.a_total, a_ztcf + (a_zvcf_u - a_zvcf_0), rtol=0.0, atol=1e-10)
    a_ctrl = a_zvcf_u - a_zvcf_0
    assert np.linalg.norm(sys["J"] @ a_ctrl, ord=np.inf) <= 1e-12


@pytest.mark.parametrize("eps", [0.0, 1e-3])
@pytest.mark.parametrize("scale", [-1.0, -3.0, 10.0])
def test_gate_rejects_reversed_or_scaled_drift(
    planar_two_link_constrained_system: dict[str, np.ndarray],
    monkeypatch: pytest.MonkeyPatch,
    scale: float,
    eps: float,
) -> None:
    """#6244: a wrong drift must not cancel out of the gate that vouches for it."""
    inputs = DynamicsStateInputs(**planar_two_link_constrained_system, eps=eps)
    assert verify_additive_decomposition(inputs).ok is True
    shipped = DynamicsStateInputs.drift_rhs
    monkeypatch.setattr(DynamicsStateInputs, "drift_rhs", lambda self: scale * shipped(self))
    with pytest.raises(AssertionError, match="drift residual"):
        verify_additive_decomposition(inputs)


def test_integrated_rollout_non_additivity_guard(
    planar_two_link_constrained_system: dict[str, np.ndarray],
) -> None:
    sys = planar_two_link_constrained_system
    q_next = sys["q"] + 0.05 * sys["v"]
    c2_next = np.cos(q_next[1])
    M_next = np.array(
        [[2.4 + 0.6 * c2_next, 0.75 + 0.3 * c2_next], [0.75 + 0.3 * c2_next, 0.95]],
        dtype=np.float64,
    )
    J_next = np.array(
        [[1.2 * np.cos(q_next[0]), 0.65 * np.cos(q_next[0] + q_next[1])]], dtype=np.float64
    )
    inputs_t0 = DynamicsStateInputs(**sys, eps=0.0)
    inputs_t1 = DynamicsStateInputs(**{**sys, "q": q_next, "M": M_next, "J": J_next}, eps=0.0)
    zero_u = np.zeros_like(sys["u"])
    a_ctrl_t0 = zvcf(sys["q"], sys["u"], inputs_t0) - zvcf(sys["q"], zero_u, inputs_t0)
    a_ctrl_t1 = zvcf(q_next, sys["u"], inputs_t1) - zvcf(q_next, zero_u, inputs_t1)
    assert np.linalg.norm(a_ctrl_t1 - a_ctrl_t0, ord=np.inf) > 1e-3


def test_state_arguments_must_match_inputs_fail_closed(
    planar_two_link_constrained_system: dict[str, np.ndarray],
) -> None:
    """Refs #5122 follow-up (#6078): x/q inconsistent with inputs must raise ValueError."""
    sys = planar_two_link_constrained_system
    inputs = DynamicsStateInputs(**sys, eps=0.0)
    x = np.concatenate([sys["q"], sys["v"]])
    bad_q = sys["q"] + np.array([0.01, 0.0], dtype=np.float64)
    bad_v = sys["v"] + np.array([0.0, 0.01], dtype=np.float64)
    with pytest.raises(ValueError, match="mismatch"):
        ztcf(np.concatenate([bad_q, sys["v"]]), inputs)
    with pytest.raises(ValueError, match="mismatch"):
        ztcf(np.concatenate([sys["q"], bad_v]), inputs)
    with pytest.raises(ValueError, match="mismatch"):
        zvcf(bad_q, sys["u"], inputs)
    with pytest.raises(ValueError, match="mismatch"):
        zvcf(sys["q"], sys["u"] + np.array([0.01, 0.0], dtype=np.float64), inputs)
    with pytest.raises(ValueError, match="mismatch"):
        zvbl(bad_q, inputs)
    # Positive controls: consistent arguments (and a counterfactual u) still work.
    assert np.all(np.isfinite(ztcf(x, inputs)))
    assert np.all(np.isfinite(zvcf(sys["q"], np.zeros_like(sys["u"]), inputs)))
    assert np.all(np.isfinite(zvbl(sys["q"], inputs)))


def test_dbc_preconditions_reject_non_finite_non_spd_and_rank_deficient_inputs(
    planar_two_link_constrained_system: dict[str, np.ndarray],
) -> None:
    sys = planar_two_link_constrained_system
    bad_v = np.array([np.nan, sys["v"][1]], dtype=np.float64)
    with pytest.raises(ValueError, match="finite"):
        DynamicsStateInputs(**{**sys, "v": bad_v}, eps=0.0)
    bad_M = np.array([[-1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    with pytest.raises(ValueError, match="positive definite|SPD"):
        compute_nullspace_projector(M=bad_M, J=sys["J"], eps=0.0)
    with pytest.raises(ValueError, match="rank|eps"):
        compute_nullspace_projector(M=sys["M"], J=np.zeros_like(sys["J"]), eps=0.0)


def test_nullspace_visualization_renders_valid_png(
    planar_two_link_constrained_system: dict[str, np.ndarray], tmp_path: Path
) -> None:
    inputs = DynamicsStateInputs(**planar_two_link_constrained_system, eps=0.0)
    out_png = tmp_path / "ztcf_zvcf_nullspace_5122.png"
    result_path = render_decomposition_figure(inputs, output_path=out_png)
    assert result_path == out_png and out_png.is_file()
    raw = out_png.read_bytes()
    assert len(raw) > 1024
    assert raw[:8] == b"\x89PNG\r\n\x1a\n"
