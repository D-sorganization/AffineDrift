"""Design-by-Contract checks of upper/lower closed-loop GRF decoupling (Refs #5968).

The golfer-club multibody is cut at L5/S1 and only wrenches reduced to the world origin are
observable across that cut. Every wrench in this module - per-foot ground truths, internal
stance wrenches, estimator and solver outputs - is a 6D vector ``w = [f, tau]`` in
np.float64, in the right-handed Z-up world frame, reduced to the world origin. Guards are
explicit ``if ...: raise ...`` so ``python -O`` cannot strip them.

The public audits are checks with stated coverage, not proofs: INV-4 checks a declared,
rank-verified grip-nullspace witness and INV-5 pins two admissible foot-wrench
alternatives, but neither establishes the property for every nullspace direction or load
case outside what is declared and exercised.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np

MAX_NESTING_DEPTH = 8
MAX_ABS_COMPONENT = 1e150
# A 6D wrench nullspace carries at most six independent directions, so a witness beyond
# this many rows is over-sampling, not coverage; the cap bounds the walk it implies.
MAX_WITNESS_ROWS = 64
_LEAF_TYPES = (int, float, np.integer, np.floating)
_PER_FOOT_KEYS = frozenset({"w_grf_left", "w_grf_right"})
REQUIRED_BOUNDARY_KEYS = frozenset(
    "mass_total_kg gravity_mps2 com_pos_m com_acc_mps2 centroidal_ang_mom_rate_nm".split()
)
PERMITTED_BOUNDARY_KEYS = REQUIRED_BOUNDARY_KEYS | _PER_FOOT_KEYS | {"w_l5s1_net"}
FORBIDDEN_UPPER_INTERNAL_KEYS = frozenset(
    ("w_grip_internal", "tau_wrist_internal", "grip_nullspace_alpha", "shaft_internal_strain")
)


class DecouplingContractError(Exception):
    """Base exception for the GRF loop-decoupling contract."""


class DecouplingTypeError(DecouplingContractError, TypeError):
    """Bool, string, None or any other non-numeric boundary leaf."""


class DecouplingRecursionError(DecouplingContractError, ValueError):
    """Nesting beyond MAX_NESTING_DEPTH, or a cyclic container reference."""


class DecouplingDomainError(DecouplingContractError, ValueError):
    """Shape mismatch, non-finite/overflowing value, or non-positive mass."""


class SignalBoundaryError(DecouplingContractError, ValueError):
    """Upper-loop internals or unsplit base keys crossing the L5/S1 boundary."""


class DecouplingInvariantError(DecouplingContractError, RuntimeError):
    """A postcondition or physical decoupling invariant is violated."""


@dataclass(frozen=True)
class GripNullspaceWitness:
    """Declared grip-nullspace directions, in the world frame at the world origin.

    ``basis`` holds one 6D wrench direction per row; ``coverage`` is the number of
    independent directions the caller asserts the basis carries. The audit verifies that
    the basis really carries at least ``coverage`` independent directions (numerical
    rank), but the span itself is trusted: it cannot be derived here without the grip
    Jacobian. A witness is not a proof of invariance - directions outside ``span(basis)``
    are never exercised.
    """

    basis: Any
    coverage: int


@dataclass(frozen=True)
class GripNullspaceQuery:
    """One evaluation request for the upper-loop total-GRF estimator.

    ``basis`` is the validated, read-only ``(k, 6)`` grip-nullspace basis in the world
    frame reduced to the world origin; ``direction`` is the row being evaluated, or
    ``None`` for the unperturbed (zero grip circulation) baseline. Carrying the whole
    basis in one query object keeps the callback single-argument and lets a Jacobian
    witness be added later without changing its arity.
    """

    boundary_state: Mapping[str, Any]
    basis: np.ndarray
    direction: int | None


class GripNullspaceEstimator(Protocol):
    """Evaluator of the 6D total GRF wrench for one grip-nullspace query.

    Returns a 6D wrench in the world frame reduced to the world origin. The callback is a
    per-query evaluator only: the basis and its declared coverage are owned and verified
    by ``audit_upper_loop_invariance``, never trusted from the callback.
    """

    def __call__(self, query: GripNullspaceQuery, /) -> np.ndarray: ...


def _leaves(value: Any, budget: int, depth: int = 0, active: set[int] | None = None) -> list[float]:
    """Flatten numeric containers to at most ``budget`` floats, failing closed on width,
    cycles, depth and leaf types.

    ``budget`` is the caller's declared component count. An over-wide container is refused
    from its own size, before anything is copied: flattening first and comparing the
    flattened shape afterwards turns a cheap to declare input (a ``range``, a strided view)
    into a raw ``MemoryError`` that escapes this module's typed errors entirely.
    """
    seen = set() if active is None else active
    if isinstance(value, np.ndarray):
        if value.size > budget:
            raise DecouplingDomainError(f"container of {value.size} leaves over budget {budget}")
        value, depth = value.tolist(), depth + 1
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        if depth > MAX_NESTING_DEPTH or id(value) in seen:
            raise DecouplingRecursionError(f"cyclic container or depth > {MAX_NESTING_DEPTH}")
        seen.add(id(value))
        leaves: list[float] = []
        for child in value:
            if len(leaves) >= budget:
                raise DecouplingDomainError(f"container holds more than {budget} leaves")
            leaves.extend(_leaves(child, budget - len(leaves), depth + 1, seen))
        seen.discard(id(value))
        return leaves
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, _LEAF_TYPES):
        raise DecouplingTypeError(f"unsupported boundary leaf: {type(value).__name__}")
    # Gate integer magnitude before coercion: float(10**400) raises a raw OverflowError.
    if isinstance(value, (int, np.integer)) and abs(int(value)) > MAX_ABS_COMPONENT:
        raise DecouplingDomainError(f"overflowing component: {value!r}")
    number = float(value)
    if not np.isfinite(number) or abs(number) > MAX_ABS_COMPONENT:
        raise DecouplingDomainError(f"non-finite or overflowing component: {number!r}")
    return [number]


def _vector(value: Any, name: str, size: int) -> np.ndarray:
    """Validate a flat (size,) vector as a read-only float64 array."""
    arr = np.asarray(_leaves(value, size), dtype=np.float64)
    if arr.shape != (size,):
        raise DecouplingDomainError(f"{name} must have shape ({size},), got {arr.shape}")
    arr.setflags(write=False)
    return arr


def _tolerance(value: Any) -> float:
    """Validate a non-negative finite relative tolerance."""
    tol = float(_vector(value, "tol", 1)[0])
    if tol < 0.0:
        raise DecouplingDomainError(f"tol must be non-negative, got {tol!r}")
    return tol


def _matrix(value: Any, name: str, columns: int, max_rows: int) -> np.ndarray:
    """Validate a nonempty (rows, columns) matrix as a read-only float64 array.

    Rows are counted before the first one is walked, so an oversized matrix is refused by
    inspection rather than after being copied into a Python list.
    """
    if isinstance(value, np.ndarray):
        rows: Any = value
    elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        rows = value
    else:
        raise DecouplingTypeError(f"{name} must be a sequence of rows")
    if not len(rows):
        raise DecouplingDomainError(f"{name} must be nonempty")
    if len(rows) > max_rows:
        raise DecouplingDomainError(f"{name} must have at most {max_rows} rows, got {len(rows)}")
    validated = [_vector(row, f"{name}[{index}]", columns) for index, row in enumerate(rows)]
    matrix = np.vstack(validated)
    matrix.setflags(write=False)
    return matrix


def _validated_witness(value: Any) -> GripNullspaceWitness:
    """Check a grip-nullspace witness's declared coverage against its actual rank."""
    if not isinstance(value, GripNullspaceWitness):
        raise DecouplingTypeError(
            f"grip_nullspace_witness must be a GripNullspaceWitness, got {type(value).__name__}"
        )
    basis = _matrix(value.basis, "grip_nullspace_witness.basis", 6, MAX_WITNESS_ROWS)
    coverage = value.coverage
    if isinstance(coverage, (bool, np.bool_)) or not isinstance(coverage, (int, np.integer)):
        raise DecouplingTypeError(f"coverage must be an integer, got {type(coverage).__name__}")
    declared = int(coverage)
    if declared < 1:
        raise DecouplingDomainError(f"coverage must be at least 1, got {declared}")
    peaks = np.max(np.abs(basis), axis=1)
    if np.any(peaks == 0.0):
        raise DecouplingDomainError(
            "grip_nullspace_witness.basis rows must be nonzero: a zero row is not a direction"
        )
    # Rank is invariant to the nonzero row scaling, which keeps the SVD finite at 1e150.
    rank = int(np.linalg.matrix_rank(basis / peaks[:, None]))
    if rank < declared:
        raise DecouplingDomainError(
            f"declared coverage {declared} exceeds the basis rank {rank}: a sampled check "
            "cannot certify directions the witness does not carry"
        )
    return GripNullspaceWitness(basis=basis, coverage=declared)


