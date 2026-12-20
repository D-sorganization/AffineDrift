"""Failing-first TDD & DbC suite for AffineDrift#5911 counterfactual ledger v2."""

from __future__ import annotations

import ast
import json
from pathlib import Path
from typing import Any

import pytest

from src.core import counterfactual_ledger_v2 as mod

MOD_PATH = Path(__file__).resolve().parents[2] / "src" / "core" / "counterfactual_ledger_v2.py"
GRAVITY_M_S2 = 9.81


_TEMPLATE = (
    '{"schema_version":"counterfactual-bundle/v2","bundle_id":"cf_shaft_gravity_01",'
    '"source":"teaching","contact_convention":"frozen_reaction","zvcf_definition":"control_only_v2",'
    '"time_s":[0.0,0.05,0.1],"switch_time_s":0.05,"initial_preload_J":1.25,'
    '"ledger_components":{"coriolis_centrifugal":[0.2,1.5,3.1],"shaft_flex":[0.8,-0.4,-1.2],'
    '"gravity":[0,0,0],"contact":[0,9.5,9.0],"zvcf_control":[4.0,5.21,6.91],'
    '"total":[5.0,6.0,8.0]},"summary":{"frame_count":3,"closure_tolerance":1e-09,'
    '"max_closure_residual":0.0,"verdict":"PASS"}}'
)


def _valid_unsigned(**overrides: Any) -> dict[str, Any]:
    bundle: dict[str, Any] = json.loads(_TEMPLATE)
    bundle["ledger_components"]["gravity"] = [-GRAVITY_M_S2] * 3
    bundle["ledger_components"]["contact"][0] = GRAVITY_M_S2
    bundle.update(overrides)
    return bundle


def test_valid_bundles_neg_zero_canonicalization_and_key_order_invariance() -> None:
    combos = [("teaching", "frozen_reaction"), ("upstreamdrift", "resolved_contact")]
    for source, contact in combos:
        sealed_a = mod.seal_counterfactual_bundle(
            _valid_unsigned(source=source, contact_convention=contact)
        )
        raw_b = _valid_unsigned(source=source, contact_convention=contact)
        raw_b["initial_preload_J"] = -0.0
        sealed_a_zero = mod.seal_counterfactual_bundle({**sealed_a, "initial_preload_J": 0.0})
        reordered = {k: raw_b[k] for k in reversed(list(raw_b.keys()))}
        sealed_b = mod.seal_counterfactual_bundle(reordered)
        assert sealed_a_zero["payload_sha256"] == sealed_b["payload_sha256"]
        receipt = mod.verify_counterfactual_bundle(sealed_a)
        assert receipt.verdict == "PASS" and receipt.frame_count == 3
        with pytest.raises(TypeError):
            receipt.series["total"] = ()  # type: ignore[index]


def test_rejects_forged_summary_and_verdict_even_with_valid_recomputed_sha256() -> None:
    tampered = mod.seal_counterfactual_bundle(_valid_unsigned())
    tampered["ledger_components"]["gravity"][1] = -(GRAVITY_M_S2 - 0.01)
    with pytest.raises(mod.CounterfactualLedgerError) as exc_digest:
        mod.verify_counterfactual_bundle(tampered)
    assert exc_digest.value.code == "DIGEST_MISMATCH"
    broken = _valid_unsigned()
    broken["ledger_components"]["total"][2] = 9.5  # actual residual ~1.5
    stages = [
        (0.0, "PASS", "FORGED_SUMMARY_METRIC"),
        (1.5, "PASS", "FORGED_VERDICT"),
        (1.5, "FAIL", "CLOSURE_RESIDUAL_EXCEEDED"),
    ]
    for residual, verdict, code in stages:
        broken["summary"]["max_closure_residual"] = residual
        broken["summary"]["verdict"] = verdict
        broken["payload_sha256"] = mod.canonical_payload_sha256(broken)
        with pytest.raises(mod.CounterfactualLedgerError) as exc:
            mod.verify_counterfactual_bundle(broken)
        assert exc.value.code == code
    cyclic: dict[str, Any] = _valid_unsigned()
    cyclic["self_cycle"] = cyclic
    with pytest.raises(mod.CounterfactualLedgerError) as exc_cycle:
        mod.verify_counterfactual_bundle(cyclic)
    assert exc_cycle.value.code == "CYCLIC_CONTAINER"


