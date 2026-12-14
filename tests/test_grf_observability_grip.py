"""Golden checks for the two-arm closed-loop grip rank account (Epic #5968).

The oracle rebuilds each hand map from grip geometry and takes a NumPy rank;
it does not reuse the module's matrices or its rank arithmetic. Published
values: the nullities of 1 and 6 in "The Same Structure at the Grip", the
planar four multipliers against three club equations, and the 6/5/3 ladder.
"""

from __future__ import annotations

import numpy as np
import pytest
import sympy as sp

import scripts.grf_observability as grf_package
from scripts.grf_observability import (
    GRIP_MODELS,
    RESTRICTIONS,
    closure_family,
    grip_account,
    hand_squeeze_is_along_line,
    published_closure_families,
    rank_deficient_split,
)
from scripts.grf_observability.constants import (
    FRAME_3D,
    FRAME_PLANAR,
    FRAMES,
    HANDS,
    LEAD_HAND,
    LEAD_HAND_POSITION,
    TRAIL_HAND,
    TRAIL_HAND_POSITION,
)

_FORCE_DIM = {FRAME_3D: 3, FRAME_PLANAR: 2}
_WRENCH_DIM = {FRAME_3D: 6, FRAME_PLANAR: 3}
_FULL = "full_wrench"
_ONE_POINT = "one_point"
_TOL = 1e-9
# frame, model, hand components, net rank, internal family: the grip section.
_PUBLISHED = (
    (FRAME_3D, _FULL, 12, 6, 6),
    (FRAME_3D, _ONE_POINT, 6, 5, 1),
    (FRAME_PLANAR, _FULL, 6, 3, 3),
    (FRAME_PLANAR, _ONE_POINT, 4, 3, 1),
)


def _centre(hand: str) -> tuple[float, float, float]:
    point = LEAD_HAND_POSITION if hand == LEAD_HAND else TRAIL_HAND_POSITION
    return (float(point[0]), float(point[1]), float(point[2]))


def _transport(frame: str, point: tuple[float, float, float]) -> np.ndarray:
    px, py, pz = point
    if frame == FRAME_PLANAR:
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [pz, -px, 1.0]])
    mapped = np.eye(6)
    mapped[3, 1], mapped[3, 2] = -pz, py
    mapped[4, 0], mapped[4, 2] = pz, -px
    mapped[5, 0], mapped[5, 1] = -py, px
    return mapped


def _hand_blocks(frame: str, model: str) -> list[np.ndarray]:
    size = _FORCE_DIM[frame] if model == _ONE_POINT else _WRENCH_DIM[frame]
    basis = np.eye(_WRENCH_DIM[frame])[:, :size]
    return [_transport(frame, _centre(hand)) @ basis for hand in HANDS]


def _stacked(frame: str, model: str) -> np.ndarray:
    return np.hstack(_hand_blocks(frame, model))


def _rank(matrix: np.ndarray) -> int:
    return int(np.linalg.matrix_rank(matrix, tol=_TOL))


def _line(frame: str) -> np.ndarray:
    delta = np.array(_centre(LEAD_HAND)) - np.array(_centre(TRAIL_HAND))
    return delta[[0, 2]] if frame == FRAME_PLANAR else delta


@pytest.mark.parametrize(("frame", "model", "components", "rank", "nullity"), _PUBLISHED)
def test_grip_account_matches_the_published_internal_families(
    frame: str, model: str, components: int, rank: int, nullity: int
) -> None:
    row = grip_account(frame, model)
    assert row.lead_components + row.trail_components == components
    assert row.net_rank == rank
    assert row.internal_nullity == nullity


@pytest.mark.parametrize(("frame", "model"), [(f, m) for f in FRAMES for m in GRIP_MODELS])
def test_rank_is_reproduced_by_an_independent_numpy_oracle(frame: str, model: str) -> None:
    row = grip_account(frame, model)
    components = sum(_rank(block) for block in _hand_blocks(frame, model))
    assert row.net_rank == _rank(_stacked(frame, model))
    assert row.internal_nullity == components - _rank(_stacked(frame, model))


