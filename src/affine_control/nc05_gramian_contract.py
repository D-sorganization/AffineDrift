"""NC-05 discrete LTV backward reachability Gramian contract (Refs #5565).

Computes the backward discrete reachability Gramian sequence
``G_m = sum_{j=N-m}^{N-1} Phi(N, j+1) B_j B_j^T Phi(N, j+1)^T`` for
``x_{k+1} = A_k x_k + B_k u_k``, verifies symmetry, positive semidefiniteness,
and Loewner monotonicity across added steps, and evaluates the Tikhonov-
regularized minimum-energy control bound ``||u*(lambda)||_2^2`` for
``min_u ||u||_2^2 + lambda ||C u - x_target||_2^2``.

Every precondition and postcondition uses explicit ``raise`` (no bare
``assert``) so contracts remain active under ``python -O``.
"""

from __future__ import annotations

import math
import numbers
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

FloatArray = NDArray[np.float64]

_SYM_ATOL = 1e-12
_DEFAULT_PSD_TOL = 1e-10


class GramianContractError(ValueError):
    """Raised when an LTV Gramian input or invariant fails closed."""


@dataclass(frozen=True)
class LtvGramianResult:
    """Verified backward LTV reachability Gramian and regularized energy bound."""

    gramian: FloatArray
    step_gramians: tuple[FloatArray, ...]
    min_eigenvalue: float
    max_eigenvalue: float
    regularized_energy_bound: float
    regularized_control_norm_bound: float
    regularization_weight: float
    is_symmetric: bool
    is_psd: bool
    loewner_monotone: bool


def _require_finite_scalar(value: object, name: str, *, non_negative: bool = True) -> float:
    """Reject bool, non-real, NaN, and inf before float conversion."""
    if isinstance(value, bool | np.bool_) or not isinstance(value, numbers.Real):
        raise GramianContractError(f"{name} must be a real number, got {value!r}")
    number = float(value)
    if not math.isfinite(number):
        raise GramianContractError(f"{name} must be finite, got {number!r}")
    if non_negative and number < 0.0:
        raise GramianContractError(f"{name} must be >= 0, got {number!r}")
    return number


def _require_real_array(value: ArrayLike, name: str, ndim: int) -> FloatArray:
    """Reject bool/non-real/NaN/inf arrays before float64 coercion."""
    raw = value if isinstance(value, np.ndarray) else np.asarray(value, dtype=object)
    if raw.dtype == np.bool_ or any(
        isinstance(item, bool | np.bool_) for item in raw.ravel().tolist()
    ):
        raise GramianContractError(f"{name} must not contain boolean values")
    try:
        arr = np.array(value, dtype=np.float64, copy=True)
    except (TypeError, ValueError) as exc:
        raise GramianContractError(f"{name} must be numeric") from exc
    if arr.ndim != ndim:
        raise GramianContractError(f"{name} must be {ndim}D, got shape {arr.shape}")
    if arr.size == 0 or not bool(np.all(np.isfinite(arr))):
        raise GramianContractError(f"{name} must be non-empty and finite")
    return arr


def _symmetrize(matrix: FloatArray) -> FloatArray:
    """Return the exact symmetric part ``0.5 * (M + M^T)``."""
    return np.asarray(0.5 * (matrix + matrix.T), dtype=np.float64)


def _check_symmetric_psd(matrix: FloatArray, psd_tol: float, label: str) -> tuple[float, float]:
    """Verify matrix symmetry and PSD spectrum; return ``(min_eig, max_eig)``."""
    scale = max(1.0, float(np.linalg.norm(matrix, ord=np.inf)))
    asym = float(np.max(np.abs(matrix - matrix.T)))
    if asym > _SYM_ATOL * scale:
        raise GramianContractError(f"{label} is not symmetric (max asym {asym:.3e})")
    evals = np.linalg.eigvalsh(_symmetrize(matrix))
    min_eig = float(evals[0])
    max_eig = float(evals[-1])
    if min_eig < -psd_tol:
        raise GramianContractError(f"{label} is not PSD (min eig {min_eig:.3e})")
    return min_eig, max_eig


