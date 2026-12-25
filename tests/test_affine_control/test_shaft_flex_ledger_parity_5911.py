"""Failing-first ledger-row schema and rollout-view parity tests for AffineDrift#5911."""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import math
from collections.abc import Callable

import numpy as np
import pytest

from src.affine_control.shaft_flex_ledger_parity import (
    _OPERATOR_TOL,
    ROW_SCHEMA_PATH,
    LedgerParityContractError,
    LedgerRow,
    build_ledger_rows_from_bundle,
    export_parity_fixture_json,
    validate_ledger_row,
    verify_ledger_rollout_parity,
)
from tests.helpers import accel_closure as rows_6361

_ZERO_SERIES = ("p_joint_W", "p_diss_W", "p_ext_W", "power_residual_W", "energy_closure_residual_J")
_ROLLOUTS = ("q_full", "q_ztcf", "q_zvcf", "q_zvbl")
_VIEWER_CONTRACT = (
    {"condition_label": "Model-conditioned · Matched-input u(t)"}
    | dict.fromkeys(("additive_stacking_allowed", "claims_muscle_intent"), False)
    | {"zvcf_excludes_preload": True}
)


def _sample_bundle_dict() -> dict:
    return {
        "schema_version": "affinedrift.counterfactual-bundle/v2",
        "coordinate_frame": "z_up_rh",
        "contact_convention": "resolved_contact",
        "switch_time_s": 0.01,
        "initial_preload_J": 1.25,
        "operator_signatures": {
            "ztcf": "ztcf/1",
            "zvcf": "zvcf/2",
            "zvbl": "zvbl/1",
            "zvcp": "zvcp/1",
        },
        "viewer_contract": dict(_VIEWER_CONTRACT),
        "time_s": [0.00, 0.01, 0.02],
        "contact_active": [True, False, False],
        "ztcf": [[1.0, -0.5], [1.1, -0.4], [1.2, -0.3]],
        "zvcf": [[2.0, 0.25], [2.0, 0.25], [1.5, 0.10]],
        "zvbl": [[-0.5, 0.1], [-0.4, 0.1], [-0.3, 0.1]],
        "zvcp": [[1.5, 0.35], [1.6, 0.35], [1.2, 0.20]],
        "a_total": [[3.0, -0.25], [3.1, -0.15], [2.7, -0.20]],
        "kinetic_J": [0.50, 0.55, 0.62],
        "gravity_potential_J": [1.00, 0.98, 0.95],
        "shaft_elastic_J": [1.25, 1.22, 1.18],
        **{name: [0.0, 0.0, 0.0] for name in _ZERO_SERIES},
        "rollouts": {name: [[0.20, -0.05], [0.21, -0.04], [0.23, -0.02]] for name in _ROLLOUTS},
    }


def test_01_row_schema_file_and_projection_closure() -> None:
    schema = json.loads(ROW_SCHEMA_PATH.read_text(encoding="utf-8"))
    assert schema["$schema"].endswith("2020-12/schema") and schema["additionalProperties"] is False
    assert list(schema["properties"]) == [field.name for field in dataclasses.fields(LedgerRow)]
    assert schema["minProperties"] == len(schema["properties"])  # every property is required

    rows = build_ledger_rows_from_bundle(_sample_bundle_dict())
    assert [r.is_post_switch for r in rows] == [False, True, True]
    for k, row in enumerate(rows):
        assert validate_ledger_row(row) == row == validate_ledger_row(row.to_dict())
        assert row.frame_idx == k
        assert abs(row.accel_residual) <= 1e-12
        assert abs(row.total_energy_J - 2.75) <= 1e-12


