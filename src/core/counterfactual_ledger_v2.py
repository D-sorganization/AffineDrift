"""Counterfactual bundle v2 verifier (AffineDrift#5911 WP-2): pure, python -O-safe."""

from __future__ import annotations

import hashlib
import hmac
import json
import math
import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, NoReturn

import numpy as np

SCHEMA_VERSION = "counterfactual-bundle/v2"
ZVCF_DEFINITION = "control_only_v2"
_CONTACTS = frozenset({"frozen_reaction", "resolved_contact"})
_SOURCES = frozenset({"teaching", "upstreamdrift"})
_VERDICTS = ("PASS", "FAIL")
_COMPONENTS = ("coriolis_centrifugal", "shaft_flex", "gravity", "contact", "zvcf_control", "total")
_ROOT_KEYS = frozenset(
    "schema_version bundle_id source contact_convention zvcf_definition time_s "
    "switch_time_s initial_preload_J ledger_components summary payload_sha256".split()
)
_SUMMARY_FIELDS = ("frame_count", "closure_tolerance", "max_closure_residual", "verdict")
_BUNDLE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{2,63}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_RESIDUAL_REL_TOL = 1e-12  # scaled by ledger magnitude; never a bare absolute
# NumPy 2 renamed np.bool_'s type to "bool", so __name__/__module__ sniffing both
# miss it and let booleans coerce to 1.0; only the tuples below are reliable.
# Left un-annotated on purpose: a tuple[type, ...] annotation blocks isinstance narrowing.
_BOOL_TYPES = (bool, np.bool_)
_REAL_TYPES = (int, float, np.integer, np.floating)


class CounterfactualLedgerError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        """Store the stable machine-readable rejection ``code``."""
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class VerifiedLedgerReceipt:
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
    """Raise a DbC rejection with the given stable code."""
    raise CounterfactualLedgerError(code, message)


def _check_graph(node: Any, depth: int = 1, path: tuple[int, ...] = ()) -> None:
    """Reject cyclic or over-deep containers along the active ancestor path."""
    if isinstance(node, (str, bytes)) or not isinstance(node, (Mapping, Sequence, set, frozenset)):
        return
    if depth > 16:
        _fail("MAX_DEPTH_EXCEEDED", "nesting exceeds 16")
    if id(node) in path:
        _fail("CYCLIC_CONTAINER", "cyclic container")
    children = node.values() if isinstance(node, Mapping) else node
    for child in children:
        _check_graph(child, depth + 1, path + (id(node),))


def _is_token(value: Any, allowed: Collection[str]) -> bool:
    """Report membership without hashing ``value``, so unhashable inputs reject cleanly."""
    return isinstance(value, str) and value in allowed


def _finite_float(value: Any, field: str) -> float:
    """Coerce a non-bool real scalar to a finite float, normalizing -0.0."""
    if isinstance(value, _BOOL_TYPES):
        _fail("BOOL_METRIC_REJECTED", f"{field} is bool")
    if not isinstance(value, _REAL_TYPES):
        _fail("NON_FINITE_METRIC", f"{field} is not numeric")
    try:
        result = float(value)
    except (OverflowError, TypeError, ValueError):
        result = math.nan
    if not math.isfinite(result):
        _fail("NON_FINITE_METRIC", f"{field} is not finite")
    return 0.0 if result == 0.0 else result


