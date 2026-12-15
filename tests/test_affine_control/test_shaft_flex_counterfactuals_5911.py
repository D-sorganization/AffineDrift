"""Failing-first physics and contract suite for the #5911 shaft-flex kernel."""

from __future__ import annotations

import math

import numpy as np
import pytest

from src.affine_control.counterfactual_bundle_v2 import validate_counterfactual_bundle
from src.affine_control.rollout_ledger_conservation import (
    CANONICAL_OPERATOR_SIGNATURES,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import (
    ContactConvention,
    PlanarShaftFlexPlant,
    compute_instantaneous_operators,
    integrate_counterfactual_rollout,
)

_KWARGS: dict[str, float] = {
    "m_hub_kg": 2.0,
    "l_hub_m": 0.40,
    "m_club_kg": 0.31,
    "l_club_m": 0.65,
    "k_shaft_Nm_per_rad": 120.0,
}
_CHANNELS = (
    "t",
    "q",
    "v",
    "a_total",
    "a_zv_full",
    "ledger_components",
    "E_mech",
    "E_dot",
    "P_joint",
    "P_diss",
    "P_ext",
    "u_ref",
    "u_rollout",
    "x_ref_0",
    "x_rollout_0",
    "lossless",
)


def _plant(**overrides: float) -> PlanarShaftFlexPlant:
    return PlanarShaftFlexPlant(**{**_KWARGS, **overrides})


def _rollout(
    plant: PlanarShaftFlexPlant | None = None,
    q0: tuple[float, float] = (0.30, 0.02),
    v0: tuple[float, float] = (1.5, -0.4),
    tau: tuple[float, float] = (0.0, 0.0),
    t_end: float = 0.30,
    dt: float = 5e-4,
    preload_j: float = 0.9,
    switch_s: float | None = None,
    convention: ContactConvention = "resolved_contact",
) -> dict[str, object]:
    return integrate_counterfactual_rollout(
        plant=plant or _plant(),
        q0=np.array(q0, dtype=np.float64),
        v0=np.array(v0, dtype=np.float64),
        tau_fn=lambda t, q, v: np.array(tau, dtype=np.float64),
        t_span=(0.0, t_end),
        dt=dt,
        initial_preload_J=preload_j,
        switch_time_s=t_end if switch_s is None else switch_s,
        contact_convention=convention,
    )


def test_zero_gravity_vs_one_g_operator_separation() -> None:
    """PHY-01/02: gravity is a separate operand and zvcf/2 stays control-only."""
    q, v, u = np.array([0.45, -0.08]), np.array([6.5, -1.2]), np.array([14.0, 0.0])
    one_g = compute_instantaneous_operators(_plant(), q, v, u, 1.2)
    zero_g = compute_instantaneous_operators(_plant(g_scalar_m_s2=0.0), q, v, u, 1.2)
    assert np.max(np.abs(zero_g["a_grav"])) == 0.0
    np.testing.assert_allclose(one_g["zvcf_2"], zero_g["zvcf_2"], rtol=0.0, atol=1e-14)
    np.testing.assert_allclose(
        one_g["qddot_total"], one_g["ztcf_1"] + one_g["zvcf_2"], rtol=0.0, atol=1e-12
    )
    np.testing.assert_allclose(
        one_g["qddot_total"] - zero_g["qddot_total"], one_g["a_grav"], rtol=0.0, atol=1e-12
    )
    np.testing.assert_allclose(one_g["zvcp_1"], one_g["zvbl_1"], rtol=0.0, atol=0.0)


def test_constant_g_energy_conservation_and_no_spurious_injection() -> None:
    """PHY-03/05: the lossless ZTCF rollout conserves and never gains energy.

    Contact is switched off at the horizon: a resolved impact removes normal
    kinetic energy, so conservation is a claim about the smooth ZTCF phase.
    """
    ledger = _rollout(dt=1.25e-4)["rollout_ledger"]
    assert isinstance(ledger, dict)
    total = sum(
        np.asarray(ledger[name], dtype=np.float64)
        for name in ("kinetic_J", "gravity_potential_J", "shaft_elastic_J")
    )
    assert np.max(np.abs(total - total[0])) <= 1e-9
    assert np.max(np.diff(total)) <= 1e-9


def test_shaft_flex_strain_to_kinetic_energy_exchange_in_zero_g() -> None:
    """PHY-04: released preload converts reversibly into kinetic energy."""
    ledger = _rollout(
        _plant(k_shaft_Nm_per_rad=100.0, g_scalar_m_s2=0.0),
        q0=(0.0, 0.0),
        v0=(0.0, 0.0),
        t_end=0.25,
        dt=1.25e-4,
        preload_j=2.0,
    )["rollout_ledger"]
    assert isinstance(ledger, dict)
    kinetic = np.asarray(ledger["kinetic_J"], dtype=np.float64)
    strain = np.asarray(ledger["shaft_elastic_J"], dtype=np.float64)
    assert 0.25 < np.max(kinetic) <= 2.0 + 1e-9
    np.testing.assert_allclose(kinetic + strain, 2.0, rtol=0.0, atol=1e-9)


def test_shaft_flex_drift_vanishes_in_rigid_stiffness_limit() -> None:
    """PHY-06: a 100x stiffer shaft shrinks peak flex by at least 50x."""
    peaks = []
    for stiffness in (100.0, 10_000.0):
        trajectory = _rollout(
            _plant(k_shaft_Nm_per_rad=stiffness, d_shaft_Nm_s_per_rad=0.1),
            q0=(0.2, 0.0),
            v0=(3.0, 0.0),
            tau=(8.0, 0.0),
            t_end=0.08,
            preload_j=0.0,
            switch_s=0.04,
        )["shaft_flex_trajectory"]
        assert isinstance(trajectory, dict)
        peaks.append(float(np.max(np.abs(trajectory["theta_shaft_rad"]))))
    assert peaks[1] < peaks[0] / 50.0


def test_resolved_contact_holds_the_wall_where_frozen_reaction_drifts() -> None:
    """PHY-06: resolving the reaction bounds penetration; freezing it cannot."""
    wall = (0.40 + 0.65) * math.cos(0.2)

    def penetration(convention: ContactConvention) -> float:
        trajectory = _rollout(
            q0=(0.2, 0.0),
            v0=(0.0, 0.0),
            tau=(-6.0, 0.0),
            t_end=0.05,
            preload_j=0.0,
            switch_s=0.0,
            convention=convention,
        )["shaft_flex_trajectory"]
        assert isinstance(trajectory, dict)
        hub = np.asarray(trajectory["theta_hub_rad"], dtype=np.float64)
        shaft = np.asarray(trajectory["theta_shaft_rad"], dtype=np.float64)
        return float(np.max(0.40 * np.cos(hub) + 0.65 * np.cos(hub + shaft) - wall))

    assert penetration("resolved_contact") <= 1e-8
    assert penetration("frozen_reaction") > 1e-4


def test_rollout_payload_passes_the_v2_schema_and_ledger_verifier() -> None:
    """The kernel output is a valid v2 bundle that closes the rollout ledger."""
    rollout = _rollout(dt=6.25e-5)
    payload = {
        "schema_version": "affinedrift.counterfactual-bundle/v2",
        "source_kind": "teaching",
        "contact_convention": "resolved_contact",
        "operator_signatures": dict(CANONICAL_OPERATOR_SIGNATURES),
        "additive_stacking_allowed": False,
        "switch_time_s": 0.30,
        "initial_preload_J": 0.9,
        "provenance": {
            "generator": "tests/test_affine_control/test_shaft_flex_counterfactuals_5911.py",
            "generated_at": "2026-12-14T00:00:00Z",
            "issue": "#5911",
        },
        **{name: rollout[name] for name in _CHANNELS},
    }
    validate_counterfactual_bundle(payload)
    report = verify_rollout_ledger_conservation(payload)
    assert report.ok is True
    assert report.max_u_diff == 0.0


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("m_hub_kg", 0.0),
        ("k_shaft_Nm_per_rad", -1.0),
        ("d_shaft_Nm_s_per_rad", -1e-3),
        ("g_scalar_m_s2", math.nan),
    ],
)
def test_plant_rejects_non_physical_parameters(name: str, value: float) -> None:
    """DbC precondition: every plant parameter is finite and physically signed."""
    with pytest.raises(ValueError, match=name):
        PlanarShaftFlexPlant(**{**_KWARGS, name: value})


def test_kernel_rejects_malformed_rollout_preconditions() -> None:
    """DbC preconditions: state, switch time and contact convention are checked."""
    with pytest.raises(ValueError, match="q0"):
        _rollout(q0=(math.nan, 0.0))
    with pytest.raises(ValueError, match="switch_time_s"):
        _rollout(switch_s=0.5)
    with pytest.raises(ValueError, match="contact_convention"):
        _rollout(convention="penalty")  # type: ignore[arg-type]
