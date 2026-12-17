"""Boolean values must never be read as metres, newtons or tolerances (#5968).

``numpy`` and ``float()`` turn ``True`` into ``1.0``, so a bool wrench, point,
polygon, ``min_fz_n`` or ``tol_m`` silently passed the GRF contracts.
"""

from __future__ import annotations

import itertools
from collections import UserList, deque

import numpy as np
import pytest

from src.affinedrift.grf.cop_bounds import (
    GRFContractError,
    InvalidSupportPolygonError,
    assert_cop_in_support_polygon,
    assert_grf_trajectory_valid,
    compute_cop,
    signed_distance_to_convex_polygon,
)
from src.affinedrift.grf.support_hull import two_foot_support_polygon

SQUARE = np.array([[-0.3, -0.15], [0.3, -0.15], [0.3, 0.15], [-0.3, 0.15]])
WRENCH = np.array([0.0, 0.0, 800.0, 0.0, 0.0, 0.0])
BOOL_WRENCH = np.array([False, False, True, False, False, False])
OBJECT_BOOL_WRENCH = np.array([0, 0, True, 0, 0, 0], dtype=object)


@pytest.mark.parametrize("bad", [BOOL_WRENCH, OBJECT_BOOL_WRENCH, list(BOOL_WRENCH)])
def test_bool_wrench_is_rejected(bad: object) -> None:
    with pytest.raises(GRFContractError):
        compute_cop(bad)  # type: ignore[arg-type]


def test_bool_point_is_rejected() -> None:
    with pytest.raises(GRFContractError):
        signed_distance_to_convex_polygon(np.array([True, False]), SQUARE)


def test_bool_polygon_is_rejected() -> None:
    bad = np.array([[True, False], [False, False], [False, True]])
    with pytest.raises(InvalidSupportPolygonError):
        signed_distance_to_convex_polygon(np.array([0.0, 0.0]), bad)


def test_bool_trajectory_is_rejected() -> None:
    with pytest.raises(GRFContractError):
        assert_grf_trajectory_valid(BOOL_WRENCH.reshape(1, 6), SQUARE)


@pytest.mark.parametrize("flag", [True, np.True_])
def test_bool_min_fz_is_rejected(flag: object) -> None:
    with pytest.raises(GRFContractError):
        compute_cop(WRENCH, min_fz_n=flag)  # type: ignore[arg-type]


@pytest.mark.parametrize("flag", [True, False, np.True_])
def test_bool_tolerance_is_rejected(flag: object) -> None:
    with pytest.raises(GRFContractError):
        assert_cop_in_support_polygon(WRENCH, SQUARE, tol_m=flag)  # type: ignore[arg-type]


def test_real_numeric_inputs_still_pass() -> None:
    assert assert_cop_in_support_polygon(WRENCH, SQUARE, min_fz_n=1.0, tol_m=0.0).margin_m > 0.0
    int_wrench = np.array([0, 0, 800, 0, 0, 0])
    assert compute_cop(int_wrench).tolist() == [-0.0, 0.0]


# Review 6380709209: numpy upcasts a bool mixed with numbers to int or float,
# so a mixed sequence must be inspected before any array coercion.
FOOT = [[0.5, 0.0], [0.7, 0.0], [0.7, 0.2]]
_NESTED_OBJECT = np.empty(2, dtype=object)
_NESTED_OBJECT[0], _NESTED_OBJECT[1] = [0.0, 0.0], [True, 0.0]
MIXED_WRENCHES = [
    [0.0, 0.0, True, 0.0, 0.0, 0.0],
    [0, 0, 800, 0, 0, np.True_],
    (0.0, 0.0, 800.0, 0.0, 0.0, False),
    np.array([0.0, 0.0, 800.0, 0.0, 0.0, True], dtype=object),
]
MIXED_FEET = [
    [[0.0, True], [0.2, 0.0], [0.2, 0.2]],
    [(0, 0), (1, 0), (0, np.True_)],
    ([0.0, 0.0], (0.2, False), [0.2, 0.2]),
    np.array([[0.0, 0.0], [0.2, True], [0.2, 0.2]], dtype=object),
    [np.array([0.0, 0.0]), np.array([0.2, 0.0], dtype=object), [0.2, np.bool_(True)]],
]


@pytest.mark.parametrize("bad", [[True, 0.5], [0, True], (0.5, np.True_), [[0.0, True]]])
def test_mixed_sequence_point_is_rejected(bad: object) -> None:
    with pytest.raises(GRFContractError, match="boolean"):
        signed_distance_to_convex_polygon(bad, SQUARE)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", MIXED_WRENCHES)
