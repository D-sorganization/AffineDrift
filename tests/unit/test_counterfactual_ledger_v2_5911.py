"""Failing-first TDD & DbC suite for AffineDrift#5911 counterfactual ledger v2."""

from __future__ import annotations

import ast
import copy
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import numpy as np
import pytest
from jsonschema import Draft202012Validator

from src.core import counterfactual_ledger_v2 as mod

REPO_ROOT = Path(__file__).resolve().parents[2]
MOD_PATH = REPO_ROOT / "src" / "core" / "counterfactual_ledger_v2.py"
SCHEMA_PATH = REPO_ROOT / "schemas" / "counterfactual_bundle_v2.schema.json"
GRAVITY_M_S2 = 9.81
_MAX_SERIES = 50_000  # mirrors the verifier's timebase cap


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


def _resealed_at_scale(scale: float, declared_residual: float) -> dict[str, Any]:
    bundle = _valid_unsigned()
    for name in ("coriolis_centrifugal", "shaft_flex", "gravity", "contact", "zvcf_control"):
        bundle["ledger_components"][name] = [scale] * 3
    bundle["ledger_components"]["total"] = [5 * scale] * 3
    sealed = mod.seal_counterfactual_bundle(bundle)
    assert sealed["summary"]["max_closure_residual"] == 0.0
    sealed["summary"]["max_closure_residual"] = declared_residual
    sealed["payload_sha256"] = mod.canonical_payload_sha256(sealed)
    return sealed


@pytest.mark.parametrize(
    "scale,declared_residual",
    [(1e12, 0.9), (1e6, 900 * 1e-9)],
    ids=["scale_1e12_declared_0.9", "scale_1e6_declared_900x_tolerance"],
)
def test_forged_summary_allowed_error_is_capped_at_closure_tolerance(
    scale: float, declared_residual: float
) -> None:
    # True residual is 0 and closure_tolerance is 1e-9: a declared residual far
    # above the tolerance is a forged summary however large the components are.
    forged = _resealed_at_scale(scale, declared_residual)
    assert forged["summary"]["closure_tolerance"] == 1e-9
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(forged)
    assert exc.value.code == "FORGED_SUMMARY_METRIC"


def test_forged_summary_scaled_tolerance_still_applies_below_the_cap() -> None:
    # Unit-scale ledger: the scaled allowance (~1e-11) is below closure_tolerance,
    # so a 1e-10 discrepancy is still rejected rather than widened to the cap.
    forged = mod.seal_counterfactual_bundle(_valid_unsigned())
    forged["summary"]["max_closure_residual"] = 1e-10
    forged["payload_sha256"] = mod.canonical_payload_sha256(forged)
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(forged)
    assert exc.value.code == "FORGED_SUMMARY_METRIC"


def test_hiding_a_real_closure_failure_at_large_scale_is_still_rejected() -> None:
    bundle = _valid_unsigned()
    scale = 1e12
    for name in ("coriolis_centrifugal", "shaft_flex", "gravity", "contact", "zvcf_control"):
        bundle["ledger_components"][name] = [scale] * 3
    bundle["ledger_components"]["total"] = [5 * scale, 5 * scale, 5 * scale + 2**20]
    sealed = mod.seal_counterfactual_bundle(bundle)
    assert sealed["summary"]["verdict"] == "FAIL"
    assert sealed["summary"]["max_closure_residual"] == float(2**20)
    sealed["summary"]["max_closure_residual"] = 0.0
    sealed["summary"]["verdict"] = "PASS"
    sealed["payload_sha256"] = mod.canonical_payload_sha256(sealed)
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(sealed)
    assert exc.value.code == "FORGED_SUMMARY_METRIC"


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


def _nested(bundle: dict[str, Any], path: tuple[Any, ...], value: Any) -> dict[str, Any]:
    """Return a deep copy of ``bundle`` with ``path`` set to ``value``."""
    mutated = copy.deepcopy(bundle)
    node: Any = mutated
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return mutated


def _without(bundle: dict[str, Any], path: tuple[Any, ...]) -> dict[str, Any]:
    """Return a deep copy of ``bundle`` with the leaf at ``path`` deleted."""
    mutated = copy.deepcopy(bundle)
    node: Any = mutated
    for key in path[:-1]:
        node = node[key]
    del node[path[-1]]
    return mutated


# Five near-max doubles summed together overflow math.fsum.
_NEAR_MAX_DOUBLE = 1.7e308


