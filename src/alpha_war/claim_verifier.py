"""Recompute Alpha War derived numeric claims from primitives and verdict-check them (#5371).

A verifier never trusts a claimed derived value: it recomputes the value from
the primitive inputs recorded alongside the claim and passes only when the
claimed value agrees within a validated relative tolerance. A forged or
transposed claim therefore fails closed instead of inheriting its own verdict.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real

from src.alpha_war.roll_projection import illustrative_alpha_zero_crossing_deg

DEFAULT_REL_TOL = 0.01
_PCT_RANGE = (0.0, 100.0)


@dataclass(frozen=True)
class VerificationResult:
    """Verdict for one recomputed claim; ``passed`` is never claimed by the record."""

    recomputed: float
    claimed: float
    rel_error: float
    passed: bool


def _scalar(value: object, name: str) -> float:
    """Reject wrong-type and non-finite inputs before arithmetic."""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a real number, got {type(value).__name__}")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return number


def _require_rel_tol(rel_tol: float) -> float:
    """Validate a relative tolerance in the open interval (0, 1)."""
    tol = _scalar(rel_tol, "rel_tol")
    if not 0.0 < tol < 1.0:
        raise ValueError(f"rel_tol must lie in (0, 1), got {rel_tol!r}")
    return tol


def _verdict(recomputed: float, claimed: float, rel_tol: float) -> VerificationResult:
    """Build a verdict by relative comparison, with an absolute floor near zero."""
    if not math.isfinite(recomputed):
        raise ValueError(f"recomputed value must be finite, got {recomputed!r}")
    rel_error = abs(claimed - recomputed) / max(abs(recomputed), 1e-12)
    if not math.isfinite(rel_error):
        raise ValueError(f"rel_error must be finite, got {rel_error!r}")
    return VerificationResult(
        recomputed=recomputed,
        claimed=claimed,
        rel_error=rel_error,
        passed=bool(rel_error <= rel_tol),
    )


def verify_ztcf_share(
    ztcf_couple_nm: float,
    total_couple_nm: float,
    claimed_pct: float,
    *,
    rel_tol: float = DEFAULT_REL_TOL,
) -> VerificationResult:
    """Recompute the ZTCF magnitude share (%) and compare it with the claim.

    Raises:
        ValueError: On bool/non-finite/wrong-type inputs, a zero total couple,
            a claimed percentage outside [0, 100], or an invalid tolerance.
    """
    ztcf = _scalar(ztcf_couple_nm, "ztcf_couple_nm")
    total = _scalar(total_couple_nm, "total_couple_nm")
    claimed = _scalar(claimed_pct, "claimed_pct")
    tol = _require_rel_tol(rel_tol)
    if total == 0.0:
        raise ValueError("total_couple_nm must be non-zero to form a share")
    if not _PCT_RANGE[0] <= claimed <= _PCT_RANGE[1]:
        raise ValueError(f"claimed_pct must lie in [0, 100], got {claimed_pct!r}")
    recomputed = abs(ztcf) / abs(total) * 100.0
    return _verdict(recomputed, claimed, tol)


def verify_transport_zero(
    couple_nm: float,
    transverse_force_n: float,
    claimed_s_m: float,
    *,
    rel_tol: float = DEFAULT_REL_TOL,
) -> VerificationResult:
    """Recompute the transport-law zero ``s* = C / R_y`` (m) and compare it with the claim.

    Raises:
        ValueError: On bool/non-finite/wrong-type inputs, a zero transverse
            force, or an invalid tolerance.
    """
    couple = _scalar(couple_nm, "couple_nm")
    force = _scalar(transverse_force_n, "transverse_force_n")
    claimed = _scalar(claimed_s_m, "claimed_s_m")
    tol = _require_rel_tol(rel_tol)
    if force == 0.0:
        raise ValueError("transverse_force_n must be non-zero to form s*")
    return _verdict(couple / force, claimed, tol)


def verify_roll_zero_crossing(
    m_in_plane_nm: float,
    m_out_of_plane_nm: float,
    claimed_deg: float,
    *,
    rel_tol: float = DEFAULT_REL_TOL,
) -> VerificationResult:
    """Recompute ``phi* = atan2(-M_in, M_out)`` (deg) and compare it with the claim.

    Raises:
        ValueError: On bool/non-finite/wrong-type inputs, a degenerate planar
            couple, or an invalid tolerance.
    """
    m_in = _scalar(m_in_plane_nm, "m_in_plane_nm")
    m_out = _scalar(m_out_of_plane_nm, "m_out_of_plane_nm")
    claimed = _scalar(claimed_deg, "claimed_deg")
    tol = _require_rel_tol(rel_tol)
    recomputed = illustrative_alpha_zero_crossing_deg(m_in, m_out)
    if not math.isfinite(recomputed):
        raise ValueError("recomputed phi* must be finite")
    return _verdict(recomputed, claimed, tol)
