"""Failing-first TDD suite for the #5968 contact-phase transition gate.

The article's phase-local counts (@sec-counts, @tbl-grf-foot-models) change
as the trail foot passes from a full wrench to toe contact to swing. This
gate recomputes each phase's balance rank and differential nullity from the
transported per-foot contact blocks (SVD, relative tolerance) instead of
trusting a declared count, and verifies the nullity sequence never grows.
"""

from __future__ import annotations

import ast
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from scripts.grf_observability.contact_phase_transition_gate import (
    ContactPhaseGateError,
    ContactPhaseRankError,
    PhaseRankReport,
    evaluate_contact_phase,
    transport_block,
    verify_contact_phase_progression,
)

IMPL_PATH = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "grf_observability"
    / "contact_phase_transition_gate.py"
)

_LEAD = (0.25, 0.12, 0.0)
_TRAIL = (-0.20, -0.08, 0.0)
_HALF = 0.13


def _transport(point: tuple[float, float, float]) -> np.ndarray:
    px, py, pz = point
    mapped = np.eye(6)
    mapped[3, 1], mapped[3, 2] = -pz, py
    mapped[4, 0], mapped[4, 2] = pz, -px
    mapped[5, 0], mapped[5, 1] = -py, px
    return mapped


def _point_force(point: tuple[float, float, float]) -> np.ndarray:
    px, py, pz = point
    return np.array(
        [
            [1.0, 0.0, 0.0],
            [0.0, 1.0, 0.0],
            [0.0, 0.0, 1.0],
            [0.0, -pz, py],
            [pz, 0.0, -px],
            [-py, px, 0.0],
        ]
    )


def _full(centre: tuple[float, float, float]) -> np.ndarray:
    return _transport(centre) @ np.eye(6)


def _two_point(centre: tuple[float, float, float]) -> np.ndarray:
    cx, cy, cz = centre
    return np.hstack(
        [
            _point_force((cx + _HALF, cy, cz)),
            _point_force((cx - _HALF, cy, cz)),
        ]
    )


def _one_point(centre: tuple[float, float, float]) -> np.ndarray:
    return _point_force(centre)


def _empty() -> np.ndarray:
    return np.zeros((6, 0), dtype=np.float64)


def _phases() -> list[PhaseRankReport]:
    return [
        evaluate_contact_phase("bilateral_full", _full(_LEAD), _full(_TRAIL)),
        evaluate_contact_phase("trail_heel_lift", _full(_LEAD), _two_point(_TRAIL)),
        evaluate_contact_phase("trail_toe_contact", _full(_LEAD), _one_point(_TRAIL)),
        evaluate_contact_phase("trail_lifted", _full(_LEAD), _empty()),
    ]


def _oracle_rank_nullity(lead: np.ndarray, trail: np.ndarray) -> tuple[int, int]:
    def _rank(matrix: np.ndarray) -> int:
        if matrix.shape[1] == 0:
            return 0
        sigma = np.linalg.svd(matrix, compute_uv=False)
        return int(np.count_nonzero(sigma > 1e-12 * sigma[0]))

    rank = _rank(np.hstack([lead, trail]))
    components = _rank(lead) + _rank(trail)
    return rank, components - rank


def test_ac01_phase_progression_recomputed_nullities() -> None:
    cases = [
        ("bilateral_full", _full(_LEAD), _full(_TRAIL), 12, 6, 6),
        ("trail_heel_lift", _full(_LEAD), _two_point(_TRAIL), 11, 6, 5),
        ("trail_toe_contact", _full(_LEAD), _one_point(_TRAIL), 9, 6, 3),
        ("trail_lifted", _full(_LEAD), _empty(), 6, 6, 0),
    ]
    for name, lead, trail, total, rank, nullity in cases:
        rep = evaluate_contact_phase(name, lead, trail)
        exp_rank, exp_nullity = _oracle_rank_nullity(lead, trail)
        assert (rep.balance_rank, rep.nullity) == (exp_rank, exp_nullity)
        assert rep.total_components == total
        assert rep.balance_rank == rank
        assert rep.nullity == nullity
        assert rep.surjective is True
        assert 0.0 < rep.sigma_min <= rep.sigma_max

    prog = verify_contact_phase_progression(_phases(), expected_nullities=(6, 5, 3, 0))
    assert prog.initial_nullity == 6
    assert prog.final_nullity == 0
    assert prog.drops == (1, 2, 3)
    assert prog.monotonic_nonincreasing is True
    assert tuple(p.name for p in prog.phases) == (
        "bilateral_full",
        "trail_heel_lift",
        "trail_toe_contact",
        "trail_lifted",
    )