def _scaled_norm(value: np.ndarray, name: str) -> float:
    """2-norm computed with max-abs pre-scaling, so no raw component is ever squared.

    Squaring leaves past sqrt(float64 max) overflows ``x.dot(x)`` to ``inf``, letting a
    caller compare a residual the verifier never evaluated (and, on ``nan``, silently
    pass). The pre-scaled form is exactly homogeneous - a uniformly scaled input keeps
    its verdict - and returns a finite float64 for every representable magnitude; a
    magnitude that still cannot be represented raises instead of returning a verdict.
    """
    peak = float(np.max(np.abs(value))) if value.size else 0.0
    if not np.isfinite(peak):
        raise DecouplingDomainError(f"non-finite operand magnitude: {name} peak={peak!r}")
    if peak == 0.0:
        return 0.0
    norm = peak * float(np.linalg.norm(value / peak))
    if not np.isfinite(norm):
        raise DecouplingDomainError(f"operand magnitude overflows float64: {name} peak={peak!r}")
    return norm


def _difference(actual: np.ndarray, expected: np.ndarray, name: str) -> np.ndarray:
    """Subtract validated operands, rejecting any magnitude that overflows the difference."""
    diff: np.ndarray = actual - expected
    if not np.all(np.isfinite(diff)):
        raise DecouplingDomainError(f"non-finite {name} difference: magnitude overflows float64")
    return diff


