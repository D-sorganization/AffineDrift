"""Clean-room contract tests for upper/lower closed-loop GRF decoupling (Refs #5968)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import pytest

from src.affinedrift.verification.grf_loop_decoupling import (
    DecouplingDomainError,
    DecouplingInvariantError,
    DecouplingRecursionError,
    DecouplingTypeError,
    GripNullspaceWitness,
    SignalBoundaryError,
    audit_l5s1_partition_balance,
    audit_lower_split_observability,
    audit_upper_loop_invariance,
    estimate_total_grf_wrench,
)

GRAVITY_M_S2 = 9.81


def _valid_boundary_state() -> dict[str, Any]:
    # Right-handed Z-up SI: m = 80 kg, g = [0, 0, -9.81], c = [0.1, -0.05, 0.95]
    # c_ddot = [1.5, -0.5, 2.19] -> f_tot = 80 * [1.5, -0.5, 12.0] = [120, -40, 960] N
    c = np.array([0.10, -0.05, 0.95], dtype=np.float64)
    f_tot = np.array([120.0, -40.0, 960.0], dtype=np.float64)
    h_dot = np.array([5.0, -12.0, 8.0], dtype=np.float64)
    tau_tot = np.cross(c, f_tot) + h_dot
    w_tot = np.concatenate([f_tot, tau_tot])
    w_left = 0.55 * w_tot
    w_right = 0.45 * w_tot
    return {
        "mass_total_kg": 80.0,
        "gravity_mps2": [0.0, 0.0, -GRAVITY_M_S2],
        "com_pos_m": c.tolist(),
        "com_acc_mps2": [1.5, -0.5, 2.19],
        "centroidal_ang_mom_rate_nm": h_dot.tolist(),
        "w_grf_left": w_left.tolist(),
        "w_grf_right": w_right.tolist(),
        "w_l5s1_net": [45.0, -15.0, -420.0, 12.0, 28.0, 4.0],
    }


def test_rejects_bool_disguised_as_int() -> None:
    state = _valid_boundary_state()
    state["mass_total_kg"] = True
    with pytest.raises(DecouplingTypeError):
        estimate_total_grf_wrench(state)

    state2 = _valid_boundary_state()
    state2["com_pos_m"] = [0.1, False, 0.95]
    with pytest.raises(DecouplingTypeError):
        estimate_total_grf_wrench(state2)


def test_rejects_cyclic_and_deep_containers() -> None:
    cyclic: dict[str, Any] = _valid_boundary_state()
    cyclic["com_pos_m"] = []
    cyclic["com_pos_m"].append(cyclic["com_pos_m"])
    with pytest.raises(DecouplingRecursionError):
        estimate_total_grf_wrench(cyclic)

    deep: Any = 1.0
    for _ in range(12):
        deep = [deep]
    bad_deep = _valid_boundary_state()
    bad_deep["com_pos_m"] = deep
    with pytest.raises(DecouplingRecursionError):
        estimate_total_grf_wrench(bad_deep)


@pytest.mark.parametrize("bad_scalar", [float("nan"), float("inf"), -float("inf"), 1e155])
def test_rejects_nan_inf_and_overflow(bad_scalar: float) -> None:
    state = _valid_boundary_state()
    state["com_acc_mps2"] = [bad_scalar, 0.0, 1.0]
    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(state)


def test_oversized_integer_leaf_is_domain_error_not_overflow() -> None:
    # float(10**400) raises a raw OverflowError; the guard must fail closed instead.
    state = _valid_boundary_state()
    state["mass_total_kg"] = 10**400
    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(state)

    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(_valid_boundary_state(), tol=10**400)


def test_relative_tolerance_cannot_saturate_to_inf() -> None:
    # Both leaves are within MAX_ABS_COMPONENT, so the wrench (~1e300) is finite, but
    # squaring it overflows the operand norm to inf and made INV-3 vacuous before.
    state = _valid_boundary_state()
    state["mass_total_kg"] = 1e150
    state["com_acc_mps2"] = [1e150, 0.0, 0.0]
    with pytest.raises(DecouplingInvariantError):
        estimate_total_grf_wrench(state)


def test_boundary_error_sorts_mixed_unexpected_keys() -> None:
    state = _valid_boundary_state()
    state[3] = 1.0  # type: ignore[index]
    state["zzz_extra"] = 1.0
    with pytest.raises(SignalBoundaryError):
        estimate_total_grf_wrench(state)


def test_signal_boundary_blocks_upper_internal_keys() -> None:
    state = _valid_boundary_state()
    state["w_grip_internal"] = [50.0, -50.0, 0.0, 2.0, -2.0, 1.0]
    with pytest.raises(SignalBoundaryError):
        estimate_total_grf_wrench(state)


def test_balanced_decoupled_fixture_passes() -> None:
    state = _valid_boundary_state()
    w_est = estimate_total_grf_wrench(state)
    w_meas = np.array(state["w_grf_left"]) + np.array(state["w_grf_right"])
    assert w_est.dtype == np.float64
    assert w_est.shape == (6,)
    assert np.allclose(w_est, w_meas, atol=1e-9, rtol=0.0)


def test_estimate_returns_read_only_float64() -> None:
    w_est = estimate_total_grf_wrench(_valid_boundary_state())
    with pytest.raises(ValueError):
        w_est[0] = 1.0


def test_nonpositive_mass_and_missing_keys_rejected() -> None:
    state = _valid_boundary_state()
    state["mass_total_kg"] = 0.0
    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(state)

    state["mass_total_kg"] = -12.5
    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(state)

    missing = _valid_boundary_state()
    del missing["com_acc_mps2"]
    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(missing)


def test_coupled_upper_leak_implementation_fails() -> None:
    state = _valid_boundary_state()
    witness = GripNullspaceWitness(basis=[_grip_direction()], coverage=1)

    # Decoupled reference passes
    audit_upper_loop_invariance(
        state,
        witness,
        estimator_fn=lambda query: estimate_total_grf_wrench(query.boundary_state),
    )

    # Coupled implementation leaking 1% of internal grip circulation MUST fail
    def leaking(query: Any) -> np.ndarray:
        base = estimate_total_grf_wrench(query.boundary_state)
        if query.direction is None:
            return base
        return base + 0.01 * query.basis[query.direction]

    with pytest.raises(DecouplingInvariantError):
        audit_upper_loop_invariance(state, witness, estimator_fn=leaking)


def test_coupled_single_foot_claim_fails_nullspace_swap() -> None:
    state = _valid_boundary_state()
    delta_stance = np.array([35.0, -20.0, 0.0, 0.0, 0.0, 5.0], dtype=np.float64)
    # A solver claiming unique left-foot recovery solely from total floating-base state
    # fails to distinguish (w_L, w_R) from (w_L + delta, w_R - delta).
    with pytest.raises(DecouplingInvariantError):
        audit_lower_split_observability(
            state,
            delta_stance=delta_stance,
            single_foot_solver_fn=lambda st: 0.5 * estimate_total_grf_wrench(st),
        )


def test_l5s1_sign_flip_fails_partition_audit() -> None:
    state = _valid_boundary_state()
    w_tot = estimate_total_grf_wrench(state)
    w_l5s1 = np.array(state["w_l5s1_net"], dtype=np.float64)
    w_lower_inertial_grav = w_tot + w_l5s1
    audit_l5s1_partition_balance(w_tot, w_l5s1, w_lower_inertial_grav)
    with pytest.raises(DecouplingInvariantError):
        audit_l5s1_partition_balance(w_tot, -w_l5s1, w_lower_inertial_grav)


def _opposed_huge_state(residual_scale: float) -> dict[str, Any]:
    """Boundary state whose INV-3 residual is exactly 1e150 * residual_scale.

    mass 1e10 kg with com_acc [1e140 * residual_scale, 0, 0] gives a net force of
    1e150 * residual_scale against grounded zero feet; every leaf stays inside the
    1e150 gate while scale 1e5 pushes the residual past sqrt(float64 max), so the
    raw square overflows.
    """
    acc = 1e140 * residual_scale
    return {
        "mass_total_kg": 1e10,
        "gravity_mps2": [0.0, 0.0, 0.0],
        "com_pos_m": [0.1, 0.0, 0.0],
        "com_acc_mps2": [acc, 0.0, 0.0],
        "centroidal_ang_mom_rate_nm": [0.0, 0.0, 0.0],
        "w_grf_left": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        "w_grf_right": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
    }


def _finite_evidence(exc: BaseException, contract: str) -> None:
    if "inf" in str(exc) or "nan" in str(exc):
        raise AssertionError(f"{contract} verdict came from an unevaluated residual: {exc}")


def test_huge_residual_verdict_matches_unscaled_verdict() -> None:
    # Paired scale invariance: the same residual scaled 1e5 (2e150 -> 2e155, whose
    # square overflows float64) must keep the unscaled verdict, not a vacuous raise.
    estimate_total_grf_wrench(_opposed_huge_state(1.0), tol=3.0)
    estimate_total_grf_wrench(_opposed_huge_state(1e5), tol=3.0)


def test_square_overflowing_residual_is_rejected_with_finite_evidence() -> None:
    # A residual crafted so the raw square overflows must be an explicit, evidence-
    # backed rejection (the evaluated residual compared against the scaled limit).
    with pytest.raises(DecouplingInvariantError) as excinfo:
        estimate_total_grf_wrench(_opposed_huge_state(1e5), tol=1e-9)
    _finite_evidence(excinfo.value, "INV-3")


@pytest.mark.parametrize("poison", [float("nan"), float("inf")])
def test_non_finite_and_huge_finite_share_an_explicit_rejection(poison: float) -> None:
    # Same tol that accepts the well-scaled residual: non-finite leaves are typed
    # rejections, so neither non-finite nor huge-finite input ends in a silent pass.
    state = _opposed_huge_state(1e5)
    state["com_acc_mps2"] = [poison, 0.0, 0.0]
    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(state, tol=3.0)


def test_boundary_audits_reject_huge_inputs_with_finite_evidence() -> None:
    # INV-4/5/6 magnitude handling must match the scale-safe INV-3 contract.
    huge = np.full(6, 1e150, dtype=np.float64)
    with pytest.raises(DecouplingInvariantError) as inv6:
        audit_l5s1_partition_balance(huge, huge, -huge)
    _finite_evidence(inv6.value, "INV-6")
    with pytest.raises(DecouplingInvariantError) as inv5:
        balanced = _opposed_huge_state(1.0)
        half = (0.5 * np.array([1e150, 0.0, 0.0, 0.0, 0.0, 0.0])).tolist()
        balanced["w_grf_left"] = half
        balanced["w_grf_right"] = half
        audit_lower_split_observability(
            balanced,
            delta_stance=np.full(6, 1e149, dtype=np.float64),
            single_foot_solver_fn=lambda st: np.zeros(6, dtype=np.float64),
        )
    _finite_evidence(inv5.value, "INV-5")
    with pytest.raises(DecouplingInvariantError) as inv4:
        audit_upper_loop_invariance(
            _opposed_huge_state(1e5),
            GripNullspaceWitness(basis=[huge], coverage=1),
            estimator_fn=lambda query: (
                np.zeros(6) if query.direction is None else query.basis[query.direction]
            ),
            tol=1e-12,
        )
    _finite_evidence(inv4.value, "INV-4")


def test_l5s1_partition_uses_relative_tolerance() -> None:
    scale = 1e9
    w_tot = np.array([scale, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
    w_cut = np.zeros(6, dtype=np.float64)
    # Absolute residual 1e-3 >> default tol, but relative residual 1e-12 << 1e-9.
    w_lower = w_tot + np.array([1e-3, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
    audit_l5s1_partition_balance(w_tot, w_cut, w_lower)
    # A forged record off by 1% must still fail at large scale.
    forged = w_tot + np.array([0.01 * scale, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
    with pytest.raises(DecouplingInvariantError):
        audit_l5s1_partition_balance(w_tot, w_cut, forged)


# ---------------------------------------------------------------------------
# INV-4: a perturbation audit must exercise at least one nonzero witness.
# ---------------------------------------------------------------------------


def test_upper_loop_audit_rejects_empty_delta_sequence() -> None:
    # An empty witness cannot exercise anything, so INV-4 would report a pass
    # having tested nothing.
    with pytest.raises(DecouplingDomainError, match="nonempty"):
        audit_upper_loop_invariance(
            _valid_boundary_state(),
            GripNullspaceWitness(basis=[], coverage=0),
            estimator_fn=lambda query: estimate_total_grf_wrench(query.boundary_state),
        )


def test_upper_loop_audit_rejects_all_zero_witnesses() -> None:
    # All-zero declared witnesses cannot perturb a linear estimator either: the
    # audit would pass without ever exercising the nullspace circulation.
    all_zero = [np.zeros(6, dtype=np.float64), [0.0] * 6]
    with pytest.raises(DecouplingDomainError, match="nonzero"):
        audit_upper_loop_invariance(
            _valid_boundary_state(),
            GripNullspaceWitness(basis=all_zero, coverage=1),
            estimator_fn=lambda query: estimate_total_grf_wrench(query.boundary_state),
        )


def test_upper_loop_audit_accepts_one_nonzero_witness() -> None:
    audit_upper_loop_invariance(
        _valid_boundary_state(),
        GripNullspaceWitness(basis=[_grip_direction()], coverage=1),
        estimator_fn=lambda query: estimate_total_grf_wrench(query.boundary_state),
    )


# ---------------------------------------------------------------------------
# Force (N) and moment (N.m) budgets must be independent: a residual that is
# within budget in one unit but far outside it in the other must fail. Under a
# single shared 6-norm both cases below pass, because the larger unit's
# magnitude inflates the one budget that is supposed to cover both.
# ---------------------------------------------------------------------------


def test_moment_residual_cannot_hide_behind_force_budget_inv6() -> None:
    w_tot = np.array([1e6, 0.0, 0.0, 0.0, 0.0, 0.0], dtype=np.float64)
    w_cut = np.zeros(6, dtype=np.float64)
    w_lower = np.array([1e6, 0.0, 0.0, 0.0, 0.0, 1e-4], dtype=np.float64)
    with pytest.raises(DecouplingInvariantError, match="moment"):
        audit_l5s1_partition_balance(w_tot, w_cut, w_lower)


def test_force_residual_cannot_hide_behind_moment_budget_inv6() -> None:
    w_tot = np.zeros(6, dtype=np.float64)
    w_cut = np.zeros(6, dtype=np.float64)
    w_lower = np.array([1e-4, 0.0, 0.0, 0.0, 0.0, 1e6], dtype=np.float64)
    with pytest.raises(DecouplingInvariantError, match="force"):
        audit_l5s1_partition_balance(w_tot, w_cut, w_lower)


def test_moment_residual_cannot_hide_behind_force_budget_inv3() -> None:
    state = _valid_boundary_state()
    w_left = np.array(state["w_grf_left"], dtype=np.float64)
    w_left[3] += 1e-7  # force block exact; moment error far outside a moment-only budget
    state["w_grf_left"] = w_left.tolist()
    with pytest.raises(DecouplingInvariantError, match="moment"):
        estimate_total_grf_wrench(state)


def test_force_residual_cannot_hide_behind_moment_budget_inv3() -> None:
    state = _valid_boundary_state()
    state["com_pos_m"] = [1e6, 0.0, 0.0]  # long moment arm makes the shared scale moment-dominated
    bare = {k: v for k, v in state.items() if k not in ("w_grf_left", "w_grf_right")}
    w_tot = estimate_total_grf_wrench(bare)
    state["w_grf_left"] = (0.55 * w_tot).tolist()
    state["w_grf_right"] = (0.45 * w_tot).tolist()
    w_left = np.array(state["w_grf_left"], dtype=np.float64)
    w_left[0] += 5e-6  # moment block exact; force error far outside a force-only budget
    state["w_grf_left"] = w_left.tolist()
    with pytest.raises(DecouplingInvariantError, match="force"):
        estimate_total_grf_wrench(state)


# ---------------------------------------------------------------------------
# Claim narrowing: INV-4 is a sampled basis check whose declared coverage is
# verified, and INV-5 pins a two-sided pair of admissible alternatives.
# ---------------------------------------------------------------------------


def _stance_delta() -> np.ndarray:
    """Internal stance wrench: equal and opposite between the feet, same total."""
    return np.array([35.0, -20.0, 0.0, 0.0, 0.0, 5.0], dtype=np.float64)


def _grip_direction() -> np.ndarray:
    return np.array([85.0, -30.0, 15.0, 4.5, -3.2, 6.1], dtype=np.float64)


def test_upper_loop_witness_coverage_must_match_basis_rank() -> None:
    # Two identical rows span one direction; declaring two is certifying beyond
    # what the witness carries, so the audit must fail loudly.
    direction = _grip_direction()
    witness = GripNullspaceWitness(basis=[direction, direction], coverage=2)
    with pytest.raises(DecouplingDomainError, match="coverage"):
        audit_upper_loop_invariance(
            _valid_boundary_state(),
            witness,
            estimator_fn=lambda query: estimate_total_grf_wrench(query.boundary_state),
        )


def test_upper_loop_witness_coverage_cannot_exceed_rows() -> None:
    witness = GripNullspaceWitness(basis=[_grip_direction()], coverage=2)
    with pytest.raises(DecouplingDomainError, match="coverage"):
        audit_upper_loop_invariance(
            _valid_boundary_state(),
            witness,
            estimator_fn=lambda query: estimate_total_grf_wrench(query.boundary_state),
        )


def test_upper_loop_estimator_receives_the_whole_basis_once() -> None:
    # One query object carrying the validated basis (and the row index) per call:
    # the callback is no longer a two-positional-argument pair that cannot carry
    # the witness the claim needs.
    seen: list[Any] = []

    def estimator(query: Any) -> np.ndarray:
        seen.append(query)
        return estimate_total_grf_wrench(query.boundary_state)

    basis = [_grip_direction(), np.array([0.0, 0.0, 0.0, 1.0, -1.0, 0.5])]
    audit_upper_loop_invariance(
        _valid_boundary_state(),
        GripNullspaceWitness(basis=basis, coverage=2),
        estimator_fn=estimator,
    )
    assert len(seen) == 3  # baseline + one call per basis row
    assert seen[0].direction is None
    assert [query.direction for query in seen[1:]] == [0, 1]
    assert all(query.basis.shape == (2, 6) for query in seen)


def test_inv5_solver_is_evaluated_once_and_cannot_alternate() -> None:
    # Two calls let a solver return a different answer each time and satisfy both
    # truths; a single-valued function of the observables cannot.
    state = _valid_boundary_state()
    left = np.array(state["w_grf_left"], dtype=np.float64)
    delta = _stance_delta()
    outputs = iter([left, left + delta])
    with pytest.raises(DecouplingInvariantError):
        audit_lower_split_observability(
            state,
            delta_stance=delta,
            single_foot_solver_fn=lambda observables: next(outputs),
        )


def test_inv5_refuses_inconsistent_per_foot_pair() -> None:
    # A pair that does not sum to the observable total is not an admissible
    # alternative set, even when a solver can satisfy each truth separately.
    state = _valid_boundary_state()
    state["w_grf_right"] = (
        np.array(state["w_grf_right"], dtype=np.float64) + np.array([1.0, 0.0, 0.0, 0.0, 0.0, 0.0])
    ).tolist()
    left = np.array(state["w_grf_left"], dtype=np.float64)
    delta = _stance_delta()
    outputs = iter([left, left + delta])
    with pytest.raises(DecouplingInvariantError):
        audit_lower_split_observability(
            state,
            delta_stance=delta,
            single_foot_solver_fn=lambda observables: next(outputs),
        )


def test_inv5_indistinguishable_alternatives_are_accepted() -> None:
    # A stance wrench inside the tolerance leaves the alternatives indistinguishable,
    # so an honest single-valued solver is accepted. A distinguishable stance cannot
    # be matched by one output at all: that is the unobservability claim exercised
    # by test_inv5_solver_is_evaluated_once_and_cannot_alternate.
    state = _valid_boundary_state()
    left = np.array(state["w_grf_left"], dtype=np.float64)
    tiny = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 1e-12], dtype=np.float64)
    audit_lower_split_observability(
        state,
        delta_stance=tiny,
        single_foot_solver_fn=lambda observables: left,
    )


def test_inv5_one_sided_truth_is_refused() -> None:
    state = _valid_boundary_state()
    del state["w_grf_right"]
    with pytest.raises(DecouplingDomainError, match="one-sided|both per-foot"):
        audit_lower_split_observability(
            state,
            delta_stance=_stance_delta(),
            single_foot_solver_fn=lambda observables: np.zeros(6),
        )


# ---------------------------------------------------------------------------
# Width: a container too wide for its declared shape must be refused by
# inspection, never by materialising it first. Flattening before the shape
# check turns a cheap-to-declare input into a raw MemoryError, which escapes
# the typed contract the same way #6210's B1 did.
# ---------------------------------------------------------------------------

# Only "wider than the declared shape" matters here; the width is kept moderate so
# the unbounded path fails an assertion quickly instead of exhausting this host.
OVERSIZED_WIDTH = 200_000
OVERSIZED_ROWS = 200
MAX_PULLS_BEFORE_REJECTION = 16


class _CountingVector(Sequence):
    """A lazy float sequence that records how many components were pulled."""

    def __init__(self, length: int) -> None:
        self.length = length
        self.pulls = 0

    def __getitem__(self, index: int) -> float:
        if index >= self.length:
            raise IndexError(index)
        self.pulls += 1
        return 1.0

    def __len__(self) -> int:
        return self.length


def _wide_vector_view(length: int) -> np.ndarray:
    """A length-n float64 view over one element, for an oversized single vector."""
    return np.lib.stride_tricks.as_strided(
        np.zeros(1, dtype=np.float64), shape=(length,), strides=(0,)
    )


def test_lazy_vector_wider_than_the_declared_shape_is_refused_without_expansion() -> None:
    state = _valid_boundary_state()
    wide = _CountingVector(OVERSIZED_WIDTH)
    state["com_pos_m"] = wide
    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(state)
    assert (
        wide.pulls <= MAX_PULLS_BEFORE_REJECTION
    ), f"validated {wide.pulls} components of a shape-(3,) field"


def test_array_wider_than_the_declared_shape_is_refused_without_copying() -> None:
    # The refusal must name the budget, proving it came from inspecting the container
    # rather than from copying all 200k leaves and comparing the flattened shape.
    state = _valid_boundary_state()
    state["com_pos_m"] = _wide_vector_view(OVERSIZED_WIDTH)
    with pytest.raises(DecouplingDomainError, match="budget"):
        estimate_total_grf_wrench(state)


def test_nested_container_wider_than_the_declared_shape_is_refused() -> None:
    state = _valid_boundary_state()
    state["com_acc_mps2"] = [[1.0, 2.0], [3.0, 4.0]]
    with pytest.raises(DecouplingDomainError):
        estimate_total_grf_wrench(state)


def test_witness_rows_are_bounded_before_the_basis_is_walked() -> None:
    basis = np.repeat(_grip_direction()[None, :], OVERSIZED_ROWS, axis=0)
    witness = GripNullspaceWitness(basis=basis, coverage=1)
    with pytest.raises(DecouplingDomainError, match="at most"):
        audit_upper_loop_invariance(
            _valid_boundary_state(),
            witness,
            estimator_fn=lambda query: estimate_total_grf_wrench(query.boundary_state),
        )


def test_a_vector_of_exactly_the_declared_width_is_still_accepted() -> None:
    state = _valid_boundary_state()
    state["com_pos_m"] = [0.10, -0.05, 0.95]
    assert estimate_total_grf_wrench(state).shape == (6,)