def _validated_body(bundle: Any, *, require_payload: bool) -> tuple[dict[str, Any], str | None]:
    """Validate all DbC preconditions; return a normalized copy without the digest."""

    def float_series(value: Any, field: str) -> tuple[float, ...]:
        """Convert a numeric sequence to a tuple of finite floats."""
        if isinstance(value, (str, bytes, Mapping)) or not isinstance(value, Sequence):
            _fail("INVALID_STRUCTURE", f"{field} must be a number sequence")
        return tuple(_finite_float(item, field) for item in value)

    _check_graph(bundle)
    if not isinstance(bundle, Mapping):
        _fail("INVALID_STRUCTURE", "bundle must be a mapping")
    required = _ROOT_KEYS if require_payload else _ROOT_KEYS - {"payload_sha256"}
    keys = set(bundle.keys())
    bundle_id = bundle.get("bundle_id")
    payload = bundle.get("payload_sha256")
    id_ok = isinstance(bundle_id, str) and _BUNDLE_ID_RE.fullmatch(bundle_id) is not None
    sha_ok = payload is None or (isinstance(payload, str) and _SHA256_RE.fullmatch(payload))
    components: Any = bundle.get("ledger_components")
    summary: Any = bundle.get("summary")
    comp_keys = set(components) if isinstance(components, Mapping) else set()
    summ_keys = set(summary) if isinstance(summary, Mapping) else set()
    comp_req, summ_req = frozenset(_COMPONENTS), frozenset(_SUMMARY_FIELDS)
    for failed, code, message in [
        (bool(required - keys), "MISSING_KEYS", f"missing {sorted(required - keys)}"),
        (bool(keys - _ROOT_KEYS), "UNKNOWN_KEYS", "unknown keys"),
        (bundle.get("schema_version") != SCHEMA_VERSION, "SCHEMA_VERSION_DRIFT", "version"),
        (bundle.get("zvcf_definition") != ZVCF_DEFINITION, "SCHEMA_VERSION_DRIFT", "zvcf"),
        (not _is_token(bundle.get("source"), _SOURCES), "INVALID_ENUM", "source"),
        (not _is_token(bundle.get("contact_convention"), _CONTACTS), "INVALID_ENUM", "contact"),
        (not id_ok or not sha_ok, "INVALID_STRUCTURE", "bundle_id/payload_sha256"),
        (not isinstance(components, Mapping), "INVALID_STRUCTURE", "components mapping"),
        (not isinstance(summary, Mapping), "INVALID_STRUCTURE", "summary mapping"),
        (bool(comp_req - comp_keys), "MISSING_KEYS", "components keys"),
        (bool(comp_keys - comp_req), "UNKNOWN_KEYS", "components keys"),
        (bool(summ_req - summ_keys), "MISSING_KEYS", "summary keys"),
        (bool(summ_keys - summ_req), "UNKNOWN_KEYS", "summary keys"),
    ]:
        if failed:
            _fail(code, message)
    time_s = float_series(bundle["time_s"], "time_s")
    series = {name: float_series(components[name], name) for name in _COMPONENTS}
    switch = _finite_float(bundle["switch_time_s"], "switch_time_s")
    preload = _finite_float(bundle["initial_preload_J"], "initial_preload_J")
    tol = _finite_float(summary["closure_tolerance"], "closure_tolerance")
    declared = _finite_float(summary["max_closure_residual"], "max_closure_residual")
    frame_count = summary["frame_count"]
    if isinstance(frame_count, _BOOL_TYPES):
        _fail("BOOL_METRIC_REJECTED", "frame_count is bool")
    if not isinstance(frame_count, int):
        _fail("INVALID_STRUCTURE", "frame_count must be strict int")
    verdict = summary["verdict"]
    length_ok = frame_count == len(time_s) and all(len(s) == len(time_s) for s in series.values())
    increasing = all(b > a for a, b in zip(time_s, time_s[1:], strict=False))
    for failed, code, message in [
        (not _is_token(verdict, _VERDICTS), "INVALID_ENUM", "verdict"),
        (not 2 <= len(time_s) <= 50_000 or not increasing, "TIMEBASE_INVALID", "timebase"),
        (not length_ok, "LENGTH_MISMATCH", "length mismatch"),
        (bool(time_s) and not time_s[0] <= switch <= time_s[-1], "OUT_OF_BOUNDS", "switch"),
        (preload < 0.0 or not 0.0 < tol <= 1e-6 or declared < 0.0, "OUT_OF_BOUNDS", "bounds"),
    ]:
        if failed:
            _fail(code, message)
    body: dict[str, Any] = {k: v for k, v in bundle.items() if k != "payload_sha256"}
    body["time_s"] = list(time_s)
    body["switch_time_s"] = switch
    body["initial_preload_J"] = preload
    body["ledger_components"] = {name: list(series[name]) for name in _COMPONENTS}
    body["summary"] = dict(
        zip(_SUMMARY_FIELDS, (int(frame_count), tol, declared, verdict), strict=True)
    )
    return body, payload