def test_ac02_rank_is_recomputed_not_assumed_surjective() -> None:
    # Two point feet: the squeeze along the foot-to-foot line survives, so
    # the stacked map has rank 5 (not 6) and exactly one differential unknown.
    rep = evaluate_contact_phase("both_point", _one_point(_LEAD), _one_point(_TRAIL))
    assert rep.total_components == 6
    assert rep.balance_rank == 5
    assert rep.nullity == 1
    assert rep.surjective is False
    assert rep.sigma_min == pytest.approx(0.0, abs=1e-12)


def test_ac03_relative_tolerance_is_scale_invariant() -> None:
    for scale in (1e-9, 1.0, 1e8):
        rep = evaluate_contact_phase("scaled", _full(_LEAD) * scale, _one_point(_TRAIL) * scale)
        assert (rep.balance_rank, rep.nullity) == (6, 3)
        stacked = np.hstack([_full(_LEAD), _one_point(_TRAIL)]) * scale
        expected_max = float(np.linalg.svd(stacked, compute_uv=False)[0])
        assert rep.sigma_max == pytest.approx(expected_max, rel=1e-9)


def test_ac04_transport_block_matches_independent_oracle() -> None:
    basis = np.eye(6)[:, :3]
    basis_snap = basis.copy()
    expected = _point_force(_LEAD)
    transported = transport_block(basis, _LEAD)
    np.testing.assert_allclose(transported, expected, atol=1e-12)
    np.testing.assert_array_equal(basis, basis_snap)
    transported[0, 0] = -999.0
    np.testing.assert_array_equal(basis, basis_snap)


@pytest.mark.parametrize(
    "bad_point",
    [
        (True, 0.0, 0.0),
        [False, 1, 2],
        (np.bool_(True), 0.0, 0.0),
        (True, False, True),
        np.array([True, False, False], dtype=bool),
        np.array([True, 0.0, 0.0], dtype=object),
        (float("nan"), 0.0, 0.0),
        (float("inf"), 0.0, 0.0),
        (-float("inf"), 0.0, 0.0),
        (1.0 + 0.0j, 0.0, 0.0),
        (0.0, 0.0),
        (0.0, 0.0, 0.0, 0.0),
        np.zeros((1, 3)),
        None,
        "abc",
    ],
)
def test_ac04b_transport_block_point_hygiene(bad_point: object) -> None:
    with pytest.raises(ContactPhaseGateError):
        transport_block(np.eye(6), bad_point)


@pytest.mark.parametrize(
    "bad_block",
    [
        [[True, 0], [0, 1], [0, 0], [0, 0], [0, 0], [0, 0]],
        ((False, 1.0), (0.0, 1.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)),
        [[np.bool_(True), 0.0], [0.0, 1.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
        np.array([[True, False]] * 6, dtype=bool),
        np.zeros((5, 3)),
        np.full((6, 3), np.nan),
        np.full((6, 3), np.inf),
        np.array([[1.0 + 1.0j, 0.0]] * 6),
        None,
        "bad-block",
    ],
)
def test_ac04c_transport_block_block_hygiene(bad_block: object) -> None:
    with pytest.raises(ContactPhaseGateError):
        transport_block(bad_block, _LEAD)


def test_ac05_forged_records_are_rejected() -> None:
    phases = _phases()
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], nullity=999)
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], balance_rank=5, nullity=7)
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], sigma_min=float("nan"))
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], surjective=False)
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], lead_components=True)  # type: ignore[arg-type]
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], lead_components=12, trail_components=0)
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], lead_components=7, trail_components=5)
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], lead_components=5, trail_components=7)
    with pytest.raises(ContactPhaseGateError):
        replace(phases[0], balance_rank=0, nullity=12, surjective=False)
    with pytest.raises(ContactPhaseGateError):
        replace(
            phases[0],
            lead_components=-1,
            trail_components=6,
            total_components=5,
            balance_rank=5,
            nullity=0,
            surjective=False,
        )

    prog = verify_contact_phase_progression(phases)
    with pytest.raises(ContactPhaseGateError):
        replace(prog, drops=(9, 9, 9))
    with pytest.raises(ContactPhaseGateError):
        replace(prog, final_nullity=3)
    with pytest.raises(ContactPhaseGateError):
        replace(prog, monotonic_nonincreasing=False)

    # A declared expectation that disagrees with the recomputed verdict fails.
    with pytest.raises(ContactPhaseRankError, match="expected"):
        verify_contact_phase_progression(phases, expected_nullities=(6, 4, 3, 0))


def test_ac06_nonmonotonic_progression_is_rejected() -> None:
    phases = _phases()
    reordered = [phases[3], phases[0]]
    with pytest.raises(ContactPhaseRankError, match="non-increasing"):
        verify_contact_phase_progression(reordered)
    duplicate = [phases[0], phases[0]]
    with pytest.raises(ContactPhaseGateError, match="unique"):
        verify_contact_phase_progression(duplicate)


