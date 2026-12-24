"""Two-order resultant parity and null-space ZTCF-invariance gate (#5122).

Companion regression gate to UpstreamDrift#13624 recorded-swing exports:

* ``validate_ud_swing_provenance`` locks the export metadata contract;
* ``verify_two_order_resultant_parity`` checks tip-to-tail ZTCF + ZVCF closure
  against the supplied total acceleration;
* ``verify_nullspace_ztcf_invariance`` checks that ZTCF is independent of the
  control torque and that constraint-range torques produce no acceleration.

All guards are explicit ``raise`` statements, so they stay active under ``-O``.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
from scipy.linalg import cho_solve

from src.affine_control.ztcf_zvcf_nullspace import _checked, _spd, compute_nullspace_projector

_SHA_RE = re.compile(r"[0-9a-f]{40}")
_EXPECTED_PROVENANCE: dict[str, object] = {
    "source_repository": "D-sorganization/UpstreamDrift",
    "upstream_issue": "UpstreamDrift#13624",
    "tree_dirty": False,
    "evaluation_mode": "instantaneous_pointwise",
    "zvcf_mode": "control_only",
    "zvcf_excludes_preload": True,
    "additive_rollout_allowed": False,
    "coordinate_frame": "z_up_rh",
}


class OrderParityContractError(ValueError):
    """A precondition of the #5122 order-parity gate was violated."""


class ProvenanceContractError(OrderParityContractError):
    """UpstreamDrift#13624 export provenance does not satisfy the contract."""


class OrderParityMismatchError(OrderParityContractError):
    """A parity, closure, or null-space invariant exceeded its tolerance."""


@dataclass(frozen=True)
class ProvenanceReport:
    """Accepted UD#13624 export provenance."""

    ok: bool
    upstream_commit: str
    frame_count: int
    duration_s: float


@dataclass(frozen=True)
class TwoOrderParityReport:
    """Tip-to-tail ZTCF/ZVCF resultants in both summation orders.

    ``order_parity_inf`` is zero by construction (IEEE addition commutes) and is
    not evidence; only ``closure_residual_inf`` can detect a wrong input.
    """

    ok: bool
    order_parity_inf: float
    closure_residual_inf: float
    resultant_ztcf_first: np.ndarray
    resultant_zvcf_first: np.ndarray


@dataclass(frozen=True)
class NullSpaceInvarianceReport:
    """Null-space torque perturbation and ZTCF-invariance residuals."""

    ok: bool
    ztcf_invariance_inf: float
    null_torque_accel_leak_inf: float
    act_delta_closure_inf: float
    constraint_tangency_inf: float
    a_ztcf: np.ndarray
    a_zvcf_ctrl: np.ndarray


def _array(
    name: str, value: object, error: type[ValueError] = OrderParityContractError
) -> np.ndarray:
    """Return a finite float64 copy; rejects bool, complex, NaN and Inf before coercion."""
    try:
        return np.array(_checked(name, value), dtype=np.float64, copy=True)
    except ValueError as exc:
        raise error(str(exc)) from exc


def _shaped(name: str, value: object, shape: tuple[int, ...]) -> np.ndarray:
    """Validated float64 array of exactly *shape*."""
    arr = _array(name, value)
    if arr.shape != shape:
        raise OrderParityContractError(f"shape mismatch: {name} must be {shape}, got {arr.shape}")
    return arr


def _tolerance(name: str, value: object) -> float:
    """Finite non-negative real scalar (bool rejected)."""
    if isinstance(value, bool | np.bool_) or not isinstance(value, int | float | np.floating):
        raise OrderParityContractError(f"{name} must be a real float")
    result = float(value)
    if not np.isfinite(result) or result < 0.0:
        raise OrderParityContractError(f"{name} must be finite and >= 0.0")
    return result


def _inf(arr: np.ndarray) -> float:
    """Infinity norm over all entries (0.0 for empty arrays)."""
    return float(np.max(np.abs(arr))) if arr.size else 0.0


