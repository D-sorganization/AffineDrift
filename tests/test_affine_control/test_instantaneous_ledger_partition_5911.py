from __future__ import annotations

import ast
import copy
import dataclasses
import math
import pathlib
import sys

import pytest

from affine_control.instantaneous_ledger_partition import (
    DEFAULT_CLOSURE_TOL_W,
    EpistemicGuardError,
    InstantaneousLedgerPartitionReceipt,
    LedgerPartitionContractError,
    PowerClosureError,
    PreloadIsolationError,
    partition_instantaneous_ledger,
)

MODULE_PATH = (
    pathlib.Path(__file__).resolve().parents[2]
    / "src"
    / "affine_control"
    / "instantaneous_ledger_partition.py"
)


def _valid_payload(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "control_W": 420.5,
        "drift_rigid_W": -85.25,
        "shaft_elastic_W": 31.75,
        "gravity_W": -17.0,
        "total_W": 350.0,
        "zvcf_power_W": 420.5,
        "contact_convention": "resolved_contact",
        "switch_time_s": 0.125,
        "initial_preload_J": 4.2,
        "zvcf_excludes_preload": True,
        "additive_stacking_allowed": False,
        "claims_muscle_intent": False,
    }
    base.update(overrides)
    return base


def test_ac01_power_partition_closure_and_frozen_receipt() -> None:
    raw = _valid_payload()
    snapshot = copy.deepcopy(raw)
    r1 = partition_instantaneous_ledger(raw)
    r2 = partition_instantaneous_ledger(raw)

    assert isinstance(r1, InstantaneousLedgerPartitionReceipt)
    assert raw == snapshot
    assert r1 == r2
    assert r1.components.sum_W == 350.0
    assert r1.zvcf_control_W == 420.5
    assert r1.ztcf_drift_W == -70.5
    assert r1.closure_residual_W <= DEFAULT_CLOSURE_TOL_W
    assert len(r1.receipt_sha256) == 64
    assert all(ch in "0123456789abcdef" for ch in r1.receipt_sha256)

    with pytest.raises(dataclasses.FrozenInstanceError):
        r1.total_W = 0.0  # type: ignore[misc]


def test_ac01_power_closure_violation_fails_closed() -> None:
    bad = _valid_payload(total_W=350.0 + 1e-9)
    with pytest.raises(PowerClosureError):
        partition_instantaneous_ledger(bad, closure_tol_W=1e-11)


@pytest.mark.parametrize(
    "overrides",
    [
        {"zvcf_excludes_preload": False},
        {"zvcf_excludes_preload": 1},
        {"zvcf_power_W": 420.5 + 31.75},  # preload leaked into ZVCF
    ],
)
def test_ac02_zvcf_preload_isolation_enforced(overrides: dict[str, object]) -> None:
    with pytest.raises(PreloadIsolationError):
        partition_instantaneous_ledger(_valid_payload(**overrides))


def test_ac03_negative_zero_canonicalization_and_conventions() -> None:
    payload = _valid_payload(
        control_W=-0.0,
        drift_rigid_W=-0.0,
        shaft_elastic_W=-0.0,
        gravity_W=-0.0,
        total_W=-0.0,
        zvcf_power_W=-0.0,
        contact_convention="frozen_reaction",
        switch_time_s=-0.0,
        initial_preload_J=-0.0,
    )
    rec = partition_instantaneous_ledger(payload)
    for val in (
        rec.components.control_W,
        rec.components.drift_rigid_W,
        rec.components.shaft_elastic_W,
        rec.components.gravity_W,
        rec.zvcf_control_W,
        rec.ztcf_drift_W,
        rec.total_W,
        rec.closure_residual_W,
        rec.switch_time_s,
        rec.initial_preload_J,
    ):
        assert val == 0.0
        assert math.copysign(1.0, val) > 0.0


@pytest.mark.parametrize(
    "overrides",
    [
        {"contact_convention": "unconstrained_free"},
        {"switch_time_s": -1e-6},
        {"initial_preload_J": -0.01},
        {"control_W": True},
        {"gravity_W": 1.0 + 0.0j},
        {"total_W": float("nan")},
        {"drift_rigid_W": float("inf")},
        {"shaft_elastic_W": "31.75"},
        {"switch_time_s": None},
    ],
)
def test_ac03_domain_and_precoercion_rejections(overrides: dict[str, object]) -> None:
    with pytest.raises(LedgerPartitionContractError):
        partition_instantaneous_ledger(_valid_payload(**overrides))


def test_ac03_invalid_closure_tol_rejected() -> None:
    for bad_tol in (0.0, -1e-12, float("nan"), float("inf"), True):
        with pytest.raises(LedgerPartitionContractError):
            partition_instantaneous_ledger(_valid_payload(), closure_tol_W=bad_tol)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "overrides",
    [
        {"additive_stacking_allowed": True},
        {"claims_muscle_intent": True},
        {"stacked_rollout_deltas": [0.1, 0.2]},
        {"rollout_ztcf_plus_zvcf": [1.0]},
        {"cumulative_delta_stack": {"enabled": True}},
    ],
)
def test_ac04_anti_stacking_and_muscle_intent_rejected(
    overrides: dict[str, object],
) -> None:
    with pytest.raises(EpistemicGuardError):
        partition_instantaneous_ledger(_valid_payload(**overrides))


def test_ac06_ast_hygiene_and_stdlib_only() -> None:
    source = MODULE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in ast.walk(tree)
    )
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                assert alias.name.split(".")[0] in sys.stdlib_module_names
        elif isinstance(node, ast.ImportFrom) and node.module:
            assert node.module.split(".")[0] in sys.stdlib_module_names