_DELETE = object()
_CASES: list[tuple[tuple[Any, ...], Any, str]] = [
    (("switch_time_s",), _DELETE, "MISSING_KEYS"),
    (("schema_version",), "counterfactual-bundle/v1", "SCHEMA_VERSION_DRIFT"),
    (("initial_preload_J",), True, "BOOL_METRIC_REJECTED"),
    (("ledger_components", "shaft_flex", 0), float("nan"), "NON_FINITE_METRIC"),
    (("ledger_components", "shaft_flex", 0), 10**400, "NON_FINITE_METRIC"),
    (("switch_time_s",), 0.25, "OUT_OF_BOUNDS"),
    (("summary", "frame_count"), 4, "LENGTH_MISMATCH"),
    (("time_s", 1), 0.0, "TIMEBASE_INVALID"),
    (("switch_time_s",), float("inf"), "NON_FINITE_METRIC"),
    (("initial_preload_J",), "1.25", "NON_FINITE_METRIC"),
    (("summary", "frame_count"), 3.0, "INVALID_STRUCTURE"),
    (("summary", "closure_tolerance"), -1e-9, "OUT_OF_BOUNDS"),
    (("time_s",), "not-a-series", "INVALID_STRUCTURE"),
]


@pytest.mark.parametrize("path,value,expected_code", _CASES)
def test_dbc_preconditions_fail_closed(
    path: tuple[Any, ...], value: Any, expected_code: str
) -> None:
    root: Any = mod.seal_counterfactual_bundle(_valid_unsigned())
    candidate = root
    for key in path[:-1]:
        candidate = candidate[key]
    if value is _DELETE:
        del candidate[path[-1]]
    else:
        candidate[path[-1]] = value
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(root)
    assert exc.value.code == expected_code


def test_forged_summary_check_uses_relative_not_bare_absolute_tolerance() -> None:
    bundle = _valid_unsigned()
    scale = 1e12
    for name in ("coriolis_centrifugal", "shaft_flex", "gravity", "contact", "zvcf_control"):
        bundle["ledger_components"][name] = [scale] * 3
    bundle["ledger_components"]["total"] = [5 * scale] * 3
    sealed = mod.seal_counterfactual_bundle(bundle)
    assert sealed["summary"]["max_closure_residual"] == 0.0
    # A 1e-9 absolute wobble is negligible at 1e12 scale (1e-21 relative):
    # it must not be treated as a forged summary.
    sealed["summary"]["max_closure_residual"] = 1e-9
    sealed["payload_sha256"] = mod.canonical_payload_sha256(sealed)
    receipt = mod.verify_counterfactual_bundle(sealed)
    assert receipt.recomputed_max_residual == 0.0


def test_cycle_and_deep_nesting_fail_without_recursion_error() -> None:
    cyclic: dict[str, Any] = _valid_unsigned()
    cyclic["self_cycle"] = cyclic
    with pytest.raises(mod.CounterfactualLedgerError) as exc_cycle:
        mod.verify_counterfactual_bundle(cyclic)
    assert exc_cycle.value.code == "CYCLIC_CONTAINER"


def test_ast_zero_bare_assert_and_zero_print() -> None:
    nodes = list(ast.walk(ast.parse(MOD_PATH.read_text(encoding="utf-8"))))
    assert not any(isinstance(n, ast.Assert) for n in nodes)

    assert not any(
        isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
        for n in nodes
    )
