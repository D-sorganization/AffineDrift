"""Wave 2 verification-batch and draft-promotion gate (Refs #5565)."""

from __future__ import annotations

import hashlib
import json
import math
import numbers
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

import numpy as np

MAX_VERIFICATION_BATCH_SIZE: int = 25

_DRAFT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{2,64}$")
_THREAD_ID_RE = re.compile(r"^th_[0-9a-f]{12}$")
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_VALID_STATUSES = frozenset({"UNVERIFIED", "PANEL_VERIFIED", "HELD", "REJECTED"})


class Wave2GateContractError(ValueError):
    """Base fail-closed contract violation for the Wave 2 verification gate."""


class BatchCapacityError(Wave2GateContractError):
    """Raised when batch size is outside [1, 25] or draft_id values duplicate."""


class MergeMapOrderError(Wave2GateContractError):
    """Raised when merge_map ranks, dependencies, or batch order are invalid."""


class UnverifiedPromotionError(Wave2GateContractError):
    """Raised when promotion is requested for a missing or non-verified draft."""


class HeldReproReceiptError(Wave2GateContractError):
    """Raised when a HELD finding lacks a valid reproducing witness receipt."""


def _require(cond: bool, exc_cls: type[Wave2GateContractError], msg: str) -> None:
    """Raise ``exc_cls(msg)`` when ``cond`` is false (active under -O)."""
    if not cond:
        raise exc_cls(msg)


def _as_finite_float64(value: object, name: str) -> float:
    """Reject bool, np.bool_, complex, NaN, and +/-Inf prior to float64 coercion."""
    if isinstance(value, bool | np.bool_) or not isinstance(value, numbers.Real):
        raise Wave2GateContractError(f"{name} must be a real number, got {value!r}")
    try:
        coerced = float(np.float64(value))
    except OverflowError as exc:
        raise Wave2GateContractError(f"{name} is out of float64 range") from exc
    if not math.isfinite(coerced):
        raise Wave2GateContractError(f"{name} must be finite, got {value!r}")
    return coerced


def _require_draft_id(value: object, name: str = "draft_id") -> str:
    """Validate identifier format against ``^[A-Za-z0-9_-]{2,64}$``."""
    ok = isinstance(value, str) and bool(_DRAFT_ID_RE.fullmatch(value))
    _require(ok, Wave2GateContractError, f"{name} invalid: {value!r}")
    return str(value)


def _validate_draft_fields(
    draft_id: object, status: object, thread_id: object, confidence: object
) -> float:
    """Re-run DraftFinding invariants; return the coerced finite confidence."""
    _require_draft_id(draft_id)
    ok_status = isinstance(status, str) and status in _VALID_STATUSES
    _require(ok_status, Wave2GateContractError, f"bad status: {status!r}")
    if thread_id is not None:
        ok_tid = isinstance(thread_id, str) and bool(_THREAD_ID_RE.fullmatch(thread_id))
        _require(ok_tid, Wave2GateContractError, f"bad thread_id: {thread_id!r}")
    conf = _as_finite_float64(confidence, "confidence_score")
    _require(0.0 <= conf <= 1.0, Wave2GateContractError, f"confidence out of range: {conf!r}")
    return conf


def _validate_draft(draft: DraftFinding) -> None:
    """Fail closed if a (possibly post-construction tampered) draft is invalid."""
    _require(isinstance(draft, DraftFinding), Wave2GateContractError, "expected DraftFinding")
    _validate_draft_fields(
        draft.draft_id, draft.verification_status, draft.panel_thread_id, draft.confidence_score
    )


def _validate_merge_entry_fields(draft_id: object, merge_rank: object, depends_on: object) -> None:
    """Re-run MergeMapEntry invariants: id format, positive int rank, tuple of deps."""
    _require_draft_id(draft_id)
    ok_rank = type(merge_rank) is int and merge_rank >= 1
    _require(ok_rank, Wave2GateContractError, f"merge_rank invalid: {merge_rank!r}")
    _require(isinstance(depends_on, tuple), Wave2GateContractError, "depends_on not tuple")
    for dep in cast(tuple[object, ...], depends_on):
        _require_draft_id(dep, "depends_on")
        _require(dep != draft_id, MergeMapOrderError, f"self-dependency on {dep}")