def _max_residual(body: Mapping[str, Any]) -> float:
    """Recompute the max pointwise superposition closure residual."""
    rows = zip(*(body["ledger_components"][name] for name in _COMPONENTS), strict=True)
    try:
        residual = max(
            (abs(math.fsum(float(v) for v in row[:-1]) - float(row[-1])) for row in rows),
            default=0.0,
        )
    except OverflowError:
        _fail("NON_FINITE_METRIC", "component superposition overflows to infinity")
    return 0.0 if residual == 0.0 else residual


def canonical_payload_sha256(bundle: Mapping[str, Any]) -> str:
    """SHA-256 of the canonical JSON body (digest stripped, -0.0 normalized).

    The digest is unkeyed, so it proves canonical identity and integrity of a
    body, not authenticity: data fabricated and re-sealed with
    :func:`seal_counterfactual_bundle` verifies PASS by design. Provenance comes
    from schema and manifest pinning, while the verdict is always recomputed.
    """
    body, _payload = _validated_body(bundle, require_payload=False)
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def seal_counterfactual_bundle(unsigned_or_signed: Mapping[str, Any]) -> dict[str, Any]:
    """Return a new dict with recomputed summary and digest; input untouched."""
    body, _payload = _validated_body(unsigned_or_signed, require_payload=False)
    residual = _max_residual(body)
    verdict = "PASS" if residual <= float(body["summary"]["closure_tolerance"]) else "FAIL"
    body["summary"].update(max_closure_residual=residual, verdict=verdict)
    body["payload_sha256"] = canonical_payload_sha256(body)
    return body


def verify_counterfactual_bundle(bundle: Mapping[str, Any]) -> VerifiedLedgerReceipt:
    """Recompute digest, closure, and verdict; forged records fail closed."""
    body, payload = _validated_body(bundle, require_payload=True)
    if payload is None or not hmac.compare_digest(payload, canonical_payload_sha256(body)):
        _fail("DIGEST_MISMATCH", "digest mismatch")
    summary = body["summary"]
    residual = _max_residual(body)
    declared_residual = float(summary["max_closure_residual"])
    magnitude = max(
        abs(residual),
        abs(declared_residual),
        *(abs(float(v)) for series in body["ledger_components"].values() for v in series),
        1.0,
    )
    closure_tolerance = float(summary["closure_tolerance"])
    # Scale with ledger magnitude for float headroom, but never past the closure
    # tolerance: a wider allowance would let a re-sealed summary misstate the residual.
    allowed_error = min(_RESIDUAL_REL_TOL * magnitude, closure_tolerance)
    if abs(residual - declared_residual) > allowed_error:
        _fail("FORGED_SUMMARY_METRIC", "declared residual forged")
    verdict = "PASS" if residual <= closure_tolerance else "FAIL"
    if summary["verdict"] != verdict:
        _fail("FORGED_VERDICT", "declared verdict forged")
    if verdict != "PASS":
        _fail("CLOSURE_RESIDUAL_EXCEEDED", "closure residual exceeds tolerance")
    components = body["ledger_components"]
    series = {name: tuple(components[name]) for name in _COMPONENTS}
    series["time_s"] = tuple(body["time_s"])
    return VerifiedLedgerReceipt(
        body["bundle_id"],
        body["source"],
        body["contact_convention"],
        int(summary["frame_count"]),
        float(body["switch_time_s"]),
        float(body["initial_preload_J"]),
        residual,
        verdict,
        payload,
        MappingProxyType(series),
    )
