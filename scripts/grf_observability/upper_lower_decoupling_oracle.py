"""Float64 oracle for upper/lower closed-loop multiplier decoupling (Epic #5968).

With ``q = [q_b, q_L, q_U]`` and loops of disjoint joint support,
``ker(J_total^T)`` always contains ``N_lower (+) N_upper``; equality holds exactly
when the loops' joint-silent multipliers share no base wrench. The probes make
the conditional claim falsifiable: an upper squeeze leaks nothing into the GRF
at fixed kinematics, but an upper acceleration change does (Fleet Critic
Finding 5). Pure NumPy; every contract raises ``DecouplingOracleError``.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

DEFAULT_RCOND = 1e-12
DIRECT_SUM_TOL = 1e-10  # Frobenius projector mismatch tolerated as round-off
_ROUNDOFF = 1e3 * np.finfo(np.float64).eps
_BASE_DIMS = (3, 6)  # planar and spatial floating bases


class DecouplingOracleError(ValueError):
    """A precondition, invariant, or postcondition of the oracle failed."""


def _require_count(name: str, value: object, minimum: int) -> None:
    if isinstance(value, bool | np.bool_) or not isinstance(value, int | np.integer):
        raise DecouplingOracleError(f"{name} must be an integer, got {value!r}")
    if value < minimum:
        raise DecouplingOracleError(f"{name} must be >= {minimum}, got {value}")


@dataclass(frozen=True)
class PartitionDims:
    """Sizes of the base, lower-joint, and upper-joint coordinate blocks."""

    d: int
    n_lower: int
    n_upper: int

    def __post_init__(self) -> None:
        _require_count("d", self.d, 1)
        if self.d not in _BASE_DIMS:
            raise DecouplingOracleError(f"d must be one of {_BASE_DIMS}, got {self.d}")
        _require_count("n_lower", self.n_lower, 1)
        _require_count("n_upper", self.n_upper, 1)

    @property
    def n_v(self) -> int:
        """Total number of generalized velocities."""
        return self.d + self.n_lower + self.n_upper

    @property
    def lower_cols(self) -> slice:
        """Columns of the lower-body joints."""
        return slice(self.d, self.d + self.n_lower)

    @property
    def upper_cols(self) -> slice:
        """Columns of the upper-body joints."""
        return slice(self.d + self.n_lower, self.n_v)


@dataclass(frozen=True)
class DecouplingReport:
    """Dimensions of the multiplier null spaces and the direct-sum verdict."""

    dim_lower: int
    dim_upper: int
    dim_total: int
    coupling_defect: int
    projector_residual: float
    direct_sum_holds: bool


@dataclass(frozen=True)
class SqueezeLeakageReport:
    """Infinity-norm responses to an upper multiplier change at fixed kinematics."""

    base_wrench_leak_inf: float
    grf_leak_inf: float
    lower_torque_leak_inf: float
    upper_torque_delta_inf: float


@dataclass(frozen=True)
class KinematicShiftReport:
    """Base wrench and minimum-norm GRF shift caused by an upper acceleration change."""

    delta_base_wrench: np.ndarray
    delta_grf_min_norm: np.ndarray
    grf_shift_norm: float
    wrench_closure_inf: float


def _as_float64(name: str, value: object, ndim: int) -> np.ndarray:
    array = np.asarray(value)
    if array.dtype.kind not in "fiu":
        raise DecouplingOracleError(f"{name} must be real numeric, got dtype {array.dtype}")
    if array.ndim != ndim or array.size == 0:
        raise DecouplingOracleError(f"{name} must be a non-empty {ndim}-D array")
    result = np.array(array, dtype=np.float64, copy=True)
    if not np.all(np.isfinite(result)):
        raise DecouplingOracleError(f"{name} contains NaN or infinite entries")
    return result


def _validate_rcond(rcond: float) -> None:
    if isinstance(rcond, bool) or not isinstance(rcond, float | int):
        raise DecouplingOracleError(f"rcond must be a real number, got {rcond!r}")
    if not 0.0 < float(rcond) < 1.0:
        raise DecouplingOracleError(f"rcond must lie in (0, 1), got {rcond}")


def _validate_jacobian(name: str, value: object, dims: PartitionDims) -> np.ndarray:
    jac = _as_float64(name, value, ndim=2)
    if jac.shape[1] != dims.n_v:
        raise DecouplingOracleError(f"{name} needs {dims.n_v} columns, got {jac.shape[1]}")
    return jac


def _validate_pair(
    j_lower: object, j_upper: object, dims: PartitionDims
) -> tuple[np.ndarray, np.ndarray]:
    lower = _validate_jacobian("j_lower", j_lower, dims)
    upper = _validate_jacobian("j_upper", j_upper, dims)
    if np.any(lower[:, dims.upper_cols] != 0.0):
        raise DecouplingOracleError("j_lower must not touch upper-joint columns")
    if np.any(upper[:, dims.lower_cols] != 0.0):
        raise DecouplingOracleError("j_upper must not touch lower-joint columns")
    return lower, upper


def _left_nullspace(jac: np.ndarray, rcond: float) -> np.ndarray:
    """Orthonormal basis of ker(jac^T), i.e. multipliers with zero generalized force."""
    u_mat, sing, _ = np.linalg.svd(jac, full_matrices=True)
    rank = 0 if sing.size == 0 or sing[0] == 0.0 else int(np.sum(sing > rcond * sing[0]))
    basis = u_mat[:, rank:]
    scale = max(float(np.linalg.norm(jac)), 1.0)
    bound = (rcond * np.sqrt(max(basis.shape[1], 1)) + _ROUNDOFF) * scale
    orthonormal = np.allclose(basis.T @ basis, np.eye(basis.shape[1]), atol=_ROUNDOFF)
    if not orthonormal or np.linalg.norm(jac.T @ basis) > bound:
        raise DecouplingOracleError("null-space basis failed its orthonormality invariant")
    return basis


def _projector(basis: np.ndarray) -> np.ndarray:
    projector: np.ndarray = basis @ basis.T
    return projector


def verify_upper_lower_decoupling(
    j_lower: np.ndarray, j_upper: np.ndarray, dims: PartitionDims, *, rcond: float = DEFAULT_RCOND
) -> DecouplingReport:
    """Check ker(J_total^T) == N_lower (+) N_upper for disjoint-support loops."""
    _validate_rcond(rcond)
    lower, upper = _validate_pair(j_lower, j_upper, dims)
    n_lower = _left_nullspace(lower, rcond)
    n_upper = _left_nullspace(upper, rcond)
    n_total = _left_nullspace(np.vstack([lower, upper]), rcond)
    m_lower, m_upper = lower.shape[0], upper.shape[0]
    block = np.zeros((m_lower + m_upper, m_lower + m_upper), dtype=np.float64)
    block[:m_lower, :m_lower] = _projector(n_lower)
    block[m_lower:, m_lower:] = _projector(n_upper)
    residual = float(np.linalg.norm(_projector(n_total) - block))
    defect = n_total.shape[1] - (n_lower.shape[1] + n_upper.shape[1])
    if defect < 0 or not np.isfinite(residual):
        raise DecouplingOracleError(f"coupling defect {defect} violates N_L (+) N_U <= N_total")
    return DecouplingReport(
        dim_lower=n_lower.shape[1],
        dim_upper=n_upper.shape[1],
        dim_total=n_total.shape[1],
        coupling_defect=defect,
        projector_residual=residual,
        direct_sum_holds=defect == 0 and residual <= DIRECT_SUM_TOL,
    )


def _inf_norm(vector: np.ndarray) -> float:
    return float(np.max(np.abs(vector))) if vector.size else 0.0


def probe_upper_squeeze_leakage(
    j_lower: np.ndarray,
    j_upper: np.ndarray,
    dims: PartitionDims,
    delta_lambda_upper: np.ndarray,
    *,
    rcond: float = DEFAULT_RCOND,
) -> SqueezeLeakageReport:
    """Propagate an upper multiplier change through the EOM with (q, v, vdot) fixed."""
    _validate_rcond(rcond)
    lower, upper = _validate_pair(j_lower, j_upper, dims)
    delta = _as_float64("delta_lambda_upper", delta_lambda_upper, ndim=1)
    if delta.shape[0] != upper.shape[0]:
        raise DecouplingOracleError(f"delta_lambda_upper needs {upper.shape[0]} entries")
    base_leak = upper[:, : dims.d].T @ delta
    grf = np.linalg.lstsq(lower[:, : dims.d].T, -base_leak, rcond=rcond)[0]
    return SqueezeLeakageReport(
        base_wrench_leak_inf=_inf_norm(base_leak),
        grf_leak_inf=_inf_norm(grf),
        lower_torque_leak_inf=_inf_norm(lower[:, dims.lower_cols].T @ grf),
        upper_torque_delta_inf=_inf_norm(upper[:, dims.upper_cols].T @ delta),
    )


def _validate_mass(value: object, dims: PartitionDims) -> np.ndarray:
    mass = _as_float64("mass", value, ndim=2)
    if mass.shape != (dims.n_v, dims.n_v):
        raise DecouplingOracleError(f"mass must be {dims.n_v}x{dims.n_v}, got {mass.shape}")
    if np.max(np.abs(mass - mass.T)) > _ROUNDOFF * np.max(np.abs(mass)):
        raise DecouplingOracleError("mass must be symmetric")
    try:
        np.linalg.cholesky(mass)
    except np.linalg.LinAlgError as exc:
        raise DecouplingOracleError("mass must be positive definite") from exc
    return mass


def _frozen(array: np.ndarray) -> np.ndarray:
    array.setflags(write=False)
    return array


def probe_kinematic_shift_grf(
    j_lower: np.ndarray,
    mass: np.ndarray,
    dims: PartitionDims,
    delta_dv_upper: np.ndarray,
    *,
    rcond: float = DEFAULT_RCOND,
) -> KinematicShiftReport:
    """Base wrench M_bU dvdot_U and the minimum-norm GRF that must balance it."""
    _validate_rcond(rcond)
    lower = _validate_jacobian("j_lower", j_lower, dims)
    if np.any(lower[:, dims.upper_cols] != 0.0):
        raise DecouplingOracleError("j_lower must not touch upper-joint columns")
    inertia = _validate_mass(mass, dims)
    dv_upper = _as_float64("delta_dv_upper", delta_dv_upper, ndim=1)
    if dv_upper.shape[0] != dims.n_upper:
        raise DecouplingOracleError(f"delta_dv_upper needs {dims.n_upper} entries")
    wrench = inertia[: dims.d, dims.upper_cols] @ dv_upper
    contact_map = lower[:, : dims.d].T
    grf = np.linalg.lstsq(contact_map, wrench, rcond=rcond)[0]
    return KinematicShiftReport(
        delta_base_wrench=_frozen(wrench),
        delta_grf_min_norm=_frozen(grf),
        grf_shift_norm=float(np.linalg.norm(grf)),
        wrench_closure_inf=_inf_norm(contact_map @ grf - wrench),
    )