@pytest.mark.parametrize(
    "bad",
    [True, np.bool_(True), float("nan"), float("inf"), -float("inf"), 1.0 + 0.0j, "1.0", None],
)
def test_ac07_scalar_hygiene(bad: object) -> None:
    with pytest.raises(ContactPhaseGateError):
        evaluate_contact_phase("bad_rcond", _full(_LEAD), _full(_TRAIL), rcond=bad)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad_name",
    [True, np.bool_(True), float("nan"), 1.0 + 0.0j, "", "   ", "\t\n", None, 42],
)
def test_ac07b_name_hygiene(bad_name: object) -> None:
    with pytest.raises(ContactPhaseGateError):
        evaluate_contact_phase(bad_name, _full(_LEAD), _full(_TRAIL))  # type: ignore[arg-type]


@pytest.mark.parametrize("rcond", [0.0, 1.0, -1e-12, 2.0])
def test_ac08_rcond_domain_bounds(rcond: float) -> None:
    with pytest.raises(ContactPhaseGateError):
        evaluate_contact_phase("bad_rcond", _full(_LEAD), _full(_TRAIL), rcond=rcond)


@pytest.mark.parametrize(
    "bad_block",
    [
        np.zeros((5, 6)),
        np.zeros((6,)),
        np.full((6, 3), np.nan),
        np.full((6, 3), np.inf),
        np.array([[True, 0, 0, 0, 0, 0]] * 6, dtype=object),
        [[True, 0], [0, 1], [0, 0], [0, 0], [0, 0], [0, 0]],
        [[False, 1.0], [0.0, 1.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
        [[np.bool_(True), 0.0], [0.0, 1.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]],
        ((True, 0.0), (0.0, 1.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0), (0.0, 0.0)),
        np.array([[True, False]] * 6, dtype=bool),
        np.array([[1.0 + 1.0j, 0, 0, 0, 0, 0]] * 6, dtype=object),
        "not-a-block",
        None,
        np.zeros((6, 3)),  # zero map: no contact transmits anything
    ],
)
def test_ac09_malformed_blocks_fail_closed(bad_block: object) -> None:
    with pytest.raises(ContactPhaseGateError):
        evaluate_contact_phase("bad", bad_block, _full(_TRAIL))
    with pytest.raises(ContactPhaseGateError):
        evaluate_contact_phase("bad", _full(_LEAD), bad_block)


def test_ac10_empty_and_degenerate_inputs_fail_closed_and_do_not_mutate() -> None:
    lead, trail = _full(_LEAD), _two_point(_TRAIL)
    lead_snap, trail_snap = lead.copy(), trail.copy()
    evaluate_contact_phase("ok", lead, trail)
    np.testing.assert_array_equal(lead, lead_snap)
    np.testing.assert_array_equal(trail, trail_snap)

    with pytest.raises(ContactPhaseGateError):
        evaluate_contact_phase("both_empty", _empty(), _empty())
    with pytest.raises(ContactPhaseGateError):
        evaluate_contact_phase("", _full(_LEAD), _full(_TRAIL))
    with pytest.raises(ContactPhaseGateError):
        verify_contact_phase_progression([])
    with pytest.raises(ContactPhaseGateError):
        verify_contact_phase_progression(_phases()[:1])
    with pytest.raises(ContactPhaseGateError):
        verify_contact_phase_progression(_phases(), expected_nullities=(6, True, 3, 0))  # type: ignore[arg-type]
    with pytest.raises(ContactPhaseGateError):
        verify_contact_phase_progression(_phases(), expected_nullities=(6, 5))  # type: ignore[arg-type]


def test_ac12_self_referential_inputs_fail_closed() -> None:
    block = np.empty((6, 1), dtype=object)
    block[:] = 1.0
    block[0, 0] = block
    with pytest.raises(ContactPhaseGateError):
        transport_block(block, _LEAD)
    cyclic_point: list[object] = [0.0, 0.0, 0.0]
    cyclic_point[0] = cyclic_point
    with pytest.raises(ContactPhaseGateError):
        transport_block(np.eye(6), cyclic_point)


def test_ac13_forged_progression_records_are_normalized() -> None:
    prog = verify_contact_phase_progression(_phases())
    forged = replace(
        prog,
        drops=tuple(np.int64(d) for d in prog.drops),
        initial_nullity=np.int64(prog.initial_nullity),
        final_nullity=np.int64(prog.final_nullity),
        monotonic_nonincreasing=np.bool_(prog.monotonic_nonincreasing),
    )
    assert type(forged.initial_nullity) is int
    assert type(forged.final_nullity) is int
    assert all(type(d) is int for d in forged.drops)
    assert type(forged.monotonic_nonincreasing) is bool


def test_ac11_ast_no_assert_or_print() -> None:
    tree = ast.parse(IMPL_PATH.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))
    prints = [
        n
        for n in ast.walk(tree)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "print"
    ]
    assert prints == []
