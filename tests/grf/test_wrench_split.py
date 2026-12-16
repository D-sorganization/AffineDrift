"""Double-support wrench-split closure for the GRF gate (#5968).

Both foot wrenches are expressed about one world point, so the ground wrench is
exactly their sum. A reported split that does not add up to the total, or that
loads a foot negatively (unilateral contact), is not a physical decomposition.
"""

from __future__ import annotations

import numpy as np
import pytest

from src.affinedrift.grf.cop_bounds import GRFContractError, VerticalGRFPositivityError
from src.affinedrift.grf.wrench_split import (
    WrenchSplit,
    check_wrench_split,
)

LEFT = np.array([10.0, -5.0, 300.0, 12.0, -30.0, 1.0])
RIGHT = np.array([-4.0, 2.0, 500.0, -20.0, 45.0, -0.5])
TOTAL = LEFT + RIGHT


def test_exact_split_closes_and_reports_the_load_fractions() -> None:
    result = check_wrench_split(TOTAL, LEFT, RIGHT)
    assert isinstance(result, WrenchSplit)
    assert result.residual_norm == pytest.approx(0.0, abs=1e-12)
    assert result.left_fz_fraction == pytest.approx(300.0 / 800.0)
    assert result.right_fz_fraction == pytest.approx(500.0 / 800.0)
    assert result.left_fz_fraction + result.right_fz_fraction == pytest.approx(1.0)


def test_a_split_that_loses_force_is_rejected() -> None:
    with pytest.raises(GRFContractError, match="closure"):
        check_wrench_split(TOTAL, LEFT, RIGHT * 0.9, atol=1e-6)


def test_a_split_that_loses_moment_is_rejected() -> None:
    skewed = RIGHT.copy()
    skewed[3] += 1.0
    with pytest.raises(GRFContractError, match="closure"):
        check_wrench_split(TOTAL, LEFT, skewed, atol=1e-6)


def test_tolerance_is_absolute_on_the_residual_norm() -> None:
    nudged = RIGHT.copy()
    nudged[2] += 1e-3
    assert check_wrench_split(TOTAL, LEFT, nudged, atol=1e-2).residual_norm == pytest.approx(1e-3)
    with pytest.raises(GRFContractError):
        check_wrench_split(TOTAL, LEFT, nudged, atol=1e-4)


def test_an_adhesive_foot_is_rejected_even_when_the_sum_closes() -> None:
    left = np.array([0.0, 0.0, -100.0, 0.0, 0.0, 0.0])
    right = np.array([0.0, 0.0, 900.0, 0.0, 0.0, 0.0])
    with pytest.raises(VerticalGRFPositivityError):
        check_wrench_split(left + right, left, right)


def test_an_unloaded_foot_is_allowed_when_its_wrench_is_zero() -> None:
    zero = np.zeros(6)
    result = check_wrench_split(RIGHT, zero, RIGHT)
    assert result.left_fz_fraction == 0.0
    assert result.right_fz_fraction == 1.0


def test_a_non_positive_total_vertical_force_is_rejected() -> None:
    zero = np.zeros(6)
    with pytest.raises(VerticalGRFPositivityError):
        check_wrench_split(zero, zero, zero)


@pytest.mark.parametrize(
    "bad",
    [
        np.zeros(5),
        np.zeros((2, 6)),
        np.full(6, np.nan),
        np.full(6, np.inf),
        np.array([True, False, True, False, True, False]),
        np.array([0, 0, True, 0, 0, 0], dtype=object),
        "not-a-wrench",
        None,
    ],
)
def test_malformed_wrenches_fail_closed(bad: object) -> None:
    with pytest.raises(GRFContractError):
        check_wrench_split(bad, LEFT, RIGHT)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError):
        check_wrench_split(TOTAL, bad, RIGHT)  # type: ignore[arg-type]
    with pytest.raises(GRFContractError):
        check_wrench_split(TOTAL, LEFT, bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("atol", [-1.0, float("nan"), float("inf"), True, "x", None])
def test_atol_is_validated(atol: object) -> None:
    with pytest.raises(GRFContractError):
        check_wrench_split(TOTAL, LEFT, RIGHT, atol=atol)  # type: ignore[arg-type]


@pytest.mark.parametrize("min_fz", [0.0, -1.0, float("nan"), True])
def test_min_fz_is_validated(min_fz: object) -> None:
    with pytest.raises(GRFContractError):
        check_wrench_split(TOTAL, LEFT, RIGHT, min_fz_n=min_fz)  # type: ignore[arg-type]