def _regularized_energy(gramian: FloatArray, target: FloatArray, weight: float) -> float:
    """Compute finite, weight-monotone ``x^T W (W + weight^{-1} I)^{-2} x``."""
    if weight == 0.0:
        return 0.0
    evals, evecs = np.linalg.eigh(_symmetrize(gramian))
    sigma = np.maximum(evals, 0.0)
    proj = evecs.T @ target
    denom = np.square(1.0 + weight * sigma)
    energy = float(np.sum(((weight * weight) * sigma / denom) * np.square(proj)))
    if not math.isfinite(energy):
        raise GramianContractError("regularized energy bound must be finite")
    return energy


def evaluate_ltv_gramian_contract(
    a_matrices: ArrayLike,
    b_matrices: ArrayLike,
    target_state: ArrayLike,
    *,
    regularization_weight: float = 1.0,
    psd_tol: float = _DEFAULT_PSD_TOL,
) -> LtvGramianResult:
    """Evaluate the backward discrete LTV reachability Gramian and energy bound.

    Preconditions:
        ``a_matrices`` has shape ``(N, n, n)``, ``b_matrices`` has shape
        ``(N, n, m)`` with ``N, n, m >= 1``, ``target_state`` has shape ``(n,)``,
        ``regularization_weight >= 0``, and ``psd_tol >= 0``. All inputs are
        finite non-boolean reals.

    Postconditions:
        Every step Gramian is symmetric and PSD, the sequence is Loewner-
        monotone (``G_{k+1} - G_k >= -psd_tol``), and the regularized energy
        and control-norm bounds are finite and non-decreasing in
        ``regularization_weight``.
    """
    weight = _require_finite_scalar(regularization_weight, "regularization_weight")
    tol = _require_finite_scalar(psd_tol, "psd_tol")
    a_seq = _require_real_array(a_matrices, "a_matrices", 3)
    b_seq = _require_real_array(b_matrices, "b_matrices", 3)
    target = _require_real_array(target_state, "target_state", 1)

    n_steps, state_dim, a_cols = a_seq.shape
    if state_dim != a_cols:
        raise GramianContractError(f"a_matrices must be square, got {a_seq.shape}")
    if b_seq.shape[0] != n_steps or b_seq.shape[1] != state_dim:
        raise GramianContractError(
            f"b_matrices shape {b_seq.shape} incompatible with a_matrices {a_seq.shape}"
        )
    if target.shape != (state_dim,):
        raise GramianContractError(
            f"target_state shape {target.shape} must match state_dim ({state_dim},)"
        )

    psi: FloatArray = np.eye(state_dim, dtype=np.float64)
    gramian: FloatArray = np.zeros((state_dim, state_dim), dtype=np.float64)
    step_gramians: list[FloatArray] = []
    min_eig = 0.0
    max_eig = 0.0

    for idx in range(n_steps - 1, -1, -1):
        mapped_b = psi @ b_seq[idx]
        increment = _symmetrize(mapped_b @ mapped_b.T)
        _check_symmetric_psd(increment, tol, f"step {idx} increment")
        next_gramian = _symmetrize(gramian + increment)
        min_eig, max_eig = _check_symmetric_psd(next_gramian, tol, f"step {idx} Gramian")
        _check_symmetric_psd(_symmetrize(next_gramian - gramian), tol, f"step {idx} Loewner delta")
        gramian = next_gramian
        frozen = gramian.copy()
        frozen.setflags(write=False)
        step_gramians.append(frozen)
        psi = psi @ a_seq[idx]

    energy = _regularized_energy(gramian, target, weight)
    norm_bound = math.sqrt(energy)
    if not (math.isfinite(energy) and math.isfinite(norm_bound)):
        raise GramianContractError("regularized control bounds must be finite")

    return LtvGramianResult(
        gramian=step_gramians[-1],
        step_gramians=tuple(step_gramians),
        min_eigenvalue=min_eig,
        max_eigenvalue=max_eig,
        regularized_energy_bound=energy,
        regularized_control_norm_bound=norm_bound,
        regularization_weight=weight,
        is_symmetric=True,
        is_psd=True,
        loewner_monotone=True,
    )