def _saturated_bundle() -> dict[str, Any]:
    """Return an unsigned bundle whose per-frame superposition overflows to infinity."""
    bundle = _valid_unsigned()
    for name in ("coriolis_centrifugal", "shaft_flex", "gravity", "contact", "zvcf_control"):
        bundle["ledger_components"][name] = [_NEAR_MAX_DOUBLE] * 3
    bundle["ledger_components"]["total"] = [0.0] * 3
    return bundle


# --- Finding 1: NumPy 2 renamed np.bool_'s type to "bool", so a name check misses it.


@pytest.mark.parametrize(
    "path",
    [
        ("switch_time_s",),
        ("initial_preload_J",),
        ("time_s", 1),
        ("ledger_components", "shaft_flex", 0),
        ("summary", "frame_count"),
        ("summary", "closure_tolerance"),
        ("summary", "max_closure_residual"),
    ],
)
def test_numpy_bool_scalars_are_rejected_as_bools(path: tuple[Any, ...]) -> None:
    root = mod.seal_counterfactual_bundle(_valid_unsigned())
    candidate = _nested(root, path, np.bool_(True))
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(candidate)
    assert exc.value.code == "BOOL_METRIC_REJECTED"


# --- Finding 2: a module-name match let np.str_/np.bytes_ coerce through float().


@pytest.mark.parametrize(
    "path,value",
    [
        (("switch_time_s",), np.str_("0.05")),
        (("initial_preload_J",), np.bytes_(b"1.25")),
        (("time_s", 1), np.str_("0.05")),
        (("ledger_components", "shaft_flex", 0), np.bytes_(b"0.8")),
        (("summary", "closure_tolerance"), np.str_("1e-09")),
        (("summary", "max_closure_residual"), np.str_("0.0")),
    ],
)
def test_numpy_string_lookalikes_are_rejected_as_non_numeric(
    path: tuple[Any, ...], value: Any
) -> None:
    root = mod.seal_counterfactual_bundle(_valid_unsigned())
    candidate = _nested(root, path, value)
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(candidate)
    assert exc.value.code == "NON_FINITE_METRIC"


def test_numpy_real_scalars_seal_identically_to_python_numbers() -> None:
    """Numpy reals are legitimate metrics: rejecting them would be a regression."""
    plain = mod.seal_counterfactual_bundle(_valid_unsigned())
    numpy_variant = _valid_unsigned()
    numpy_variant["switch_time_s"] = np.float64(0.05)
    numpy_variant["initial_preload_J"] = np.float64(1.25)
    numpy_variant["time_s"] = [np.float64(0.0), np.float64(0.05), np.float64(0.1)]
    numpy_variant["ledger_components"]["shaft_flex"] = [
        np.float64(0.8),
        np.float64(-0.4),
        np.float64(-1.2),
    ]
    sealed = mod.seal_counterfactual_bundle(numpy_variant)
    assert sealed["payload_sha256"] == plain["payload_sha256"]
    assert mod.verify_counterfactual_bundle(sealed).verdict == "PASS"


def test_narrow_numpy_float_is_accepted_and_widened_not_rejected_as_a_lookalike() -> None:
    """np.float32 is a real number; it widens to a different double rather than failing."""
    bundle = _valid_unsigned()
    bundle["ledger_components"]["shaft_flex"][1] = np.float32(-0.4)
    sealed = mod.seal_counterfactual_bundle(bundle)
    assert sealed["ledger_components"]["shaft_flex"][1] == float(np.float32(-0.4))


def test_unhashable_enum_values_reject_with_a_stable_code() -> None:
    root = mod.seal_counterfactual_bundle(_valid_unsigned())
    for path, value in [(("source",), []), (("contact_convention",), {})]:
        with pytest.raises(mod.CounterfactualLedgerError) as exc:
            mod.verify_counterfactual_bundle(_nested(root, path, value))
        assert exc.value.code == "INVALID_ENUM"


def test_saturated_component_series_do_not_escape_the_error_contract() -> None:
    saturated = _saturated_bundle()
    with pytest.raises(mod.CounterfactualLedgerError) as seal_exc:
        mod.seal_counterfactual_bundle(saturated)
    assert seal_exc.value.code == "NON_FINITE_METRIC"

    # A producer can pin a matching digest without ever calling seal (the digest
    # covers the body only), so verify() must guard the same arithmetic.
    forged = _saturated_bundle()
    forged["summary"]["max_closure_residual"] = 0.0
    forged["summary"]["verdict"] = "PASS"
    forged["payload_sha256"] = mod.canonical_payload_sha256(forged)
    with pytest.raises(mod.CounterfactualLedgerError) as verify_exc:
        mod.verify_counterfactual_bundle(forged)
    assert verify_exc.value.code == "NON_FINITE_METRIC"


