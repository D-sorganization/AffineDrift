"""Golden checks for the foot contact-wrench rank account (Epic #5968).

The oracle rebuilds each contact map from point-force geometry and takes a
NumPy rank; it does not reuse the module's matrices or its rank arithmetic.
"""

from __future__ import annotations

import numpy as np
import pytest

from scripts.grf_observability import (
    CONTACT_MODELS,
    contact_account,
    contact_table,
    squeeze_is_along_line,
)
from scripts.grf_observability.constants import (
    FOOT_LEAD,
    FOOT_TRAIL,
    FRAME_3D,
    FRAME_PLANAR,
    FRAMES,
    HALF_LENGTH_M,
    LEAD_POSITION,
    TRAIL_POSITION,
)

_POINT_OFFSETS = ((float(HALF_LENGTH_M), 0.0, 0.0), (-float(HALF_LENGTH_M), 0.0, 0.0))
_FORCE_DIM = {FRAME_3D: 3, FRAME_PLANAR: 2}
_WRENCH_DIM = {FRAME_3D: 6, FRAME_PLANAR: 3}
_FULL = "full_wrench"
_TWO_POINT = "two_point"
_ONE_POINT = "one_point"
_TOL = 1e-9
# frame, model, contact components, balance rank, lower-loop unknowns: @tbl-grf-foot-models.
_PUBLISHED = (
    (FRAME_3D, _FULL, 12, 6, 6),
    (FRAME_3D, _TWO_POINT, 10, 6, 4),
    (FRAME_3D, _ONE_POINT, 6, 5, 1),
    (FRAME_PLANAR, _FULL, 6, 3, 3),
    (FRAME_PLANAR, _ONE_POINT, 4, 3, 1),
)


def _centre(foot: str) -> tuple[float, float, float]:
    point = LEAD_POSITION if foot == FOOT_LEAD else TRAIL_POSITION
    return (float(point[0]), float(point[1]), float(point[2]))


def _point_force(frame: str, point: tuple[float, float, float]) -> np.ndarray:
    """Wrench columns of a pure force at ``point``, about the origin."""
    px, py, pz = point
    if frame == FRAME_PLANAR:
        return np.array([[1.0, 0.0], [0.0, 1.0], [pz, -px]])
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


def _contact_basis(frame: str, model: str) -> np.ndarray:
    if model == _FULL:
        return np.eye(_WRENCH_DIM[frame])
    if model == _ONE_POINT:
        return np.eye(_WRENCH_DIM[frame])[:, : _FORCE_DIM[frame]]
    return np.hstack([_point_force(frame, offset) for offset in _POINT_OFFSETS])


def _transport(frame: str, point: tuple[float, float, float]) -> np.ndarray:
    px, py, pz = point
    if frame == FRAME_PLANAR:
        return np.array([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [pz, -px, 1.0]])
    mapped = np.eye(6)
    mapped[3, 1], mapped[3, 2] = -pz, py
    mapped[4, 0], mapped[4, 2] = pz, -px
    mapped[5, 0], mapped[5, 1] = -py, px
    return mapped


def _foot_blocks(frame: str, model: str) -> list[np.ndarray]:
    basis = _contact_basis(frame, model)
    return [_transport(frame, _centre(foot)) @ basis for foot in (FOOT_LEAD, FOOT_TRAIL)]


def _stacked(frame: str, model: str) -> np.ndarray:
    return np.hstack(_foot_blocks(frame, model))


def _rank(matrix: np.ndarray) -> int:
    return int(np.linalg.matrix_rank(matrix, tol=_TOL))


def _line(frame: str) -> np.ndarray:
    lead, trail = np.array(_centre(FOOT_LEAD)), np.array(_centre(FOOT_TRAIL))
    delta = lead - trail
    return delta[[0, 2]] if frame == FRAME_PLANAR else delta


@pytest.mark.parametrize(("frame", "model", "components", "rank", "nullity"), _PUBLISHED)
def test_contact_account_matches_the_published_table(
    frame: str, model: str, components: int, rank: int, nullity: int
) -> None:
    row = contact_account(frame, model)
    assert row.lead_components + row.trail_components == components
    assert row.balance_rank == rank
    assert row.nullity == nullity


@pytest.mark.parametrize(("frame", "model"), [(f, m) for f in FRAMES for m in CONTACT_MODELS])
def test_rank_is_reproduced_by_an_independent_numpy_oracle(frame: str, model: str) -> None:
    stacked = _stacked(frame, model)
    row = contact_account(frame, model)
    components = sum(_rank(block) for block in _foot_blocks(frame, model))
    assert row.balance_rank == _rank(stacked)
    assert row.nullity == components - _rank(stacked)


@pytest.mark.parametrize("frame", FRAMES)
def test_point_foot_null_vector_is_the_squeeze_along_the_foot_line(frame: str) -> None:
    stacked = _stacked(frame, _ONE_POINT)
    _, _, rows = np.linalg.svd(stacked)
    null_vector = rows[-1]
    line = _line(frame)
    expected = np.concatenate([line, -line])
    assert _rank(np.vstack([null_vector, expected])) == 1
    assert squeeze_is_along_line(frame) is True


def test_two_point_feet_cannot_resist_a_moment_about_the_line_between_them() -> None:
    stacked = _stacked(FRAME_3D, _ONE_POINT)
    line = _line(FRAME_3D)
    moment = np.zeros(6)
    moment[3:] = line / np.linalg.norm(line)
    solution, *_ = np.linalg.lstsq(stacked, moment, rcond=None)
    assert np.linalg.norm(stacked @ solution - moment) > _TOL


def test_contact_table_has_one_row_per_frame_and_model() -> None:
    table = contact_table()
    assert [(row.frame, row.model) for row in table] == [
        (frame, model) for frame in FRAMES for model in CONTACT_MODELS
    ]
    assert all(0 <= row.nullity <= _WRENCH_DIM[row.frame] for row in table)


@pytest.mark.parametrize(
    "call",
    [
        lambda: contact_account("bogus", _FULL),
        lambda: contact_account(FRAME_3D, "bogus"),
        lambda: squeeze_is_along_line("bogus"),
    ],
)
def test_unknown_frame_or_model_is_rejected(call: object) -> None:
    with pytest.raises(ValueError):
        call()  # type: ignore[operator]
