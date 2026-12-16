"""Slice 2 of #5550: machine-checked contract against the dated Option A amendment."""

from __future__ import annotations

from dataclasses import replace

import numpy as np
import pytest

from src.affine_control.option_a_amendment_contract import (
    DEFAULT_AMENDMENT_CONTRACT,
    AmendmentContractError,
    check_document,
    check_drift_term,
    check_lead_time,
    check_task_coordinate,
    require_amendment_contract,
)


def _amendment_text() -> str:
    return DEFAULT_AMENDMENT_CONTRACT.amendment_path.read_text(encoding="utf-8")


def test_committed_amendment_and_implementation_satisfy_contract() -> None:
    report = require_amendment_contract()
    assert report.violations == ()
    assert report.checked == ("document", "task_coordinate", "drift_term", "lead_time")


@pytest.mark.parametrize(
    "clause", ["**Task Coordinate:**", "**Drift Term:**", "**Lead Time:**", "**Scientific Scope:**"]
)
def test_missing_frozen_clause_is_a_violation(clause: str) -> None:
    text = _amendment_text().replace(clause, "**Removed:**")
    assert any(clause in item for item in check_document(text))


def test_reordered_clauses_are_a_violation() -> None:
    text = _amendment_text().replace("**Drift Term:**", "**Tmp:**")
    text = text.replace("**Lead Time:**", "**Drift Term:**").replace("**Tmp:**", "**Lead Time:**")
    assert any("order" in item for item in check_document(text))


@pytest.mark.parametrize(
    "phrase",
    [
        "one fixture, one task, and one",
        "Assessment Board sign-off remains required",
        "no metre-space guarantee is claimed",
    ],
)
def test_missing_claim_boundary_or_scope_phrase_is_a_violation(phrase: str) -> None:
    text = _amendment_text().replace(phrase, "removed")
    assert any(phrase in item for item in check_document(text))


def test_lead_time_with_inverted_sign_is_a_violation() -> None:
    def inverted(flag: float | None, failure: float | None) -> float | None:
        if flag is None or failure is None:
            return None
        return flag - failure

    assert any("positive" in item for item in check_lead_time(inverted))


def test_lead_time_inventing_a_value_for_an_absent_event_is_a_violation() -> None:
    def zero_fill(flag: float | None, failure: float | None) -> float | None:
        return (failure or 0.0) - (flag or 0.0)

    assert any("unavailable" in item for item in check_lead_time(zero_fill))


def test_drift_term_that_is_not_the_one_step_residual_is_a_violation() -> None:
    def model_only(
        x: np.ndarray, u: np.ndarray, a: np.ndarray, b: np.ndarray
    ) -> tuple[np.ndarray, ...]:
        return tuple(np.zeros_like(x[0]) for _ in range(x.shape[0] - 1))

    assert any("residual" in item for item in check_drift_term(model_only))


def test_task_coordinate_in_radians_is_a_violation() -> None:
    def joint_space(angles: np.ndarray) -> np.ndarray:
        return np.asarray(angles[:2], dtype=np.float64)

    assert any("metres" in item for item in check_task_coordinate(joint_space))


def test_failing_contract_raises_with_every_violation(tmp_path) -> None:  # type: ignore[no-untyped-def]
    broken = tmp_path / "amendment.md"
    broken.write_text("# empty\n", encoding="utf-8")
    contract = replace(DEFAULT_AMENDMENT_CONTRACT, amendment_path=broken)
    with pytest.raises(AmendmentContractError) as excinfo:
        require_amendment_contract(contract)
    assert len(excinfo.value.violations) >= 4


def test_contract_rejects_bad_settings() -> None:
    with pytest.raises(ValueError, match="residual_atol"):
        replace(DEFAULT_AMENDMENT_CONTRACT, residual_atol=-1.0)
    with pytest.raises(ValueError, match="clauses"):
        replace(DEFAULT_AMENDMENT_CONTRACT, clauses=())
