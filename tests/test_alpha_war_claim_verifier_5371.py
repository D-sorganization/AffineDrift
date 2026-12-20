"""Failing-first TDD tests for the Alpha War numeric-claim verifier (#5371 slice 2988)."""

from __future__ import annotations

import numpy as np
import pytest

from src.alpha_war.claim_verifier import (
    verify_roll_zero_crossing,
    verify_transport_zero,
    verify_ztcf_share,
)


def test_ztcf_share_recomputed_from_primitives_passes() -> None:
    """86.04% is the share of -19.6294 in -22.8148 (panel spot-check values)."""
    result = verify_ztcf_share(-19.6294, -22.8148, 86.04)
    assert result.passed is True
    assert result.recomputed == pytest.approx(86.0380, rel=1e-4)
    assert result.claimed == 86.04


def test_forged_ztcf_share_fails() -> None:
    """A forged claimed percentage must not pass against the primitives."""
    result = verify_ztcf_share(-19.6294, -22.8148, 99.99)
    assert result.passed is False


def test_transport_zero_illustrative_and_simulated_cases() -> None:
    """Illustrative s*=+0.213 m and simulated s*=+0.737 m stay labelled apart."""
    illustrative = verify_transport_zero(-16.00, -75.00, 0.2133)
    simulated = verify_transport_zero(-22.81, -30.96, 0.737)
    assert illustrative.passed is True
    assert simulated.passed is True
    assert illustrative.recomputed != pytest.approx(simulated.recomputed, rel=0.05)


def test_forged_transport_zero_fails() -> None:
    """Swapping the illustrative and simulated s* values must fail."""
    assert verify_transport_zero(-16.00, -75.00, 0.737).passed is False


def test_roll_zero_crossing_recomputed() -> None:
    """phi* = atan2(15, 8) = 61.93 deg for the illustrative components."""
    result = verify_roll_zero_crossing(-15.0, 8.0, 61.93)
    assert result.passed is True
    assert verify_roll_zero_crossing(-15.0, 8.0, 28.07).passed is False


@pytest.mark.parametrize(
    "args",
    [
        (True, -22.8148, 86.04),
        (float("nan"), -22.8148, 86.04),
        (float("inf"), -22.8148, 86.04),
        ("-19.6294", -22.8148, 86.04),
        (-19.6294, 0.0, 86.04),
        (-19.6294, -22.8148, -1.0),
        (-19.6294, -22.8148, float("nan")),
    ],
)
def test_ztcf_share_rejects_invalid_inputs(args: tuple[object, ...]) -> None:
    """Bool/NaN/inf/wrong-type/zero-denominator/out-of-range inputs fail closed."""
    with pytest.raises(ValueError):
        verify_ztcf_share(*args)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad_tol", [0.0, -0.1, 1.0, 1.5, float("nan"), float("inf"), True, "0.01"]
)
def test_relative_tolerance_validated(bad_tol: object) -> None:
    """rel_tol must be a finite number in (0, 1)."""
    with pytest.raises(ValueError):
        verify_ztcf_share(-19.6294, -22.8148, 86.04, rel_tol=bad_tol)  # type: ignore[arg-type]


def test_transport_zero_rejects_zero_force() -> None:
    """Ry = 0 leaves s* undefined and must fail closed."""
    with pytest.raises(ValueError):
        verify_transport_zero(-16.0, 0.0, 0.2133)


@pytest.mark.parametrize(
    "args",
    [
        (True, 8.0, 61.93),
        (np.bool_(True), 8.0, 61.93),
        (float("nan"), 8.0, 61.93),
        (float("inf"), 8.0, 61.93),
        ("-15.0", "8.0", 61.93),
        (None, 8.0, 61.93),
        (0.0, 0.0, 61.93),
        (-15.0, True, 61.93),
        (-15.0, np.bool_(True), 61.93),
        (-15.0, float("nan"), 61.93),
        (-15.0, float("inf"), 61.93),
        (-15.0, "8.0", 61.93),
        (-15.0, None, 61.93),
    ],
)
def test_roll_zero_crossing_rejects_invalid_inputs(args: tuple[object, ...]) -> None:
    """Bool/np.bool_/NaN/inf/wrong-type/degenerate inputs fail closed with ValueError."""
    with pytest.raises(ValueError):
        verify_roll_zero_crossing(*args)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "args",
    [
        (True, -75.00, 0.2133),
        (float("nan"), -75.00, 0.2133),
        (float("inf"), -75.00, 0.2133),
        ("-16.00", -75.00, 0.2133),
        (None, -75.00, 0.2133),
        (-16.00, True, 0.2133),
        (-16.00, float("nan"), 0.2133),
        (-16.00, float("inf"), 0.2133),
        (-16.00, "-75.00", 0.2133),
        (-16.00, None, 0.2133),
    ],
)
def test_transport_zero_rejects_invalid_inputs(args: tuple[object, ...]) -> None:
    """Bool/NaN/inf/wrong-type inputs fail closed with ValueError."""
    with pytest.raises(ValueError):
        verify_transport_zero(*args)  # type: ignore[arg-type]


def test_division_overflow_raises_value_error() -> None:
    """Division overflow must fail closed with ValueError instead of inf/nan."""
    with pytest.raises(ValueError):
        verify_ztcf_share(1e308, 1e-308, 86.04)
    with pytest.raises(ValueError):
        verify_transport_zero(1e308, 1e-308, 0.2133)
