"""Instantaneous ledger power-balance and shaft-preload partition gate."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from dataclasses import dataclass

VALID_CONTACT_CONVENTIONS: frozenset[str] = frozenset({"frozen_reaction", "resolved_contact"})
FORBIDDEN_STACKING_KEYS: frozenset[str] = frozenset(
    {"stacked_rollout_deltas", "rollout_ztcf_plus_zvcf", "cumulative_delta_stack"}
)
DEFAULT_CLOSURE_TOL_W: float = 1e-11

_REQUIRED_KEYS: tuple[str, ...] = (
    "control_W",
    "drift_rigid_W",
    "shaft_elastic_W",
    "gravity_W",
    "total_W",
    "zvcf_power_W",
    "contact_convention",
    "switch_time_s",
    "initial_preload_J",
    "zvcf_excludes_preload",
    "additive_stacking_allowed",
    "claims_muscle_intent",
)


class LedgerPartitionContractError(ValueError):
    """Raised when an instantaneous ledger partition contract is violated."""


class PowerClosureError(LedgerPartitionContractError):
    """Raised when instantaneous power components fail to close within tolerance."""


class PreloadIsolationError(LedgerPartitionContractError):
    """Raised when elastic preload leaks into ZVCF control power."""


class EpistemicGuardError(LedgerPartitionContractError):
    """Raised when anti-stacking or muscle-intent epistemic guards are violated."""


def _canonicalize_float(value: float) -> float:
    """Canonicalize -0.0 to +0.0 while preserving all other finite floats."""
    return 0.0 if value == 0.0 else value


def _validate_finite_float(
    raw: object,
    name: str,
    *,
    min_value: float | None = None,
    strictly_positive: bool = False,
) -> float:
    """Validate an untyped numeric value before float coercion and canonicalize -0.0."""
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        raise LedgerPartitionContractError(
            f"{name} must be a real int or float, got {type(raw).__name__}"
        )
    val = float(raw)
    if not math.isfinite(val):
        raise LedgerPartitionContractError(f"{name} must be finite, got {val!r}")
    if strictly_positive and not (val > 0.0):
        raise LedgerPartitionContractError(f"{name} must be > 0.0, got {val!r}")
    if min_value is not None and val < min_value:
        raise LedgerPartitionContractError(f"{name} must be >= {min_value}, got {val!r}")
    return _canonicalize_float(val)


def _require_finite_float(
    mapping: Mapping[str, object],
    key: str,
    *,
    min_value: float | None = None,
) -> float:
    """Extract and validate a required finite float field from a mapping."""
    if key not in mapping:
        raise LedgerPartitionContractError(f"Missing required field: {key}")
    return _validate_finite_float(mapping[key], key, min_value=min_value)


def _canonical_sha256(obj: Mapping[str, object]) -> str:
    """Compute a deterministic lowercase 64-hex SHA-256 over canonical UTF-8 JSON."""
    encoded = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class CanonicalPowerComponents:
    """Immutable 4-component instantaneous mechanical power decomposition."""

    control_W: float
    drift_rigid_W: float
    shaft_elastic_W: float
    gravity_W: float

    @property
    def sum_W(self) -> float:
        """Total instantaneous mechanical power across all four components."""
        return _canonicalize_float(
            self.control_W + self.drift_rigid_W + self.shaft_elastic_W + self.gravity_W
        )

    @property
    def ztcf_drift_W(self) -> float:
        """Zero-torque counterfactual drift power including elastic preload and gravity."""
        return _canonicalize_float(self.drift_rigid_W + self.shaft_elastic_W + self.gravity_W)


@dataclass(frozen=True)
class InstantaneousLedgerPartitionReceipt:
    """Frozen, hashed receipt for a validated instantaneous ledger partition."""

    components: CanonicalPowerComponents
    zvcf_control_W: float
    ztcf_drift_W: float
    total_W: float
    closure_residual_W: float
    closure_tol_W: float
    contact_convention: str
    switch_time_s: float
    initial_preload_J: float
    zvcf_excludes_preload: bool
    additive_stacking_allowed: bool
    claims_muscle_intent: bool
    receipt_sha256: str

    def to_canonical_dict(self) -> dict[str, object]:
        """Return a deterministic JSON-serializable dictionary representation."""
        return {
            "additive_stacking_allowed": self.additive_stacking_allowed,
            "claims_muscle_intent": self.claims_muscle_intent,
            "closure_residual_W": self.closure_residual_W,
            "closure_tol_W": self.closure_tol_W,
            "components": {
                "control_W": self.components.control_W,
                "drift_rigid_W": self.components.drift_rigid_W,
                "gravity_W": self.components.gravity_W,
                "shaft_elastic_W": self.components.shaft_elastic_W,
            },
            "contact_convention": self.contact_convention,
            "initial_preload_J": self.initial_preload_J,
            "switch_time_s": self.switch_time_s,
            "total_W": self.total_W,
            "ztcf_drift_W": self.ztcf_drift_W,
            "zvcf_control_W": self.zvcf_control_W,
            "zvcf_excludes_preload": self.zvcf_excludes_preload,
        }


def _ensure_receipt_postconditions(receipt: InstantaneousLedgerPartitionReceipt) -> None:
    """Verify ENS-01 postconditions on all emitted floats and receipt digest."""
    numeric_fields = (
        receipt.components.control_W,
        receipt.components.drift_rigid_W,
        receipt.components.shaft_elastic_W,
        receipt.components.gravity_W,
        receipt.zvcf_control_W,
        receipt.ztcf_drift_W,
        receipt.total_W,
        receipt.closure_residual_W,
        receipt.closure_tol_W,
        receipt.switch_time_s,
        receipt.initial_preload_J,
    )
    for val in numeric_fields:
        if not math.isfinite(val):
            raise LedgerPartitionContractError(f"Non-finite emitted float: {val!r}")
        if val == 0.0 and math.copysign(1.0, val) < 0.0:
            raise LedgerPartitionContractError("Emitted -0.0 failed canonicalization")
    if len(receipt.receipt_sha256) != 64:
        raise LedgerPartitionContractError("Invalid receipt_sha256 length")


def _validate_payload_preamble(payload: Mapping[str, object]) -> str:
    """Validate mapping type, required keys, epistemic guards, and contact convention."""
    if not isinstance(payload, Mapping):
        raise LedgerPartitionContractError("payload must be a Mapping[str, object]")

    for key in _REQUIRED_KEYS:
        if key not in payload:
            raise LedgerPartitionContractError(f"Missing required field: {key}")

    forbidden_present = FORBIDDEN_STACKING_KEYS.intersection(payload.keys())
    if forbidden_present:
        raise EpistemicGuardError(
            f"Forbidden stacked-rollout keys present: {sorted(forbidden_present)}"
        )
    if payload["additive_stacking_allowed"] is not False:
        raise EpistemicGuardError("additive_stacking_allowed must be False")
    if payload["claims_muscle_intent"] is not False:
        raise EpistemicGuardError("claims_muscle_intent must be False")

    contact_convention = payload["contact_convention"]
    if (
        not isinstance(contact_convention, str)
        or contact_convention not in VALID_CONTACT_CONVENTIONS
    ):
        raise LedgerPartitionContractError(
            f"contact_convention must be one of {sorted(VALID_CONTACT_CONVENTIONS)}"
        )
    return contact_convention


def partition_instantaneous_ledger(
    payload: Mapping[str, object],
    *,
    closure_tol_W: float = DEFAULT_CLOSURE_TOL_W,
) -> InstantaneousLedgerPartitionReceipt:
    """Validate and partition an instantaneous mechanical power ledger payload."""
    contact_convention = _validate_payload_preamble(payload)
    tol_W = _validate_finite_float(closure_tol_W, "closure_tol_W", strictly_positive=True)

    control_W = _require_finite_float(payload, "control_W")
    drift_rigid_W = _require_finite_float(payload, "drift_rigid_W")
    shaft_elastic_W = _require_finite_float(payload, "shaft_elastic_W")
    gravity_W = _require_finite_float(payload, "gravity_W")
    total_W = _require_finite_float(payload, "total_W")
    zvcf_power_W = _require_finite_float(payload, "zvcf_power_W")
    switch_time_s = _require_finite_float(payload, "switch_time_s", min_value=0.0)
    initial_preload_J = _require_finite_float(payload, "initial_preload_J", min_value=0.0)

    if payload["zvcf_excludes_preload"] is not True:
        raise PreloadIsolationError("zvcf_excludes_preload must be strictly True")
    if abs(zvcf_power_W - control_W) > tol_W:
        raise PreloadIsolationError(
            f"ZVCF power {zvcf_power_W!r} deviates from control_W {control_W!r} beyond {tol_W!r}"
        )

    components = CanonicalPowerComponents(
        control_W=control_W,
        drift_rigid_W=drift_rigid_W,
        shaft_elastic_W=shaft_elastic_W,
        gravity_W=gravity_W,
    )
    sum_W = components.sum_W
    closure_residual_W = _canonicalize_float(abs(total_W - sum_W))
    if closure_residual_W > tol_W:
        raise PowerClosureError(
            f"Power closure residual {closure_residual_W!r} exceeds tolerance {tol_W!r}"
        )

    canonical_body: dict[str, object] = {
        "additive_stacking_allowed": False,
        "claims_muscle_intent": False,
        "closure_residual_W": closure_residual_W,
        "closure_tol_W": tol_W,
        "components": {
            "control_W": components.control_W,
            "drift_rigid_W": components.drift_rigid_W,
            "gravity_W": components.gravity_W,
            "shaft_elastic_W": components.shaft_elastic_W,
        },
        "contact_convention": contact_convention,
        "initial_preload_J": initial_preload_J,
        "switch_time_s": switch_time_s,
        "total_W": total_W,
        "ztcf_drift_W": components.ztcf_drift_W,
        "zvcf_control_W": control_W,
        "zvcf_excludes_preload": True,
    }
    receipt_sha256 = _canonical_sha256(canonical_body)

    receipt = InstantaneousLedgerPartitionReceipt(
        components=components,
        zvcf_control_W=control_W,
        ztcf_drift_W=components.ztcf_drift_W,
        total_W=total_W,
        closure_residual_W=closure_residual_W,
        closure_tol_W=tol_W,
        contact_convention=contact_convention,
        switch_time_s=switch_time_s,
        initial_preload_J=initial_preload_J,
        zvcf_excludes_preload=True,
        additive_stacking_allowed=False,
        claims_muscle_intent=False,
        receipt_sha256=receipt_sha256,
    )
    _ensure_receipt_postconditions(receipt)
    return receipt
