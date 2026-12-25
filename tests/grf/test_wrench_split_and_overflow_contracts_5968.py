"""Wrench-split mixed-bool, overflow, polygon-overflow, and NumPy scalar contracts (#5968).

Pins four fail-open or inconsistent boundaries across ``src/affinedrift/grf``:
1. ``check_wrench_split`` used a separate ``_is_bool`` helper that coerced via
   ``np.asarray`` first, letting mixed bool+float containers upcast to float64
   and pass as physical forces/moments.
2. ``check_wrench_split`` let huge-int thresholds (``10**400``) escape as raw
   ``OverflowError`` and let subnormal ``total_fz`` produce ``inf`` load fractions.
3. ``check_friction_cone`` rejected ``np.float32`` / ``np.int64`` scalar
   parameters while ``cop_bounds`` and ``wrench_split`` accepted them.
4. ``_validated_polygon_ccw`` compared ``nan``/``inf`` area and cross products
   against finite thresholds without rejecting float64-overflowing polygons.
"""

from __future__ import annotations

import inspect
import itertools
from collections import UserList, deque
from typing import Any, cast

import numpy as np
import pytest

from src.affinedrift.grf import (
    GRFContractError,
    InvalidSupportPolygonError,
    signed_distance_to_convex_polygon,
    two_foot_support_polygon,
)
from src.affinedrift.grf import wrench_split as ws
from src.affinedrift.grf.friction_cone import (
    check_friction_cone,
    check_friction_cone_trajectory,
)
from src.affinedrift.grf.wrench_split import check_wrench_split

TOTAL = [1.0, 0.0, 500.0, 0.0, 0.0, 0.0]
LEFT = [1.0, 0.0, 250.0, 0.0, 0.0, 0.0]
RIGHT = [0.0, 0.0, 250.0, 0.0, 0.0, 0.0]
INSIDE_CONE = np.array([30.0, 40.0, 100.0, 1.0, -2.0, 0.5], dtype=np.float64)


class _SequenceProbe:
    """Sequence-protocol container (``__len__``/``__getitem__`` only)."""

    def __init__(self, values: list[object]) -> None:
        self._values = values

    def __len__(self) -> int:
        return len(self._values)

    def __getitem__(self, index: int) -> object:
        return self._values[index]


_MIXED_LEFT_LIST: list[object] = [True, 0.0, 250.0, 0.0, 0.0, 0.0]
_MIXED_WRENCH_FORMS: list[tuple[str, object]] = [
    ("list-leading-true", list(_MIXED_LEFT_LIST)),
    ("tuple-trailing-false", (1.0, 0.0, 250.0, 0.0, 0.0, False)),
    ("list-int-np-bool", [1, 0, 250, 0, 0, np.False_]),
    ("deque-mixed-bool", deque(_MIXED_LEFT_LIST)),
    ("userlist-mixed-bool", UserList(_MIXED_LEFT_LIST)),
    ("sequence-protocol-mixed-bool", _SequenceProbe(_MIXED_LEFT_LIST)),
]


@pytest.mark.parametrize(
    "bad",
    [val for _, val in _MIXED_WRENCH_FORMS],
    ids=[name for name, _ in _MIXED_WRENCH_FORMS],
)
@pytest.mark.parametrize("slot", ["total", "left", "right"])
def test_wrench_split_rejects_mixed_bool_containers(bad: object, slot: str) -> None:
    """Mixed bool+numeric containers must never upcast to float64 in check_wrench_split."""
    args: dict[str, object] = {"total": TOTAL, "left": LEFT, "right": RIGHT}
    if slot == "total":
        args["total"] = bad
        args["left"] = [1.0, 0.0, 125.0, 0.0, 0.0, 0.0]
        args["right"] = [0.0, 0.0, 125.0, 0.0, 0.0, 0.0]
    elif slot == "left":
        args["left"] = bad
    else:
        args["total"] = [2.0, 0.0, 500.0, 0.0, 0.0, 0.0]
        args["right"] = bad
    with pytest.raises(GRFContractError, match="boolean"):
        check_wrench_split(args["total"], args["left"], args["right"])


def test_wrench_split_rejects_nested_bool_object_array_and_opaque_containers() -> None:
    nested = np.empty(6, dtype=object)
    nested[:] = [0.0, 0.0, 250.0, [True], 0.0, 0.0]
    with pytest.raises(GRFContractError, match="boolean"):
        check_wrench_split(TOTAL, nested, RIGHT)

    loop: list[object] = []
    loop.append(loop)
    with pytest.raises(GRFContractError):
        check_wrench_split(TOTAL, [0.0, 0.0, 250.0, loop, 0.0, 0.0], RIGHT)

    with pytest.raises(GRFContractError):
        check_wrench_split(TOTAL, itertools.count(), RIGHT)