def test_02_parity_verifier_passes_and_exports_deterministic_sha256() -> None:
    bundle = _sample_bundle_dict()
    pristine = copy.deepcopy(bundle)
    rows = build_ledger_rows_from_bundle(bundle)
    report = verify_ledger_rollout_parity(rows, bundle)
    assert bundle == pristine and report.ok is True and report.row_count == 3
    assert max(report.max_accel_residual, report.preload_delta_J) <= 1e-12
    assert report.max_power_residual_W <= 1e-11 and report.max_energy_residual_J <= 1e-9
    assert report.rollout_meta["operator_signatures"]["zvcf"] == "zvcf/2"

    blob_a, sha_a = export_parity_fixture_json(report)
    assert (blob_a, sha_a) == export_parity_fixture_json(report) and len(sha_a) == 64
    assert sha_a == hashlib.sha256(blob_a.encode("utf-8")).hexdigest()
    assert json.loads(blob_a)["row_count"] == 3


@pytest.mark.parametrize(
    "mutator,match",
    [
        (lambda b: b["operator_signatures"].__setitem__("zvcf", "zvcf/1"), "zvcf/2"),
        (lambda b: b.__setitem__("schema_version", "v1"), "schema_version"),
        (lambda b: b.__setitem__("contact_convention", "sticky"), "contact_convention"),
        (lambda b: b["viewer_contract"].__setitem__("condition_label", "Swing"), "condition"),
        (lambda b: b["viewer_contract"].__setitem__("additive_stacking_allowed", True), "stacking"),
        (lambda b: b["viewer_contract"].__setitem__("claims_muscle_intent", True), "muscle"),
        (lambda b: b["viewer_contract"].__setitem__("zvcf_excludes_preload", False), "preload"),
        (lambda b: b.__setitem__("initial_preload_J", True), "bool"),
        (lambda b: b.__setitem__("switch_time_s", 0.5), "switch_time_s"),
        (lambda b: b["shaft_elastic_J"].__setitem__(0, 1.50), "preload"),
        (lambda b: b["a_total"][1].__setitem__(0, 9.9), "closure"),
        (lambda b: b["zvcp"][2].__setitem__(1, 0.9), "closure"),
        (lambda b: b["time_s"].__setitem__(2, 0.01), "monotonic"),
        (lambda b: b["zvcf"][0].__setitem__(1, "0.25"), "real number"),
        (lambda b: b["rollouts"]["q_ztcf"].pop(), "length"),
        (lambda b: b["rollouts"]["q_zvbl"][1].__setitem__(0, float("inf")), "finite"),
        (lambda b: b["power_residual_W"].__setitem__(2, 1e-6), "power_residual"),
        (lambda b: b["energy_closure_residual_J"].__setitem__(1, 1e-6), "energy_closure"),
    ],
)
def test_03_fail_closed_on_schema_dbc_and_parity_violations(
    mutator: Callable[[dict], None], match: str
) -> None:
    bundle = copy.deepcopy(_sample_bundle_dict())
    mutator(bundle)
    with pytest.raises(LedgerParityContractError, match=match):
        rows = build_ledger_rows_from_bundle(bundle)
        verify_ledger_rollout_parity(rows, bundle)


@pytest.mark.parametrize(
    "edit,match",
    [
        ({"zvbl": None}, "missing"),
        ({"zvcf_legacy": [0.0, 0.0]}, "unexpected"),
        ({"total_energy_J": 3.0}, "total_energy_J"),
        ({"accel_residual": 0.5}, "accel_residual"),
        ({"contact_convention": "sticky"}, "contact_convention"),
        ({"frame_idx": True}, "frame_idx"),
        ({"kinetic_J": np.bool_(True)}, "bool"),
        ({"p_joint_W": float("nan")}, "finite"),
        ({"ztcf": [1.0 + 0j, -0.5]}, "complex"),
    ],
)
def test_04_rejects_bad_types_missing_extra_and_tampered_rows(edit: dict, match: str) -> None:
    row = build_ledger_rows_from_bundle(_sample_bundle_dict())[0].to_dict() | edit
    tampered = {k: v for k, v in row.items() if v is not None}
    with pytest.raises(LedgerParityContractError, match=match):
        validate_ledger_row(tampered)


