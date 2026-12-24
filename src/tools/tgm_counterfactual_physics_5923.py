"""WP-2 counterfactual physics audit gate for #5923 (C02-27, CG-03, PR #5922 hold-lock)."""

from __future__ import annotations

import dataclasses
import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from src.tools.tgm_counterfactual_physics_5923_guards import (
    CounterfactualClassificationError,
    CounterfactualPhysicsError,
    HoldLockViolationError,
    InertialImpulseContractError,
    PreCoercionNumericError,
    _as_vec3,
    _canonical_sha256,
    _require,
    _require_bool_flag,
    _require_bounded_tolerance,
    _require_canonical_float,
    _require_canonical_vec,
    _require_nonneg_finite,
    _require_stripped_id,
    _sum_impulses,
    _vec3_norm,
    canonicalize_finite_float,
)

SCHEMA_VERSION = "affinedrift.tgm-counterfactual-physics-receipt/v1"
REQUIRED_HOLD_LABELS: frozenset[str] = frozenset({"do-not-merge", "needs-owner"})
REQUIRED_EXTERNAL_IMPULSE_SOURCES: frozenset[str] = frozenset({"grip", "gravity"})
# Only real external angular impulses about the inertial point O may close the
# CG-03 balance; fictitious (frame) terms such as centrifugal sources are refused.
ALLOWED_EXTERNAL_IMPULSE_SOURCES: frozenset[str] = frozenset({"grip", "gravity", "aero"})
# Tolerance caps: a forged or careless tolerance cannot widen a gate verdict.
MAX_RELATIVE_TOLERANCE = 1e-3
MAX_TARGET_ATOL = 1e-3
MAX_COUPLE_ATOL_NM = 1e-6
MAX_IMPULSE_ATOL_NMS = 1e-6
_HELD_PR_NUMBER = 5922
_ISSUE_NUMBER = 5923
_C02_VERDICTS: frozenset[str] = frozenset({"Contradicted", "Partly supported", "Unfalsifiable"})


@dataclass(frozen=True)
class HoldLockStatus:
    """Verified hold-lock status for draft PR #5922."""

    pr_number: int
    draft: bool
    auto_merge_enabled: bool
    labels: tuple[str, ...]
    locked: bool

    def __post_init__(self) -> None:
        """Fail fast on any forged hold-lock field."""
        _validate_hold_lock_record(self)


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
    feasible: bool
    baseline_target_abs: float
    target_atol: float
    target_rtol: float
    couple_atol_nm: float
    # Raw evaluator inputs that bind the derived scales; a record without them is refused.
    baseline_target: float | None = None
    counterfactual_target: float | None = None
    wrist_couple_series_nm: tuple[float, ...] | None = None

    def __post_init__(self) -> None:
        """Fail fast on forged or internally inconsistent C02-27 records."""
        _validate_zero_couple_record(self)


@dataclass(frozen=True)
class InertialImpulseAuditResult:
    """Conservation and proxy-rejection result for a CG-03 angular-impulse run."""

    claim_id: str
    reference_point_id: str
    impulse_sources: tuple[str, ...]
    impulse_residual_nms: float
    conservation_atol_nms: float
    conservation_rtol: float
    impulse_norm_nms: float
    conserved: bool
    segment_peak_proxy_rejected: bool
    non_identifiable_proxy: bool
    # Raw evaluator inputs that bind residual and norm; a record without them is refused.
    delta_l_o_nms: tuple[float, float, float] | None = None
    external_impulse_vectors_nms: tuple[tuple[float, float, float], ...] | None = None

    def __post_init__(self) -> None:
        """Fail fast on forged or internally inconsistent CG-03 records."""
        _validate_cg03_record(self)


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

    def __post_init__(self) -> None:
        """Fail fast when passed or receipt_sha256 do not match the record inputs."""
        _validate_receipt_record(self)