def test_deep_nesting_fails_without_recursion_error() -> None:
    bundle = _valid_unsigned()
    deep: Any = 1.0
    for _ in range(100_000):
        deep = [deep]
    bundle["ledger_components"]["gravity"] = deep
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(bundle)
    assert exc.value.code == "MAX_DEPTH_EXCEEDED"


_EXTRA_CASES: list[tuple[tuple[Any, ...], Any, str]] = [
    (("ledger_components", "shaft_flex", 0), Decimal("0.8"), "NON_FINITE_METRIC"),
    (("switch_time_s",), np.complex128(0.05 + 0j), "NON_FINITE_METRIC"),
    (("source",), "teach", "INVALID_ENUM"),
    (("contact_convention",), "other", "INVALID_ENUM"),
    (("summary", "verdict"), "MAYBE", "INVALID_ENUM"),
    (("zvcf_definition",), "unpinned_v1", "SCHEMA_VERSION_DRIFT"),
    (("bogus_root_key",), 1, "UNKNOWN_KEYS"),
    (("ledger_components", "bogus"), [1.0, 2.0, 3.0], "UNKNOWN_KEYS"),
    (("summary", "bogus"), 1, "UNKNOWN_KEYS"),
]


@pytest.mark.parametrize("path,value,expected_code", _EXTRA_CASES)
def test_extra_dbc_preconditions_fail_closed(
    path: tuple[Any, ...], value: Any, expected_code: str
) -> None:
    root = mod.seal_counterfactual_bundle(_valid_unsigned())
    with pytest.raises(mod.CounterfactualLedgerError) as exc:
        mod.verify_counterfactual_bundle(_nested(root, path, value))
    assert exc.value.code == expected_code


# --- Finding 3: the published schema must not be looser than the verifier.


def _schema_validator() -> Draft202012Validator:
    """Compile the published counterfactual bundle v2 schema."""
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))


def _schema_negatives() -> list[tuple[str, dict[str, Any]]]:
    """Structural inputs the verifier rejects; the schema must reject them too."""
    sealed = mod.seal_counterfactual_bundle(_valid_unsigned())
    long_series = [float(index) / (_MAX_SERIES + 1) for index in range(_MAX_SERIES + 1)]
    return [
        ("components as array", _nested(sealed, ("ledger_components",), [1, 2, 3])),
        (
            "components bogus key",
            _nested(sealed, ("ledger_components", "bogus"), [1.0, 2.0, 3.0]),
        ),
        ("components missing total", _without(sealed, ("ledger_components", "total"))),
        ("summary as string", _nested(sealed, ("summary",), "nope")),
        ("summary bogus key", _nested(sealed, ("summary", "bogus"), 1)),
        ("summary missing verdict", _without(sealed, ("summary", "verdict"))),
        ("series over cap", _nested(sealed, ("ledger_components", "gravity"), long_series)),
        ("root unknown key", _nested(sealed, ("bogus_root_key",), 1)),
        ("root missing source", _without(sealed, ("source",))),
        ("digest not lowercase hex", _nested(sealed, ("payload_sha256",), "A" * 64)),
        ("preload as string", _nested(sealed, ("initial_preload_J",), "1.25")),
        ("verdict not enum", _nested(sealed, ("summary", "verdict"), "MAYBE")),
    ]


def test_published_schema_accepts_the_bundle_the_verifier_accepts() -> None:
    sealed = mod.seal_counterfactual_bundle(_valid_unsigned())
    assert mod.verify_counterfactual_bundle(sealed).verdict == "PASS"
    assert _schema_validator().is_valid(sealed)


@pytest.mark.parametrize("label,bundle", _schema_negatives())
def test_published_schema_rejects_every_structural_input_the_verifier_rejects(
    label: str, bundle: dict[str, Any]
) -> None:
    with pytest.raises(mod.CounterfactualLedgerError):
        mod.verify_counterfactual_bundle(bundle)
    assert not _schema_validator().is_valid(bundle), f"schema too loose: {label}"