def _validate_merge_entry(entry: object) -> None:
    """Fail closed if a (possibly post-construction tampered) merge entry is invalid."""
    _require(isinstance(entry, MergeMapEntry), MergeMapOrderError, "expected MergeMapEntry")
    e = cast(MergeMapEntry, entry)
    _validate_merge_entry_fields(e.draft_id, e.merge_rank, e.depends_on)


def _validate_receipt_fields(
    draft_id: object,
    reproduced: object,
    artifact_sha256: object,
    verifier_gate: object,
    observed_residual: object,
    tolerance: object,
) -> tuple[float, float]:
    """Re-run ReproReceipt invariants; return the coerced (observed, tolerance) pair."""
    _require_draft_id(draft_id)
    _require(type(reproduced) is bool, Wave2GateContractError, "reproduced must be bool")
    ok_sha = isinstance(artifact_sha256, str) and bool(_SHA256_RE.fullmatch(artifact_sha256))
    _require(ok_sha, Wave2GateContractError, f"bad sha256: {artifact_sha256!r}")
    ok_gate = isinstance(verifier_gate, str) and bool(verifier_gate.strip())
    _require(ok_gate, Wave2GateContractError, "verifier_gate must be non-empty")
    obs = _as_finite_float64(observed_residual, "observed_residual")
    tol = _as_finite_float64(tolerance, "tolerance")
    _require(tol >= 0.0, Wave2GateContractError, f"tolerance must be >= 0.0: {tol!r}")
    return obs, tol


def _validate_receipt(receipt: ReproReceipt) -> tuple[float, float]:
    """Fail closed if a (possibly post-construction tampered) receipt is invalid."""
    return _validate_receipt_fields(
        receipt.draft_id,
        receipt.reproduced,
        receipt.artifact_sha256,
        receipt.verifier_gate,
        receipt.observed_residual,
        receipt.tolerance,
    )