def _validate_hold_lock_record(record: HoldLockStatus) -> None:
    """Enforce the canonical PR #5922 hold-lock invariants on a record."""
    _require(
        type(record.pr_number) is int and record.pr_number == _HELD_PR_NUMBER,
        HoldLockViolationError,
        f"pr_number must be int {_HELD_PR_NUMBER}",
    )
    _require_bool_flag(record.draft, name="draft", exc_cls=HoldLockViolationError)
    _require_bool_flag(
        record.auto_merge_enabled, name="auto_merge_enabled", exc_cls=HoldLockViolationError
    )
    _require_bool_flag(record.locked, name="locked", exc_cls=HoldLockViolationError)
    _require(record.draft is True, HoldLockViolationError, "draft must be True")
    _require(
        record.auto_merge_enabled is False,
        HoldLockViolationError,
        "auto_merge_enabled must be False",
    )
    _require(record.locked is True, HoldLockViolationError, "locked must be True")
    _require(isinstance(record.labels, tuple), HoldLockViolationError, "labels must be a tuple")
    for label in record.labels:
        _require(
            isinstance(label, str) and bool(label.strip()),
            HoldLockViolationError,
            "all labels must be non-empty strings",
        )
    _require(
        REQUIRED_HOLD_LABELS <= set(record.labels),
        HoldLockViolationError,
        "labels must carry do-not-merge and needs-owner",
    )


def _validate_zero_couple_fields(record: ZeroCoupleAuditResult) -> None:
    """Validate C02-27 field types, domains, and tolerance invariants."""
    exc_cls = CounterfactualClassificationError
    _require_stripped_id(record.claim_id, name="claim_id", exc_cls=exc_cls)
    _require(
        record.verdict in _C02_VERDICTS,
        exc_cls,
        f"verdict must be one of {sorted(_C02_VERDICTS)}",
    )
    for flag_name, flag_val in (
        ("hits_same_target", record.hits_same_target),
        ("wrist_couple_necessary", record.wrist_couple_necessary),
        ("unfalsifiable_feel_only", record.unfalsifiable_feel_only),
        ("feasible", record.feasible),
    ):
        _require_bool_flag(flag_val, name=flag_name, exc_cls=exc_cls)
    for num_name, num_val in (
        ("target_residual", record.target_residual),
        ("max_abs_wrist_couple_nm", record.max_abs_wrist_couple_nm),
        ("baseline_target_abs", record.baseline_target_abs),
    ):
        _require_nonneg_finite(num_val, name=num_name, exc_cls=exc_cls)
    for tol_name, tol_val, cap in (
        ("target_atol", record.target_atol, MAX_TARGET_ATOL),
        ("target_rtol", record.target_rtol, MAX_RELATIVE_TOLERANCE),
        ("couple_atol_nm", record.couple_atol_nm, MAX_COUPLE_ATOL_NM),
    ):
        _require_bounded_tolerance(tol_val, name=tol_name, cap=cap, exc_cls=exc_cls)
    _require_canonical_float(record.baseline_target, name="baseline_target", exc_cls=exc_cls)
    _require_canonical_float(
        record.counterfactual_target, name="counterfactual_target", exc_cls=exc_cls
    )
    _require_canonical_vec(
        record.wrist_couple_series_nm, name="wrist_couple_series_nm", length=None, exc_cls=exc_cls
    )
    _require(
        record.target_atol + record.target_rtol > 0.0,
        exc_cls,
        "target_atol + target_rtol must be > 0.0",
    )


def _c02_derived_numbers(
    baseline_target: float, counterfactual_target: float, couples: Sequence[float]
) -> tuple[float, float, float]:
    """Return (target_residual, baseline_target_abs, max_abs_wrist_couple_nm)."""
    return (
        canonicalize_finite_float(
            abs(counterfactual_target - baseline_target), name="target_residual"
        ),
        canonicalize_finite_float(abs(baseline_target), name="baseline_target_abs"),
        canonicalize_finite_float(max(abs(c) for c in couples), name="max_abs_wrist_couple_nm"),
    )


def _classify_c02_outcome(unfalsifiable: bool, hits_same_target: bool) -> tuple[str, bool]:
    """Return (verdict, wrist_couple_necessary) from C02-27 classification flags."""
    if unfalsifiable:
        return "Unfalsifiable", False
    if hits_same_target:
        return "Contradicted", False
    return "Partly supported", True


def _c02_recomputed_outcome(record: ZeroCoupleAuditResult) -> tuple[bool, str, bool]:
    """Recompute hits_same_target, verdict, and wrist_couple_necessary from inputs."""
    hits = record.feasible and (
        record.target_residual
        <= record.target_atol + record.target_rtol * record.baseline_target_abs
    )
    verdict, necessary = _classify_c02_outcome(record.unfalsifiable_feel_only, hits)
    return hits, verdict, necessary