def validate_ud_swing_provenance(meta: Mapping[str, object], time_s: object) -> ProvenanceReport:
    """Validate UpstreamDrift#13624 recorded-swing export provenance (REQ-5122-03).

    Raises:
        ProvenanceContractError: on any missing/mismatched key, a non-canonical
            commit SHA, or a time axis that is not 1-D, finite, strictly
            increasing, and at least two samples long.
    """
    for key, expected in _EXPECTED_PROVENANCE.items():
        actual = meta.get(key)
        if type(actual) is not type(expected) or actual != expected:
            raise ProvenanceContractError(f"{key} must be {expected!r}, got {actual!r}")
    commit = meta.get("upstream_commit")
    if not isinstance(commit, str) or _SHA_RE.fullmatch(commit) is None:
        raise ProvenanceContractError("upstream_commit must be a lowercase 40-hex SHA")
    t = _array("time_s", time_s, ProvenanceContractError)
    if t.ndim != 1 or t.size < 2 or not np.all(np.diff(t) > 0.0):
        raise ProvenanceContractError("time_s must be 1-D, len >= 2, strictly increasing")
    return ProvenanceReport(
        ok=True, upstream_commit=commit, frame_count=int(t.size), duration_s=float(t[-1] - t[0])
    )


def verify_two_order_resultant_parity(
    a_ztcf: object,
    a_zvcf_ctrl: object,
    a_total: object,
    *,
    parity_atol: float = 1e-14,
    closure_atol: float = 1e-12,
) -> TwoOrderParityReport:
    """Check that ZTCF + ZVCF closes on the supplied a_total (INV-5122-01).

    This is a closure check only: ``a_total`` must come from a route independent
    of ``a_ztcf``, otherwise a wrong drift cancels.
    Accepts a single frame ``(n_v,)`` or a batch ``(T, n_v)``.
    """
    parity_tol = _tolerance("parity_atol", parity_atol)
    closure_tol = _tolerance("closure_atol", closure_atol)
    ztcf_arr = _array("a_ztcf", a_ztcf)
    if ztcf_arr.ndim not in (1, 2):
        raise OrderParityContractError("a_ztcf must be (n_v,) or (T, n_v)")
    zvcf_arr = _shaped("a_zvcf_ctrl", a_zvcf_ctrl, ztcf_arr.shape)
    total_arr = _shaped("a_total", a_total, ztcf_arr.shape)
    ztcf_first = ztcf_arr + zvcf_arr
    zvcf_first = zvcf_arr + ztcf_arr
    parity = _inf(ztcf_first - zvcf_first)
    closure = max(_inf(ztcf_first - total_arr), _inf(zvcf_first - total_arr))
    if parity > parity_tol or closure > closure_tol:
        raise OrderParityMismatchError(
            f"two-order parity {parity:.3e} (tol {parity_tol:.1e}) / "
            f"closure {closure:.3e} (tol {closure_tol:.1e})"
        )
    return TwoOrderParityReport(True, parity, closure, ztcf_first, zvcf_first)


@dataclass(frozen=True)
class _ConstrainedSystem:
    """Validated constrained system with accelerations a = M^-1 P_N^T f."""

    factor: tuple[np.ndarray, bool]
    projector_t: np.ndarray
    B: np.ndarray
    h: np.ndarray

    def accel(self, force: np.ndarray) -> np.ndarray:
        """Constrained acceleration produced by generalized force *force*."""
        return np.asarray(cho_solve(self.factor, self.projector_t @ force), dtype=np.float64)

    def ztcf(self) -> np.ndarray:
        """Zero-torque counterfactual acceleration (independent of u)."""
        return self.accel(-self.h)

    def zvcf_ctrl(self, u: np.ndarray) -> np.ndarray:
        """Control-only acceleration contribution of actuator command *u*."""
        return self.accel(self.B @ u)

    def total(self, u: np.ndarray) -> np.ndarray:
        """Total constrained acceleration under actuator command *u*."""
        return self.accel(self.B @ u - self.h)


