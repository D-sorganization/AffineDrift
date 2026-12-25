"""Failing-first tests for #6362: plant-anchored operator recomputation in the #5911 verifier."""

from __future__ import annotations

import copy
import dataclasses
import math
from typing import Any

import numpy as np
import pytest

from src.affine_control.counterfactual_ledger_view import (
    LedgerViewProjectionError,
    project_ledger_view,
)
from src.affine_control.counterfactual_teaching_bundle import (
    REPO_ROOT,
    TeachingBundleSettings,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    OPERATOR_RECOMPUTE_TOL,
    PLANT_OPERATOR_CHECK_ID,
    STATUS_IDENTITIES_ONLY,
    STATUS_VERIFIED,
    EnergyConservationError,
    RolloutContractError,
    acceleration_closure,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import (
    PlanarShaftFlexPlant,
    compute_instantaneous_operators,
)

Payload = dict[str, Any]
DEFAULTS = load_teaching_bundle_settings()
PLANT = DEFAULTS.plant
DOC_PATH = REPO_ROOT / "docs" / "development" / "counterfactual-bundle-v2.md"

QUOTED_LOAD_CASES: dict[str, dict[str, object]] = {
    "zero-torque": {"tau_Nm": (0.0, 0.0), "switch_time_s": DEFAULTS.t_end_s},
    "moderate-torque": {"tau_Nm": (50.0, 10.0), "switch_time_s": DEFAULTS.t_end_s},
    "high-torque": {"tau_Nm": (200.0, 40.0), "switch_time_s": DEFAULTS.t_end_s},
    "midspan-frozen": {
        "tau_Nm": (-200.0, -40.0),
        "contact_convention": "frozen_reaction",
        "switch_time_s": 0.0125,
    },
}


def _settings(**overrides: object) -> TeachingBundleSettings:
    return dataclasses.replace(DEFAULTS, **overrides)


def _gravity_accelerations(bundle: Payload, plant: PlanarShaftFlexPlant) -> np.ndarray:
    """Return ``a_g = M(q)^-1 (-g(q))`` per sample independently of recorded operators."""
    q, v, u = (np.asarray(bundle[k], dtype=np.float64) for k in ("q", "v", "u_ref"))
    preload = float(bundle["initial_preload_J"])
    return np.array(
        [
            compute_instantaneous_operators(plant, q[k], v[k], u[k], preload)["a_grav"]
            for k in range(len(q))
        ],
        dtype=np.float64,
    )


def _move_gravity(
    bundle: Payload,
    plant: PlanarShaftFlexPlant,
    *,
    scale: float = 1.0,
    indices: slice | list[int] | None = None,
) -> Payload:
    """Forge #6362: move ``scale * a_g`` from ``ztcf`` into ``zvcf``, ``zvcp``, ``a_zv_full``."""
    forged = copy.deepcopy(bundle)
    shift = scale * _gravity_accelerations(forged, plant)
    mask = slice(None) if indices is None else indices
    comps = forged["ledger_components"]
    for name, sign in (("zvcf", 1.0), ("zvcp", 1.0), ("ztcf", -1.0)):
        arr = np.asarray(comps[name], dtype=np.float64)
        arr[mask] = arr[mask] + sign * shift[mask]
        comps[name] = arr.tolist()
    a_zv = np.asarray(forged["a_zv_full"], dtype=np.float64)
    a_zv[mask] = a_zv[mask] + shift[mask]
    forged["a_zv_full"] = a_zv.tolist()
    return forged


def _assert_identities_hold(bundle: Payload) -> None:
    """Assert the three internal acceleration identities still close on *bundle*."""
    comps = bundle["ledger_components"]
    for total, left, tol in (
        (bundle["a_total"], comps["ztcf"], 1e-11),
        (bundle["a_zv_full"], comps["zvbl"], 1e-12),
        (comps["zvcp"], comps["zvbl"], 1e-12),
    ):
        residual, bound = acceleration_closure(total, left, comps["zvcf"], tol)
        assert bool(np.all(residual <= bound))


@pytest.mark.parametrize("case_name", QUOTED_LOAD_CASES)
def test_quoted_load_cases_verify_genuine_and_reject_gravity_move(case_name: str) -> None:
    """#6362: all four quoted load cases pass genuine and fail closed when gravity moves."""
    settings = _settings(**QUOTED_LOAD_CASES[case_name])
    bundle = build_teaching_bundle(settings)
    report = verify_rollout_ledger_conservation(bundle, plant=settings.plant)
    assert report.ok is True
    assert report.operators_recomputed is True
    assert report.verification_status == STATUS_VERIFIED
    assert PLANT_OPERATOR_CHECK_ID in report.checks_run
    expected_n = (
        len(bundle["t"])
        if settings.switch_time_s >= settings.t_end_s - 1e-11
        else int(np.searchsorted(np.asarray(bundle["t"]), settings.switch_time_s - 1e-11))
    )
    assert report.operator_samples_recomputed == expected_n

    forged = _move_gravity(bundle, settings.plant)
    _assert_identities_hold(forged)
    with pytest.raises(EnergyConservationError, match=r"(ztcf|zvcf).*sample 0"):
        verify_rollout_ledger_conservation(forged, plant=settings.plant)
    with pytest.raises(LedgerViewProjectionError, match=r"(ztcf|zvcf).*sample 0") as caught:
        project_ledger_view(forged, plant=settings.plant)
    assert isinstance(caught.value.__cause__, EnergyConservationError)


def test_no_plant_and_zero_preswitch_never_report_verified() -> None:
    """Without a plant (or with switch at t[0]), operator channels are not recomputed."""
    bundle = build_teaching_bundle(DEFAULTS)
    for payload in (bundle, _move_gravity(bundle, PLANT)):
        report = verify_rollout_ledger_conservation(payload, plant=None)
        assert report.operators_recomputed is False
        assert report.operator_samples_recomputed == 0
        assert report.verification_status == STATUS_IDENTITIES_ONLY
        assert PLANT_OPERATOR_CHECK_ID not in report.checks_run

    start_switch = _settings(
        q0_rad=(-1.0, 0.0),
        v0_rad_s=(0.0, 0.0),
        tau_Nm=(2.0, -1.0),
        switch_time_s=0.0,
        contact_convention="frozen_reaction",
    )
    held = verify_rollout_ledger_conservation(build_teaching_bundle(start_switch), plant=PLANT)
    assert held.operators_recomputed is False and held.operator_samples_recomputed == 0
    assert held.verification_status == STATUS_IDENTITIES_ONLY
    assert PLANT_OPERATOR_CHECK_ID not in held.checks_run


@pytest.mark.parametrize("scale", [1e-6, 0.01, 2.5])
def test_scaled_gravity_move_is_rejected(scale: float) -> None:
    """F2: moving a scaled fraction of gravity between ztcf and zvcf is rejected."""
    forged = _move_gravity(build_teaching_bundle(DEFAULTS), PLANT, scale=scale)
    _assert_identities_hold(forged)
    with pytest.raises(EnergyConservationError, match=r"(ztcf|zvcf).*sample 0"):
        verify_rollout_ledger_conservation(forged, plant=PLANT)


@pytest.mark.parametrize(("indices", "sample"), [(slice(40, 60), 40), ([17], 17), ([200], 200)])
def test_partial_span_and_single_sample_forgeries_name_exact_sample(
    indices: slice | list[int], sample: int
) -> None:
    """F4: partial-span, single pre-switch, and last-sample moves name the exact sample."""
    forged = _move_gravity(build_teaching_bundle(DEFAULTS), PLANT, indices=indices)
    _assert_identities_hold(forged)
    with pytest.raises(EnergyConservationError, match=rf"(ztcf|zvcf).*sample {sample}"):
        verify_rollout_ledger_conservation(forged, plant=PLANT)


def test_zvbl_and_zvcp_consistent_shift_names_zvbl_and_sample() -> None:
    """Shifting zvbl, zvcp, and a_zv_full together keeps identities closed but fails anchor."""
    forged = copy.deepcopy(build_teaching_bundle(DEFAULTS))
    a_g = _gravity_accelerations(forged, PLANT)
    sample = 12
    comps = forged["ledger_components"]
    for name in ("zvbl", "zvcp"):
        comps[name][sample] = (np.asarray(comps[name][sample]) + a_g[sample]).tolist()
    forged["a_zv_full"][sample] = (np.asarray(forged["a_zv_full"][sample]) + a_g[sample]).tolist()
    _assert_identities_hold(forged)
    with pytest.raises(EnergyConservationError, match=rf"zvbl.*sample {sample}"):
        verify_rollout_ledger_conservation(forged, plant=PLANT)


def test_row_scaled_tolerance_boundary_for_plant_operator_recompute() -> None:
    """Sec. 6: shift inside row-scaled bound passes; shift just above bound rejects."""
    bundle = build_teaching_bundle(_settings(tau_Nm=(50.0, 10.0)))
    sample = 10
    comps0 = bundle["ledger_components"]
    scales = [max(1.0, float(np.max(np.abs(comps0[k][sample])))) for k in ("ztcf", "zvcf", "zvcp")]
    delta_in = 0.5 * OPERATOR_RECOMPUTE_TOL * min(scales)
    delta_out = math.nextafter(OPERATOR_RECOMPUTE_TOL * scales[1], math.inf) * 1.05

    def _shifted(delta: float) -> Payload:
        out = copy.deepcopy(bundle)
        c = out["ledger_components"]
        c["zvcf"][sample][0] += delta
        c["zvcp"][sample][0] += delta
        out["a_zv_full"][sample][0] += delta
        c["ztcf"][sample][0] -= delta
        return out

    inside = _shifted(delta_in)
    _assert_identities_hold(inside)
    report = verify_rollout_ledger_conservation(inside, plant=PLANT)
    assert (
        report.operators_recomputed is True and report.max_operator_recompute_err >= 0.9 * delta_in
    )

    outside = _shifted(delta_out)
    _assert_identities_hold(outside)
    with pytest.raises(EnergyConservationError, match=rf"(ztcf|zvcf|zvcp).*sample {sample}"):
        verify_rollout_ledger_conservation(outside, plant=PLANT)


def test_steep_plant_infinite_recomputed_operator_is_refused() -> None:
    """Review 6508390950: inf recomputed operand must not satisfy ``inf <= inf``.

    Bundle channels are finite (genuine teaching bundle) but a steep plant
    (``g_scalar = 1e308``) makes ``compute_instantaneous_operators`` overflow
    to inf at sample 0, so both residual and row-scaled bound are inf. The
    comparison alone never fires; verification must fail closed instead.
    """
    bundle = build_teaching_bundle(DEFAULTS)
    steep = dataclasses.replace(PLANT, g_scalar_m_s2=1e308)
    with pytest.raises(EnergyConservationError, match=r"ztcf.*sample 0"):
        verify_rollout_ledger_conservation(bundle, plant=steep)


def test_velocity_and_forged_input_perturbations_are_rejected() -> None:
    """F3/F5: forged velocity breaks plant operators; forged u_ref fails work-energy closure."""
    bundle = build_teaching_bundle(_settings(tau_Nm=(50.0, 10.0)))
    bad_v = copy.deepcopy(bundle)
    bad_v["v"][20] = [bad_v["v"][20][0] + 5.0, bad_v["v"][20][1] - 5.0]
    with pytest.raises(EnergyConservationError, match=r"(ztcf|a_total).*sample 20"):
        verify_rollout_ledger_conservation(bad_v, plant=PLANT)

    bad_u = copy.deepcopy(bundle)
    q, v = (np.asarray(bad_u[k], dtype=np.float64) for k in ("q", "v"))
    u_forged = np.asarray(bad_u["u_ref"], dtype=np.float64) + np.array([10.0, 5.0])
    bad_u["u_ref"] = u_forged.tolist()
    bad_u["u_rollout"] = u_forged.tolist()
    preload = float(bad_u["initial_preload_J"])
    for k in range(len(q)):
        ops = compute_instantaneous_operators(PLANT, q[k], v[k], u_forged[k], preload)
        bad_u["ledger_components"]["zvcf"][k] = ops["zvcf_2"].tolist()
        bad_u["ledger_components"]["zvcp"][k] = ops["zvcp_1"].tolist()
        bad_u["a_zv_full"][k] = ops["zvcp_1"].tolist()
        bad_u["a_total"][k] = ops["qddot_total"].tolist()
    with pytest.raises(EnergyConservationError, match="work-energy"):
        verify_rollout_ledger_conservation(bad_u, plant=PLANT)


@pytest.mark.parametrize("bad_plant", [{}, "plant", True, 42])
def test_dbc_rejects_wrong_plant_type(bad_plant: Any) -> None:
    """DbC precondition: non-PlanarShaftFlexPlant values raise RolloutContractError."""
    with pytest.raises(RolloutContractError, match="plant"):
        verify_rollout_ledger_conservation(build_teaching_bundle(DEFAULTS), plant=bad_plant)


def test_dbc_rejects_mismatched_dof_with_plant() -> None:
    """DbC precondition: a 3-DOF bundle cannot be recomputed against a 2-DOF plant."""
    bundle = build_teaching_bundle(DEFAULTS)
    for name in ("q", "v", "a_total", "a_zv_full", "u_ref", "u_rollout"):
        bundle[name] = [row + [0.0] for row in bundle[name]]
    for name in ("ztcf", "zvcf", "zvbl", "zvcp"):
        bundle["ledger_components"][name] = [r + [0.0] for r in bundle["ledger_components"][name]]
    bundle["x_ref_0"] = bundle["q"][0] + bundle["v"][0]
    bundle["x_rollout_0"] = list(bundle["x_ref_0"])
    with pytest.raises(RolloutContractError, match="plant operator recomputation"):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)


def test_bundle_reference_documents_recomputed_and_uncovered_samples() -> None:
    """Acceptance #3: docs/development/counterfactual-bundle-v2.md states coverage explicitly."""
    text = DOC_PATH.read_text(encoding="utf-8")
    for phrase in (
        "compute_instantaneous_operators",
        "t < switch_time_s",
        "operators_recomputed",
        "IDENTITIES_ONLY",
    ):
        assert phrase in text, f"missing {phrase!r} in counterfactual-bundle-v2.md"