def _validate_zero_couple_record(record: ZeroCoupleAuditResult) -> None:
    """Enforce C02-27 domain, couple-bound, and verdict-recompute invariants."""
    exc_cls = CounterfactualClassificationError
    base, cf, series = (
        record.baseline_target,
        record.counterfactual_target,
        record.wrist_couple_series_nm,
    )
    if base is None or cf is None or series is None:
        raise exc_cls(
            "baseline_target, counterfactual_target and wrist_couple_series_nm are required "
            "so the stored residual, baseline scale and couple bind to evaluator inputs"
        )
    _validate_zero_couple_fields(record)
    _require(
        (record.target_residual, record.baseline_target_abs, record.max_abs_wrist_couple_nm)
        == _c02_derived_numbers(base, cf, series),
        exc_cls,
        "target_residual, baseline_target_abs and max_abs_wrist_couple_nm must match the "
        "values recomputed from the raw targets and wrist-couple series",
    )
    # The zero-couple counterfactual is only a counterfactual when the couple is zero,
    # whether or not the cue predicts an observable (Unfalsifiable included).
    _require(
        record.max_abs_wrist_couple_nm <= record.couple_atol_nm,
        exc_cls,
        "max_abs_wrist_couple_nm exceeds couple_atol_nm",
    )
    expected_hits, expected_verdict, expected_necessary = _c02_recomputed_outcome(record)
    _require(
        record.hits_same_target is expected_hits,
        exc_cls,
        "hits_same_target must match the recomputed tolerance verdict",
    )
    _require(
        record.verdict == expected_verdict,
        exc_cls,
        "verdict must match the recomputed C02-27 outcome",
    )
    _require(
        record.wrist_couple_necessary is expected_necessary,
        exc_cls,
        "wrist_couple_necessary must match the recomputed C02-27 outcome",
    )


def _cg03_conservation_verdict(record: InertialImpulseAuditResult) -> bool:
    """Recompute the conservation verdict from the stored tolerance inputs."""
    return (
        record.impulse_residual_nms
        <= record.conservation_atol_nms + record.conservation_rtol * record.impulse_norm_nms
    )


def _validate_cg03_record(record: InertialImpulseAuditResult) -> None:
    """Enforce CG-03 domain, source, and conservation-recompute invariants."""
    exc_cls = InertialImpulseContractError
    _require_stripped_id(record.claim_id, name="claim_id", exc_cls=exc_cls)
    _require_stripped_id(record.reference_point_id, name="reference_point_id", exc_cls=exc_cls)
    _require(
        isinstance(record.impulse_sources, tuple),
        exc_cls,
        "impulse_sources must be a tuple",
    )
    for source in record.impulse_sources:
        _require_stripped_id(source, name="impulse_sources entry", exc_cls=exc_cls)
    _require_allowed_sources(record.impulse_sources)
    _require(
        record.impulse_sources == tuple(sorted(set(record.impulse_sources))),
        exc_cls,
        "impulse_sources must be sorted and unique",
    )
    delta, vectors = record.delta_l_o_nms, record.external_impulse_vectors_nms
    if delta is None or vectors is None:
        raise exc_cls(
            "delta_l_o_nms and external_impulse_vectors_nms are required so the stored "
            "residual and norm bind to evaluator inputs"
        )
    _require_canonical_vec(delta, name="delta_l_o_nms", length=3, exc_cls=exc_cls)
    _require(
        isinstance(vectors, tuple) and len(vectors) == len(record.impulse_sources),
        exc_cls,
        "external_impulse_vectors_nms must be a tuple aligned with impulse_sources",
    )
    for source, vec in zip(record.impulse_sources, vectors, strict=True):
        _require_canonical_vec(
            vec, name=f"external_impulse_vectors_nms[{source!r}]", length=3, exc_cls=exc_cls
        )
    _require_nonneg_finite(
        record.impulse_residual_nms, name="impulse_residual_nms", exc_cls=exc_cls
    )
    _require_bounded_tolerance(
        record.conservation_atol_nms,
        name="conservation_atol_nms",
        cap=MAX_IMPULSE_ATOL_NMS,
        exc_cls=exc_cls,
    )
    _require_bounded_tolerance(
        record.conservation_rtol,
        name="conservation_rtol",
        cap=MAX_RELATIVE_TOLERANCE,
        exc_cls=exc_cls,
    )
    _require_nonneg_finite(record.impulse_norm_nms, name="impulse_norm_nms", exc_cls=exc_cls)
    _require(
        (record.impulse_residual_nms, record.impulse_norm_nms)
        == _cg03_residual_and_norm(delta, vectors),
        exc_cls,
        "impulse_residual_nms and impulse_norm_nms must match the values recomputed from "
        "delta_l_o_nms and external_impulse_vectors_nms",
    )
    _require(
        record.conservation_atol_nms + record.conservation_rtol > 0.0,
        exc_cls,
        "conservation_atol_nms + conservation_rtol must be > 0.0",
    )
    _require_bool_flag(record.conserved, name="conserved", exc_cls=exc_cls)
    _require_bool_flag(
        record.segment_peak_proxy_rejected, name="segment_peak_proxy_rejected", exc_cls=exc_cls
    )
    _require_bool_flag(
        record.non_identifiable_proxy, name="non_identifiable_proxy", exc_cls=exc_cls
    )
    _require(
        record.segment_peak_proxy_rejected is record.non_identifiable_proxy,
        exc_cls,
        "segment_peak_proxy_rejected must equal non_identifiable_proxy",
    )
    recomputed = _cg03_conservation_verdict(record)
    _require(
        record.conserved is recomputed,
        exc_cls,
        "conserved must match the recomputed tolerance verdict",
    )