def _relative_limit(tol: float, *values: np.ndarray) -> float:
    """Scale ``tol`` by the largest operand norm (never a bare absolute bound)."""
    scale = max((1.0, *(_scaled_norm(value, "operand") for value in values)))
    limit = tol * scale
    if not np.isfinite(limit):
        raise DecouplingDomainError(f"relative limit is not finite: tol={tol!r} scale={scale!r}")
    return limit


_WRENCH_BLOCKS = (("force", slice(0, 3)), ("moment", slice(3, 6)))


def _wrench_limits(tol: float, *operands: np.ndarray) -> list[tuple[str, slice, float]]:
    """Independent budgets per physical block of a 6D wrench.

    Force (N) and moment (N.m) are not commensurable, so one norm over all six
    components lets a residual that is large in one unit hide behind the
    magnitude of the other. Each block is scaled only by its own operands, and
    no characteristic length is invented to convert between the units.
    """
    return [
        (label, block, _relative_limit(tol, *(operand[block] for operand in operands)))
        for label, block in _WRENCH_BLOCKS
    ]


def _validate_boundary_state(state: Any) -> Mapping[str, Any]:
    """Enforce the L5/S1 signal boundary before any numeric coercion (INV-1, INV-2)."""
    if not isinstance(state, Mapping):
        raise DecouplingTypeError(f"boundary state must be a mapping, got {type(state).__name__}")
    keys = set(state.keys())
    missing = REQUIRED_BOUNDARY_KEYS - keys
    if missing:
        raise DecouplingDomainError(f"boundary state is missing keys: {sorted(missing)}")
    forbidden = keys & FORBIDDEN_UPPER_INTERNAL_KEYS
    unexpected = keys - PERMITTED_BOUNDARY_KEYS
    if forbidden or unexpected:
        raise SignalBoundaryError(
            f"internals {sorted(forbidden, key=str)} / "
            f"unsplittable {sorted(unexpected, key=str)} at L5/S1"
        )
    return state


