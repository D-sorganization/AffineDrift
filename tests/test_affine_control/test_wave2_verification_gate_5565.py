"""Failing-first zero-mock TDD suite for Wave 2 verification & promotion gate (#5565)."""

from __future__ import annotations

import ast
import dataclasses
from pathlib import Path
from typing import cast

import numpy as np
import pytest

from src.affine_control.wave2_verification_gate import (
    BatchCapacityError,
    DraftFinding,
    HeldReproReceiptError,
    MergeMapEntry,
    MergeMapOrderError,
    ReproReceipt,
    UnverifiedPromotionError,
    VerificationBatchReport,
    Wave2GateContractError,
    _compute_batch_sha256,
    authorize_draft_promotion,
    authorize_held_issue_filing,
    validate_verification_batch,
)

GATE_SRC = (
    Path(__file__).resolve().parents[2] / "src" / "affine_control" / "wave2_verification_gate.py"
)


def _sample_merge_map(n: int = 3) -> dict[str, MergeMapEntry]:
    entries: dict[str, MergeMapEntry] = {}
    for idx in range(1, n + 1):
        did = f"W2-{idx:02d}"
        deps = (f"W2-{idx - 1:02d}",) if idx > 1 else ()
        entries[did] = MergeMapEntry(draft_id=did, merge_rank=idx, depends_on=deps)
    return entries


def test_ac01_batch_accepts_25_and_rejects_empty_26_or_duplicates() -> None:
    mm25 = _sample_merge_map(25)
    drafts25 = tuple(
        DraftFinding(
            draft_id=f"W2-{i:02d}",
            verification_status="PANEL_VERIFIED",
            panel_thread_id="th_53ea4f35295b",
            confidence_score=0.95,
        )
        for i in range(1, 26)
    )
    report = validate_verification_batch(drafts25, mm25)
    assert report.batch_size == 25
    assert report.ordered_draft_ids[0] == "W2-01"
    assert report.ordered_draft_ids[-1] == "W2-25"
    assert len(report.batch_sha256) == 64
    with pytest.raises(BatchCapacityError):
        validate_verification_batch((), mm25)
    mm26 = _sample_merge_map(26)
    drafts26 = drafts25 + (DraftFinding("W2-26", "PANEL_VERIFIED", "th_53ea4f35295b", 0.90),)
    with pytest.raises(BatchCapacityError):
        validate_verification_batch(drafts26, mm26)
    with pytest.raises(BatchCapacityError):
        validate_verification_batch((drafts25[0], drafts25[0]), mm25)


def test_ac02_merge_map_ordering_and_dependency_monotonicity() -> None:
    mm = _sample_merge_map(3)
    d1 = DraftFinding("W2-01", "PANEL_VERIFIED", "th_53ea4f35295b", 0.92)
    d2 = DraftFinding("W2-02", "PANEL_VERIFIED", "th_53ea4f35295b", 0.88)
    with pytest.raises(MergeMapOrderError):
        validate_verification_batch((d2, d1), mm)
    bad_mm = {
        "W2-01": MergeMapEntry("W2-01", merge_rank=2, depends_on=("W2-02",)),
        "W2-02": MergeMapEntry("W2-02", merge_rank=1, depends_on=("W2-01",)),
    }
    with pytest.raises(MergeMapOrderError):
        validate_verification_batch((d2, d1), bad_mm)


def test_ac03_draft_promotion_blocks_unverified_and_held() -> None:
    mm = _sample_merge_map(3)
    verified = DraftFinding("W2-01", "PANEL_VERIFIED", "th_53ea4f35295b", 0.875)
    unverified = DraftFinding("W2-02", "UNVERIFIED", None, 0.50)
    held = DraftFinding("W2-03", "HELD", "th_53ea4f35295b", 0.80)
    batch = validate_verification_batch((verified, unverified, held), mm)
    promo = authorize_draft_promotion(batch, "W2-01")
    assert promo.promoted is True
    assert promo.merge_rank == 1
    assert np.isclose(promo.confidence_score, np.float64(0.875), atol=1e-15, rtol=0.0)
    for blocked_id in ("W2-02", "W2-03", "W2-99"):
        with pytest.raises(UnverifiedPromotionError):
            authorize_draft_promotion(batch, blocked_id)