def _receipt_payload(
    hold_lock: HoldLockStatus,
    c02_27: ZeroCoupleAuditResult,
    cg_03: InertialImpulseAuditResult,
    passed: bool,
) -> dict[str, object]:
    """Return the canonical receipt payload for digest computation."""
    return {
        "schema_version": SCHEMA_VERSION,
        "issue_number": _ISSUE_NUMBER,
        "hold_lock": dataclasses.asdict(hold_lock),
        "c02_27": dataclasses.asdict(c02_27),
        "cg_03": dataclasses.asdict(cg_03),
        "passed": passed,
    }


def _derived_passed(hold_lock: HoldLockStatus, cg_03: InertialImpulseAuditResult) -> bool:
    """Recompute the gate verdict from the record inputs.

    C02-27 is a classification, not a gate criterion, so its verdict is
    intentionally excluded here (it is still validated and hashed).
    """
    return hold_lock.locked and cg_03.conserved and not cg_03.non_identifiable_proxy


def _validate_receipt_record(record: TgmCounterfactualPhysicsReceiptV1) -> None:
    """Recompute passed and receipt_sha256 from the record inputs."""
    exc_cls = CounterfactualPhysicsError
    _require(record.schema_version == SCHEMA_VERSION, exc_cls, "schema_version mismatch")
    _require(
        type(record.issue_number) is int and record.issue_number == _ISSUE_NUMBER,
        exc_cls,
        "issue_number mismatch",
    )
    _require(
        isinstance(record.hold_lock, HoldLockStatus),
        exc_cls,
        "hold_lock must be a HoldLockStatus",
    )
    _require(
        isinstance(record.c02_27, ZeroCoupleAuditResult),
        exc_cls,
        "c02_27 must be a ZeroCoupleAuditResult",
    )
    _require(
        isinstance(record.cg_03, InertialImpulseAuditResult),
        exc_cls,
        "cg_03 must be an InertialImpulseAuditResult",
    )
    _require(type(record.passed) is bool, exc_cls, "passed must be a bool")
    expected_passed = _derived_passed(record.hold_lock, record.cg_03)
    _require(
        record.passed is expected_passed,
        exc_cls,
        "passed must match the recomputed gate verdict",
    )
    expected_digest = _canonical_sha256(
        _receipt_payload(record.hold_lock, record.c02_27, record.cg_03, record.passed)
    )
    _require(record.receipt_sha256 == expected_digest, exc_cls, "receipt_sha256 mismatch")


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


