"""Failing-first suite for the #5911 WP-3 Instantaneous-Ledger view projection."""

from __future__ import annotations

import copy
import dataclasses
import json
import math
import subprocess
from collections.abc import Callable
from typing import Any

import numpy as np
import pytest

from src.affine_control import shaft_flex_ledger_parity as parity
from src.affine_control import shaft_flex_plant
from src.affine_control.counterfactual_ledger_view import (
    LedgerViewProjectionError,
    project_ledger_view,
)
from src.affine_control.counterfactual_teaching_bundle import (
    REPO_ROOT,
    build_teaching_bundle,
    load_teaching_bundle_settings,
)
from src.affine_control.rollout_ledger_conservation import (
    EnergyConservationError,
    RolloutContractError,
    energy_closure_residuals_J,
    verify_rollout_ledger_conservation,
)
from src.affine_control.shaft_flex_counterfactuals import compute_instantaneous_operators
from tests.helpers.node import require_node

Payload = dict[str, Any]

SETTINGS = load_teaching_bundle_settings()
PLANT = SETTINGS.plant
CASE_FIELDS = ("q0_rad", "v0_rad_s", "tau_Nm", "switch_time_s", "contact_convention")
# Explicit start states: the impact case must hit the wall and the held case must push on it.
# The shaft starts at angle 0, where the first sample stores the declared initial_preload_J.
CASES: dict[str, tuple[object, ...]] = {
    "default": (),
    "impact": ((0.3, 0.0), (-4.0, 1.0), (2.0, -1.0), 0.0025, "resolved_contact"),
    "frozen-switch": ((0.3, 0.0), (-4.0, 1.0), (2.0, -1.0), 0.0025, "frozen_reaction"),
    "frozen-held": ((-1.0, 0.0), (0.0, 0.0), (2.0, -1.0), 0.0, "frozen_reaction"),
    "torque": ((0.3, 0.0), (-4.0, 1.0), (2.0, -1.0), SETTINGS.t_end_s, "resolved_contact"),
}
COPIED_HEADER = (
    "schema_version source_kind contact_convention operator_signatures switch_time_s "
    "initial_preload_J additive_stacking_allowed"
).split()
# Relative to the row's largest acceleration: strictly between the view tolerance (1e-12)
# and the conservation verifier's (1e-11), which both scale with it (#6361).
SUB_VERIFIER_GAP = 5e-12
# In the band where the builder accepts bundles that the old absolute 1e-12 gate refused.
HIGH_LOAD_TAU_NM = (300.0, 60.0)
JS_NAMES = {"frame_idx": "frameIdx", "a_total": "aTotal", "power_residual_W": "powerResidualW"}
JS_NAMES["energy_closure_residual_J"] = "energyClosureResidualJ"
NODE_PROGRAM = """
const LR = require('./js/counterfactual-ledger-rollout.js');
const views = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(views.map((raw) => {
  const view = LR.validateLedgerViewV2(raw);
  let refusal = null;
  try { LR.computeRolloutCursor(view, 0); } catch (error) { refusal = error.message; }
  return { refusal, unit: view.acceleration_unit, units: Object.keys(LR.ACCELERATION_UNIT_LABELS),
    frames: raw.time_s.map((_, idx) => LR.computeLedgerFrame(view, idx)) };
})));
"""
NODE_REFUSALS = """
const LR = require('./js/counterfactual-ledger-rollout.js');
const views = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(views.map((raw) => {
  const view = LR.validateLedgerViewV2(raw);
  return raw.time_s.map((_, idx) => {
    try { LR.computeLedgerFrame(view, idx); return null; } catch (error) { return error.message; }
  });
})));
"""


