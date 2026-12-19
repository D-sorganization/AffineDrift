"""WP-2 counterfactual physics audit gate for #5923 (C02-27, CG-03, PR #5922 hold-lock)."""

from __future__ import annotations

import dataclasses
import hashlib
import json
import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

SCHEMA_VERSION = "affinedrift.tgm-counterfactual-physics-receipt/v1"
REQUIRED_HOLD_LABELS: frozenset[str] = frozenset({"do-not-merge", "needs-owner"})
REQUIRED_EXTERNAL_IMPULSE_SOURCES: frozenset[str] = frozenset({"grip", "gravity"})
_HELD_PR_NUMBER = 5922
_ISSUE_NUMBER = 5923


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


@dataclass(frozen=True)
class HoldLockStatus:
    """Verified hold-lock status for draft PR #5922."""

    pr_number: int
    draft: bool
    auto_merge_enabled: bool
    labels: tuple[str, ...]
    locked: bool


@dataclass(frozen=True)
class ZeroCoupleAuditResult:
    """Classification result for a C02-27 zero-wrist-couple counterfactual run."""

    claim_id: str
    verdict: str
    hits_same_target: bool
    wrist_couple_necessary: bool
    target_residual: float
    max_abs_wrist_couple_nm: float
    unfalsifiable_feel_only: bool


@dataclass(frozen=True)
class InertialImpulseAuditResult:
    """Conservation and proxy-rejection result for a CG-03 angular-impulse run."""

    claim_id: str
    reference_point_id: str
    impulse_sources: tuple[str, ...]
    impulse_residual_nms: float
    conserved: bool
    segment_peak_proxy_rejected: bool
    non_identifiable_proxy: bool


@dataclass(frozen=True)
class TgmCounterfactualPhysicsReceiptV1:
    """Immutable SHA-256 receipt for the WP-2 counterfactual physics audit gate."""

    schema_version: str
    issue_number: int
    hold_lock: HoldLockStatus
    c02_27: ZeroCoupleAuditResult
    cg_03: InertialImpulseAuditResult
    passed: bool
    receipt_sha256: str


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


def _canonical_sha256(payload: Mapping[str, object]) -> str:
    """Return lowercase 64-hex SHA-256 of canonical JSON with NaN/Inf forbidden."""
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def audit_pr_hold_lock(pr_meta: Mapping[str, object]) -> HoldLockStatus:
    """Verify that PR #5922 remains draft, disarmed, and hold-labeled."""
    _require(isinstance(pr_meta, Mapping), HoldLockViolationError, "pr_meta must be a mapping")
    pr_number = pr_meta.get("pr_number")
    _require(
        type(pr_number) is int and pr_number == _HELD_PR_NUMBER,
        HoldLockViolationError,
        f"pr_number must be int {_HELD_PR_NUMBER}",
    )
    _require(
        pr_meta.get("draft") is True,
        HoldLockViolationError,
        "PR #5922 must remain draft=True",
    )
    _require(
        pr_meta.get("auto_merge_enabled") is False,
        HoldLockViolationError,
        "PR #5922 must remain auto_merge_enabled=False",
    )
    raw_labels = pr_meta.get("labels")
    if not isinstance(raw_labels, Sequence) or isinstance(raw_labels, (str, bytes, bytearray)):
        raise HoldLockViolationError("labels must be a sequence of non-empty strings")
    labels: list[str] = []
    for label in raw_labels:
        if not isinstance(label, str) or not label.strip():
            raise HoldLockViolationError("all labels must be non-empty strings")
        labels.append(label)
    label_set = set(labels)
    _require(
        REQUIRED_HOLD_LABELS <= label_set,
        HoldLockViolationError,
        "PR #5922 must carry do-not-merge and needs-owner labels",
    )
    return HoldLockStatus(
        pr_number=_HELD_PR_NUMBER,
        draft=True,
        auto_merge_enabled=False,
        labels=tuple(sorted(label_set)),
        locked=True,
    )


