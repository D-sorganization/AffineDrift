# Refs #5550
"""IC family parameter grid determinism and A-4 acceptance-threshold pre-execution gate."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from typing import Any

import numpy as np
import numpy.typing as npt

STATE_DIM, MIN_IC_COUNT, MAX_IC_COUNT = 4, 10, 20
SEPARATION_TOL = PARITY_TOL = 1e-12
SCHEMA_VERSION = "affinedrift.option-a-ic-fk-grid/v1"
_VALID_MODES = frozenset({"rad_space_only", "jacobian_linearized_metre"})
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class A4ThresholdContractError(ValueError):
    """Raised when an A-4 threshold contract or invariant is violated."""


class ICGridBoundsError(A4ThresholdContractError):
    """Raised when IC grid cardinality, separation, or box bounds are violated."""


class SpaceTransferError(A4ThresholdContractError):
    """Raised when rad-space to metre-space transfer rules are violated."""


def _f64(
    val: npt.ArrayLike,
    shape: tuple[int | None, ...] | None,
    name: str,
    err: type[A4ThresholdContractError] = A4ThresholdContractError,
) -> npt.NDArray[np.float64]:
    """Coerce ``val`` to a float64 array and check its shape and finiteness."""
    try:
        raw = np.asarray(val)
    except (TypeError, ValueError):
        raise err(f"{name} must be a rectangular numeric array") from None
    if raw.dtype == np.bool_ or not (
        np.issubdtype(raw.dtype, np.floating) or np.issubdtype(raw.dtype, np.integer)
    ):
        raise err(f"{name} must be real-valued numeric, got {raw.dtype}")
    arr = np.array(raw, dtype=np.float64, copy=True)
    if not bool(np.all(np.isfinite(arr))):
        raise err(f"{name} must be finite")
    if shape is not None and (
        arr.ndim != len(shape)
        or any(exp is not None and d != exp for d, exp in zip(arr.shape, shape, strict=True))
    ):
        raise err(f"{name} shape mismatch: expected {shape}, got {arr.shape}")
    arr.setflags(write=False)
    return arr


def _scalar(
    val: Any,
    name: str,
    err: type[A4ThresholdContractError] = A4ThresholdContractError,
    pos: bool = False,
) -> float:
    """Return ``val`` as a finite float, optionally required to be positive."""
    real = isinstance(val, (int, float, np.integer, np.floating))
    if isinstance(val, (bool, np.bool_)) or not real:
        raise err(f"{name} must be a real scalar, got {type(val).__name__}")
    try:
        out = float(val)
    except OverflowError:
        raise err(f"{name} is out of float64 range") from None
    if not math.isfinite(out) or (pos and out <= 0.0):
        raise err(f"{name} must be finite{' and > 0' if pos else ''}")
    return out


@dataclass(frozen=True)
class PlanarTwoLinkKinematics:
    """Planar 2-link FK in the Z=0 plane (metres), angles measured from +y.

    Matches the Option A amendment task coordinate
    (``option_a_comparison._planar_tip_xy``): q = 0 puts the tip at (0, l1 + l2).
    """

    link1_m: float
    link2_m: float

    def __post_init__(self) -> None:
        """Validate and normalise the two link lengths."""
        object.__setattr__(self, "link1_m", _scalar(self.link1_m, "link1_m", pos=True))
        object.__setattr__(self, "link2_m", _scalar(self.link2_m, "link2_m", pos=True))

    def forward(self, q_rad: npt.ArrayLike) -> npt.NDArray[np.float64]:
        """Compute distal-tip coordinate p_k in R^3 (metres)."""
        q = _f64(q_rad, (2,), "q_rad")
        q1, q2, l1, l2 = float(q[0]), float(q[1]), self.link1_m, self.link2_m
        p = np.array(
            [
                l1 * math.sin(q1) + l2 * math.sin(q1 + q2),
                l1 * math.cos(q1) + l2 * math.cos(q1 + q2),
                0.0,
            ],
            dtype=np.float64,
        )
        p.setflags(write=False)
        return p

    def jacobian(self, q_rad: npt.ArrayLike) -> npt.NDArray[np.float64]:
        """Compute analytical Jacobian J_FK(q_k) in R^(3x2) (m/rad)."""
        q = _f64(q_rad, (2,), "q_rad")
        q1, q2, l1, l2 = float(q[0]), float(q[1]), self.link1_m, self.link2_m
        s1, c1, s12, c12 = math.sin(q1), math.cos(q1), math.sin(q1 + q2), math.cos(q1 + q2)
        j = np.array(
            [[l1 * c1 + l2 * c12, l2 * c12], [-l1 * s1 - l2 * s12, -l2 * s12], [0.0, 0.0]],
            dtype=np.float64,
        )
        j.setflags(write=False)
        return j


def _min_pairwise_separation(states: npt.NDArray[np.float64]) -> float:
    """Return the smallest distance between distinct rows of ``states``."""
    dists = np.linalg.norm(states[:, None, :] - states[None, :, :], axis=-1)
    np.fill_diagonal(dists, np.inf)
    return float(np.min(dists))


@dataclass(frozen=True)
class CanonicalICGrid:
    """Canonical, deterministic initial-condition perturbation grid."""

    fixture_id: str
    n_ic: int
    state_dim: int
    recovery_threshold_rad: float
    single_fixture_only: bool
    rng_used: bool
    amplitudes_rad: npt.NDArray[np.float64]
    states: npt.NDArray[np.float64]

    def __post_init__(self) -> None:
        """Re-check the grid invariants so a hand-built grid cannot reach a manifest."""
        n_ok = type(self.n_ic) is int and MIN_IC_COUNT <= self.n_ic <= MAX_IC_COUNT
        ok = isinstance(self.fixture_id, str) and bool(self.fixture_id.strip()) and n_ok
        flags = self.single_fixture_only is True and self.rng_used is False
        if not (ok and flags and type(self.state_dim) is int and self.state_dim == STATE_DIM):
            raise ICGridBoundsError("CanonicalICGrid header violates the grid contract")
        rec_rad = _scalar(
            self.recovery_threshold_rad, "recovery_threshold_rad", ICGridBoundsError, True
        )
        amps = _f64(self.amplitudes_rad, (self.n_ic,), "amplitudes_rad", ICGridBoundsError)
        states = _f64(self.states, (self.n_ic, STATE_DIM), "states", ICGridBoundsError)
        if float(np.min(np.diff(amps))) <= SEPARATION_TOL:
            raise ICGridBoundsError("amplitudes_rad must be strictly increasing")
        if _min_pairwise_separation(states) <= SEPARATION_TOL:
            raise ICGridBoundsError("Duplicate or near-duplicate grid points")
        object.__setattr__(self, "recovery_threshold_rad", rec_rad)
        object.__setattr__(self, "amplitudes_rad", amps)
        object.__setattr__(self, "states", states)


@dataclass(frozen=True)
class A4ThresholdEvaluation:
    """Result of A-4 pre-execution threshold evaluation."""

    fixture_id: str
    p_k_m: npt.NDArray[np.float64]
    d_k: npt.NDArray[np.float64]
    lead_time_s: float
    flag_precedes_failure: bool
    rad_space_pass: bool
    metre_readout_pass: bool
    space_transfer_mode: str
    metre_bound_certified: bool
    is_measured_residual: bool
    single_fixture_only: bool
    generalizable_claim_allowed: bool
    public_claim_unlocked: bool


@dataclass(frozen=True)
class SpaceDisagreementReport:
    """Joint-angle vs distal-tip disagreement-rate report."""

    n_ic: int
    disagreement_count: int
    rad_pass_metre_fail_count: int
    rad_fail_metre_pass_count: int
    disagreement_rate: float
    rad_space_pass: npt.NDArray[np.bool_]
    metre_readout_pass: npt.NDArray[np.bool_]


def build_canonical_ic_grid(
    *,
    fixture_id: str,
    x_nominal: npt.ArrayLike,
    unit_direction: npt.ArrayLike,
    amplitudes_rad: npt.ArrayLike,
    lower_bounds: npt.ArrayLike,
    upper_bounds: npt.ArrayLike,
    recovery_threshold_rad: float,
) -> CanonicalICGrid:
    """Build a canonical, sorted IC perturbation grid in R^4 with zero RNG."""
    if not isinstance(fixture_id, str) or not fixture_id.strip():
        raise ICGridBoundsError("fixture_id must be a non-empty string")
    rec_rad = _scalar(recovery_threshold_rad, "recovery_threshold_rad", ICGridBoundsError, True)
    x_nom = _f64(x_nominal, (STATE_DIM,), "x_nominal", ICGridBoundsError)
    e_dir = _f64(unit_direction, (STATE_DIM,), "unit_direction", ICGridBoundsError)
    if abs(float(np.linalg.norm(e_dir)) - 1.0) > SEPARATION_TOL:
        raise ICGridBoundsError("unit_direction must have Euclidean norm 1.0")
    lo = _f64(lower_bounds, (STATE_DIM,), "lower_bounds", ICGridBoundsError)
    hi = _f64(upper_bounds, (STATE_DIM,), "upper_bounds", ICGridBoundsError)
    if not bool(np.all(lo < hi)):
        raise ICGridBoundsError("lower_bounds must be < upper_bounds")

    amps = _f64(amplitudes_rad, (None,), "amplitudes_rad", ICGridBoundsError)
    n_ic = int(amps.shape[0])
    if n_ic < MIN_IC_COUNT or n_ic > MAX_IC_COUNT:
        raise ICGridBoundsError(f"n_ic must be in [{MIN_IC_COUNT}, {MAX_IC_COUNT}], got {n_ic}")

    raw = x_nom[None, :] + amps[:, None] * e_dir[None, :]
    order = sorted(
        range(n_ic), key=lambda i: (float(amps[i]), *(float(raw[i, d]) for d in range(4)))
    )
    s_amps = np.array(amps[order], dtype=np.float64)
    s_states = np.array(raw[order], dtype=np.float64)
    if (
        float(np.min(np.diff(s_amps))) <= SEPARATION_TOL
        or _min_pairwise_separation(s_states) <= SEPARATION_TOL
    ):
        raise ICGridBoundsError("Duplicate or near-duplicate grid points")
    if not bool(np.all(s_states >= lo[None, :]) and np.all(s_states <= hi[None, :])):
        raise ICGridBoundsError("Grid states violate box bounds")
    s_amps.setflags(write=False)
    s_states.setflags(write=False)
    return CanonicalICGrid(fixture_id, n_ic, STATE_DIM, rec_rad, True, False, s_amps, s_states)


def export_ic_fk_manifest(
    *, grid: CanonicalICGrid, kinematics: PlanarTwoLinkKinematics, amendment_sha256: str
) -> dict[str, Any]:
    """Export deterministic FK distal-tip manifest and SHA-256 digest."""
    if not isinstance(grid, CanonicalICGrid) or not isinstance(kinematics, PlanarTwoLinkKinematics):
        raise A4ThresholdContractError(
            "grid/kinematics must be CanonicalICGrid/PlanarTwoLinkKinematics"
        )
    if not isinstance(amendment_sha256, str) or not _SHA256_RE.fullmatch(amendment_sha256):
        raise A4ThresholdContractError("amendment_sha256 must be 64-char hex")
    members = [
        {
            "index": i,
            "amplitude_rad": float(grid.amplitudes_rad[i]),
            "x0": grid.states[i].tolist(),
            "p_k_m": kinematics.forward(grid.states[i, :2]).tolist(),
        }
        for i in range(grid.n_ic)
    ]
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "units": "m",
        "state_dim": grid.state_dim,
        "n_ic": grid.n_ic,
        "fixture_id": grid.fixture_id,
        "amendment_sha256": amendment_sha256,
        "single_fixture_only": grid.single_fixture_only,
        "rng_used": grid.rng_used,
        "members": members,
    }
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return {**payload, "manifest_sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest()}


def _validate_transfer(
    mode: str,
    certified: bool,
    rem_m: float | None,
    kin: PlanarTwoLinkKinematics,
    x_k: npt.NDArray[np.float64],
    p_k_m: npt.NDArray[np.float64],
) -> bool:
    """Check the rad-space to metre-space transfer mode against its certification."""
    if not isinstance(mode, str) or mode not in _VALID_MODES:
        raise SpaceTransferError(f"Unsupported space_transfer_mode: {mode!r}")
    if not isinstance(certified, (bool, np.bool_)):
        raise SpaceTransferError("metre_bound_certified must be a boolean")
    certified = bool(certified)
    if mode == "rad_space_only":
        if certified:
            raise SpaceTransferError("rad_space_only forbids metre_bound_certified=True")
        return certified
    if not certified or rem_m is None:
        raise SpaceTransferError("jacobian_linearized_metre requires certification & remainder")
    if x_k.shape[0] < 2:
        raise SpaceTransferError("jacobian_linearized_metre needs >= 2 steps for Taylor closure")
    rem = _scalar(rem_m, "remainder_bound_m", SpaceTransferError, pos=True)
    for k in range(x_k.shape[0] - 1):
        dq, dp = x_k[k + 1, :2] - x_k[k, :2], p_k_m[k + 1] - p_k_m[k]
        if float(np.linalg.norm(dp - kin.jacobian(x_k[k, :2]) @ dq)) > rem + PARITY_TOL:
            raise SpaceTransferError(f"Taylor closure failed at step {k}")
    return certified


def evaluate_a4_thresholds(
    *,
    fixture_id: str,
    kinematics: PlanarTwoLinkKinematics,
    x_k: npt.ArrayLike,
    x_next_fixture: npt.ArrayLike,
    a_k: npt.ArrayLike,
    b_k: npt.ArrayLike,
    u_k: npt.ArrayLike,
    q_ref_rad: npt.ArrayLike,
    t_flag_s: float,
    t_failure_s: float,
    recovery_threshold_rad: float,
    readout_threshold_m: float,
    space_transfer_mode: str,
    metre_bound_certified: bool,
    adr0003_board_status: str,
    remainder_bound_m: float | None = None,
) -> A4ThresholdEvaluation:
    """Evaluate frozen A-4 inputs and enforce Sci 4th clause & ADR-0003 gate."""
    if type(adr0003_board_status) is not str:
        raise A4ThresholdContractError("adr0003_board_status must be an exact str")
    if not isinstance(fixture_id, str) or not fixture_id.strip():
        raise A4ThresholdContractError("fixture_id must be a non-empty string")
    if not isinstance(kinematics, PlanarTwoLinkKinematics):
        raise A4ThresholdContractError("kinematics must be PlanarTwoLinkKinematics")
    t_flag, t_fail = _scalar(t_flag_s, "t_flag_s"), _scalar(t_failure_s, "t_failure_s")
    rec_rad = _scalar(recovery_threshold_rad, "recovery_threshold_rad", pos=True)
    read_m = _scalar(readout_threshold_m, "readout_threshold_m", pos=True)

    xk = _f64(x_k, (None, STATE_DIM), "x_k")
    k_n = int(xk.shape[0])
    if k_n < 1:
        raise A4ThresholdContractError("x_k must have >= 1 step")
    xnext = _f64(x_next_fixture, (k_n, STATE_DIM), "x_next_fixture")
    ak = _f64(a_k, (k_n, STATE_DIM, STATE_DIM), "a_k")
    uk = _f64(u_k, (k_n, None), "u_k")
    bk = _f64(b_k, (k_n, STATE_DIM, int(uk.shape[1])), "b_k")
    qref = _f64(q_ref_rad, (k_n, 2), "q_ref_rad")
    p_k = np.vstack([kinematics.forward(xk[k, :2]) for k in range(k_n)])
    certified = _validate_transfer(
        space_transfer_mode, metre_bound_certified, remainder_bound_m, kinematics, xk, p_k
    )
    d_k = xnext - (np.einsum("kij,kj->ki", ak, xk) + np.einsum("kij,kj->ki", bk, uk))
    p_k.setflags(write=False)
    d_k.setflags(write=False)
    lead_s = t_fail - t_flag
    p_ref = np.vstack([kinematics.forward(qref[k]) for k in range(k_n)])
    rad_ok = bool(float(np.max(np.linalg.norm(xk[:, :2] - qref, axis=1))) <= rec_rad)
    m_ok = bool(float(np.max(np.linalg.norm(p_k - p_ref, axis=1))) <= read_m)
    unlocked = adr0003_board_status == "APPROVED" and rad_ok and m_ok and lead_s > 0.0
    return A4ThresholdEvaluation(
        fixture_id,
        p_k,
        d_k,
        lead_s,
        lead_s > 0.0,
        rad_ok,
        m_ok,
        space_transfer_mode,
        certified,
        True,
        True,
        False,
        unlocked,
    )


def compute_space_disagreement_rate(
    *, rad_space_pass: npt.ArrayLike, metre_readout_pass: npt.ArrayLike
) -> SpaceDisagreementReport:
    """Compute honest disagreement counts and rate between rad-space and metre-space."""
    try:
        rad = np.array(np.asarray(rad_space_pass), copy=True)
        metre = np.array(np.asarray(metre_readout_pass), copy=True)
    except (TypeError, ValueError):
        raise A4ThresholdContractError("Boolean vectors must be rectangular arrays") from None
    if rad.dtype != np.bool_ or metre.dtype != np.bool_:
        raise A4ThresholdContractError("rad_space_pass and metre_readout_pass must be boolean")
    if rad.ndim != 1 or metre.ndim != 1 or rad.shape != metre.shape:
        raise A4ThresholdContractError("Boolean vectors must be 1-D with identical shape")
    n_ic = int(rad.shape[0])
    if n_ic < MIN_IC_COUNT or n_ic > MAX_IC_COUNT:
        raise A4ThresholdContractError(f"n_ic must be in [10, 20], got {n_ic}")
    r_pm = int(np.sum(rad & (~metre)))
    r_fm = int(np.sum((~rad) & metre))
    disagree = r_pm + r_fm
    rad.setflags(write=False)
    metre.setflags(write=False)
    return SpaceDisagreementReport(n_ic, disagree, r_pm, r_fm, disagree / n_ic, rad, metre)
