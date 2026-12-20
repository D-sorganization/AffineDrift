"""Counterfactual bundle v2 verifier (AffineDrift#5911 WP-2): pure, ``python -O``-safe.

Digest/verdict are recomputed; forged summaries fail closed. ZVCF = control-only.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, NoReturn

__all__ = [
    "CounterfactualLedgerError",
    "VerifiedLedgerReceipt",
    "canonical_payload_sha256",
    "seal_counterfactual_bundle",
    "verify_counterfactual_bundle",
]
MAX_DEPTH = 16
MAX_FRAMES = 50_000
MIN_FRAMES = 2
MAX_TOLERANCE = 1e-6
METRIC_TOL = 1e-15
SCHEMA_VERSION = "counterfactual-bundle/v2"
ZVCF_DEFINITION = "control_only_v2"
_SOURCES = frozenset({"teaching", "upstreamdrift"})
_CONTACTS = frozenset({"frozen_reaction", "resolved_contact"})
_COMPONENTS = ("coriolis_centrifugal", "shaft_flex", "gravity", "contact", "zvcf_control", "total")
_ROOT_KEYS = frozenset(
    "schema_version bundle_id source contact_convention zvcf_definition time_s "
    "switch_time_s initial_preload_J ledger_components summary payload_sha256".split()
)
_UNSIGNED_KEYS = _ROOT_KEYS - {"payload_sha256"}
_SUMMARY_KEYS = frozenset({"frame_count", "closure_tolerance", "max_closure_residual", "verdict"})
_BUNDLE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{2,63}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_NUMERIC_NAMES = frozenset({"float16", "float32", "float64", "int8", "int16", "int32", "int64"})


class CounterfactualLedgerError(ValueError):
    """DbC rejection carrying a stable machine-readable ``code``."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class VerifiedLedgerReceipt:
    """Immutable receipt for a bundle whose digest and verdict recomputed clean."""

    bundle_id: str
    source: str
    contact_convention: str
    frame_count: int
    switch_time_s: float
    initial_preload_J: float
    recomputed_max_residual: float
    verdict: str
    payload_sha256: str
    series: MappingProxyType[str, tuple[float, ...]]


def _fail(code: str, message: str) -> NoReturn:
    raise CounterfactualLedgerError(code, message)


def _check_graph(root: Any) -> None:
    """Iterative DFS rejecting cycles/deep nesting before recursive traversal."""
    active: set[int] = set()
    stack: list[tuple[Any, int, bool]] = [(root, 1, False)]
    while stack:
        node, depth, is_exit = stack.pop()
        if is_exit:
            active.discard(id(node))
            continue
        is_map = isinstance(node, Mapping)
        is_cont = is_map or isinstance(node, (set, frozenset))
        is_cont = is_cont or (isinstance(node, Sequence) and not isinstance(node, (str, bytes)))
        if not is_cont:
            continue
        if depth > MAX_DEPTH:
            _fail("MAX_DEPTH_EXCEEDED", f"nesting exceeds {MAX_DEPTH}")
        if id(node) in active:
            _fail("CYCLIC_CONTAINER", "cyclic container")
        active.add(id(node))
        stack.append((node, depth, True))
        stack.extend((child, depth + 1, False) for child in (node.values() if is_map else node))


def _finite_float(value: Any, field: str) -> float:
    if isinstance(value, bool) or type(value).__name__ == "bool_":
        _fail("BOOL_METRIC_REJECTED", f"{field} is bool")
    if not isinstance(value, (int, float)) and type(value).__name__ not in _NUMERIC_NAMES:
        _fail("NON_FINITE_METRIC", f"{field} is not numeric")
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError):
        _fail("NON_FINITE_METRIC", f"{field} is not finite")
    if not math.isfinite(result):
        _fail("NON_FINITE_METRIC", f"{field} is not finite")
    return 0.0 if result == 0.0 else result


def _strict_int(value: Any) -> int:
    if isinstance(value, bool) or type(value).__name__ == "bool_":
        _fail("BOOL_METRIC_REJECTED", "frame_count is bool")
    if not isinstance(value, int):
        _fail("INVALID_STRUCTURE", "frame_count must be strict int")
    return int(value)


