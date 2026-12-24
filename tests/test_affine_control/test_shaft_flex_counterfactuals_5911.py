"""Failing-first physics and contract suite for the #5911 shaft-flex kernel."""

from __future__ import annotations

import math

import numpy as np
import pytest

import src.affine_control.shaft_flex_counterfactuals as shaft_kernel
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
    "contact_force_N",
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
    np.testing.assert_allclose(
        one_g["zvcp_1"], one_g["zvbl_1"] + one_g["zvcf_2"], rtol=0.0, atol=1e-12
    )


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


def test_contact_branch_operators_switch_mid_span() -> None:
    """Decision 4: the branch split follows each sample, not the final wall.

    Red-first against the pre-fix kernel: it projected every sample once the
    wall existed (including samples before the switch) and assigned the whole
    reaction to ``ztcf`` while emitting ``zvcf = M^-1 u`` on the active branch.

    The ``frozen_reaction`` half is red against the kernel that applied the
    constrained split to a held multiplier: with no constraint in the
    integrated dynamics, ``zvcf`` must stay ``M^-1 u`` and the held reaction
    must live in ``ztcf``.
    """
    plant = _plant()
    switch = 0.04

    def tau_fn(t: float, q: np.ndarray, v: np.ndarray) -> np.ndarray:
        del q, v
        return np.array([0.0, 0.0]) if t < switch - 1e-12 else np.array([6.0, 0.0])

    rollout = integrate_counterfactual_rollout(
        plant=plant,
        q0=np.array([0.2, 0.0]),
        v0=np.zeros(2),
        tau_fn=tau_fn,
        t_span=(0.0, 0.05),
        dt=5e-4,
        initial_preload_J=0.0,
        switch_time_s=switch,
        contact_convention="resolved_contact",
    )
    t = np.asarray(rollout["t"], dtype=np.float64)
    q = np.asarray(rollout["q"], dtype=np.float64)
    v = np.asarray(rollout["v"], dtype=np.float64)
    u = np.asarray(rollout["u_ref"], dtype=np.float64)
    a_total = np.asarray(rollout["a_total"], dtype=np.float64)
    components = rollout["ledger_components"]
    assert isinstance(components, dict)
    ztcf = np.asarray(components["ztcf"], dtype=np.float64)
    zvcf = np.asarray(components["zvcf"], dtype=np.float64)
    zvbl = np.asarray(components["zvbl"], dtype=np.float64)
    zvcp = np.asarray(components["zvcp"], dtype=np.float64)

    mass = shaft_kernel._mass_matrices(plant, q)
    jacobian = shaft_kernel._tip_jacobians(plant, q)
    mass_inverse_jacobian = np.linalg.solve(mass, jacobian[..., None])[..., 0]
    denominator = np.einsum("ni,ni->n", jacobian, mass_inverse_jacobian)
    free = np.array(
        [shaft_kernel._free_acceleration(plant, q[i], v[i], u[i], 0.0) for i in range(len(t))]
    )
    jdot_v = np.array([shaft_kernel._tip_jdot_v(plant, q[i], v[i]) for i in range(len(t))])
    multiplier = np.maximum((np.einsum("ni,ni->n", jacobian, free) + jdot_v) / denominator, 0.0)
    wall = float(shaft_kernel._tip_positions(plant, q[t >= switch - 1e-12][:1])[0])
    gap = shaft_kernel._tip_positions(plant, q) - wall
    active = (t >= switch - 1e-12) & (gap >= -1e-12) & (multiplier > 1e-12)
    before = t < switch - 1e-12

    assert active.any()
    assert np.all(zvcf[before] == 0.0)
    np.testing.assert_allclose(zvcp[before], zvbl[before], rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(zvcp, zvbl + zvcf, rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(ztcf + zvcf, a_total, rtol=0.0, atol=1e-9)

    mass_inverse_control = np.linalg.solve(mass, u[..., None])[..., 0]
    projected_control = (
        mass_inverse_control
        - mass_inverse_jacobian
        * (np.einsum("ni,ni->n", jacobian, mass_inverse_control) / denominator)[:, None]
    )
    np.testing.assert_allclose(zvcf[active], projected_control[active], rtol=0.0, atol=1e-9)
    assert np.max(np.abs(projected_control[active] - u[active])) > 1.0

    multiplier_zero = (
        np.einsum("ni,ni->n", jacobian, free - mass_inverse_control) + jdot_v
    ) / denominator
    branch_drift = free - mass_inverse_control - mass_inverse_jacobian * multiplier_zero[:, None]
    np.testing.assert_allclose(ztcf[active], branch_drift[active], rtol=0.0, atol=1e-9)

    frozen = integrate_counterfactual_rollout(
        plant=plant,
        q0=np.array([0.2, 0.0]),
        v0=np.zeros(2),
        tau_fn=tau_fn,
        t_span=(0.0, 0.05),
        dt=5e-4,
        initial_preload_J=0.0,
        switch_time_s=switch,
        contact_convention="frozen_reaction",
    )
    frozen_q = np.asarray(frozen["q"], dtype=np.float64)
    frozen_u = np.asarray(frozen["u_ref"], dtype=np.float64)
    frozen_a_total = np.asarray(frozen["a_total"], dtype=np.float64)
    frozen_components = frozen["ledger_components"]
    assert isinstance(frozen_components, dict)
    frozen_ztcf = np.asarray(frozen_components["ztcf"], dtype=np.float64)
    frozen_zvcf = np.asarray(frozen_components["zvcf"], dtype=np.float64)
    frozen_wall_time = frozen["t"]
    assert isinstance(frozen_wall_time, list)
    frozen_mass = shaft_kernel._mass_matrices(plant, frozen_q)
    frozen_mass_inverse_control = np.linalg.solve(frozen_mass, frozen_u[..., None])[..., 0]
    free_without_control = np.array(
        [
            shaft_kernel._free_acceleration(plant, frozen_q[i], np.zeros(2), np.zeros(2), 0.0)
            for i in range(len(frozen_q))
        ]
    )
    after = np.asarray(frozen_wall_time, dtype=np.float64) >= switch - 1e-12
    assert np.max(np.abs(frozen_ztcf[after] - free_without_control[after])) > 1e-6
    np.testing.assert_allclose(frozen_zvcf, frozen_mass_inverse_control, rtol=0.0, atol=1e-9)
    np.testing.assert_allclose(frozen_ztcf + frozen_zvcf, frozen_a_total, rtol=0.0, atol=1e-9)


def test_frozen_reaction_zero_velocity_channels_carry_the_held_force() -> None:
    """Frozen samples keep the held wall force in ``zvbl``, ``zvcp`` and ``a_zv_full``.

    Under ``frozen_reaction`` the integrated dynamics are
    ``M^-1(f0 + u - J^T lambda_frozen)`` with a constant held multiplier, so
    ``zvbl/1 = a(q, 0, 0)`` must include ``-M^-1 J^T lambda_frozen`` exactly as
    the preload is included. Red against the kernel that emitted the free
    baseline on frozen samples (off by ~32 rad/s^2 with this held multiplier).
    """
    plant = _plant()
    q0, v0, tau = np.array([0.2, 0.0]), np.zeros(2), np.array([6.0, 0.0])
    rollout = integrate_counterfactual_rollout(
        plant=plant,
        q0=q0,
        v0=v0,
        tau_fn=lambda t, q, v: tau,
        t_span=(0.0, 0.05),
        dt=5e-4,
        initial_preload_J=0.0,
        switch_time_s=0.0,
        contact_convention="frozen_reaction",
    )
    wall_x = float(shaft_kernel._tip_positions(plant, np.atleast_2d(q0))[0])
    held = shaft_kernel._contact_multiplier(plant, q0, v0, tau, 0.0, wall_x)
    assert held > 1.0

    q = np.asarray(rollout["q"], dtype=np.float64)
    components = rollout["ledger_components"]
    assert isinstance(components, dict)
    zvbl = np.asarray(components["zvbl"], dtype=np.float64)
    zvcf = np.asarray(components["zvcf"], dtype=np.float64)
    zvcp = np.asarray(components["zvcp"], dtype=np.float64)
    a_zv_full = np.asarray(rollout["a_zv_full"], dtype=np.float64)

    mass = shaft_kernel._mass_matrices(plant, q)
    jacobian = shaft_kernel._tip_jacobians(plant, q)
    held_reaction = np.linalg.solve(mass, jacobian[..., None])[..., 0] * held
    static_free = np.array(
        [shaft_kernel._free_acceleration(plant, qi, np.zeros(2), np.zeros(2), 0.0) for qi in q]
    )
    np.testing.assert_allclose(zvbl, static_free - held_reaction, rtol=0.0, atol=1e-9)
    np.testing.assert_allclose(zvcp, zvbl + zvcf, rtol=0.0, atol=1e-12)
    np.testing.assert_allclose(a_zv_full, zvcp, rtol=0.0, atol=1e-12)


def test_rollout_payload_passes_the_v2_schema_and_ledger_verifier() -> None:
    """The kernel output is a valid v2 bundle that closes the rollout ledger."""
    rollout = _rollout(dt=6.25e-5)
    payload = {
        "schema_version": "affinedrift.counterfactual-bundle/v2",
        "source_kind": "teaching",
        "contact_convention": "resolved_contact",
        "control_hold": "zero_order",
        "operator_signatures": dict(CANONICAL_OPERATOR_SIGNATURES),
        "additive_stacking_allowed": False,
        "switch_time_s": 0.30,
        "initial_preload_J": 0.9,
        "provenance": {
            "generator": "tests/test_affine_control/test_shaft_flex_counterfactuals_5911.py",
            "generated_at": "2026-12-14T00:00:00Z",
            "issue": "#5911",
        },
        "W_impulse_J": np.zeros(len(np.asarray(rollout["t"]))).tolist(),
        **{name: rollout[name] for name in _CHANNELS},
    }
    validate_counterfactual_bundle(payload)
    report = verify_rollout_ledger_conservation(payload, plant=_plant())
    assert report.ok is True
    assert report.max_u_diff == 0.0
    assert report.max_impulse_work_err_J <= 1e-9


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