def evaluate_c02_27_zero_couple(
    baseline_target: float,
    counterfactual_target: float,
    wrist_couple_series_nm: Sequence[float],
    *,
    observable_prediction: str | None,
    feasible: bool = True,
    atol: float = 1e-9,
    rtol: float = 1e-9,
    couple_atol_nm: float = 1e-12,
    claim_id: str = "C02-27",
) -> ZeroCoupleAuditResult:
    """Classify a C02-27 zero-wrist-couple counterfactual run."""
    base_val = canonicalize_finite_float(baseline_target, name="baseline_target")
    cf_val = canonicalize_finite_float(counterfactual_target, name="counterfactual_target")
    tol_atol = canonicalize_finite_float(atol, name="atol")
    tol_rtol = canonicalize_finite_float(rtol, name="rtol")
    tol_couple = canonicalize_finite_float(couple_atol_nm, name="couple_atol_nm")
    _require(
        tol_atol >= 0.0 and tol_rtol >= 0.0 and tol_atol + tol_rtol > 0.0,
        PreCoercionNumericError,
        "invalid atol/rtol",
    )
    _require(tol_couple >= 0.0, PreCoercionNumericError, "couple_atol_nm must be >= 0.0")
    _require(type(feasible) is bool, CounterfactualClassificationError, "feasible must be bool")
    _require(
        isinstance(claim_id, str) and bool(claim_id.strip()),
        CounterfactualClassificationError,
        "claim_id must be a non-empty string",
    )
    _require(
        observable_prediction is None or isinstance(observable_prediction, str),
        CounterfactualClassificationError,
        "observable_prediction must be str or None",
    )
    _require(
        isinstance(wrist_couple_series_nm, Sequence)
        and not isinstance(wrist_couple_series_nm, (str, bytes, bytearray))
        and len(wrist_couple_series_nm) > 0,
        CounterfactualClassificationError,
        "wrist_couple_series_nm must be a non-empty sequence",
    )
    couples = [
        canonicalize_finite_float(s, name=f"wrist_couple_series_nm[{i}]")
        for i, s in enumerate(wrist_couple_series_nm)
    ]
    max_abs_couple = canonicalize_finite_float(
        max(abs(s) for s in couples), name="max_abs_wrist_couple_nm"
    )
    target_residual = canonicalize_finite_float(abs(cf_val - base_val), name="target_residual")
    hits_same_target = feasible and (target_residual <= tol_atol + tol_rtol * abs(base_val))
    unfalsifiable = observable_prediction is None or not observable_prediction.strip()
    if unfalsifiable:
        verdict, wrist_couple_necessary = "Unfalsifiable", False
    else:
        _require(
            max_abs_couple <= tol_couple,
            CounterfactualClassificationError,
            f"wrist couple {max_abs_couple} exceeds {tol_couple}",
        )
        if hits_same_target:
            verdict, wrist_couple_necessary = "Contradicted", False
        else:
            verdict, wrist_couple_necessary = "Partly supported", True
    return ZeroCoupleAuditResult(
        claim_id=claim_id.strip(),
        verdict=verdict,
        hits_same_target=hits_same_target,
        wrist_couple_necessary=wrist_couple_necessary,
        target_residual=target_residual,
        max_abs_wrist_couple_nm=max_abs_couple,
        unfalsifiable_feel_only=unfalsifiable,
    )