def _float_series(value: Any, field: str) -> tuple[float, ...]:
    if isinstance(value, (str, bytes, Mapping)) or not isinstance(value, Sequence):
        _fail("INVALID_STRUCTURE", f"{field} must be a number sequence")
    return tuple(_finite_float(item, field) for item in value)


def _exact_keys(mapping: Any, required: frozenset[str], field: str) -> Mapping[str, Any]:
    if not isinstance(mapping, Mapping):
        _fail("INVALID_STRUCTURE", f"{field} must be a mapping")
    keys = set(mapping.keys())
    if required - keys:
        _fail("MISSING_KEYS", f"{field} missing {sorted(required - keys)}")
    if keys - required:
        _fail("UNKNOWN_KEYS", f"{field} unknown {sorted(keys - required, key=repr)}")
    return mapping


def _run_checks(checks: list[tuple[bool, str, str]]) -> None:
    for failed, code, message in checks:
        if failed:
            _fail(code, message)


def _validated_body(bundle: Any, *, require_payload: bool) -> tuple[dict[str, Any], str | None]:
    """Validate all DbC preconditions; return normalized copy without the digest."""
    _check_graph(bundle)
    if not isinstance(bundle, Mapping):
        _fail("INVALID_STRUCTURE", "bundle must be a mapping")
    required = _ROOT_KEYS if require_payload else _UNSIGNED_KEYS
    keys = set(bundle.keys())
    bundle_id = bundle.get("bundle_id")
    payload = bundle.get("payload_sha256")
    id_ok = isinstance(bundle_id, str) and _BUNDLE_ID_RE.fullmatch(bundle_id) is not None
    sha_ok = payload is None or (isinstance(payload, str) and _SHA256_RE.fullmatch(payload))
    unknown = sorted(keys - _ROOT_KEYS, key=repr)
    _run_checks(
        [
            (bool(required - keys), "MISSING_KEYS", f"missing {sorted(required - keys)}"),
            (bool(unknown), "UNKNOWN_KEYS", f"unknown {unknown}"),
            (bundle.get("schema_version") != SCHEMA_VERSION, "SCHEMA_VERSION_DRIFT", "version"),
            (bundle.get("zvcf_definition") != ZVCF_DEFINITION, "SCHEMA_VERSION_DRIFT", "zvcf"),
            (bundle.get("source") not in _SOURCES, "INVALID_ENUM", "source"),
            (bundle.get("contact_convention") not in _CONTACTS, "INVALID_ENUM", "contact"),
            (not id_ok, "INVALID_STRUCTURE", "bundle_id"),
            (not sha_ok, "INVALID_STRUCTURE", "payload_sha256"),
        ]
    )
    components = _exact_keys(bundle["ledger_components"], frozenset(_COMPONENTS), "components")
    summary = _exact_keys(bundle["summary"], _SUMMARY_KEYS, "summary")
    time_s = _float_series(bundle["time_s"], "time_s")
    series = {name: _float_series(components[name], name) for name in _COMPONENTS}
    scalars = {
        "switch": _finite_float(bundle["switch_time_s"], "switch_time_s"),
        "preload": _finite_float(bundle["initial_preload_J"], "initial_preload_J"),
        "tol": _finite_float(summary["closure_tolerance"], "closure_tolerance"),
        "declared": _finite_float(summary["max_closure_residual"], "max_closure_residual"),
    }
    frame_count = _strict_int(summary["frame_count"])
    verdict = summary["verdict"]
    length_ok = frame_count == len(time_s) and all(len(s) == len(time_s) for s in series.values())
    increasing = all(b > a for a, b in zip(time_s, time_s[1:], strict=False))
    switch_bad = bool(time_s) and not time_s[0] <= scalars["switch"] <= time_s[-1]
    _run_checks(
        [
            (verdict not in ("PASS", "FAIL"), "INVALID_ENUM", "verdict"),
            (not MIN_FRAMES <= len(time_s) <= MAX_FRAMES, "TIMEBASE_INVALID", "frame range"),
            (not length_ok, "LENGTH_MISMATCH", "length mismatch"),
            (not increasing, "TIMEBASE_INVALID", "time increasing"),
            (switch_bad, "OUT_OF_BOUNDS", "switch"),
            (scalars["preload"] < 0.0, "OUT_OF_BOUNDS", "preload"),
            (not 0.0 < scalars["tol"] <= MAX_TOLERANCE, "OUT_OF_BOUNDS", "tolerance"),
            (scalars["declared"] < 0.0, "OUT_OF_BOUNDS", "residual"),
        ]
    )
    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "bundle_id": bundle_id,
        "source": bundle["source"],
        "contact_convention": bundle["contact_convention"],
        "zvcf_definition": ZVCF_DEFINITION,
        "time_s": list(time_s),
        "switch_time_s": scalars["switch"],
        "initial_preload_J": scalars["preload"],
        "ledger_components": {name: list(series[name]) for name in _COMPONENTS},
        "summary": {
            "frame_count": frame_count,
            "closure_tolerance": scalars["tol"],
            "max_closure_residual": scalars["declared"],
            "verdict": verdict,
        },
    }
    return body, payload