@dataclass(frozen=True)
class MergeMapEntry:
    """Declared merge-map rank and transitive predecessor dependencies."""

    draft_id: str
    merge_rank: int
    depends_on: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Enforce rank/dependency contract fields at construction time."""
        _validate_merge_entry_fields(self.draft_id, self.merge_rank, self.depends_on)


@dataclass(frozen=True)
class DraftFinding:
    """Immutable finding record entering the Wave 2 verification batch."""

    draft_id: str
    verification_status: str
    panel_thread_id: str | None
    confidence_score: float

    def __post_init__(self) -> None:
        """Validate status, thread id and confidence range, freezing the score."""
        conf = _validate_draft_fields(
            self.draft_id,
            self.verification_status,
            self.panel_thread_id,
            self.confidence_score,
        )
        object.__setattr__(self, "confidence_score", conf)


@dataclass(frozen=True)
class ReproReceipt:
    """Deterministic reproduction witness required to file a HELD finding."""

    draft_id: str
    reproduced: bool
    artifact_sha256: str
    verifier_gate: str
    observed_residual: float
    tolerance: float

    def __post_init__(self) -> None:
        """Validate the witness fields and coerce residuals to finite float64."""
        obs, tol = _validate_receipt(self)
        object.__setattr__(self, "observed_residual", obs)
        object.__setattr__(self, "tolerance", tol)


@dataclass(frozen=True)
class VerificationBatchReport:
    """Validated, immutable Wave 2 verification batch summary."""

    batch_size: int
    ordered_draft_ids: tuple[str, ...]
    verified_draft_ids: tuple[str, ...]
    merge_ranks: tuple[int, ...]
    batch_sha256: str
    drafts: tuple[DraftFinding, ...]

    def draft_with_rank(self, draft_id: str) -> tuple[DraftFinding, int] | None:
        """Return ``(draft, merge_rank)`` for ``draft_id``, or ``None`` if absent."""
        for draft, rank in zip(self.drafts, self.merge_ranks, strict=True):
            if draft.draft_id == draft_id:
                return draft, rank
        return None


@dataclass(frozen=True)
class PromotionAuthorization:
    """Fail-closed authorization receipt for promoting a verified draft."""

    draft_id: str
    promoted: bool
    merge_rank: int
    panel_thread_id: str
    confidence_score: float
    batch_sha256: str


@dataclass(frozen=True)
class HeldIssueAuthorization:
    """Fail-closed authorization receipt for filing a HELD finding issue."""

    draft_id: str
    filing_authorized: bool
    artifact_sha256: str
    verifier_gate: str
    excess_residual: float


def _validate_merge_map(merge_map: Mapping[str, MergeMapEntry]) -> None:
    """Ensure merge_map has unique positive ranks and acyclic rank-ordered deps."""
    _require(isinstance(merge_map, Mapping), MergeMapOrderError, "merge_map must be a Mapping")
    seen_ranks: set[int] = set()
    for key, entry in merge_map.items():
        _validate_merge_entry(entry)
        ok_entry = entry.draft_id == key
        _require(ok_entry, MergeMapOrderError, f"merge_map mismatch for {key!r}")
        _require(entry.merge_rank not in seen_ranks, MergeMapOrderError, "duplicate merge_rank")
        seen_ranks.add(entry.merge_rank)
    for entry in merge_map.values():
        for dep in entry.depends_on:
            _require(dep in merge_map, MergeMapOrderError, f"missing dep {dep!r}")
            ok_dep = merge_map[dep].merge_rank < entry.merge_rank
            _require(ok_dep, MergeMapOrderError, f"dep {dep!r} rank >= {entry.draft_id}")


def _compute_batch_sha256(drafts: tuple[DraftFinding, ...], ranks: tuple[int, ...]) -> str:
    """Compute canonical SHA-256 over ordered drafts and merge ranks."""
    payload = [
        {
            "draft_id": d.draft_id,
            "merge_rank": r,
            "verification_status": d.verification_status,
            "panel_thread_id": d.panel_thread_id,
            "confidence_score": d.confidence_score,
        }
        for d, r in zip(drafts, ranks, strict=True)
    ]
    try:
        encoded = json.dumps(payload, allow_nan=False, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise Wave2GateContractError(f"failed to serialize batch payload: {exc}") from exc
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def validate_verification_batch(
    drafts: Sequence[DraftFinding],
    merge_map: Mapping[str, MergeMapEntry],
) -> VerificationBatchReport:
    """Validate batch capacity, uniqueness, and merge-map rank ordering."""
    _require(
        isinstance(drafts, Sequence) and not isinstance(drafts, str | bytes),
        Wave2GateContractError,
        "drafts must be a Sequence",
    )
    ok_size = 1 <= len(drafts) <= MAX_VERIFICATION_BATCH_SIZE
    _require(ok_size, BatchCapacityError, f"batch size {len(drafts)} outside [1, 25]")
    _validate_merge_map(merge_map)
    seen_ids: set[str] = set()
    ranks: list[int] = []
    prev_rank = 0
    for draft in drafts:
        _require(isinstance(draft, DraftFinding), Wave2GateContractError, "expected DraftFinding")
        _validate_draft(draft)
        _require(draft.draft_id not in seen_ids, BatchCapacityError, f"dup {draft.draft_id}")
        seen_ids.add(draft.draft_id)
        _require(draft.draft_id in merge_map, MergeMapOrderError, f"missing {draft.draft_id!r}")
        rank = merge_map[draft.draft_id].merge_rank
        _require(rank > prev_rank, MergeMapOrderError, f"rank {rank} out of order")
        ranks.append(rank)
        prev_rank = rank
    draft_tuple = tuple(drafts)
    rank_tuple = tuple(ranks)
    return VerificationBatchReport(
        batch_size=len(draft_tuple),
        ordered_draft_ids=tuple(d.draft_id for d in draft_tuple),
        verified_draft_ids=tuple(
            d.draft_id for d in draft_tuple if d.verification_status == "PANEL_VERIFIED"
        ),
        merge_ranks=rank_tuple,
        batch_sha256=_compute_batch_sha256(draft_tuple, rank_tuple),
        drafts=draft_tuple,
    )


def _require_consistent_report(report: VerificationBatchReport) -> None:
    """Fail closed unless ``report`` is self-consistent and its digest recomputes."""
    _require(
        isinstance(report.drafts, tuple)
        and all(isinstance(d, DraftFinding) for d in report.drafts),
        Wave2GateContractError,
        "report drafts must be a tuple of DraftFinding",
    )
    _require(
        isinstance(report.merge_ranks, tuple)
        and all(type(r) is int and r >= 1 for r in report.merge_ranks),
        Wave2GateContractError,
        "report merge_ranks must be a tuple of positive int",
    )
    _require(type(report.batch_size) is int, Wave2GateContractError, "batch_size must be int")
    _require(
        isinstance(report.ordered_draft_ids, tuple)
        and isinstance(report.verified_draft_ids, tuple)
        and isinstance(report.batch_sha256, str),
        Wave2GateContractError,
        "report summary fields have invalid types",
    )
    for draft in report.drafts:
        _validate_draft(draft)
    n = len(report.drafts)
    ok_shape = n == report.batch_size and n == len(report.merge_ranks)
    _require(ok_shape, Wave2GateContractError, "report size fields disagree with drafts")
    ids = tuple(d.draft_id for d in report.drafts)
    _require(len(set(ids)) == n, Wave2GateContractError, "duplicate draft_id in report")
    _require(ids == report.ordered_draft_ids, Wave2GateContractError, "ordered ids mismatch")
    verified = tuple(d.draft_id for d in report.drafts if d.verification_status == "PANEL_VERIFIED")
    _require(verified == report.verified_draft_ids, Wave2GateContractError, "verified ids mismatch")
    ranks = report.merge_ranks
    ok_ranks = all(a < b for a, b in zip((0, *ranks), ranks, strict=False))
    _require(ok_ranks, Wave2GateContractError, "merge ranks must be positive and increasing")
    digest = _compute_batch_sha256(report.drafts, ranks)
    _require(digest == report.batch_sha256, Wave2GateContractError, "batch_sha256 mismatch")


def authorize_draft_promotion(
    batch_report: VerificationBatchReport,
    draft_id: str,
) -> PromotionAuthorization:
    """Authorize promotion iff ``draft_id`` is PANEL_VERIFIED in ``batch_report``."""
    _require(
        isinstance(batch_report, VerificationBatchReport),
        Wave2GateContractError,
        "expected VerificationBatchReport",
    )
    _require_consistent_report(batch_report)
    _require(isinstance(draft_id, str), UnverifiedPromotionError, f"bad draft_id: {draft_id!r}")
    found = batch_report.draft_with_rank(draft_id)
    _require(found is not None, UnverifiedPromotionError, f"draft_id {draft_id!r} not in batch")
    if found is None:  # pragma: no cover - unreachable type narrowing
        raise UnverifiedPromotionError(f"draft_id {draft_id!r} not in batch")
    draft, rank = found
    _require(
        draft.verification_status == "PANEL_VERIFIED",
        UnverifiedPromotionError,
        f"draft {draft_id!r} status {draft.verification_status!r} != PANEL_VERIFIED",
    )
    thread_id = draft.panel_thread_id
    ok_tid = thread_id is not None and bool(_THREAD_ID_RE.fullmatch(thread_id))
    _require(ok_tid, UnverifiedPromotionError, f"draft {draft_id!r} lacks panel_thread_id")
    if thread_id is None:  # pragma: no cover - unreachable type narrowing
        raise UnverifiedPromotionError(f"draft {draft_id!r} lacks panel_thread_id")
    return PromotionAuthorization(
        draft_id=draft.draft_id,
        promoted=True,
        merge_rank=rank,
        panel_thread_id=thread_id,
        confidence_score=draft.confidence_score,
        batch_sha256=batch_report.batch_sha256,
    )


def authorize_held_issue_filing(
    draft: DraftFinding,
    repro_receipt: ReproReceipt | None,
) -> HeldIssueAuthorization:
    """Authorize issue filing for a HELD draft iff a valid witness receipt exists."""
    _require(isinstance(draft, DraftFinding), Wave2GateContractError, "expected DraftFinding")
    _validate_draft(draft)
    _require(draft.verification_status == "HELD", HeldReproReceiptError, "draft status != HELD")
    _require(isinstance(repro_receipt, ReproReceipt), HeldReproReceiptError, "missing receipt")
    if repro_receipt is None:  # pragma: no cover - unreachable type narrowing
        raise HeldReproReceiptError("missing receipt")
    obs, tol = _validate_receipt(repro_receipt)
    _require(repro_receipt.draft_id == draft.draft_id, HeldReproReceiptError, "draft_id mismatch")
    _require(repro_receipt.reproduced is True, HeldReproReceiptError, "receipt not reproduced")
    excess = float(np.float64(obs) - np.float64(tol))
    _require(math.isfinite(excess) and excess > 0.0, HeldReproReceiptError, "excess <= 0")
    return HeldIssueAuthorization(
        draft_id=draft.draft_id,
        filing_authorized=True,
        artifact_sha256=repro_receipt.artifact_sha256,
        verifier_gate=repro_receipt.verifier_gate,
        excess_residual=excess,
    )