def _validate_c02_tolerances(
    atol: float, rtol: float, couple_atol_nm: float
) -> tuple[float, float, float]:
    """Validate C02-27 tolerances: finite, non-negative, and strictly positive in sum."""
    tol_atol = canonicalize_finite_float(atol, name="atol")
    tol_rtol = canonicalize_finite_float(rtol, name="rtol")
    tol_couple = canonicalize_finite_float(couple_atol_nm, name="couple_atol_nm")
    _require(
        tol_atol >= 0.0 and tol_rtol >= 0.0 and tol_atol + tol_rtol > 0.0,
        PreCoercionNumericError,
        "invalid atol/rtol",
    )
    _require(tol_couple >= 0.0, PreCoercionNumericError, "couple_atol_nm must be >= 0.0")
    _require(tol_atol <= MAX_TARGET_ATOL, PreCoercionNumericError, "atol exceeds cap")
    _require(tol_rtol <= MAX_RELATIVE_TOLERANCE, PreCoercionNumericError, "rtol exceeds cap")
    _require(
        tol_couple <= MAX_COUPLE_ATOL_NM, PreCoercionNumericError, "couple_atol_nm exceeds cap"
    )
    return tol_atol, tol_rtol, tol_couple


def _validate_c02_metadata(
    observable_prediction: str | None, feasible: bool, claim_id: str
) -> tuple[bool, str, str | None]:
    """Validate C02-27 bool/string metadata before numeric work."""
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
    return feasible, claim_id.strip(), observable_prediction


