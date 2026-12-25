"""Failing-first float64 energy-conservation & anti-stacking tests for AffineDrift#5911."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import FrozenInstanceError

import numpy as np
import pytest

from src.affine_control.rollout_ledger_conservation import (
    CANONICAL_OPERATOR_SIGNATURES,
    EnergyConservationError,
    LegacyWriteForbiddenError,
    RolloutContractError,
    RolloutStackingError,
    acceleration_closure,
    verify_rollout_ledger_conservation,
)
from tests.helpers import accel_closure as rows

Mutator = Callable[[dict[str, object]], None]


def _canonical_header(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "schema_version": "affinedrift.counterfactual-bundle/v2",
        "source_kind": "teaching",
        "contact_convention": "frozen_reaction",
        "control_hold": "zero_order",
        "switch_time_s": 0.125,
        "initial_preload_J": 0.5,
        "operator_signatures": dict(CANONICAL_OPERATOR_SIGNATURES),
        "additive_stacking_allowed": False,
    }
    base.update(overrides)
    return base


def _build_lossless_shaft_flex_rollout(phi0: float = 0.1) -> dict[str, object]:
    """Closed-form 2-DOF lossless flexible-shaft oscillator (I1=2.0, I2=0.5, k_s=100.0)."""
    i1, i2, k_s = 2.0, 0.5, 100.0
    mu = (i1 * i2) / (i1 + i2)
    wn = float(np.sqrt(k_s / mu))
    t = np.linspace(0.0, 0.25, 2001, dtype=np.float64)
    phi = phi0 * np.cos(wn * t)
    phi_dot = -phi0 * wn * np.sin(wn * t)
    phi_ddot = -phi0 * (wn**2) * np.cos(wn * t)
    q1 = (i2 / (i1 + i2)) * (phi0 - phi)
    q2 = (i2 / (i1 + i2)) * phi0 + (i1 / (i1 + i2)) * phi
    v1 = -(i2 / (i1 + i2)) * phi_dot
    v2 = (i1 / (i1 + i2)) * phi_dot
    a1 = -(i2 / (i1 + i2)) * phi_ddot
    a2 = (i1 / (i1 + i2)) * phi_ddot
    q = np.column_stack([q1, q2])
    v = np.column_stack([v1, v2])
    a_total = np.column_stack([a1, a2])
    zeros_2 = np.zeros_like(a_total)
    zeros_1 = np.zeros_like(t)
    e_mech = 0.5 * (i1 * v1**2 + i2 * v2**2) + 0.5 * k_s * phi**2
    x0 = np.concatenate([q[0], v[0]])
    payload = _canonical_header(initial_preload_J=0.5 * k_s * phi0**2)
    payload.update(
        {
            "t": t,
            "q": q,
            "v": v,
            "a_total": a_total,
            "a_zv_full": a_total,
            "ledger_components": {
                "ztcf": a_total,
                "zvcf": zeros_2,
                "zvbl": a_total,
                "zvcp": a_total,
            },
            "E_mech": e_mech,
            "E_dot": zeros_1,
            "P_joint": zeros_1,
            "P_diss": zeros_1,
            "P_ext": zeros_1,
            "u_ref": zeros_2,
            "u_rollout": zeros_2,
            "x_ref_0": x0,
            "x_rollout_0": x0,
            "contact_force_N": zeros_1,
            "W_impulse_J": zeros_1,
            "lossless": True,
        }
    )
    return payload


def _build_forced_damped_rollout() -> dict[str, object]:
    """Closed-form forced + damped 2-DOF flexible-shaft rollout with exact work-energy closure."""
    i1, i2, k_s, d_s = 2.0, 0.5, 100.0, 1.5
    g_vec = np.array([4.0, 2.0], dtype=np.float64)
    t = np.linspace(0.0, 0.25, 10001, dtype=np.float64)
    q1, q2 = 0.2 * t**2, 0.1 + 0.3 * t**2
    v1, v2 = 0.4 * t, 0.6 * t
    a1, a2 = np.full_like(t, 0.4), np.full_like(t, 0.6)
    phi, phi_dot = q2 - q1, v2 - v1
    q = np.column_stack([q1, q2])
    v = np.column_stack([v1, v2])
    a_total = np.column_stack([a1, a2])
    # Generalized forces: M a + g + k(q) + D v = tau
    tau1 = i1 * a1 + g_vec[0] - k_s * phi - d_s * phi_dot
    tau2 = i2 * a2 + g_vec[1] + k_s * phi + d_s * phi_dot
    u = np.column_stack([tau1, tau2])
    # ZVCF v2 single-gravity-count decomposition:
    # ztcf = M^{-1}(-g - k(q) - D v), zvbl = M^{-1}(-g - k(q)), zvcf = M^{-1} tau
    a_zvbl = np.column_stack([(-g_vec[0] + k_s * phi) / i1, (-g_vec[1] - k_s * phi) / i2])
    spring_damp = k_s * phi + d_s * phi_dot
    a_ztcf = np.column_stack([(-g_vec[0] + spring_damp) / i1, (-g_vec[1] - spring_damp) / i2])
    a_zvcf = np.column_stack([tau1 / i1, tau2 / i2])
    a_zv_full = a_zvcf + a_zvbl
    e_mech = 0.5 * (i1 * v1**2 + i2 * v2**2) + 0.5 * k_s * phi**2 + g_vec[0] * q1 + g_vec[1] * q2
    p_joint = tau1 * v1 + tau2 * v2
    p_diss = d_s * phi_dot**2
    p_ext = np.zeros_like(t)
    payload = _canonical_header(
        contact_convention="resolved_contact", initial_preload_J=0.5 * k_s * 0.1**2
    )
    payload.update(
        {
            "t": t,
            "q": q,
            "v": v,
            "a_total": a_total,
            "a_zv_full": a_zv_full,
            "ledger_components": {
                "ztcf": a_ztcf,
                "zvcf": a_zvcf,
                "zvbl": a_zvbl,
                "zvcp": np.column_stack([k_s * phi / i1, -k_s * phi / i2]),
            },
            "E_mech": e_mech,
            "E_dot": p_joint - p_diss + p_ext,
            "P_joint": p_joint,
            "P_diss": p_diss,
            "P_ext": p_ext,
            "u_ref": u,
            "u_rollout": u.copy(),
            "x_ref_0": np.concatenate([q[0], v[0]]),
            "x_rollout_0": np.concatenate([q[0], v[0]]),
            "contact_force_N": p_ext.copy(),
            "W_impulse_J": p_ext.copy(),
            "lossless": False,
        }
    )
    return payload


def test_lossless_preloaded_shaft_flex_conserves_energy() -> None:
    """INV-5911-E1/E2: Lossless preloaded shaft-flex rollout conserves E_mech <= 1e-11 J."""
    report = verify_rollout_ledger_conservation(_build_lossless_shaft_flex_rollout(phi0=0.1))
    assert report.ok is True
    assert report.max_lossless_drift_J <= 1e-11
    assert report.max_power_rate_err_W <= 1e-11
    assert report.max_energy_work_err_J <= 1e-9
    assert report.max_u_diff == 0.0
    with pytest.raises(FrozenInstanceError):
        report.max_u_diff = 0.0  # type: ignore[misc]


def test_forced_damped_rollout_passes_instantaneous_and_cumulative_closure() -> None:
    """INV-5911-E1/E2 & ENS-5911-E1: closure holds and no caller array is rewritten."""
    payload = _build_forced_damped_rollout()
    energy = np.array(payload["E_mech"], dtype=np.float64, copy=True)
    report = verify_rollout_ledger_conservation(payload)
    assert report.ok is True
    assert report.max_accel_closure_err <= 1e-11
    assert report.max_power_rate_err_W <= 1e-11
    assert report.max_energy_work_err_J <= 1e-9
    assert np.array_equal(np.asarray(payload["E_mech"]), energy)


def test_energy_drift_and_negative_dissipation_fail_closed() -> None:
    """INV-5911-E2: Spurious energy injection or negative dissipation raises EnergyConservationError."""
    bad_energy = _build_lossless_shaft_flex_rollout()
    bad_energy["E_mech"] = np.asarray(bad_energy["E_mech"]) + 1e-6 * np.asarray(bad_energy["t"])
    with pytest.raises(EnergyConservationError, match="lossless|energy"):
        verify_rollout_ledger_conservation(bad_energy)

    bad_diss = _build_forced_damped_rollout()
    bad_diss["P_diss"] = -np.abs(np.asarray(bad_diss["P_diss"])) - 1e-3
    with pytest.raises(EnergyConservationError, match="dissipation|power"):
        verify_rollout_ledger_conservation(bad_diss)


def test_double_counted_gravity_and_zvcf_v1_emission_rejected() -> None:
    """REQ-5911-E2 & INV-5911-E1: Reject double-counted gravity in zvcf/2 and legacy zvcf/1."""
    double_g = _build_forced_damped_rollout()
    double_g["ledger_components"]["zvcf"] = double_g["a_zv_full"]  # forgot baseline subtraction
    with pytest.raises(EnergyConservationError, match="gravity|zvcf|closure"):
        verify_rollout_ledger_conservation(double_g)

    legacy = _build_lossless_shaft_flex_rollout()
    legacy["operator_signatures"] = {
        "ztcf": "ztcf/1",
        "zvcf": "zvcf/1",
        "zvbl": "zvbl/1",
        "zvcp": "zvcp/1",
    }
    with pytest.raises(LegacyWriteForbiddenError, match="zvcf/1"):
        verify_rollout_ledger_conservation(legacy)


_REJECTIONS = (
    (RolloutStackingError, "stacking", lambda p: p.update(additive_stacking_allowed=True)),
    (RolloutStackingError, "stacking", lambda p: p.update(rollout_ztcf_plus_zvcf=p["a_total"])),
    (RolloutStackingError, "matched-input", lambda p: p.update(u_rollout=p["u_rollout"] + 1e-12)),
    (RolloutStackingError, "matched-input", lambda p: p.update(x_rollout_0=np.arange(4.0))),
    (RolloutContractError, "schema_version", lambda p: p.update(schema_version="bundle/v1")),
    (RolloutContractError, "source_kind", lambda p: p.update(source_kind="vendor")),
    (RolloutContractError, "contact_convention", lambda p: p.update(contact_convention="soft")),
    (RolloutContractError, "operator_signatures", lambda p: p.update(operator_signatures={})),
    (RolloutContractError, "not bool", lambda p: p.update(switch_time_s=True)),
    (RolloutContractError, "non-negative", lambda p: p.update(initial_preload_J=-1e-3)),
    (RolloutContractError, "strictly increasing", lambda p: p.update(t=np.full(2001, 0.1))),
    (RolloutContractError, "at least 2 samples", lambda p: p.update(t=np.linspace(0.0, 0.25, 1))),
    (RolloutContractError, "must be finite", lambda p: p.update(E_mech=np.full(2001, np.nan))),
    (RolloutContractError, "numeric array", lambda p: p.update(P_ext=[[1.0], [2.0, 3.0]])),
    (RolloutContractError, "must have shape", lambda p: p.update(x_ref_0=np.zeros(2))),
    (RolloutContractError, "must map each operator", lambda p: p.update(ledger_components=None)),
    (RolloutContractError, "ledger_components\\.ztcf", lambda p: p.update(ledger_components={})),
)


@pytest.mark.parametrize(("error", "pattern", "mutate"), _REJECTIONS)
def test_matched_input_anti_stacking_and_dbc_preconditions(
    error: type[Exception], pattern: str, mutate: Mutator
) -> None:
    """REQ-5911-E1 & INV-5911-E3: Reject stacking flags, input mismatch, bool, and NaN."""
    payload = _build_lossless_shaft_flex_rollout()
    mutate(payload)
    with pytest.raises(error, match=pattern):
        verify_rollout_ledger_conservation(payload)


# (total channel, tolerance, refusal) of the two per-sample acceleration checks (#6361).
_ACCEL_CHECKS = [
    ("a_total", 1e-11, "ledger closure failed"),
    ("a_zv_full", 1e-12, "gravity-count parity failed"),
]


@pytest.mark.parametrize("kind", rows.ROWS)
@pytest.mark.parametrize(("total", "tol", "refusal"), _ACCEL_CHECKS)
def test_acceleration_limits_scale_with_the_sample(
    total: str, tol: float, refusal: str, kind: str
) -> None:
    """#6361: the gap at ``tol * max(1, s)`` passes and the next float is refused."""
    at_bound, above = rows.limits(kind, tol)
    payload = _build_forced_damped_rollout()
    rows.put_row(payload, 7, rows.channels(total, kind, at_bound))
    assert verify_rollout_ledger_conservation(payload).max_accel_closure_err == at_bound
    rows.put_row(payload, 7, rows.channels(total, kind, above))
    with pytest.raises(EnergyConservationError, match=f"{refusal} at sample 7"):
        verify_rollout_ledger_conservation(payload)


@pytest.mark.parametrize(("total", "tol", "refusal"), _ACCEL_CHECKS)
def test_large_sample_does_not_loosen_a_small_one(total: str, tol: float, refusal: str) -> None:
    """#6361: the bound is per sample, never the peak acceleration of the bundle."""
    payload = _build_forced_damped_rollout()
    rows.put_row(payload, 3, rows.channels(total, "total-1024", 10.0 * tol))
    verify_rollout_ledger_conservation(payload)
    rows.put_row(payload, 7, rows.channels(total, "floor", 10.0 * tol))
    with pytest.raises(EnergyConservationError, match=f"{refusal} at sample 7"):
        verify_rollout_ledger_conservation(payload)


def test_acceleration_closure_never_admits_nan() -> None:
    """A NaN operand yields a residual that is not within its bound."""
    residual, bound = acceleration_closure([[np.nan, 1.0]], [[0.0, 1.0]], [[0.0, 0.0]], 1e-12)
    assert not residual[0] <= bound[0]