def test_ac04_held_item_requires_validated_repro_receipt() -> None:
    held = DraftFinding("W2-03", "HELD", "th_53ea4f35295b", 0.80)
    valid_receipt = ReproReceipt(
        draft_id="W2-03",
        reproduced=True,
        artifact_sha256="a" * 64,
        verifier_gate="ts_ev_repro_gate",
        observed_residual=1.25e-6,
        tolerance=1.0e-9,
    )
    auth = authorize_held_issue_filing(held, valid_receipt)
    assert auth.filing_authorized is True
    assert np.isclose(auth.excess_residual, np.float64(1.249e-6), atol=1e-15, rtol=0.0)
    with pytest.raises(HeldReproReceiptError):
        authorize_held_issue_filing(held, None)
    non_exceeding = ReproReceipt(
        draft_id="W2-03",
        reproduced=True,
        artifact_sha256="a" * 64,
        verifier_gate="ts_ev_repro_gate",
        observed_residual=5.0e-13,
        tolerance=1.0e-12,
    )
    with pytest.raises(HeldReproReceiptError):
        authorize_held_issue_filing(held, non_exceeding)


@pytest.mark.parametrize(
    "bad_val",
    [True, False, np.bool_(True), float("nan"), float("inf"), -float("inf"), 1 + 0j],
)
def test_ac05_rejects_bool_complex_and_nonfinite_before_float64_coercion(bad_val: object) -> None:
    with pytest.raises(Wave2GateContractError):
        DraftFinding("W2-01", "PANEL_VERIFIED", "th_53ea4f35295b", cast(float, bad_val))
    with pytest.raises(Wave2GateContractError):
        ReproReceipt("W2-03", True, "b" * 64, "gate", cast(float, bad_val), 1e-9)


def test_ac05_ast_zero_bare_assert_and_zero_print_in_src() -> None:
    tree = ast.parse(GATE_SRC.read_text(encoding="utf-8"))
    asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    prints = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
    ]
    assert asserts == []
    assert prints == []


def test_huge_integers_raise_the_gate_contract_error() -> None:
    """A beyond-float integer must not escape as a raw OverflowError."""
    with pytest.raises(Wave2GateContractError):
        DraftFinding("ab", "UNVERIFIED", None, 10**400)
    with pytest.raises(Wave2GateContractError):
        ReproReceipt("ab", True, "a" * 64, "g", 1.0, 10**400)


def _verified_report() -> VerificationBatchReport:
    drafts = tuple(
        DraftFinding(f"W2-{i:02d}", "PANEL_VERIFIED", "th_53ea4f35295b", 0.95) for i in (1, 2)
    )
    return validate_verification_batch(drafts, _sample_merge_map(2))


def test_promotion_refuses_a_tampered_or_hand_built_report() -> None:
    good = _verified_report()
    assert authorize_draft_promotion(good, "W2-01").promoted is True
    swapped_digest = dataclasses.replace(good, batch_sha256="0" * 64)
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(swapped_digest, "W2-01")
    forged = dataclasses.replace(
        good, ordered_draft_ids=("zz", "W2-02"), batch_sha256="not-a-digest"
    )
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(forged, "W2-01")
    short_ranks = dataclasses.replace(good, merge_ranks=(1,))
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(short_ranks, "W2-01")
    wrong_size = dataclasses.replace(good, batch_size=5)
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(wrong_size, "W2-01")
    wrong_verified = dataclasses.replace(good, verified_draft_ids=())
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(wrong_verified, "W2-01")


@pytest.mark.parametrize("bad_drafts", [None, 5, "W2-01"])
def test_validate_batch_rejects_wrong_type_drafts_with_contract_error(
    bad_drafts: object,
) -> None:
    with pytest.raises(Wave2GateContractError):
        validate_verification_batch(cast(tuple[DraftFinding, ...], bad_drafts), {})