def _normalize_couple_series(wrist_couple_series_nm: Sequence[float]) -> tuple[float, ...]:
    """Validate the wrist-couple series is a non-empty finite numeric sequence."""
    _require(
        isinstance(wrist_couple_series_nm, Sequence)
        and not isinstance(wrist_couple_series_nm, (str, bytes, bytearray))
        and len(wrist_couple_series_nm) > 0,
        CounterfactualClassificationError,
        "wrist_couple_series_nm must be a non-empty sequence",
    )
    return tuple(
        canonicalize_finite_float(s, name=f"wrist_couple_series_nm[{i}]")
        for i, s in enumerate(wrist_couple_series_nm)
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
    tol_atol, tol_rtol, tol_couple = _validate_c02_tolerances(atol, rtol, couple_atol_nm)
    feasible_checked, claim_checked, observable_checked = _validate_c02_metadata(
        observable_prediction, feasible, claim_id
    )
    couples = _normalize_couple_series(wrist_couple_series_nm)
    target_residual, base_abs, max_abs_couple = _c02_derived_numbers(base_val, cf_val, couples)
    hits_same_target = feasible_checked and (target_residual <= tol_atol + tol_rtol * base_abs)
    unfalsifiable = observable_checked is None or not observable_checked.strip()
    _require(
        max_abs_couple <= tol_couple,
        CounterfactualClassificationError,
        f"wrist couple {max_abs_couple} exceeds {tol_couple}",
    )
    verdict, wrist_couple_necessary = _classify_c02_outcome(unfalsifiable, hits_same_target)
    return ZeroCoupleAuditResult(
        claim_id=claim_checked,
        verdict=verdict,
        baseline_target=base_val,
        counterfactual_target=cf_val,
        wrist_couple_series_nm=couples,
        hits_same_target=hits_same_target,
        wrist_couple_necessary=wrist_couple_necessary,
        target_residual=target_residual,
        max_abs_wrist_couple_nm=max_abs_couple,
        unfalsifiable_feel_only=unfalsifiable,
        feasible=feasible_checked,
        baseline_target_abs=base_abs,
        target_atol=tol_atol,
        target_rtol=tol_rtol,
        couple_atol_nm=tol_couple,
    )


def _validate_cg03_flags(
    reference_point_id: str,
    is_inertial_reference: bool,
    uses_segment_peak_proxy: bool,
    claim_id: str,
) -> None:
    """Validate CG-03 string and bool preconditions before numeric work."""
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


def _validate_cg03_tolerances(atol_nms: float, rtol: float) -> tuple[float, float]:
    """Validate non-negative CG-03 tolerances with a strictly positive sum."""
    tol_atol = canonicalize_finite_float(atol_nms, name="atol_nms")
    tol_rtol = canonicalize_finite_float(rtol, name="rtol")
    _require(tol_atol >= 0.0, PreCoercionNumericError, "atol_nms must be >= 0.0")
    _require(tol_rtol >= 0.0, PreCoercionNumericError, "rtol must be >= 0.0")
    _require(
        tol_atol + tol_rtol > 0.0,
        PreCoercionNumericError,
        "atol_nms + rtol must be > 0.0",
    )
    _require(tol_atol <= MAX_IMPULSE_ATOL_NMS, PreCoercionNumericError, "atol_nms exceeds cap")
    _require(tol_rtol <= MAX_RELATIVE_TOLERANCE, PreCoercionNumericError, "rtol exceeds cap")
    return tol_atol, tol_rtol


def _require_allowed_sources(sources: Iterable[str]) -> None:
    """Require grip and gravity, and refuse any source outside grip/gravity/aero."""
    source_set = set(sources)
    _require(
        REQUIRED_EXTERNAL_IMPULSE_SOURCES <= source_set,
        InertialImpulseContractError,
        "external impulse sources must include grip and gravity",
    )
    _require(
        source_set <= ALLOWED_EXTERNAL_IMPULSE_SOURCES,
        InertialImpulseContractError,
        f"external impulse sources must be a subset of {sorted(ALLOWED_EXTERNAL_IMPULSE_SOURCES)}, "
        f"got {sorted(source_set - ALLOWED_EXTERNAL_IMPULSE_SOURCES)}",
    )


def _normalize_impulse_sources(
    external_impulses_nms: Mapping[str, Sequence[float]],
) -> dict[str, tuple[float, float, float]]:
    """Normalize impulse-source keys, rejecting silent post-strip collisions."""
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
        normalized = key.strip()
        _require(
            normalized not in impulses,
            InertialImpulseContractError,
            f"impulse source key {normalized!r} collides after normalization",
        )
        impulses[normalized] = _as_vec3(vec, name=f"external_impulses_nms[{key!r}]")
    _require_allowed_sources(impulses)
    return impulses


def _cg03_residual_and_norm(
    delta_vec: Sequence[float], vectors: Sequence[Sequence[float]]
) -> tuple[float, float]:
    """Return (impulse_residual_nms, impulse_norm_nms) from the raw CG-03 vectors."""
    total = _sum_impulses(vectors)
    residual = canonicalize_finite_float(
        math.hypot(delta_vec[0] - total[0], delta_vec[1] - total[1], delta_vec[2] - total[2]),
        name="impulse_residual_nms",
    )
    norm = canonicalize_finite_float(
        max(_vec3_norm(delta_vec), _vec3_norm(total)), name="impulse_norm_nms"
    )
    return residual, norm


def evaluate_cg03_angular_impulse(
    reference_point_id: str,
    is_inertial_reference: bool,
    delta_l_o_nms: Sequence[float],
    external_impulses_nms: Mapping[str, Sequence[float]],
    *,
    uses_segment_peak_proxy: bool = False,
    atol_nms: float = 1e-12,
    rtol: float = 1e-9,
    claim_id: str = "CG-03",
) -> InertialImpulseAuditResult:
    """Verify CG-03 inertial angular-impulse conservation and reject segment-peak proxies."""
    _validate_cg03_flags(
        reference_point_id, is_inertial_reference, uses_segment_peak_proxy, claim_id
    )
    tol_atol, tol_rtol = _validate_cg03_tolerances(atol_nms, rtol)
    delta_vec = _as_vec3(delta_l_o_nms, name="delta_l_o_nms")
    impulses = _normalize_impulse_sources(external_impulses_nms)
    sources = tuple(sorted(impulses))
    vectors = tuple(impulses[name] for name in sources)
    impulse_residual, impulse_norm = _cg03_residual_and_norm(delta_vec, vectors)
    return InertialImpulseAuditResult(
        claim_id=claim_id.strip(),
        reference_point_id=reference_point_id.strip(),
        impulse_sources=sources,
        delta_l_o_nms=delta_vec,
        external_impulse_vectors_nms=vectors,
        impulse_residual_nms=impulse_residual,
        conservation_atol_nms=tol_atol,
        conservation_rtol=tol_rtol,
        impulse_norm_nms=impulse_norm,
        conserved=impulse_residual <= tol_atol + tol_rtol * impulse_norm,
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
    passed = _derived_passed(hold_lock, cg_03)
    return TgmCounterfactualPhysicsReceiptV1(
        schema_version=SCHEMA_VERSION,
        issue_number=_ISSUE_NUMBER,
        hold_lock=hold_lock,
        c02_27=c02_27,
        cg_03=cg_03,
        passed=passed,
        receipt_sha256=_canonical_sha256(_receipt_payload(hold_lock, c02_27, cg_03, passed)),
    )
