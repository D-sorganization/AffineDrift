"""Design-by-Contract verification of upper/lower closed-loop GRF decoupling (Refs #5968).

The golfer-club multibody is cut at L5/S1 and only wrenches reduced to the world origin are
observable across that cut; each public function states the invariance (INV-1..6) it enforces.
Wrenches are ``w = [f, tau]`` in np.float64, right-handed Z-up SI, and guards are explicit
``if ...: raise ...`` so ``python -O`` cannot strip them.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from typing import Any

import numpy as np

MAX_NESTING_DEPTH = 8
MAX_ABS_COMPONENT = 1e150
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


def _leaves(value: Any, depth: int = 0, active: set[int] | None = None) -> list[float]:
    """Flatten numeric containers to floats, failing closed on cycles, depth and leaf types."""
    seen = set() if active is None else active
    if isinstance(value, np.ndarray):
        value, depth = value.tolist(), depth + 1
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        if depth > MAX_NESTING_DEPTH or id(value) in seen:
            raise DecouplingRecursionError(f"cyclic container or depth > {MAX_NESTING_DEPTH}")
        seen.add(id(value))
        leaves = [leaf for child in value for leaf in _leaves(child, depth + 1, seen)]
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
    arr = np.asarray(_leaves(value), dtype=np.float64)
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
    grip_nullspace_deltas: Sequence[Any],
    *,
    estimator_fn: Callable[[Mapping[str, Any], np.ndarray], Any],
    tol: float = 1e-12,
) -> None:
    """Prove grip-nullspace circulation cannot perturb the total GRF wrench (INV-4)."""
    state = _validate_boundary_state(boundary_state)
    leak_tol = _tolerance(tol)
    if not callable(estimator_fn):
        raise DecouplingTypeError("estimator_fn must be callable")
    if not isinstance(grip_nullspace_deltas, Sequence) or isinstance(
        grip_nullspace_deltas, (str, bytes)
    ):
        raise DecouplingTypeError("grip_nullspace_deltas must be a sequence of 6D wrenches")
    if len(grip_nullspace_deltas) == 0:
        raise DecouplingDomainError(
            "grip_nullspace_deltas must be nonempty: with no declared witness INV-4 would "
            "report a pass without ever exercising a perturbation"
        )
    steps = [
        _vector(delta, f"grip_nullspace_deltas[{index}]", 6)
        for index, delta in enumerate(grip_nullspace_deltas)
    ]
    if not any(np.any(step) for step in steps):
        raise DecouplingDomainError(
            "grip_nullspace_deltas must declare at least one nonzero 6D wrench witness: "
            "all-zero witnesses cannot perturb the estimator, so INV-4 would report a pass "
            "having tested nothing"
        )
    baseline = _vector(estimator_fn(state, np.zeros(6)), "estimator baseline", 6)
    for index, step in enumerate(steps):
        shifted = _vector(estimator_fn(state, step), f"estimator output[{index}]", 6)
        diff = _difference(shifted, baseline, "INV-4")
        for label, block, limit in _wrench_limits(leak_tol, baseline, shifted):
            leak = float(np.max(np.abs(diff[block])))
            if leak > limit:
                raise DecouplingInvariantError(
                    f"INV-4 delta {index} {label} leaks {leak:.3e} > {limit:.1e}"
                )


def audit_lower_split_observability(
    boundary_state: Mapping[str, Any],
    *,
    delta_stance: Any,
    single_foot_solver_fn: Callable[[Mapping[str, Any]], Any],
    tol: float = 1e-9,
) -> None:
    """Prove the L/R foot split is unobservable from floating-base state alone (INV-5)."""
    state = _validate_boundary_state(boundary_state)
    split_tol = _tolerance(tol)
    if not callable(single_foot_solver_fn):
        raise DecouplingTypeError("single_foot_solver_fn must be callable")
    if not _PER_FOOT_KEYS <= set(state.keys()):
        raise DecouplingDomainError("boundary state must declare both per-foot ground truths")
    left = _vector(state["w_grf_left"], "w_grf_left", 6)
    stance = _vector(delta_stance, "delta_stance", 6)
    if not np.any(stance):
        raise DecouplingDomainError("delta_stance must be a non-zero internal stance wrench")
    observables = {key: value for key, value in state.items() if key not in _PER_FOOT_KEYS}
    for truth in (left, left + stance):
        claim = _vector(single_foot_solver_fn(observables), "solver output", 6)
        diff = _difference(claim, truth, "INV-5")
        for label, block, limit in _wrench_limits(split_tol, claim, truth):
            residual = _scaled_norm(diff[block], f"INV-5 {label}")
            if residual > limit:
                raise DecouplingInvariantError(
                    f"INV-5 {label} claim off {residual:.3e} > {limit:.1e}"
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