def _max_residual(body: Mapping[str, Any]) -> float:
    components = body["ledger_components"]
    parts = [components[name] for name in _COMPONENTS[:-1]]
    residual = 0.0
    for index, total in enumerate(components["total"]):
        residual = max(residual, abs(math.fsum(float(p[index]) for p in parts) - float(total)))
    return 0.0 if residual == 0.0 else residual


def _digest(body: Mapping[str, Any]) -> str:
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def canonical_payload_sha256(bundle: Mapping[str, Any]) -> str:
    """SHA-256 of canonical JSON body (digest stripped, -0.0 normalized)."""
    body, _payload = _validated_body(bundle, require_payload=False)
    return _digest(body)


def seal_counterfactual_bundle(unsigned_or_signed: Mapping[str, Any]) -> dict[str, Any]:
    """New dict with recomputed summary + digest; caller input is untouched."""
    body, _payload = _validated_body(unsigned_or_signed, require_payload=False)
    residual = _max_residual(body)
    body["summary"]["max_closure_residual"] = residual
    body["summary"]["verdict"] = (
        "PASS" if residual <= float(body["summary"]["closure_tolerance"]) else "FAIL"
    )
    sealed = dict(body)
    sealed["payload_sha256"] = _digest(body)
    return sealed


def verify_counterfactual_bundle(bundle: Mapping[str, Any]) -> VerifiedLedgerReceipt:
    """Recompute digest, closure, and verdict; forged records fail closed."""
    body, payload = _validated_body(bundle, require_payload=True)
    if payload is None or not hmac.compare_digest(payload, _digest(body)):
        _fail("DIGEST_MISMATCH", "digest mismatch")
    summary = body["summary"]
    residual = _max_residual(body)
    if abs(residual - float(summary["max_closure_residual"])) > METRIC_TOL:
        _fail("FORGED_SUMMARY_METRIC", "declared residual forged")
    verdict = "PASS" if residual <= float(summary["closure_tolerance"]) else "FAIL"
    if summary["verdict"] != verdict:
        _fail("FORGED_VERDICT", "declared verdict forged")
    if verdict != "PASS":
        _fail("CLOSURE_RESIDUAL_EXCEEDED", "closure residual exceeds tolerance")
    components = body["ledger_components"]
    series = {name: tuple(components[name]) for name in _COMPONENTS}
    series["time_s"] = tuple(body["time_s"])
    return VerifiedLedgerReceipt(
        bundle_id=body["bundle_id"],
        source=body["source"],
        contact_convention=body["contact_convention"],
        frame_count=int(summary["frame_count"]),
        switch_time_s=float(body["switch_time_s"]),
        initial_preload_J=float(body["initial_preload_J"]),
        recomputed_max_residual=residual,
        verdict=verdict,
        payload_sha256=payload,
        series=MappingProxyType(series),
    )
