"""Failing-first tests for #5911: post-switch contact-branch plant operator recomputation."""

from __future__ import annotations

import copy
import dataclasses
import math
from typing import Any

import numpy as np
import pytest

from src.affine_control.contact_branch_operators import recompute_rollout_operators
from src.affine_control.counterfactual_ledger_view import (
    LedgerViewProjectionError,
    project_ledger_view,
)
from src.affine_control.counterfactual_teaching_bundle import (
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    OPERATOR_RECOMPUTE_TOL,
    PLANT_OPERATOR_CHECK_ID,
    STATUS_VERIFIED,
    EnergyConservationError,
    acceleration_closure,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import compute_instantaneous_operators

Payload = dict[str, Any]
DEFAULTS = load_teaching_bundle_settings()
PLANT = DEFAULTS.plant
CASES: dict[str, dict[str, Any]] = {
    "frozen_mid": {
        "tau_Nm": (-200.0, -40.0),
        "contact_convention": "frozen_reaction",
        "switch_time_s": 0.0125,
    },
    "frozen_t0": {
        "q0_rad": (-1.0, 0.0),
        "v0_rad_s": (0.0, 0.0),
        "tau_Nm": (2.0, -1.0),
        "contact_convention": "frozen_reaction",
        "switch_time_s": 0.0,
    },
    "frozen_mid_held": {
        "q0_rad": (-1.0, 0.0),
        "v0_rad_s": (0.0, 0.0),
        "tau_Nm": (2.0, -1.0),
        "contact_convention": "frozen_reaction",
        "switch_time_s": 0.005,
    },
    "resolved_impact": {
        "q0_rad": (0.3, 0.0),
        "v0_rad_s": (-4.0, 1.0),
        "tau_Nm": (2.0, -1.0),
        "contact_convention": "resolved_contact",
        "switch_time_s": 0.0025,
    },
    "resolved_press_mid": {
        "q0_rad": (0.2, 0.0),
        "v0_rad_s": (0.0, 0.0),
        "tau_Nm": (-1.5, 0.0),
        "initial_preload_J": 0.0,
        "contact_convention": "resolved_contact",
        "switch_time_s": 0.0002,
        "t_end_s": 0.002,
        "dt_s": 1e-5,
    },
    "resolved_press_t0": {
        "q0_rad": (0.2, 0.0),
        "v0_rad_s": (0.0, 0.0),
        "tau_Nm": (-1.5, 0.0),
        "initial_preload_J": 0.0,
        "contact_convention": "resolved_contact",
        "switch_time_s": 0.0,
        "t_end_s": 0.004,
        "dt_s": 2e-5,
    },
}


def _bundle(case: str) -> Payload:
    return build_teaching_bundle(dataclasses.replace(DEFAULTS, **CASES[case]))


def _assert_identities_hold(bundle: Payload) -> None:
    comps = bundle["ledger_components"]
    for total, left, tol in (
        (bundle["a_total"], comps["ztcf"], 1e-11),
        (bundle["a_zv_full"], comps["zvbl"], 1e-12),
        (comps["zvcp"], comps["zvbl"], 1e-12),
    ):
        residual, bound = acceleration_closure(total, left, comps["zvcf"], tol)
        assert bool(np.all(residual <= bound))


def _forge(bundle: Payload, sample: int, mode: str) -> Payload:
    forged = copy.deepcopy(bundle)
    q, v, u = (np.asarray(forged[k][sample], dtype=np.float64) for k in ("q", "v", "u_ref"))
    ops = compute_instantaneous_operators(PLANT, q, v, u, float(forged["initial_preload_J"]))
    comps = forged["ledger_components"]
    if mode == "gravity":
        a_g = ops["a_grav"]
        for name, sign in (("ztcf", -1.0), ("zvcf", 1.0), ("zvcp", 1.0)):
            comps[name][sample] = (np.asarray(comps[name][sample]) + sign * a_g).tolist()
        forged["a_zv_full"][sample] = (np.asarray(forged["a_zv_full"][sample]) + a_g).tolist()
    else:
        for ch, key in (
            ("ztcf", "ztcf_1"),
            ("zvcf", "zvcf_2"),
            ("zvbl", "zvbl_1"),
            ("zvcp", "zvcp_1"),
        ):
            comps[ch][sample] = ops[key].tolist()
        forged["a_total"][sample] = ops["qddot_total"].tolist()
        forged["a_zv_full"][sample] = ops["zvcp_1"].tolist()
    _assert_identities_hold(forged)
    return forged


@pytest.mark.parametrize(
    ("case", "samples"), [("frozen_mid", (100, 150, 200)), ("frozen_t0", (0, 50, 200))]
)
def test_frozen_reaction_post_switch_recomputes_all_samples_and_rejects_gravity_shift(
    case: str, samples: tuple[int, ...]
) -> None:
    """Post-switch frozen_reaction samples anchor to plant and reject gravity shifts."""
    bundle = _bundle(case)
    report = verify_rollout_ledger_conservation(bundle, plant=PLANT)
    assert (
        report.ok and report.operators_recomputed and report.verification_status == STATUS_VERIFIED
    )
    assert PLANT_OPERATOR_CHECK_ID in report.checks_run
    assert report.operator_samples_recomputed == len(bundle["t"])
    for sample in samples:
        forged = _forge(bundle, sample, "gravity")
        with pytest.raises(EnergyConservationError, match=rf"(ztcf|zvcf).*sample {sample}"):
            verify_rollout_ledger_conservation(forged, plant=PLANT)
        with pytest.raises(
            LedgerViewProjectionError, match=rf"(ztcf|zvcf).*sample {sample}"
        ) as exc:
            project_ledger_view(forged, plant=PLANT)
        assert isinstance(exc.value.__cause__, EnergyConservationError)


def test_frozen_reaction_rejects_wall_free_operators_after_switch() -> None:
    """Dropping the held wall reaction from post-switch ztcf/zvbl/a_total fails closed."""
    bundle = _bundle("frozen_mid_held")
    assert any(abs(p) > 0.0 for p in bundle["P_ext"])
    with pytest.raises(EnergyConservationError, match=r"(ztcf|zvbl|a_total).*sample 60"):
        verify_rollout_ledger_conservation(_forge(bundle, 60, "wall_free"), plant=PLANT)


@pytest.mark.parametrize(
    ("case", "sample", "expect_active"),
    [
        ("resolved_impact", 40, False),
        ("resolved_press_mid", 150, True),
        ("resolved_press_t0", 0, True),
        ("resolved_press_t0", 200, True),
    ],
)
def test_resolved_contact_post_switch_rejects_gravity_shift_and_unprojected_operators(
    case: str, sample: int, expect_active: bool
) -> None:
    """Resolved-contact bundles anchor every sample and reject gravity shift or dropped H."""
    bundle = _bundle(case)
    report = verify_rollout_ledger_conservation(bundle, plant=PLANT)
    assert (
        report.ok and report.operators_recomputed and report.verification_status == STATUS_VERIFIED
    )
    assert report.operator_samples_recomputed == len(bundle["t"])
    with pytest.raises(EnergyConservationError, match=rf"(ztcf|zvcf).*sample {sample}"):
        verify_rollout_ledger_conservation(_forge(bundle, sample, "gravity"), plant=PLANT)
    if expect_active:
        unprojected = _forge(bundle, sample, "wall_free")
        z_cur = np.asarray(bundle["ledger_components"]["zvcf"][sample])
        assert (
            float(
                np.max(np.abs(z_cur - np.asarray(unprojected["ledger_components"]["zvcf"][sample])))
            )
            > 1.0
        )
        with pytest.raises(
            EnergyConservationError, match=rf"(ztcf|zvcf|zvbl|a_total).*sample {sample}"
        ):
            verify_rollout_ledger_conservation(unprojected, plant=PLANT)


@pytest.mark.parametrize("case", ["frozen_t0", "resolved_press_t0"])
def test_post_switch_row_scaled_boundary_and_steep_plant_refusal(case: str) -> None:
    """Post-switch samples obey the row-scaled 1e-11 bound and refuse steep-plant overflow."""
    bundle, sample = _bundle(case), 25
    comps = bundle["ledger_components"]
    scales = [max(1.0, float(np.max(np.abs(comps[k][sample])))) for k in ("ztcf", "zvcf", "zvcp")]
    delta_in = 0.5 * OPERATOR_RECOMPUTE_TOL * min(scales)
    delta_out = math.nextafter(OPERATOR_RECOMPUTE_TOL * max(scales), math.inf) * 1.05
    for delta, should_fail in ((delta_in, False), (delta_out, True)):
        out = copy.deepcopy(bundle)
        for name, sign in (("zvcf", 1.0), ("zvcp", 1.0), ("ztcf", -1.0)):
            out["ledger_components"][name][sample][0] += sign * delta
        out["a_zv_full"][sample][0] += delta
        _assert_identities_hold(out)
        if should_fail:
            with pytest.raises(
                EnergyConservationError, match=rf"(ztcf|zvcf|zvcp).*sample {sample}"
            ):
                verify_rollout_ledger_conservation(out, plant=PLANT)
        else:
            report = verify_rollout_ledger_conservation(out, plant=PLANT)
            assert report.operators_recomputed and report.operator_samples_recomputed == len(
                bundle["t"]
            )
            assert report.max_operator_recompute_err >= 0.9 * delta_in
    steep = dataclasses.replace(PLANT, g_scalar_m_s2=1e308)
    with pytest.raises(EnergyConservationError, match=r"(ztcf|zvcf|zvbl|a_total).*sample 0"):
        verify_rollout_ledger_conservation(bundle, plant=steep)


DBC_BAD = [
    ({"plant": "bad"}, "plant"),
    ({"contact_convention": "bad"}, "contact_convention"),
    ({"q": np.zeros((2, 3))}, "shape"),
    ({"q": np.array([[True, False], [False, True]])}, "real numeric"),
    ({"v": np.array([[0.0, np.nan], [0.0, 0.0]])}, "finite"),
    ({"u": np.zeros((3, 2))}, "share the same shape"),
    ({"switch_index": True}, "switch_index"),
    ({"switch_index": 2}, "switch_index"),
    ({"initial_preload_J": -0.1}, "initial_preload_J"),
]


@pytest.mark.parametrize(("kwargs", "pattern"), DBC_BAD)
def test_recompute_rollout_operators_dbc_preconditions(
    kwargs: dict[str, Any], pattern: str
) -> None:
    """DbC: recompute_rollout_operators refuses invalid plants, arrays, indices and preloads."""
    z = np.zeros((2, 2), dtype=np.float64)
    base: dict[str, Any] = dict(
        plant=PLANT,
        q=z,
        v=z,
        u=z,
        initial_preload_J=0.0,
        switch_index=0,
        contact_convention="frozen_reaction",
    )
    with pytest.raises(ValueError, match=pattern):
        recompute_rollout_operators(**(base | kwargs))


@pytest.mark.parametrize("boolean", [True, False, np.bool_(True)])
@pytest.mark.parametrize("channel", ["q", "v", "u"])
def test_mixed_boolean_numeric_matrix_is_rejected(boolean: Any, channel: str) -> None:
    from src.affine_control.contact_branch_operators import MixedBooleanNumericError, _finite_matrix

    with pytest.raises(MixedBooleanNumericError, match="bool"):
        _finite_matrix(channel, [[0.0, boolean], [1.0, 0.0]])


@pytest.mark.parametrize("dtype", [np.float64, np.int64, np.uint64])
def test_finite_numeric_matrix_values_are_unchanged(dtype: Any) -> None:
    from src.affine_control.contact_branch_operators import _finite_matrix

    original = np.array([[0, 1], [2, 3]], dtype=dtype)
    snapshot = original.copy()
    result = _finite_matrix("q", original)
    np.testing.assert_array_equal(result, snapshot)
    np.testing.assert_array_equal(original, snapshot)
    if dtype is np.float64 and result is not original:
        pytest.fail("float64 arrays must pass through untouched")
