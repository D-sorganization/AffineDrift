"""Synthetic Butterworth sweep for the Alpha War Figure 4 panels.

The clean record has no collision. The impact record subtracts an angular-velocity
impulse at t = 0. Panel (a) reads one sample at least 20 ms before contact twice:
with the record cut there, and with the later data kept. The gap is an end effect.
Panel (b) filters the whole record, so the impulse can bleed backward.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from numpy.typing import NDArray
from scipy.integrate import cumulative_trapezoid
from scipy.signal import butter, filtfilt

SAMPLE_RATE_HZ = 1000.0
INERTIA_KG_M2 = 0.045
TRUNCATION_BEFORE_CONTACT_S = 0.020
ORDER_PER_PASS = 2
EFFECTIVE_ZERO_LAG_ORDER = 4
# Two passes square the gain, so half power falls below the per-pass design cutoff.
TWO_PASS_CUTOFF_RATIO = (math.sqrt(2.0) - 1.0) ** (1.0 / (2 * ORDER_PER_PASS))
IMPACT_IMPULSE_RAD_S = 7.8
READOUT_LEAD_SAMPLES = 5
MIN_SERIES_SAMPLES = 16
CUTOFFS_HZ = (4.0, 6.0, 8.0, 10.0, 15.0, 20.0, 30.0, 50.0, 100.0)
PHASE_HANDLING = (
    "zero-lag bidirectional filtfilt (2nd-order Butterworth per pass, 4th-order effective)"
)
POSITIVE_LOBE_NM = 42.0
POSITIVE_LOBE_CENTER_S = -0.095
POSITIVE_LOBE_WIDTH_S = 0.065
NEGATIVE_LOBE_NM = 24.5
NEGATIVE_LOBE_CENTER_S = -0.004
NEGATIVE_LOBE_WIDTH_S = 0.014
WINDOW_START_S = -0.250
WINDOW_END_S = 0.100

FloatArray = NDArray[np.float64]


@dataclass(frozen=True)
class _SweepContext:
    """Angles and indices shared by every cutoff in one sweep."""

    theta_clean: FloatArray
    theta_impact: FloatArray
    true_tau: FloatArray
    time_s: FloatArray
    dt: float
    impact: int
    end: int


def butterworth_coefficients(
    cutoff_hz: float, sample_rate_hz: float
) -> tuple[FloatArray, FloatArray]:
    """Return the 2nd-order low-pass Butterworth coefficients for one pass."""
    if sample_rate_hz <= 0.0:
        raise ValueError("sample rate must be positive")
    nyquist = 0.5 * sample_rate_hz
    if cutoff_hz <= 0.0 or cutoff_hz >= nyquist:
        raise ValueError("cutoff must lie inside (0, Nyquist)")
    b_coeff, a_coeff = butter(ORDER_PER_PASS, cutoff_hz / nyquist, btype="low")
    return np.asarray(b_coeff, dtype=float), np.asarray(a_coeff, dtype=float)


def effective_cutoff_hz(cutoff_hz: float, sample_rate_hz: float) -> float:
    """Return the -3 dB frequency after both passes, including bilinear warping."""
    if sample_rate_hz <= 0.0 or not 0.0 < cutoff_hz < 0.5 * sample_rate_hz:
        raise ValueError("cutoff must lie inside (0, Nyquist)")
    warped = math.tan(math.pi * cutoff_hz / sample_rate_hz)
    return sample_rate_hz / math.pi * math.atan(TWO_PASS_CUTOFF_RATIO * warped)


def butterworth_zero_lag(signal: FloatArray, cutoff_hz: float, sample_rate_hz: float) -> FloatArray:
    """Apply one zero-lag filtfilt pass of the 2nd-order Butterworth."""
    if signal.ndim != 1 or signal.size < MIN_SERIES_SAMPLES:
        raise ValueError("signal must be a 1-d series of at least 16 samples")
    b_coeff, a_coeff = butterworth_coefficients(cutoff_hz, sample_rate_hz)
    return np.asarray(filtfilt(b_coeff, a_coeff, signal), dtype=float)


def _synthetic_couple_nm(time_s: FloatArray) -> FloatArray:
    """Broad positive downswing lobe plus a sharp negative reversal near impact."""
    positive = POSITIVE_LOBE_NM * np.exp(
        -(((time_s - POSITIVE_LOBE_CENTER_S) / POSITIVE_LOBE_WIDTH_S) ** 2)
    )
    negative = NEGATIVE_LOBE_NM * np.exp(
        -(((time_s - NEGATIVE_LOBE_CENTER_S) / NEGATIVE_LOBE_WIDTH_S) ** 2)
    )
    return np.asarray(positive - negative, dtype=float)


def _time_base() -> tuple[FloatArray, float, int]:
    """Return the 1 kHz window, its step, and the impact sample."""
    dt = 1.0 / SAMPLE_RATE_HZ
    time_s = np.arange(WINDOW_START_S, WINDOW_END_S + 0.5 * dt, dt, dtype=float)
    impact = int(np.argmin(np.abs(time_s)))
    return time_s, dt, impact


def _angles(
    time_s: FloatArray, dt: float, impact: int
) -> tuple[FloatArray, FloatArray, FloatArray]:
    """Integrate the synthetic couple, then apply the collision impulse at impact.

    The trapezoid rule keeps each angle at its own time stamp; forward sums would
    make the twice-differentiated couple arrive one sample early.
    """
    true_tau = _synthetic_couple_nm(time_s)
    omega = cumulative_trapezoid(true_tau / INERTIA_KG_M2, dx=dt, initial=0.0)
    theta_clean = np.asarray(cumulative_trapezoid(omega, dx=dt, initial=0.0), dtype=float)
    since_impact = np.maximum(time_s - time_s[impact], 0.0)
    theta_impact = theta_clean - IMPACT_IMPULSE_RAD_S * since_impact
    return theta_clean, theta_impact, true_tau


def _retention_end(time_s: FloatArray, impact: int) -> int:
    """Last sample that is still at least 20 ms before contact."""
    target = -TRUNCATION_BEFORE_CONTACT_S
    end = int(np.argmin(np.abs(time_s - target)))
    if time_s[end] > target:
        end -= 1
    if end <= READOUT_LEAD_SAMPLES or end >= impact:
        raise ValueError("pre-impact truncation leaves no retained samples")
    return end


def _filtered_couple(theta: FloatArray, cutoff_hz: float, dt: float) -> FloatArray:
    """Recover couple from a zero-lag-filtered angle."""
    filtered = butterworth_zero_lag(theta, cutoff_hz, SAMPLE_RATE_HZ)
    omega = np.gradient(filtered, dt, edge_order=2)
    alpha = np.gradient(omega, dt, edge_order=2)
    return np.asarray(INERTIA_KG_M2 * alpha, dtype=float)


def _cutoff_row(cutoff_hz: float, ctx: _SweepContext) -> dict[str, Any]:
    """One cutoff: boundary couple with and without later data, and impact bleed."""
    retained = slice(0, ctx.end + 1)
    tau_trunc = _filtered_couple(ctx.theta_clean[retained], cutoff_hz, ctx.dt)
    tau_trunc_hit = _filtered_couple(ctx.theta_impact[retained], cutoff_hz, ctx.dt)
    tau_clean = _filtered_couple(ctx.theta_clean, cutoff_hz, ctx.dt)
    tau_hit = _filtered_couple(ctx.theta_impact, cutoff_hz, ctx.dt)
    lead = ctx.impact - READOUT_LEAD_SAMPLES
    clean_at_impact = float(tau_clean[ctx.impact])
    hit_at_impact = float(tau_hit[ctx.impact])
    clean_lead = float(tau_clean[lead])
    hit_lead = float(tau_hit[lead])
    return {
        "cutoff_hz": cutoff_hz,
        "effective_cutoff_hz": effective_cutoff_hz(cutoff_hz, SAMPLE_RATE_HZ),
        "truncated_pre_contact_at_boundary_nm": float(tau_trunc[-1]),
        "full_record_at_boundary_nm": float(tau_clean[ctx.end]),
        "truncated_pre_contact_5ms_before_boundary_nm": float(
            tau_trunc[-(READOUT_LEAD_SAMPLES + 1)]
        ),
        "truncated_boundary_collision_bleed_nm": float(abs(tau_trunc_hit[-1] - tau_trunc[-1])),
        "clean_filtered_at_impact_nm": clean_at_impact,
        "clean_filtered_5ms_pre_nm": clean_lead,
        "across_impact_filtered_at_impact_nm": hit_at_impact,
        "across_impact_filtered_5ms_pre_nm": hit_lead,
        "pre_impact_collision_bleed_5ms_nm": hit_lead - clean_lead,
        "true_couple_at_impact_nm": float(ctx.true_tau[ctx.impact]),
    }


def run_butterworth_cutoff_sweep() -> dict[str, Any]:
    """Sweep 4–100 Hz and separate the record-end effect from across-impact bleed."""
    time_s, dt, impact = _time_base()
    theta_clean, theta_impact, true_tau = _angles(time_s, dt, impact)
    end = _retention_end(time_s, impact)
    ctx = _SweepContext(theta_clean, theta_impact, true_tau, time_s, dt, impact, end)
    rows = [_cutoff_row(cutoff_hz, ctx) for cutoff_hz in CUTOFFS_HZ]
    return {
        "filter_order_per_pass": ORDER_PER_PASS,
        "effective_zero_lag_order": EFFECTIVE_ZERO_LAG_ORDER,
        "phase_handling": PHASE_HANDLING,
        "truncation_before_contact_s": TRUNCATION_BEFORE_CONTACT_S,
        "retained_end_time_s": float(time_s[end]),
        "true_couple_at_boundary_nm": float(true_tau[end]),
        "true_couple_at_impact_nm": float(true_tau[impact]),
        "rows": rows,
    }
