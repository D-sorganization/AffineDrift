"""Numeric and record guards shared by the #5923 WP-2 counterfactual physics gate."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping, Sequence


class CounterfactualPhysicsError(ValueError):
    """Base error for #5923 WP-2 counterfactual physics audit failures."""


class PreCoercionNumericError(CounterfactualPhysicsError):
    """Raised when a numeric input fails pre-coercion finiteness or type checks."""


class HoldLockViolationError(CounterfactualPhysicsError):
    """Raised when PR #5922 hold-lock invariants are violated."""


class InertialImpulseContractError(CounterfactualPhysicsError):
    """Raised when CG-03 inertial angular-impulse contract preconditions fail."""


class CounterfactualClassificationError(CounterfactualPhysicsError):
    """Raised when C02-27 zero-couple counterfactual preconditions or invariants fail."""


def _require(condition: bool, exc_cls: type[CounterfactualPhysicsError], message: str) -> None:
    """Raise ``exc_cls(message)`` when ``condition`` is falsy."""
    if not condition:
        raise exc_cls(message)


def canonicalize_finite_float(value: object, *, name: str) -> float:
    """Validate a scalar before float coercion and canonicalize -0.0 to +0.0."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise PreCoercionNumericError(
            f"{name} must be a real int or float, got {type(value).__name__}"
        )
    try:
        out = float(value)
    except OverflowError as exc:
        raise PreCoercionNumericError(f"{name} overflows IEEE-754 float64") from exc
    _require(math.isfinite(out), PreCoercionNumericError, f"{name} must be finite, got {out!r}")
    return 0.0 if out == 0.0 else out


def _canonical_sha256(payload: Mapping[str, object]) -> str:
    """Return lowercase 64-hex SHA-256 of canonical JSON with NaN/Inf forbidden."""
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _require_bool_flag(
    value: object, *, name: str, exc_cls: type[CounterfactualPhysicsError]
) -> None:
    """Reject non-bool flag values such as 0/1 integers."""
    _require(type(value) is bool, exc_cls, f"{name} must be a bool, got {type(value).__name__}")


def _require_nonneg_finite(
    value: object, *, name: str, exc_cls: type[CounterfactualPhysicsError]
) -> None:
    """Reject non-numeric, non-finite, or negative record fields."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise exc_cls(f"{name} must be a real number, got {type(value).__name__}")
    try:
        number = float(value)
    except OverflowError as exc:
        raise exc_cls(f"{name} overflows IEEE-754 float64") from exc
    _require(
        math.isfinite(number) and number >= 0.0 and math.copysign(1.0, number) > 0.0,
        exc_cls,
        f"{name} must be finite, non-negative, and not -0.0, got {value!r}",
    )


def _require_bounded_tolerance(
    value: object, *, name: str, cap: float, exc_cls: type[CounterfactualPhysicsError]
) -> None:
    """Reject tolerances that are not finite, non-negative, and at most ``cap``."""
    _require_nonneg_finite(value, name=name, exc_cls=exc_cls)
    _require(
        isinstance(value, (int, float)) and float(value) <= cap,
        exc_cls,
        f"{name} must be <= {cap}, got {value!r}",
    )


def _require_canonical_float(
    value: object, *, name: str, exc_cls: type[CounterfactualPhysicsError]
) -> None:
    """Reject stored raw inputs that are not canonical finite floats (no bool/int/-0.0)."""
    _require(
        type(value) is float
        and math.isfinite(value)
        and (value != 0.0 or math.copysign(1.0, value) > 0.0),
        exc_cls,
        f"{name} must be a canonical finite float, got {value!r}",
    )


def _require_canonical_vec(
    value: object, *, name: str, length: int | None, exc_cls: type[CounterfactualPhysicsError]
) -> None:
    """Reject stored vectors that are not non-empty tuples of canonical finite floats."""
    if not (
        isinstance(value, tuple) and len(value) > 0 and (length is None or len(value) == length)
    ):
        raise exc_cls(
            f"{name} must be a non-empty tuple" + (f" of length {length}" if length else "")
        )
    for i, item in enumerate(value):
        _require_canonical_float(item, name=f"{name}[{i}]", exc_cls=exc_cls)


def _require_stripped_id(
    value: object, *, name: str, exc_cls: type[CounterfactualPhysicsError]
) -> None:
    """Reject non-string, empty, or unstripped record identifiers."""
    _require(
        isinstance(value, str) and bool(value.strip()) and value.strip() == value,
        exc_cls,
        f"{name} must be a non-empty stripped string",
    )


def _as_vec3(values: Sequence[float], *, name: str) -> tuple[float, float, float]:
    """Validate and canonicalize a 3D numeric sequence into a finite float tuple."""
    _require(
        isinstance(values, Sequence) and not isinstance(values, (str, bytes, bytearray)),
        InertialImpulseContractError,
        f"{name} must be a 3D sequence",
    )
    _require(len(values) == 3, InertialImpulseContractError, f"{name} must have length 3")
    return (
        canonicalize_finite_float(values[0], name=f"{name}[0]"),
        canonicalize_finite_float(values[1], name=f"{name}[1]"),
        canonicalize_finite_float(values[2], name=f"{name}[2]"),
    )


def _sum_impulses(vectors: Sequence[Sequence[float]]) -> list[float]:
    """Per-axis exact sum of impulse sources; overflow fails closed."""
    try:
        return [math.fsum(v[i] for v in vectors) for i in range(3)]
    except OverflowError as exc:
        raise PreCoercionNumericError("total external impulse overflows IEEE-754 float64") from exc


def _vec3_norm(vec: Sequence[float]) -> float:
    """Overflow-safe Euclidean norm of a validated finite 3D vector."""
    return math.hypot(*vec)