def _build_system(M: object, J: object, B: object, h: object, eps: float) -> _ConstrainedSystem:
    """Validate (M, J, B, h, eps) per REQ-5122-01/02 and build the projector."""
    eps_value = _tolerance("eps", eps)
    M_arr = _array("M", M)
    if M_arr.ndim != 2 or M_arr.shape[0] != M_arr.shape[1]:
        raise OrderParityContractError("M must be square (n_v, n_v)")
    n_v = M_arr.shape[0]
    J_arr = _array("J", J)
    if J_arr.ndim != 2 or J_arr.shape[0] < 1 or J_arr.shape[1] != n_v:
        raise OrderParityContractError(f"J must be (m >= 1, {n_v})")
    B_arr = _array("B", B)
    if B_arr.ndim != 2 or B_arr.shape[0] != n_v:
        raise OrderParityContractError(f"B must be ({n_v}, n_u)")
    h_arr = _shaped("h", h, (n_v,))
    try:
        factor = _spd("M", M_arr)
        projector = compute_nullspace_projector(M_arr, J_arr, eps_value)
    except ValueError as exc:
        raise OrderParityContractError(str(exc)) from exc
    return _ConstrainedSystem(factor, projector.T, B_arr, h_arr)


def verify_nullspace_ztcf_invariance(
    M: object,
    J: object,
    B: object,
    h: object,
    u: object,
    delta_u_null: object,
    delta_u_act: object,
    *,
    eps: float = 0.0,
    inv_atol: float = 1e-12,
) -> NullSpaceInvarianceReport:
    """Check ZTCF invariance and null-space torque behaviour (INV-5122-02).

    The ZTCF-split residual is bounded relative to the accelerations it is made
    of, ``inv_atol * max(1, max |total|_inf, max |zvcf_ctrl|_inf)``, because its
    rounding scales with them; a fixed absolute bound rejects valid large loads.
    The strict constraint-range leak and tangency checks apply at ``eps == 0``
    (exact projector); with Tikhonov ``eps > 0`` they are reported, not enforced.
    """
    system = _build_system(M, J, B, h, eps)
    tol = _tolerance("inv_atol", inv_atol)
    n_u = system.B.shape[1]
    u_arr = _shaped("u", u, (n_u,))
    du_null = _shaped("delta_u_null", delta_u_null, (n_u,))
    du_act = _shaped("delta_u_act", delta_u_act, (n_u,))
    a_ztcf = system.ztcf()
    splits = [(system.total(u_arr + du), system.zvcf_ctrl(u_arr + du)) for du in (du_null, du_act)]
    ztcf_drift = max(_inf(total - ctrl - a_ztcf) for total, ctrl in splits)
    split_terms = [value for total, ctrl in splits for value in (total, ctrl)]
    drift_tol = tol * max(1.0, *(_inf(term) for term in split_terms))
    null_leak = _inf(system.zvcf_ctrl(du_null))
    delta_act = system.zvcf_ctrl(du_act)
    act_closure = _inf(system.total(u_arr + du_act) - system.total(u_arr) - delta_act)
    tangency = _inf(_array("J", J) @ delta_act)
    strict = eps == 0.0
    if ztcf_drift > drift_tol or act_closure > tol:
        raise OrderParityMismatchError(
            f"ztcf drift {ztcf_drift:.3e} (tol {drift_tol:.3e}), closure {act_closure:.3e}"
        )
    if strict and (null_leak > tol or tangency > tol):
        raise OrderParityMismatchError(f"null leak {null_leak:.3e}, tangency {tangency:.3e}")
    return NullSpaceInvarianceReport(
        ok=True,
        ztcf_invariance_inf=ztcf_drift,
        null_torque_accel_leak_inf=null_leak,
        act_delta_closure_inf=act_closure,
        constraint_tangency_inf=tangency,
        a_ztcf=a_ztcf,
        a_zvcf_ctrl=system.zvcf_ctrl(u_arr),
    )
