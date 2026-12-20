"""Failing-first TDD & DbC suite for AffineDrift#5911 counterfactual ledger v2."""

from __future__ import annotations

import ast
import copy
from pathlib import Path
from typing import Any

import pytest

from src.core import counterfactual_ledger_v2 as mod

MOD_PATH = Path(__file__).resolve().parents[2] / "src" / "core" / "counterfactual_ledger_v2.py"


def _valid_unsigned(
    *, source: str = "teaching", contact: str = "frozen_reaction"
) -> dict[str, Any]:
    return {
        "schema_version": "counterfactual-bundle/v2",
        "bundle_id": "cf_shaft_gravity_01",
        "source": source,
        "contact_convention": contact,
        "zvcf_definition": "control_only_v2",
        "time_s": [0.0, 0.05, 0.10],
        "switch_time_s": 0.05,
        "initial_preload_J": 1.25,
        "ledger_components": {
            "coriolis_centrifugal": [0.2, 1.5, 3.1],
            "shaft_flex": [0.8, -0.4, -1.2],
            "gravity": [-9.81, -9.81, -9.81],
            "contact": [9.81, 9.50, 9.00],
            "zvcf_control": [4.0, 5.21, 6.91],
            "total": [5.0, 6.0, 8.0],
        },
        "summary": {
            "frame_count": 3,
            "closure_tolerance": 1e-9,
            "max_closure_residual": 0.0,
            "verdict": "PASS",
        },
    }


@pytest.mark.parametrize(
    "source,contact",
    [("teaching", "frozen_reaction"), ("upstreamdrift", "resolved_contact")],
)
def test_valid_bundles_neg_zero_canonicalization_and_key_order_invariance(
    source: str, contact: str
) -> None:
    sealed_a = mod.seal_counterfactual_bundle(_valid_unsigned(source=source, contact=contact))
    raw_b = _valid_unsigned(source=source, contact=contact)
    raw_b["initial_preload_J"] = -0.0
    sealed_a_zero = copy.deepcopy(sealed_a)
    sealed_a_zero["initial_preload_J"] = 0.0
    sealed_a_zero = mod.seal_counterfactual_bundle(sealed_a_zero)
    reordered = {k: raw_b[k] for k in reversed(list(raw_b.keys()))}
    sealed_b = mod.seal_counterfactual_bundle(reordered)
    assert sealed_a_zero["payload_sha256"] == sealed_b["payload_sha256"]
    receipt = mod.verify_counterfactual_bundle(sealed_a)
    assert receipt.verdict == "PASS" and receipt.frame_count == 3
    assert receipt.recomputed_max_residual <= 1e-12
    with pytest.raises(TypeError):
        receipt.series["total"] = ()  # type: ignore[index]


def test_seal_does_not_mutate_caller_input() -> None:
    raw = _valid_unsigned()
    snapshot = copy.deepcopy(raw)
    mod.seal_counterfactual_bundle(raw)
    assert raw == snapshot


def test_rejects_forged_digest_and_tampered_float() -> None:
    tampered = mod.seal_counterfactual_bundle(_valid_unsigned())
    tampered["ledger_components"]["gravity"][1] = -9.80
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(tampered)
    assert exc.value.code == "DIGEST_MISMATCH"


def test_rejects_forged_summary_and_verdict_even_with_valid_recomputed_sha256() -> None:
    broken = _valid_unsigned()
    broken["ledger_components"]["total"][2] = 9.5  # actual residual ~1.5
    broken["payload_sha256"] = mod.canonical_payload_sha256(broken)
    with pytest.raises(mod.CounterfactualLedgerError) as exc_metric:
        mod.verify_counterfactual_bundle(broken)
    assert exc_metric.value.code == "FORGED_SUMMARY_METRIC"
    broken["summary"]["max_closure_residual"] = 1.5  # honest metric, forged PASS
    broken["payload_sha256"] = mod.canonical_payload_sha256(broken)
    with pytest.raises(mod.CounterfactualLedgerError) as exc_verdict:
        mod.verify_counterfactual_bundle(broken)
    assert exc_verdict.value.code == "FORGED_VERDICT"


def test_honest_fail_verdict_raises_closure_exceeded() -> None:
    broken = _valid_unsigned()
    broken["ledger_components"]["total"][2] = 9.5
    sealed = mod.seal_counterfactual_bundle(broken)
    assert sealed["summary"]["verdict"] == "FAIL"
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(sealed)
    assert exc.value.code == "CLOSURE_RESIDUAL_EXCEEDED"


_DELETE = object()
_CASES: list[tuple[tuple[Any, ...], Any, str]] = [
    (("switch_time_s",), _DELETE, "MISSING_KEYS"),
    (("extra",), 1, "UNKNOWN_KEYS"),
    (("schema_version",), "counterfactual-bundle/v1", "SCHEMA_VERSION_DRIFT"),
    (("zvcf_definition",), "includes_gravity", "SCHEMA_VERSION_DRIFT"),
    (("source",), "synthetic", "INVALID_ENUM"),
    (("initial_preload_J",), True, "BOOL_METRIC_REJECTED"),
    (("summary", "frame_count"), True, "BOOL_METRIC_REJECTED"),
    (("ledger_components", "shaft_flex", 0), float("nan"), "NON_FINITE_METRIC"),
    (("ledger_components", "shaft_flex", 0), float("inf"), "NON_FINITE_METRIC"),
    (("ledger_components", "shaft_flex", 0), 10**400, "NON_FINITE_METRIC"),
    (("switch_time_s",), 0.25, "OUT_OF_BOUNDS"),
    (("initial_preload_J",), -1.0, "OUT_OF_BOUNDS"),
    (("summary", "closure_tolerance"), 0.0, "OUT_OF_BOUNDS"),
    (("summary", "frame_count"), 4, "LENGTH_MISMATCH"),
    (("time_s", 1), 0.0, "TIMEBASE_INVALID"),
]


def _apply_path(bundle: dict[str, Any], path: tuple[Any, ...], value: Any) -> None:
    parent: Any = bundle
    for key in path[:-1]:
        parent = parent[key]
    if value is _DELETE:
        del parent[path[-1]]
    else:
        parent[path[-1]] = value


@pytest.mark.parametrize("path,value,expected_code", _CASES)
def test_dbc_preconditions_fail_closed(
    path: tuple[Any, ...], value: Any, expected_code: str
) -> None:
    candidate = mod.seal_counterfactual_bundle(_valid_unsigned())
    _apply_path(candidate, path, value)
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(candidate)
    assert exc.value.code == expected_code


def test_cycle_and_deep_nesting_fail_without_recursion_error() -> None:
    cyclic: dict[str, Any] = _valid_unsigned()
    cyclic["self_cycle"] = cyclic
    with pytest.raises(mod.CounterfactualLedgerError) as exc_cycle:
        mod.verify_counterfactual_bundle(cyclic)
    assert exc_cycle.value.code == "CYCLIC_CONTAINER"
    deep: Any = 1.0
    for _ in range(25):
        deep = {"nest": deep}
    with pytest.raises(mod.CounterfactualLedgerError) as exc_depth:
        mod.verify_counterfactual_bundle(deep)
    assert exc_depth.value.code == "MAX_DEPTH_EXCEEDED"


def test_ast_zero_bare_assert_and_zero_print() -> None:
    tree = ast.parse(MOD_PATH.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Assert):
            raise AssertionError("Bare assert forbidden under python -O")
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "print"
        ):
            raise AssertionError("print() forbidden in pure verifier")
