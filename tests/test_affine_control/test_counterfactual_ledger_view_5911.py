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
    RolloutContractError,
    energy_closure_residuals_J,
    verify_rollout_ledger_conservation,
)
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
# Strictly between the view tolerance (1e-12) and the conservation verifier's (1e-11).
SUB_VERIFIER_GAP = 5e-12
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


@pytest.fixture(scope="module")
def bundles() -> dict[str, Payload]:
    return {
        name: build_teaching_bundle(
            dataclasses.replace(SETTINGS, **dict(zip(CASE_FIELDS, values, strict=False)))
        )
        for name, values in CASES.items()
    }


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
ACCEL_GAP = _edit("a_total", 3, 0, to=lambda a: a + SUB_VERIFIER_GAP)
ZVCP_GAP = _edit("ledger_components", "zvcp", 3, 1, to=lambda a: a + SUB_VERIFIER_GAP)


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
    assert report.max_accel_closure_err > parity.OPERATOR_TOL


def test_browser_accepts_every_projected_frame(bundles: dict[str, Payload]) -> None:
    node = require_node("node is unavailable; Jest covers the browser contract")
    views: list[Payload] = [project_ledger_view(b, plant=PLANT) for b in bundles.values()]
    result = subprocess.run(
        [node, "-e", NODE_PROGRAM],
        input=json.dumps(views, allow_nan=False),
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=REPO_ROOT,
        timeout=60,
        check=True,
    )
    for view, seen in zip(views, json.loads(result.stdout), strict=True):
        assert "ledger-only" in seen["refusal"]
        assert seen["unit"] == shaft_flex_plant.GENERALIZED_ACCELERATION_UNIT
        assert shaft_flex_plant.GENERALIZED_ACCELERATION_UNIT in seen["units"]
        for row, frame in zip(view["ledger_rows"], seen["frames"], strict=True):
            assert {name: frame[JS_NAMES.get(name, name)] for name in row} == row