def test_05_parity_rejects_row_timestamp_and_switch_drift() -> None:
    bundle = _sample_bundle_dict()
    rows = list(build_ledger_rows_from_bundle(bundle))
    shifted = [rows[0], dataclasses.replace(rows[1], time_s=0.010000001), rows[2]]
    with pytest.raises(LedgerParityContractError, match="time_s"):
        verify_ledger_rollout_parity(shifted, bundle)
    flipped = [rows[0], dataclasses.replace(rows[1], is_post_switch=False), rows[2]]
    with pytest.raises(LedgerParityContractError, match="is_post_switch"):
        verify_ledger_rollout_parity(flipped, bundle)
    with pytest.raises(LedgerParityContractError, match="length"):
        verify_ledger_rollout_parity(rows[:2], bundle)


_ROW_CHECKS = {
    "accel_closure": "a_total != ztcf",
    "recorded_residual": "accel_residual disagrees",
    "zvcp_closure": "zvcp != zvbl",
    "total_energy": "total_energy_J closure",
}
# Largest operand [rad/s^2] of the sample row's scaled acceleration closures (#6361).
_ROW_SCALES = {"accel_closure": 3.0, "zvcp_closure": 2.0}
_MULTIPLES = [-2.0, -0.5, 0.5, 2.0]


def _perturbed_row(check: str, delta: float) -> tuple[dict, float]:
    """Return an honest row with one closure moved by ``delta``, and the gap the gate sees."""
    row = build_ledger_rows_from_bundle(_sample_bundle_dict())[0].to_dict()
    if check == "accel_closure":
        row["a_total"][1] += delta
        gap = float(np.max(np.abs(np.subtract(row["a_total"], np.add(row["ztcf"], row["zvcf"])))))
        row["accel_residual"] = gap  # keep the recorded residual honest
    elif check == "recorded_residual":
        row["accel_residual"] += delta
        gap = abs(row["accel_residual"])  # the honest operands close exactly
    elif check == "zvcp_closure":
        row["zvcp"][1] += delta
        gap = float(np.max(np.abs(np.subtract(row["zvcp"], np.add(row["zvbl"], row["zvcf"])))))
    else:
        row["total_energy_J"] += delta
        energies = ("kinetic_J", "gravity_potential_J", "shaft_elastic_J")
        gap = abs(row["total_energy_J"] - math.fsum(row[name] for name in energies))
    return row, gap


@pytest.mark.parametrize("multiple", _MULTIPLES)
@pytest.mark.parametrize("check", _ROW_CHECKS)
def test_06_row_closure_limits_from_both_sides(check: str, multiple: float) -> None:
    limit = _OPERATOR_TOL * _ROW_SCALES.get(check, 1.0)
    row, gap = _perturbed_row(check, multiple * limit)
    inside = abs(multiple) < 1.0
    assert (gap <= limit) is inside
    if inside:
        assert validate_ledger_row(row).to_dict() == row
    else:
        with pytest.raises(LedgerParityContractError, match=_ROW_CHECKS[check]):
            validate_ledger_row(row)


@pytest.mark.parametrize("multiple", _MULTIPLES)
def test_07_parity_preload_delta_limit_from_both_sides(multiple: float) -> None:
    bundle = _sample_bundle_dict()
    rows = build_ledger_rows_from_bundle(bundle)
    bundle["initial_preload_J"] += multiple * _OPERATOR_TOL
    gap = abs(rows[0].shaft_elastic_J - bundle["initial_preload_J"])
    inside = abs(multiple) < 1.0
    assert (gap <= _OPERATOR_TOL) is inside
    if inside:
        assert verify_ledger_rollout_parity(rows, bundle).preload_delta_J == gap
    else:
        with pytest.raises(LedgerParityContractError, match="preload parity"):
            verify_ledger_rollout_parity(rows, bundle)


