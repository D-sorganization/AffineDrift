"""A-4 joint-angle vs. distal-tip FK disagreement and Jacobian-linearization remainder audit."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

type Array = NDArray[np.float64]
STATE_DIM = 4
MIN_IC_COUNT = 10
MAX_IC_COUNT = 20
_VALID_PROOF_MODES = frozenset({"rad_space_only", "jacobian_linearized_metre"})


class A4AuditContractError(ValueError):
    """Raised when an A-4 disagreement audit precondition, invariant, or postcondition fails."""


class SpaceTransferError(A4AuditContractError):
    """Raised when rad-space to metre-space transfer or remainder bounds are violated."""


class SingleFixtureScopeError(A4AuditContractError):
    """Raised when the single-fixture claim boundary is violated."""


class ADR0003GateError(A4AuditContractError):
    """Raised when a public claim is requested without ADR-0003 APPROVED status."""


def _require(cond: bool, exc_type: type[A4AuditContractError], msg: str) -> None:
    """Raise ``exc_type`` with ``msg`` when ``cond`` is false (python -O-safe)."""
    if not cond:
        raise exc_type(msg)


def _as_f64_scalar(value: object, name: str) -> float:
    """Validate and coerce a finite non-bool real scalar to float."""
    _require(not isinstance(value, (bool, np.bool_)), A4AuditContractError, f"{name} is bool")
    if isinstance(value, (complex, np.complexfloating)):
        raise A4AuditContractError(f"{name} is complex")
    if not isinstance(value, (int, float, np.integer, np.floating)):
        raise A4AuditContractError(f"{name} must be real, not {type(value).__name__}")
    out = float(np.float64(value))
    _require(math.isfinite(out), A4AuditContractError, f"{name} must be finite")
    return out


def _as_f64_array(arr: object, expected_shape: tuple[int, ...] | None, name: str) -> Array:
    """Validate and copy an array-like input into a finite np.float64 ndarray."""
    try:
        raw = np.asarray(arr)
    except (TypeError, ValueError) as exc:
        raise A4AuditContractError(f"{name} invalid ndarray: {exc}") from exc
    _require(raw.dtype.kind in ("i", "u", "f"), A4AuditContractError, f"{name} non-real dtype")
    out = np.array(raw, dtype=np.float64, copy=True)
    _require(bool(np.all(np.isfinite(out))), A4AuditContractError, f"{name} has NaN/Inf")
    if expected_shape is not None:
        _require(out.shape == expected_shape, A4AuditContractError, f"{name} shape {out.shape}")
    return out


@dataclass(frozen=True)
class PlanarTwoLinkFK:
    """Planar two-link forward kinematics and analytical Jacobian in metres."""

    link1_m: float
    link2_m: float

    def __post_init__(self) -> None:
        """Validate positive link lengths."""
        l1, l2 = _as_f64_scalar(self.link1_m, "link1_m"), _as_f64_scalar(self.link2_m, "link2_m")
        _require(l1 > 0.0 and l2 > 0.0, A4AuditContractError, "link lengths must be > 0")
        object.__setattr__(self, "link1_m", l1)
        object.__setattr__(self, "link2_m", l2)

    def forward(self, q_rad: Array) -> Array:
        """Map joint configuration (q1, q2) in rad to distal-tip position (3,) in m."""
        q = _as_f64_array(q_rad, (2,), "q_rad")
        q1, q2 = float(q[0]), float(q[1])
        q12 = q1 + q2
        x = self.link1_m * math.cos(q1) + self.link2_m * math.cos(q12)
        y = self.link1_m * math.sin(q1) + self.link2_m * math.sin(q12)
        return np.array([x, y, 0.0], dtype=np.float64)

    def jacobian(self, q_rad: Array) -> Array:
        """Compute analytical Jacobian J_FK(q) of shape (3, 2) in m/rad."""
        q = _as_f64_array(q_rad, (2,), "q_rad")
        q1, q2 = float(q[0]), float(q[1])
        q12 = q1 + q2
        s1, c1, s12, c12 = math.sin(q1), math.cos(q1), math.sin(q12), math.cos(q12)
        return np.array(
            [
                [-self.link1_m * s1 - self.link2_m * s12, -self.link2_m * s12],
                [self.link1_m * c1 + self.link2_m * c12, self.link2_m * c12],
                [0.0, 0.0],
            ],
            dtype=np.float64,
        )


@dataclass(frozen=True)
class ResidualAuditReport:
    """Verified one-step measured residual audit result."""

    state_dim: int
    residual_source: str
    d_k: Array
    max_mismatch: float


@dataclass(frozen=True)
class LeadTimeReport:
    """Lead-time sign-convention audit result."""

    lead_time_s: float
    flag_precedes_failure: bool


@dataclass(frozen=True)
class ICDisagreementSample:
    """Single initial-condition snapshot for rad-vs-metre disagreement auditing."""

    fixture_id: str
    q_rad: Array
    dq_rad: Array
    t_failure_s: float
    t_flag_s: float

    def __post_init__(self) -> None:
        """Validate fixture_id, joint arrays, and event timestamps."""
        if not isinstance(self.fixture_id, str) or not self.fixture_id.strip():
            raise SingleFixtureScopeError("fixture_id must be a non-empty string")
        object.__setattr__(self, "q_rad", _as_f64_array(self.q_rad, (2,), "q_rad"))
        object.__setattr__(self, "dq_rad", _as_f64_array(self.dq_rad, (2,), "dq_rad"))
        object.__setattr__(self, "t_failure_s", _as_f64_scalar(self.t_failure_s, "t_failure_s"))
        object.__setattr__(self, "t_flag_s", _as_f64_scalar(self.t_flag_s, "t_flag_s"))


@dataclass(frozen=True)
class DisagreementAuditReport:
    """Frozen report for 10-20 IC rad-vs-metre disagreement and remainder audit."""

    fixture_id: str
    n_ic: int
    disagreement_count: int
    disagreement_rate: float
    max_remainder_m: float
    proof_mode: str
    metre_readout_guaranteed: bool
    single_fixture_only: bool
    cross_fixture_generalization_claimed: bool


def compute_jacobian_remainder_m(fk: PlanarTwoLinkFK, q_rad: Array, dq_rad: Array) -> float:
    """Compute exact Jacobian-linearization remainder ||FK(q+dq) - FK(q) - J_FK(q)dq||_2."""
    _require(isinstance(fk, PlanarTwoLinkFK), A4AuditContractError, "fk must be PlanarTwoLinkFK")
    q, dq = _as_f64_array(q_rad, (2,), "q_rad"), _as_f64_array(dq_rad, (2,), "dq_rad")
    rem = float(np.linalg.norm(fk.forward(q + dq) - fk.forward(q) - fk.jacobian(q) @ dq, ord=2))
    _require(math.isfinite(rem) and rem >= 0.0, A4AuditContractError, "remainder must be finite")
    return rem


def audit_one_step_residual(
    x_k: Array,
    x_next_fixture: Array,
    A_k: Array,
    B_k: Array,
    u_k: Array,
    *,
    reported_d_k: Array | None = None,
    atol: float = 1e-12,
) -> ResidualAuditReport:
    """Audit one-step measured residual d_k = x_{k+1}^{fixture} - (A_k x_k + B_k u_k)."""
    xk = _as_f64_array(x_k, (STATE_DIM,), "x_k")
    xnext = _as_f64_array(x_next_fixture, (STATE_DIM,), "x_next_fixture")
    ak = _as_f64_array(A_k, (STATE_DIM, STATE_DIM), "A_k")
    bk = _as_f64_array(B_k, None, "B_k")
    if bk.ndim != 2 or bk.shape[0] != STATE_DIM or bk.shape[1] < 1:
        raise A4AuditContractError(f"B_k must have shape (4, m) with m >= 1, got {bk.shape}")
    uk = _as_f64_array(u_k, (bk.shape[1],), "u_k")
    atol_f = _as_f64_scalar(atol, "atol")
    _require(atol_f >= 0.0, A4AuditContractError, "atol must be >= 0")

    d_k = xnext - (ak @ xk + bk @ uk)
    _require(bool(np.all(np.isfinite(d_k))), A4AuditContractError, "d_k must be finite")
    max_mismatch = 0.0
    if reported_d_k is not None:
        rep = _as_f64_array(reported_d_k, (STATE_DIM,), "reported_d_k")
        max_mismatch = float(np.max(np.abs(d_k - rep)))
        _require(max_mismatch <= atol_f, A4AuditContractError, f"d_k mismatch {max_mismatch}")
    return ResidualAuditReport(STATE_DIM, "measured_one_step_residual", d_k, max_mismatch)


def compute_lead_time_s(t_failure_s: float, t_flag_s: float) -> LeadTimeReport:
    """Compute lead time t_failure_s - t_flag_s; positive means flag precedes failure."""
    tf, tfl = _as_f64_scalar(t_failure_s, "t_failure_s"), _as_f64_scalar(t_flag_s, "t_flag_s")
    lead = float(np.float64(tf) - np.float64(tfl))
    _require(math.isfinite(lead), A4AuditContractError, "lead_time_s must be finite")
    return LeadTimeReport(lead_time_s=lead, flag_precedes_failure=(lead > 0.0))


def _validate_samples(
    samples: Sequence[ICDisagreementSample],
    single_fixture_only: bool,
    cross_fixture_generalization_claimed: bool,
) -> tuple[str, int]:
    """Validate 10-20 IC sample count and single-fixture claim boundary."""
    if not isinstance(samples, Sequence) or not all(
        isinstance(s, ICDisagreementSample) for s in samples
    ):
        raise A4AuditContractError("samples must be a Sequence of ICDisagreementSample")
    n_ic = len(samples)
    if type(n_ic) is not int or not (MIN_IC_COUNT <= n_ic <= MAX_IC_COUNT):
        raise A4AuditContractError(f"len(samples) must be in [10, 20], got {n_ic!r}")
    _require(single_fixture_only is True, SingleFixtureScopeError, "single_fixture_only != True")
    if cross_fixture_generalization_claimed is not False:
        raise SingleFixtureScopeError("cross_fixture_generalization_claimed != False")
    fixture_ids = {s.fixture_id for s in samples}
    _require(len(fixture_ids) == 1, SingleFixtureScopeError, f"mixed fixture_ids: {fixture_ids}")
    return next(iter(fixture_ids)), n_ic


def _validate_mode(
    proof_mode: str,
    metre_readout_guaranteed: bool,
    remainder_bound_m: float | None,
    public_claim_requested: bool,
    board_status: str,
) -> float | None:
    """Validate ADR-0003 gate and rad-vs-metre space-transfer preconditions."""
    if not isinstance(public_claim_requested, bool) or not isinstance(board_status, str):
        raise ADR0003GateError("invalid gate types")
    if public_claim_requested and board_status != "APPROVED":
        raise ADR0003GateError(f"public claim blocked with board_status={board_status!r}")
    if proof_mode not in _VALID_PROOF_MODES or not isinstance(metre_readout_guaranteed, bool):
        raise SpaceTransferError(f"invalid proof_mode={proof_mode!r}")
    if proof_mode == "rad_space_only":
        _require(metre_readout_guaranteed is False, SpaceTransferError, "rad_space_only conflict")
        return None
    _require(metre_readout_guaranteed is True, SpaceTransferError, "metre mode requires True")
    _require(remainder_bound_m is not None, SpaceTransferError, "remainder_bound_m required")
    bound = _as_f64_scalar(remainder_bound_m, "remainder_bound_m")
    _require(bound > 0.0, SpaceTransferError, f"remainder_bound_m must be > 0, got {bound}")
    return bound


def audit_ic_family_disagreement(
    samples: Sequence[ICDisagreementSample],
    fk: PlanarTwoLinkFK,
    recovery_threshold_rad: float,
    tip_threshold_m: float,
    *,
    proof_mode: str,
    metre_readout_guaranteed: bool,
    remainder_bound_m: float | None = None,
    single_fixture_only: bool = True,
    cross_fixture_generalization_claimed: bool = False,
    public_claim_requested: bool = False,
    board_status: str = "PENDING",
) -> DisagreementAuditReport:
    """Audit rad-vs-metre disagreement rate and Jacobian remainder across 10-20 ICs."""
    _require(isinstance(fk, PlanarTwoLinkFK), A4AuditContractError, "fk must be PlanarTwoLinkFK")
    rec_thresh = _as_f64_scalar(recovery_threshold_rad, "recovery_threshold_rad")
    tip_thresh = _as_f64_scalar(tip_threshold_m, "tip_threshold_m")
    _require(rec_thresh > 0.0 and tip_thresh > 0.0, A4AuditContractError, "thresholds must be > 0")
    fixture_id, n_ic = _validate_samples(
        samples, single_fixture_only, cross_fixture_generalization_claimed
    )
    bound = _validate_mode(
        proof_mode,
        metre_readout_guaranteed,
        remainder_bound_m,
        public_claim_requested,
        board_status,
    )

    disagreement_count, max_remainder_m = 0, 0.0
    for sample in samples:
        compute_lead_time_s(sample.t_failure_s, sample.t_flag_s)
        rad_err = float(np.linalg.norm(sample.dq_rad, ord=2))
        tip_delta = fk.forward(sample.q_rad + sample.dq_rad) - fk.forward(sample.q_rad)
        tip_err = float(np.linalg.norm(tip_delta, ord=2))
        if (rad_err <= rec_thresh) != (tip_err <= tip_thresh):
            disagreement_count += 1
        rem = compute_jacobian_remainder_m(fk, sample.q_rad, sample.dq_rad)
        max_remainder_m = max(max_remainder_m, rem)

    if bound is not None:
        _require(max_remainder_m <= bound, SpaceTransferError, f"rem {max_remainder_m} > {bound}")
    rate = float(np.float64(disagreement_count) / np.float64(n_ic))
    _require(math.isfinite(rate) and 0.0 <= rate <= 1.0, A4AuditContractError, "invalid rate")
    return DisagreementAuditReport(
        fixture_id,
        n_ic,
        disagreement_count,
        rate,
        max_remainder_m,
        proof_mode,
        metre_readout_guaranteed,
        single_fixture_only,
        cross_fixture_generalization_claimed,
    )