@pytest.mark.parametrize("frame", FRAMES)
def test_point_hand_null_vector_is_the_squeeze_along_the_hand_line(frame: str) -> None:
    _, _, rows = np.linalg.svd(_stacked(frame, _ONE_POINT))
    null_vector = rows[-1]
    expected = np.concatenate([_line(frame), -_line(frame)])
    assert _rank(np.vstack([null_vector, expected])) == 1
    assert hand_squeeze_is_along_line(frame) is True


def test_two_point_hands_cannot_resist_a_twist_about_the_hand_line() -> None:
    stacked = _stacked(FRAME_3D, _ONE_POINT)
    moment = np.zeros(6)
    moment[3:] = _line(FRAME_3D) / np.linalg.norm(_line(FRAME_3D))
    solution, *_ = np.linalg.lstsq(stacked, moment, rcond=None)
    assert np.linalg.norm(stacked @ solution - moment) > _TOL


def test_restriction_ladder_matches_the_published_counts() -> None:
    assert published_closure_families() == {"weld": 6, "shaft_free": 5, "ball": 3}
    assert closure_family(FRAME_PLANAR, "weld", sp.Matrix.eye(3)) == 3
    assert closure_family(FRAME_PLANAR, "ball", sp.Matrix.eye(3)) == 2


def test_rank_deficient_arm_lowers_the_family_below_the_nominal_row_count() -> None:
    locked = sp.Matrix.vstack(sp.Matrix.eye(4), sp.zeros(2, 4))
    assert closure_family(FRAME_3D, "weld", locked) == 4
    assert closure_family(FRAME_3D, "shaft_free", locked) == 3
    assert closure_family(FRAME_3D, "ball", locked) == 3
    singular = sp.Matrix([[1, 0], [0, 1], [1, 1]])
    assert closure_family(FRAME_PLANAR, "weld", singular) == 2


def test_closure_family_never_exceeds_transmittable_rows_or_arm_rank() -> None:
    arms = (sp.Matrix.eye(6), sp.Matrix([[1, 0], [0, 1], [0, 0], [1, 1], [0, 0], [0, 1]]))
    rows = {"weld": 6, "shaft_free": 5, "ball": 3}
    for arm in arms:
        arm_rank = int(arm.rank())
        for restriction in RESTRICTIONS:
            family = closure_family(FRAME_3D, restriction, arm)
            assert family <= min(rows[restriction], arm_rank)


def test_rank_deficient_grip_splits_keep_the_loops_disjoint() -> None:
    for keep in ((0, 1), (0,), (1,), ()):
        split = rank_deficient_split(keep)
        assert split.intersection == 0
        assert split.lower_family == 1
        assert split.upper_family == (0 if not keep else 1)
    assert rank_deficient_split((0, 1)).spans_combined_nullity is True
    assert rank_deficient_split((0,)).spans_combined_nullity is False
    assert rank_deficient_split((0,)).combined_nullity == 3


def test_every_published_export_resolves() -> None:
    missing = [name for name in grf_package.__all__ if not hasattr(grf_package, name)]
    assert missing == []


@pytest.mark.parametrize(
    "call",
    [
        lambda: grip_account("bogus", _FULL),
        lambda: grip_account(FRAME_3D, "bogus"),
        lambda: hand_squeeze_is_along_line("bogus"),
        lambda: closure_family("bogus", "weld", sp.Matrix.eye(6)),
        lambda: closure_family(FRAME_3D, "bogus", sp.Matrix.eye(6)),
        lambda: closure_family(FRAME_PLANAR, "shaft_free", sp.Matrix.eye(3)),
        lambda: closure_family(FRAME_3D, "weld", sp.Matrix.eye(4)),
        lambda: rank_deficient_split((0, 5)),
    ],
)
def test_unknown_names_and_wrong_shapes_fail_closed(call: object) -> None:
    with pytest.raises(ValueError):
        call()  # type: ignore[operator]