@pytest.mark.parametrize(
    "kwargs",
    [{"atol": 10**400}, {"min_fz_n": 10**400}],
    ids=["atol_huge_int", "min_fz_huge_int"],
)
def test_wrench_split_huge_int_scalars_raise_contract_error_not_overflow(
    kwargs: dict[str, object],
) -> None:
    """Out-of-range integer scalars must raise GRFContractError, never raw OverflowError."""
    with pytest.raises(GRFContractError):
        check_wrench_split(TOTAL, LEFT, RIGHT, **cast(Any, kwargs))


@pytest.mark.parametrize(
    ("left_fz", "right_fz"),
    [(0.5, 0.0), (0.0, 0.5)],
    ids=["left_fraction_overflow", "right_fraction_overflow"],
)
def test_wrench_split_rejects_nonfinite_fz_fractions_on_subnormal_total(
    left_fz: float, right_fz: float
) -> None:
    """Subnormal total_fz inside closure slack must not return inf load fractions."""
    total = [0.0, 0.0, 1e-323, 0.0, 0.0, 0.0]
    left = [0.0, 0.0, left_fz, 0.0, 0.0, 0.0]
    right = [0.0, 0.0, right_fz, 0.0, 0.0, 0.0]
    with pytest.raises(GRFContractError, match="fraction"):
        check_wrench_split(total, left, right, min_fz_n=1e-323, atol=1.0)


def test_wrench_split_rejects_overflowing_residual() -> None:
    total = [1e308, 0.0, 500.0, 0.0, 0.0, 0.0]
    left = [-1e308, 0.0, 250.0, 0.0, 0.0, 0.0]
    right = [0.0, 0.0, 250.0, 0.0, 0.0, 0.0]
    with pytest.raises(GRFContractError):
        check_wrench_split(total, left, right)


def test_wrench_split_guards_survive_python_optimise_flag() -> None:
    assert "assert " not in inspect.getsource(ws)


@pytest.mark.parametrize(
    ("mu", "min_fz", "tol"),
    [
        (np.float32(0.6), np.float32(1e-6), np.float32(0.0)),
        (np.float64(0.6), np.float64(1e-6), np.float64(1e-6)),
        (np.int64(1), np.int64(1), np.int64(0)),
    ],
    ids=["float32", "float64", "int64"],
)
def test_friction_cone_accepts_numpy_real_scalars(mu: object, min_fz: object, tol: object) -> None:
    """Friction-cone scalar parameters must accept NumPy real scalars like cop_bounds."""
    single = check_friction_cone(
        INSIDE_CONE, cast(Any, mu), min_fz_n=cast(Any, min_fz), tol_n=cast(Any, tol)
    )
    assert single.margin_n > 0.0
    traj = check_friction_cone_trajectory(
        INSIDE_CONE[None, :], cast(Any, mu), min_fz_n=cast(Any, min_fz), tol_n=cast(Any, tol)
    )
    assert len(traj) == 1 and traj[0].margin_n == pytest.approx(single.margin_n)


@pytest.mark.parametrize(
    "bad_np_scalar",
    [np.bool_(True), np.bool_(False), np.float32(np.nan), np.float32(np.inf)],
    ids=["np_true", "np_false", "np_float32_nan", "np_float32_inf"],
)
def test_friction_cone_still_rejects_bool_and_nonfinite_numpy_scalars(
    bad_np_scalar: object,
) -> None:
    with pytest.raises(GRFContractError):
        check_friction_cone(INSIDE_CONE, cast(Any, bad_np_scalar))


def test_overflowing_support_polygon_fails_closed_with_invalid_polygon_error() -> None:
    """Finite vertices whose edges/area/cross-products overflow float64 must fail closed."""
    huge_left = np.array([[1e200, 1e200], [2e200, 1e200], [2e200, 2e200]], dtype=np.float64)
    huge_right = np.array([[3e200, 1e200], [4e200, 1e200], [4e200, 2e200]], dtype=np.float64)
    edge_overflow = np.array([[-1e308, 0.0], [1e308, 0.0], [0.0, 1e308]], dtype=np.float64)
    with pytest.raises(InvalidSupportPolygonError):
        two_foot_support_polygon(huge_left, huge_right)
    with pytest.raises(InvalidSupportPolygonError):
        signed_distance_to_convex_polygon(np.array([1.5e200, 1.2e200]), huge_left)
    with pytest.raises(InvalidSupportPolygonError, match="overflow"):
        signed_distance_to_convex_polygon(np.array([0.0, 1.0]), edge_overflow)