def evaluate_cg03_angular_impulse(
    reference_point_id: str,
    is_inertial_reference: bool,
    delta_l_o_nms: Sequence[float],
    external_impulses_nms: Mapping[str, Sequence[float]],
    *,
    uses_segment_peak_proxy: bool = False,
    atol_nms: float = 1e-12,
    claim_id: str = "CG-03",
) -> InertialImpulseAuditResult:
    """Verify CG-03 inertial angular-impulse conservation and reject segment-peak proxies."""
    _require(
        isinstance(reference_point_id, str) and bool(reference_point_id.strip()),
        InertialImpulseContractError,
        "reference_point_id must be a non-empty string",
    )
    _require(
        type(is_inertial_reference) is bool and is_inertial_reference is True,
        InertialImpulseContractError,
        "CG-03 requires is_inertial_reference=True",
    )
    _require(
        type(uses_segment_peak_proxy) is bool,
        InertialImpulseContractError,
        "uses_segment_peak_proxy must be bool",
    )
    _require(
        isinstance(claim_id, str) and bool(claim_id.strip()),
        InertialImpulseContractError,
        "claim_id must be a non-empty string",
    )
    tol_nms = canonicalize_finite_float(atol_nms, name="atol_nms")
    _require(tol_nms >= 0.0, PreCoercionNumericError, "atol_nms must be >= 0.0")
    delta_vec = _as_vec3(delta_l_o_nms, name="delta_l_o_nms")
    _require(
        isinstance(external_impulses_nms, Mapping),
        InertialImpulseContractError,
        "external_impulses_nms must be a mapping",
    )
    impulses: dict[str, tuple[float, float, float]] = {}
    for key, vec in external_impulses_nms.items():
        _require(
            isinstance(key, str) and bool(key.strip()),
            InertialImpulseContractError,
            "impulse source keys must be non-empty strings",
        )
        impulses[key.strip()] = _as_vec3(vec, name=f"external_impulses_nms[{key!r}]")
    _require(
        REQUIRED_EXTERNAL_IMPULSE_SOURCES <= set(impulses.keys()),
        InertialImpulseContractError,
        "external_impulses_nms must include grip and gravity",
    )
    total = [sum(v[i] for v in impulses.values()) for i in range(3)]
    impulse_residual = canonicalize_finite_float(
        math.sqrt(sum((delta_vec[i] - total[i]) ** 2 for i in range(3))),
        name="impulse_residual_nms",
    )
    return InertialImpulseAuditResult(
        claim_id=claim_id.strip(),
        reference_point_id=reference_point_id.strip(),
        impulse_sources=tuple(sorted(impulses.keys())),
        impulse_residual_nms=impulse_residual,
        conserved=impulse_residual <= tol_nms,
        segment_peak_proxy_rejected=uses_segment_peak_proxy,
        non_identifiable_proxy=uses_segment_peak_proxy,
    )


def audit_counterfactual_physics_gate(
    pr_meta: Mapping[str, object],
    c02_27: ZeroCoupleAuditResult,
    cg_03: InertialImpulseAuditResult,
) -> TgmCounterfactualPhysicsReceiptV1:
    """Assemble the frozen SHA-256 receipt for the WP-2 counterfactual physics gate."""
    hold_lock = audit_pr_hold_lock(pr_meta)
    _require(
        isinstance(c02_27, ZeroCoupleAuditResult),
        CounterfactualPhysicsError,
        "c02_27 must be a ZeroCoupleAuditResult",
    )
    _require(
        isinstance(cg_03, InertialImpulseAuditResult),
        CounterfactualPhysicsError,
        "cg_03 must be an InertialImpulseAuditResult",
    )
    passed = hold_lock.locked and cg_03.conserved and not cg_03.non_identifiable_proxy
    payload: dict[str, object] = {
        "schema_version": SCHEMA_VERSION,
        "issue_number": _ISSUE_NUMBER,
        "hold_lock": dataclasses.asdict(hold_lock),
        "c02_27": dataclasses.asdict(c02_27),
        "cg_03": dataclasses.asdict(cg_03),
        "passed": passed,
    }
    return TgmCounterfactualPhysicsReceiptV1(
        schema_version=SCHEMA_VERSION,
        issue_number=_ISSUE_NUMBER,
        hold_lock=hold_lock,
        c02_27=c02_27,
        cg_03=cg_03,
        passed=passed,
        receipt_sha256=_canonical_sha256(payload),
    )