def test_mixed_sequence_wrench_is_rejected(bad: object) -> None:
    with pytest.raises(GRFContractError, match="boolean"):
        compute_cop(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", MIXED_FEET)
def test_mixed_nested_foot_is_rejected(bad: object) -> None:
    with pytest.raises(InvalidSupportPolygonError, match="boolean"):
        two_foot_support_polygon(bad, FOOT)
    with pytest.raises(InvalidSupportPolygonError, match="boolean"):
        two_foot_support_polygon(FOOT, bad)


def test_object_array_holding_a_nested_bool_list_is_rejected() -> None:
    with pytest.raises(GRFContractError, match="boolean"):
        signed_distance_to_convex_polygon(_NESTED_OBJECT, SQUARE)


def _self_referential_list() -> list[object]:
    loop: list[object] = []
    loop.append(loop)
    return loop


@pytest.mark.parametrize(
    "opaque",
    [{}, {"a": True}, {True}, (x for x in [True]), _self_referential_list()],
    ids=["empty-dict", "bool-dict", "bool-set", "generator", "self-referential-list"],
)
def test_opaque_container_is_rejected_without_recursing(opaque: object) -> None:
    # np.asarray wraps a dict, set, generator or scalar in a 0-d object array that
    # holds the value itself; the bool walk must not follow that self-wrap forever.
    with pytest.raises(GRFContractError):
        compute_cop([0.0, 0.0, 800.0, opaque, 0.0, 0.0])  # type: ignore[list-item]
    with pytest.raises(InvalidSupportPolygonError):
        two_foot_support_polygon([opaque, [0.2, 0.0], [0.2, 0.2]], FOOT)


def test_mixed_numeric_sequences_without_bool_still_pass() -> None:
    assert compute_cop([0, 0, 800, 0.0, 0.0, 0.0]).tolist() == [-0.0, 0.0]  # type: ignore[arg-type]
    hull = two_foot_support_polygon([(0, 0), [0.2, 0], np.array([0.2, 0.2])], FOOT)
    assert hull.shape[1] == 2


class _SequenceProbe:
    """Sequence-protocol container (``__len__``/``__getitem__`` only) holding mixed data."""

    def __init__(self, values: list[object]) -> None:
        self._values = values

    def __len__(self) -> int:
        return len(self._values)

    def __getitem__(self, index: int) -> object:
        return self._values[index]


_MIXED_WRENCH_VALUES: list[object] = [0.0, 0.0, True, 0.0, 0.0, 0.0]
_MIXED_FOOT_VALUES: list[object] = [[0.0, True], [0.2, 0.0], [0.2, 0.2]]


@pytest.mark.parametrize(
    "bad",
    [
        deque(_MIXED_WRENCH_VALUES),
        UserList(_MIXED_WRENCH_VALUES),
        _SequenceProbe(_MIXED_WRENCH_VALUES),
        [0.0, 0.0, 800.0, deque([True, 0.5]), 0.0, 0.0],
    ],
    ids=["deque", "userlist", "sequence-protocol", "nested-deque"],
)
def test_mixed_bool_in_other_containers_is_rejected(bad: object) -> None:
    # deque/UserList/sequence-protocol containers are not list/tuple, and numpy
    # upcasts their mixed bool elements to float64 exactly as for lists.
    with pytest.raises(GRFContractError, match="boolean"):
        compute_cop(bad)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad",
    [deque(_MIXED_FOOT_VALUES), UserList(_MIXED_FOOT_VALUES), _SequenceProbe(_MIXED_FOOT_VALUES)],
    ids=["deque", "userlist", "sequence-protocol"],
)
def test_mixed_bool_foot_in_other_containers_is_rejected(bad: object) -> None:
    with pytest.raises(InvalidSupportPolygonError, match="boolean"):
        two_foot_support_polygon(bad, FOOT)


def test_numeric_other_containers_still_pass() -> None:
    values: list[object] = [0, 0, 800, 0.0, 0.0, 0.0]
    assert compute_cop(deque(values)).tolist() == [-0.0, 0.0]  # type: ignore[arg-type]
    assert compute_cop(UserList(values)).tolist() == [-0.0, 0.0]  # type: ignore[arg-type]
    assert compute_cop(_SequenceProbe(values)).tolist() == [-0.0, 0.0]  # type: ignore[arg-type]


def test_infinite_iterator_is_rejected_without_walk_hanging() -> None:
    # One-shot iterators cannot be coerced by numpy; the bool walk must not
    # consume them element by element (count() never ends).
    with pytest.raises(GRFContractError):
        compute_cop(itertools.count())  # type: ignore[arg-type]