def _run_node(program: str, views: list[Payload]) -> Any:
    """Feed *views* to a Node *program* over stdin and return its decoded JSON output."""
    result = subprocess.run(
        [require_node("node is unavailable; Jest covers the browser contract"), "-e", program],
        input=json.dumps(views, allow_nan=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=REPO_ROOT,
        timeout=60,
        check=True,
    )
    return json.loads(result.stdout)


@pytest.fixture(scope="module")
def bundles() -> dict[str, Payload]:
    return {
        name: build_teaching_bundle(
            dataclasses.replace(SETTINGS, **dict(zip(CASE_FIELDS, values, strict=False)))
        )
        for name, values in CASES.items()
    }


@pytest.fixture(scope="module")
def high_load() -> Payload:
    return build_teaching_bundle(dataclasses.replace(SETTINGS, tau_Nm=HIGH_LOAD_TAU_NM))


def test_projection_maps_every_field_from_the_bundle(bundles: dict[str, Payload]) -> None:
    bundle = bundles["default"]
    view: Payload = project_ledger_view(bundle, plant=PLANT)
    added = {"coordinate_frame", "claims_muscle_intent", "time_s", "ledger_rows"}
    added |= {"acceleration_unit"}
    assert set(view) == {*COPIED_HEADER} | added
    assert {name: view[name] for name in COPIED_HEADER} == {n: bundle[n] for n in COPIED_HEADER}
    assert view["coordinate_frame"] == parity.COORDINATE_FRAME
    assert view["claims_muscle_intent"] is False
    assert view["time_s"] == bundle["t"]
    energy = energy_closure_residuals_J(bundle, plant=PLANT)
    assert len(view["ledger_rows"]) == len(bundle["t"])
    for k, row in enumerate(view["ledger_rows"]):
        net = bundle["P_joint"][k] - bundle["P_diss"][k] + bundle["P_ext"][k]
        assert row == {
            "frame_idx": k,
            "time_s": bundle["t"][k],
            **{name: channel[k] for name, channel in bundle["ledger_components"].items()},
            "a_total": bundle["a_total"][k],
            "power_residual_W": bundle["E_dot"][k] - net,
            "energy_closure_residual_J": energy[k],
        }


def test_projection_declares_the_plants_acceleration_unit(bundles: dict[str, Payload]) -> None:
    for bundle in bundles.values():
        view = project_ledger_view(bundle, plant=PLANT)
        assert view["acceleration_unit"] == shaft_flex_plant.GENERALIZED_ACCELERATION_UNIT
        assert "acceleration_unit" not in bundle
    assert shaft_flex_plant.GENERALIZED_ACCELERATION_UNIT == "rad/s^2"


def test_projection_is_deterministic_and_detached(bundles: dict[str, Payload]) -> None:
    bundle = copy.deepcopy(bundles["default"])
    first: Payload = project_ledger_view(bundle, plant=PLANT)
    blob = json.dumps(first, allow_nan=False)
    assert blob == json.dumps(project_ledger_view(bundle, plant=PLANT), allow_nan=False)
    assert json.loads(blob) == first
    first["operator_signatures"]["zvcf"] = "edited"
    first["ledger_rows"][0]["a_total"][0] = -1.0
    assert bundle == bundles["default"]


@pytest.mark.parametrize("case", CASES)
def test_energy_residual_is_the_verifiers_own_series(
    bundles: dict[str, Payload], case: str
) -> None:
    bundle = bundles[case]
    rows: Any = project_ledger_view(bundle, plant=PLANT)["ledger_rows"]
    residuals = [abs(row["energy_closure_residual_J"]) for row in rows]
    report = verify_rollout_ledger_conservation(bundle, plant=PLANT)
    assert residuals[0] == 0.0
    assert max(residuals) == report.max_energy_work_err_J <= parity.ENERGY_CLOSURE_TOL_J
    assert (max(bundle["contact_force_N"]) > 0.0) is (case == "impact")
    assert any(bundle["P_ext"]) is (case == "frozen-held")


@pytest.mark.parametrize("plant", [None, {}, dataclasses.asdict(PLANT)])
def test_missing_or_untyped_plant_is_refused(bundles: dict[str, Payload], plant: Any) -> None:
    with pytest.raises(LedgerViewProjectionError, match="plant"):
        project_ledger_view(bundles["default"], plant=plant)
    with pytest.raises(RolloutContractError, match="plant"):
        energy_closure_residuals_J(bundles["default"], plant=plant)


def _edit(*path: str | int, to: Callable[[Any], object]) -> Callable[[Payload], None]:
    def mutate(payload: Payload) -> None:
        target: Any = payload
        for key in path[:-1]:
            target = target[key]
        target[path[-1]] = to(target[path[-1]])

    return mutate


UPSTREAM = {"generator": "x", "generated_at": "x", "issue": "#1", "command": "x"}
UPSTREAM["upstreamdrift_revision"] = "a" * 40
UPSTREAM_BUNDLE = {"source_kind": "upstreamdrift", "provenance": UPSTREAM}
# Entry 1 is the largest of row 3, so a relative edit to it is relative to the row scale.
ACCEL_GAP = _edit("a_total", 3, 1, to=lambda a: a * (1.0 + SUB_VERIFIER_GAP))
ZVCP_GAP = _edit("ledger_components", "zvcp", 3, 1, to=lambda a: a * (1.0 + SUB_VERIFIER_GAP))


@pytest.mark.parametrize(
    ("mutate", "message", "chained"),
    [
        (lambda p: p.pop("t"), "'t'", True),
        (lambda p: p.update(rollouts={}), "rollouts", True),
        (_edit("a_total", 3, 0, to=lambda _: True), "a_total", True),
        (_edit("a_total", 3, 0, to=str), "a_total", True),
        (_edit("a_total", 3, 0, to=lambda _: math.nan), "finite", True),
        (_edit("E_dot", 3, to=lambda _: math.inf), "finite", True),
        (_edit("t", to=np.asarray), "t:", True),
        (_edit("contact_force_N", to=lambda _: []), "zero-size", True),
        (_edit("a_total", 3, to=lambda _: []), "non-empty", False),
        (lambda p: p.update(UPSTREAM_BUNDLE), "source_kind", False),
        (_edit("provenance", "generator", to=lambda _: "other.py"), "generator", False),
        (_edit("E_dot", 3, to=lambda p: p + 1e-9), "power-rate", True),
        (_edit("E_mech", 3, to=lambda e: e + 1e-6), "work-energy", True),
        (ACCEL_GAP, "row 3: acceleration", False),
        (ZVCP_GAP, "row 3: zvcp", False),
    ],
)
def test_projection_refuses(
    bundles: dict[str, Payload], mutate: Callable[[Payload], None], message: str, chained: bool
) -> None:
    payload = copy.deepcopy(bundles["default"])
    mutate(payload)
    with pytest.raises(LedgerViewProjectionError, match=message) as caught:
        project_ledger_view(payload, plant=PLANT)
    assert (caught.value.__cause__ is not None) is chained


def test_view_gate_is_stricter_than_the_conservation_verifier(bundles: dict[str, Payload]) -> None:
    """The refused acceleration gap above is one the conservation verifier accepts."""
    payload = copy.deepcopy(bundles["default"])
    ACCEL_GAP(payload)
    report = verify_rollout_ledger_conservation(payload, plant=PLANT)
    scale = max(abs(a) for a in bundles["default"]["a_total"][3])
    assert report.max_accel_closure_err > parity.OPERATOR_TOL * scale


def test_browser_accepts_every_projected_frame(bundles: dict[str, Payload]) -> None:
    views: list[Payload] = [project_ledger_view(b, plant=PLANT) for b in bundles.values()]
    for view, seen in zip(views, _run_node(NODE_PROGRAM, views), strict=True):
        assert "ledger-only" in seen["refusal"]
        assert seen["unit"] == shaft_flex_plant.GENERALIZED_ACCELERATION_UNIT
        assert shaft_flex_plant.GENERALIZED_ACCELERATION_UNIT in seen["units"]
        for row, frame in zip(view["ledger_rows"], seen["frames"], strict=True):
            assert {name: frame[JS_NAMES.get(name, name)] for name in row} == row


def _parity_row(row: Payload) -> Payload:
    """Complete a view row to the ``LedgerRow`` contract; energies and powers are zero."""
    split = np.add(row["ztcf"], row["zvcf"])
    return {
        **dict.fromkeys((field.name for field in dataclasses.fields(parity.LedgerRow)), 0.0),
        **{"is_post_switch": False, "contact_active": False},
        "contact_convention": "resolved_contact",
        "accel_residual": float(np.max(np.abs(np.subtract(row["a_total"], split)))),
        **row,
    }


def test_high_load_bundle_passes_every_gate(high_load: Payload) -> None:
    """#6361: round-off at 300 N m stays a few ulp of each row, so every gate accepts it."""
    report = verify_rollout_ledger_conservation(high_load, plant=PLANT)
    view: Payload = project_ledger_view(high_load, plant=PLANT)
    residuals = [
        parity.validate_ledger_row(_parity_row(r)).accel_residual for r in view["ledger_rows"]
    ]
    assert max(residuals) == report.max_accel_closure_err > 0.0
    channels = high_load["ledger_components"]
    operands = zip(high_load["a_total"], channels["ztcf"], channels["zvcf"], strict=True)
    scales = [max(1.0, *(abs(x) for v in row for x in v)) for row in operands]
    # Whether honest round-off also clears the old absolute 1e-12 floor depends on the host's
    # summation order (1.2506e-12 here, 9.0949e-13 on the Linux runner), so the gate that
    # decides is the row's own bound and a few ulp is all a relative tolerance can promise.
    assert max(r / np.spacing(s) for r, s in zip(residuals, scales, strict=True)) <= 8.0
    assert max(r / (parity.OPERATOR_TOL * s) for r, s in zip(residuals, scales, strict=True)) < 1e-2
    (seen,) = _run_node(NODE_PROGRAM, [view])
    assert [frame["accelResidual"] for frame in seen["frames"]] == residuals


@pytest.mark.parametrize("seed", ["a_total", "gravity"])
def test_high_load_seeds_are_refused_by_every_gate(high_load: Payload, seed: str) -> None:
    """#6361: 1e-9 of the largest a_total entry, or one extra gravity count, is still caught."""
    k = 100
    if seed == "a_total":
        entry = int(np.argmax(np.abs(high_load["a_total"][k])))
        edit = _edit("a_total", k, entry, to=lambda a: a * (1.0 + 1e-9))
        messages = ("ledger closure failed", "a_total != ", "acceleration")
    else:
        state = (np.asarray(high_load[name][k]) for name in ("q", "v", "u_ref"))
        gravity = compute_instantaneous_operators(PLANT, *state, SETTINGS.initial_preload_J)
        shifted = np.add(high_load["ledger_components"]["zvbl"][k], gravity["a_grav"]).tolist()
        edit = _edit("ledger_components", "zvbl", k, to=lambda _: shifted)
        messages = ("gravity-count parity failed", "zvcp != ", "zvcp")
    bundle = copy.deepcopy(high_load)
    edit(bundle)
    with pytest.raises(EnergyConservationError, match=f"{messages[0]} at sample {k}"):
        verify_rollout_ledger_conservation(bundle, plant=PLANT)
    with pytest.raises(LedgerViewProjectionError, match=f"{messages[0]} at sample {k}"):
        project_ledger_view(bundle, plant=PLANT)
    view: Payload = project_ledger_view(high_load, plant=PLANT)
    row = view["ledger_rows"][k]
    row.update(a_total=bundle["a_total"][k], zvbl=bundle["ledger_components"]["zvbl"][k])
    with pytest.raises(parity.LedgerParityContractError, match=messages[1]):
        parity.validate_ledger_row(_parity_row(row))
    (refusals,) = _run_node(NODE_REFUSALS, [view])
    assert [i for i, message in enumerate(refusals) if message] == [k]
    assert f"({messages[2]})" in refusals[k]


@pytest.mark.parametrize("kind", ["total-dominant", "left-dominant", "zvcf-dominant", "floor"])
@pytest.mark.parametrize(("total", "label"), [("a_total", "acceleration"), ("zvcp", "zvcp")])
def test_view_limits_scale_with_the_row(total: str, label: str, kind: str) -> None:
    """#6361/#5911: genuine rows pass at ``<= 1e-12 * max(1, s)`` and fail just above it."""
    override: dict[str, object] = (
        {
            "q0_rad": (-math.pi / 2, 0.0),
            "v0_rad_s": (6.0, 0.0),
            "tau_Nm": (0.0, 0.0),
            "initial_preload_J": 0.0,
        }
        if kind == "floor"
        else {
            "tau_Nm": (-200.0, -40.0),
            "contact_convention": "frozen_reaction",
            "switch_time_s": 0.0125,
        }
    )
    base = build_teaching_bundle(dataclasses.replace(SETTINGS, **override))
    left_name = "ztcf" if total == "a_total" else "zvbl"
    comps = base["ledger_components"]
    target_rows = base[total] if total in base else comps[total]
    mt, ml, mz = (
        np.max(np.abs(np.asarray(arr, dtype=np.float64)), axis=1)
        for arr in (target_rows, comps[left_name], comps["zvcf"])
    )
    preds = {
        "total-dominant": (mt > ml) & (mt > mz) & (mt > 5.0),
        "left-dominant": (ml > mt) & (ml > mz) & (ml > 5.0),
        "zvcf-dominant": (mz > mt) & (mz > ml) & (mz > 5.0),
        "floor": np.maximum.reduce([mt, ml, mz]) < 1.0,
    }
    idx = int(np.flatnonzero(preds[kind])[0])
    bound = parity.OPERATOR_TOL * float(max(1.0, mt[idx], ml[idx], mz[idx]))
    entry = int(np.argmin(np.abs(target_rows[idx])))
    exact = float(comps[left_name][idx][entry]) + float(comps["zvcf"][idx][entry])
    at_val = exact + bound
    if abs(at_val - exact) > bound:
        at_val = math.nextafter(at_val, exact)
    above_val = math.nextafter(at_val, math.inf)
    assert abs(at_val - exact) <= bound < abs(above_val - exact)
    for value, should_fail in ((at_val, False), (above_val, True)):
        out = copy.deepcopy(base)
        (out[total] if total in out else out["ledger_components"][total])[idx][entry] = value
        if should_fail:
            with pytest.raises(LedgerViewProjectionError, match=f"row {idx}: {label}"):
                project_ledger_view(out, plant=PLANT)
        else:
            project_ledger_view(out, plant=PLANT)


@pytest.mark.parametrize("boolean", [True, False, np.bool_(True)])
@pytest.mark.parametrize("nested", [False, True])
def test_mixed_boolean_numeric_ledger_is_rejected(boolean: Any, nested: bool) -> None:
    from src.affine_control.rollout_ledger_conservation import _float_array

    values = [[0.0, boolean], [1.0, 0.0]] if nested else [0.0, boolean]
    with pytest.raises(RolloutContractError, match="bool"):
        _float_array("E_dot", values)


@pytest.mark.parametrize("dtype", [np.float64, np.int64, np.uint64])
def test_finite_numeric_ledger_values_are_unchanged(dtype: Any) -> None:
    from src.affine_control.rollout_ledger_conservation import _float_array

    original = np.array([0, 1, 2], dtype=dtype)
    snapshot = original.copy()
    result = _float_array("E_dot", original)
    np.testing.assert_array_equal(result, snapshot)
    np.testing.assert_array_equal(original, snapshot)
    if dtype is np.float64 and result is not original:
        pytest.fail("float64 arrays must pass through untouched")