def estimate_total_grf_wrench(
    boundary_state: Mapping[str, Any], *, tol: float = 1e-9
) -> np.ndarray:
    """Total observable 6D GRF wrench reduced to the world origin (INV-1..INV-3)."""
    state = _validate_boundary_state(boundary_state)
    balance_tol = _tolerance(tol)
    mass = float(_vector(state["mass_total_kg"], "mass_total_kg", 1)[0])
    if mass <= 0.0:
        raise DecouplingDomainError(f"mass_total_kg must be positive, got {mass!r}")
    gravity = _vector(state["gravity_mps2"], "gravity_mps2", 3)
    com = _vector(state["com_pos_m"], "com_pos_m", 3)
    com_acc = _vector(state["com_acc_mps2"], "com_acc_mps2", 3)
    spin = _vector(state["centroidal_ang_mom_rate_nm"], "centroidal_ang_mom_rate_nm", 3)
    net_force = mass * (com_acc - gravity)
    wrench = np.concatenate((net_force, np.cross(com, net_force) + spin)).astype(np.float64)
    if not np.all(np.isfinite(wrench)):
        raise DecouplingDomainError("total GRF wrench is not finite")
    if _PER_FOOT_KEYS <= set(state.keys()):
        measured = _vector(state["w_grf_left"], "w_grf_left", 6)
        measured = measured + _vector(state["w_grf_right"], "w_grf_right", 6)
        diff = _difference(wrench, measured, "INV-3")
        for label, block, limit in _wrench_limits(balance_tol, wrench, measured):
            residual = _scaled_norm(diff[block], f"INV-3 {label}")
            if residual > limit:
                raise DecouplingInvariantError(
                    f"INV-3 {label} residual {residual:.3e} > {limit:.1e}"
                )
    wrench.setflags(write=False)
    return wrench


def audit_upper_loop_invariance(
    boundary_state: Mapping[str, Any],
    grip_nullspace_witness: GripNullspaceWitness,
    *,
    estimator_fn: GripNullspaceEstimator,
    tol: float = 1e-12,
) -> None:
    """Check the total-GRF estimator over a declared grip-nullspace basis (INV-4).

    This is a sampled regression check, not a proof of invariance. The witness declares
    a basis of 6D grip-nullspace wrenches and the number of independent directions it
    claims to cover; the audit verifies that the basis carries at least that many
    independent directions (numerical rank) and checks the estimator along every
    supplied row within the declared relative tolerance. Invariance outside
    ``span(basis)`` is not established, and the span itself is trusted rather than
    derived from a grip Jacobian.

    Every wrench is in the world frame reduced to the world origin. The estimator is
    queried through ``GripNullspaceQuery``: one argument carrying the validated basis
    and the row being evaluated (``None`` for the zero-circulation baseline), so a
    Jacobian or basis witness can be added to the query without changing its arity.
    """
    state = _validate_boundary_state(boundary_state)
    leak_tol = _tolerance(tol)
    if not callable(estimator_fn):
        raise DecouplingTypeError("estimator_fn must be callable")
    witness = _validated_witness(grip_nullspace_witness)
    baseline = _vector(
        estimator_fn(GripNullspaceQuery(state, witness.basis, None)), "estimator baseline", 6
    )
    for index in range(witness.basis.shape[0]):
        shifted = _vector(
            estimator_fn(GripNullspaceQuery(state, witness.basis, index)),
            f"estimator output[{index}]",
            6,
        )
        diff = _difference(shifted, baseline, "INV-4")
        for label, block, limit in _wrench_limits(leak_tol, baseline, shifted):
            leak = float(np.max(np.abs(diff[block])))
            if leak > limit:
                raise DecouplingInvariantError(
                    f"INV-4 direction {index} {label} leaks {leak:.3e} > {limit:.1e}"
                )