@pytest.mark.parametrize("multiple", [0.5, 2.0])
def test_08_switch_stamp_limit_from_both_sides(multiple: float) -> None:
    """A frame stamped just before the switch time still counts as post-switch."""
    bundle = _sample_bundle_dict()
    rows = build_ledger_rows_from_bundle(bundle)
    stamp = bundle["time_s"][1]
    bundle["switch_time_s"] = stamp + multiple * _OPERATOR_TOL
    inside = multiple < 1.0
    assert (bundle["switch_time_s"] - stamp <= _OPERATOR_TOL) is inside
    assert build_ledger_rows_from_bundle(bundle)[1].is_post_switch is inside
    if inside:
        assert verify_ledger_rollout_parity(rows, bundle).ok is True
    else:
        with pytest.raises(LedgerParityContractError, match="is_post_switch"):
            verify_ledger_rollout_parity(rows, bundle)


def _closure_row(total: str, kind: str, gap: float, frame_idx: int = 0) -> dict:
    """Return a full ledger row whose only open closure is *total*, open by *gap*."""
    row = build_ledger_rows_from_bundle(_sample_bundle_dict())[frame_idx].to_dict()
    vectors = rows_6361.channels(total, kind, gap)
    del vectors["a_zv_full"]
    return row | vectors | {"accel_residual": gap if total == "a_total" else 0.0}


@pytest.mark.parametrize("kind", rows_6361.ROWS)
@pytest.mark.parametrize("total", ["a_total", "zvcp"])
def test_09_acceleration_limits_scale_with_the_row(total: str, kind: str) -> None:
    """#6361: the gap at ``1e-12 * max(1, s)`` passes and the next float is refused."""
    at_bound, above = rows_6361.limits(kind, 1e-12)
    validate_ledger_row(_closure_row(total, kind, at_bound))
    with pytest.raises(LedgerParityContractError, match=f"{total} != "):
        validate_ledger_row(_closure_row(total, kind, above))


@pytest.mark.parametrize("total", ["a_total", "zvcp"])
def test_10_large_row_does_not_loosen_a_small_one(total: str) -> None:
    """#6361: a gap the large row's bound admits is refused in the small row by name."""
    validate_ledger_row(_closure_row(total, "total-1024", 1e-11, frame_idx=0))
    bundle = _sample_bundle_dict()
    for index, kind in ((0, "total-1024"), (2, "floor")):
        for name, values in rows_6361.channels(total, kind, 1e-11).items():
            if name in bundle:
                bundle[name][index] = values
    with pytest.raises(LedgerParityContractError, match=f"frame 2: {total} != "):
        build_ledger_rows_from_bundle(bundle)


def test_11_relative_seed_on_a_cancelling_entry_is_a_known_limit() -> None:
    """Documented limit (#6361): the row scale hides a 1e-9 relative change to a tiny entry.

    ``ztcf`` and ``zvcf`` nearly cancel in entry 1, so its seed (6.9e-10 rad/s^2) is below
    the row's bound (1.07e-9); the same seed on the row's largest entry is refused.
    """
    honest = _closure_row("a_total", "floor", 0.0) | copy.deepcopy(rows_6361.CANCELLING_ROW)
    honest |= {"zvbl": [0.0, 0.0], "zvcp": honest["zvcf"]}
    for entry, refused in ((1, False), (0, True)):
        row = copy.deepcopy(honest)
        row["a_total"][entry] *= 1.0 + 1e-9
        split = np.add(row["ztcf"], row["zvcf"])
        row["accel_residual"] = float(np.max(np.abs(np.subtract(row["a_total"], split))))
        assert (row["accel_residual"] > 1e-12 * 1070.692405294368) is refused
        if refused:
            with pytest.raises(LedgerParityContractError, match="a_total != "):
                validate_ledger_row(row)
        else:
            assert row["accel_residual"] > 6e-10
            validate_ledger_row(row)