def test_promotion_rejects_wrong_type_forged_report_parts_with_contract_error() -> None:
    good = _verified_report()
    bad_drafts = dataclasses.replace(good, drafts=cast(tuple[DraftFinding, ...], (1, 2)))
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(bad_drafts, "W2-01")
    none_drafts = dataclasses.replace(good, drafts=cast(tuple[DraftFinding, ...], None))
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(none_drafts, "W2-01")
    bad_ranks = dataclasses.replace(good, merge_ranks=cast(tuple[int, ...], ("a", "b")))
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(bad_ranks, "W2-01")
    bool_ranks = dataclasses.replace(good, merge_ranks=cast(tuple[int, ...], (True, 2)))
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(bool_ranks, "W2-01")
    nan_draft = DraftFinding("W2-01", "PANEL_VERIFIED", "th_53ea4f35295b", 0.95)
    object.__setattr__(nan_draft, "confidence_score", float("nan"))
    nan_report = dataclasses.replace(good, drafts=(nan_draft, good.drafts[1]))
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(nan_report, "W2-01")


def test_promotion_rejects_forged_duplicate_ids_with_recomputed_digest() -> None:
    good = _verified_report()
    dup = (good.drafts[0], good.drafts[0])
    forged = dataclasses.replace(
        good,
        drafts=dup,
        ordered_draft_ids=("W2-01", "W2-01"),
        verified_draft_ids=("W2-01", "W2-01"),
        batch_sha256=_compute_batch_sha256(dup, (1, 2)),
    )
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(forged, "W2-01")


def test_tampered_confidence_out_of_range_rejected_by_both_paths() -> None:
    tampered = DraftFinding("W2-01", "PANEL_VERIFIED", "th_53ea4f35295b", 0.95)
    object.__setattr__(tampered, "confidence_score", 5.0)
    with pytest.raises(Wave2GateContractError):
        validate_verification_batch((tampered, _verified_report().drafts[1]), _sample_merge_map(2))
    good = _verified_report()
    forged = dataclasses.replace(good, drafts=(tampered, good.drafts[1]))
    # Recompute digest so only the range check can fail closed.
    forged = dataclasses.replace(
        forged, batch_sha256=_compute_batch_sha256(forged.drafts, forged.merge_ranks)
    )
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(forged, "W2-01")


def test_list_draft_id_tamper_raises_contract_not_type_error() -> None:
    tampered = DraftFinding("W2-01", "PANEL_VERIFIED", "th_53ea4f35295b", 0.95)
    object.__setattr__(tampered, "draft_id", ["W2-01"])
    with pytest.raises(Wave2GateContractError):
        validate_verification_batch((tampered,), _sample_merge_map(2))
    good = _verified_report()
    forged = dataclasses.replace(good, drafts=(tampered, good.drafts[1]))
    with pytest.raises(Wave2GateContractError):
        authorize_draft_promotion(forged, "W2-01")


_HELD_SHA = "a" * 64


@pytest.mark.parametrize(
    "tamper",
    [
        {"tolerance": -5.0},
        {"observed_residual": True, "tolerance": 0.0},
        {"observed_residual": 2.0, "artifact_sha256": "not-a-sha"},
        {"observed_residual": 2.0, "verifier_gate": ""},
        {"observed_residual": "x"},
        {"observed_residual": 10**400},
    ],
)
def test_held_filing_rejects_post_construction_tampered_receipt(tamper: dict[str, object]) -> None:
    held = DraftFinding("W2-01", "HELD", None, 0.5)
    receipt = ReproReceipt("W2-01", True, _HELD_SHA, "gate", 0.0, 1.0)
    for field, value in tamper.items():
        object.__setattr__(receipt, field, value)
    with pytest.raises(Wave2GateContractError):
        authorize_held_issue_filing(held, receipt)


@pytest.mark.parametrize("bad_rank", [True, 1.5, "a", [1]])
def test_merge_map_rejects_post_construction_tampered_rank(bad_rank: object) -> None:
    mm = _sample_merge_map(2)
    object.__setattr__(mm["W2-01"], "merge_rank", bad_rank)
    d1 = DraftFinding("W2-01", "PANEL_VERIFIED", "th_53ea4f35295b", 0.9)
    d2 = DraftFinding("W2-02", "UNVERIFIED", None, 0.1)
    with pytest.raises(Wave2GateContractError):
        validate_verification_batch((d1, d2), mm)