def audit_lower_split_observability(
    boundary_state: Mapping[str, Any],
    *,
    delta_stance: Any,
    single_foot_solver_fn: Callable[[Mapping[str, Any]], Any],
    tol: float = 1e-9,
) -> None:
    """Check the L/R foot split is unobservable from floating-base state alone (INV-5).

    Two-sided per-foot truth: both ``w_grf_left`` and ``w_grf_right`` are required and
    used; a state carrying only one foot is refused, because a one-sided truth cannot
    pin the opposed alternative.

    Wrench frames and origins: every wrench here - both per-foot ground truths,
    ``delta_stance`` and the solver output - is a 6D wrench in the right-handed Z-up
    world frame, reduced to the world origin. A per-foot wrench quoted without its
    frame and origin is not interpretable and is not accepted here.

    External-load assumption: gravity and the two ground-reaction wrenches are the only
    external loads. The declared pair must therefore sum to the centroidal Newton-Euler
    total GRF wrench (the INV-3 balance), and the two alternatives ``(w_L, w_R)`` and
    ``(w_L + delta_stance, w_R - delta_stance)`` are admissible under the same bilateral
    contact model: they share the origin and total, and differ by an opposite internal
    wrench. Unilateral and friction-cone feasibility is not checked.

    The solver is evaluated once, on the observables alone, and must match the left-foot
    truth of *both* alternatives within ``tol``. A single-valued function of the
    observables cannot do that when the alternatives differ, which is the unobservability
    claim.
    """
    state = _validate_boundary_state(boundary_state)
    split_tol = _tolerance(tol)
    if not callable(single_foot_solver_fn):
        raise DecouplingTypeError("single_foot_solver_fn must be callable")
    if not _PER_FOOT_KEYS <= set(state.keys()):
        raise DecouplingDomainError(
            "boundary state must declare both per-foot ground truths: a one-sided truth "
            "cannot pin the two admissible alternatives"
        )
    total = estimate_total_grf_wrench(state)
    left = _vector(state["w_grf_left"], "w_grf_left", 6)
    right = _vector(state["w_grf_right"], "w_grf_right", 6)
    stance = _vector(delta_stance, "delta_stance", 6)
    if not np.any(stance):
        raise DecouplingDomainError("delta_stance must be a non-zero internal stance wrench")
    alternatives = ((left, right), (left + stance, right - stance))
    for index, (alternative_left, alternative_right) in enumerate(alternatives):
        pair = alternative_left + alternative_right
        diff = _difference(pair, total, f"INV-5 alternative {index}")
        for label, block, limit in _wrench_limits(split_tol, pair, total):
            residual = _scaled_norm(diff[block], f"INV-5 alternative {index} {label}")
            if residual > limit:
                raise DecouplingInvariantError(
                    f"INV-5 alternative {index} {label} off total {residual:.3e} > {limit:.1e}"
                )
    observables = {key: value for key, value in state.items() if key not in _PER_FOOT_KEYS}
    claim = _vector(single_foot_solver_fn(observables), "solver output", 6)
    for index, (alternative_left, _alternative_right) in enumerate(alternatives):
        diff = _difference(claim, alternative_left, "INV-5")
        for label, block, limit in _wrench_limits(split_tol, claim, alternative_left):
            residual = _scaled_norm(diff[block], f"INV-5 {label}")
            if residual > limit:
                raise DecouplingInvariantError(
                    f"INV-5 {label} claim off alternative {index} " f"{residual:.3e} > {limit:.1e}"
                )


def audit_l5s1_partition_balance(
    w_grf_total: Any,
    w_l5s1_upper_to_lower: Any,
    w_lower_inertial_grav: Any,
    *,
    tol: float = 1e-9,
) -> None:
    """Enforce L5/S1 partition closure: w_grf_tot + w_L5S1 = w_lower_inertial_grav (INV-6)."""
    balance_tol = _tolerance(tol)
    total = _vector(w_grf_total, "w_grf_total", 6)
    cut = _vector(w_l5s1_upper_to_lower, "w_l5s1_upper_to_lower", 6)
    lower = _vector(w_lower_inertial_grav, "w_lower_inertial_grav", 6)
    combined: np.ndarray = total + cut
    diff = _difference(combined, lower, "INV-6")
    for label, block, limit in _wrench_limits(balance_tol, combined, lower):
        residual = _scaled_norm(diff[block], f"INV-6 {label}")
        if residual > limit:
            raise DecouplingInvariantError(f"INV-6 {label} residual {residual:.3e} > {limit:.1e}")
