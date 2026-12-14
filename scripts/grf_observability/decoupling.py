"""Direct-sum decoupling of two loops with disjoint Jacobian columns.

A torque in the kernel of the stacked constraint Jacobian splits uniquely
into a lower-loop vector and an upper-loop vector when those Jacobians use
different joints. That is a direct sum. It is not an orthogonality claim:
the same vectors have a nonzero inner product under a coupled joint inertia.

Article: @sec-decoupling, @eq-grf_block_support and @eq-grf_null_split in
``articles/grf-observability-and-loop-decoupling.qmd``.
"""

from __future__ import annotations

import sympy as sp

from scripts.grf_observability.constants import COUPLING
from scripts.grf_observability.models import DecouplingReport, RankDeficientSplit

_LOWER = sp.Matrix([[1, 0, 1, 0, 0, 0], [0, 1, 1, 0, 0, 0]])
_UPPER = sp.Matrix([[0, 0, 0, 1, 1, 0], [0, 0, 0, 0, 1, 1]])
_UPPER_SHARED = sp.Matrix([[0, 0, 1, 1, 1, 0], [0, 0, 0, 0, 1, 1]])


def decoupling_report() -> DecouplingReport:
    """Compare the disjoint-support loops with one shared-column counterexample."""
    lower_columns = support_columns(_LOWER)
    upper_columns = support_columns(_UPPER)
    lower_vectors = supported_kernel(_LOWER, lower_columns)
    upper_vectors = supported_kernel(_UPPER, upper_columns)
    combined = sp.Matrix.vstack(_LOWER, _UPPER)
    shared_lower = support_columns(_LOWER)
    shared_upper = support_columns(_UPPER_SHARED)
    shared = sp.Matrix.vstack(_LOWER, _UPPER_SHARED)
    shared_lower_vectors = supported_kernel(_LOWER, shared_lower)
    shared_upper_vectors = supported_kernel(_UPPER_SHARED, shared_upper)
    return DecouplingReport(
        lower_columns=lower_columns,
        upper_columns=upper_columns,
        lower_nullity=len(lower_vectors),
        upper_nullity=len(upper_vectors),
        combined_nullity=combined.cols - int(combined.rank()),
        intersection_dimension=_intersection_dim(lower_vectors, upper_vectors),
        direct_sum=direct_sum_holds(combined, lower_vectors, upper_vectors),
        euclidean_inner_product=float(_dot(lower_vectors[0], upper_vectors[0])),
        inertia_inner_product=float(_dot(lower_vectors[0], upper_vectors[0], _inertia())),
        shared_lower_columns=shared_lower,
        shared_upper_columns=shared_upper,
        shared_column_direct_sum=direct_sum_holds(
            shared, shared_lower_vectors, shared_upper_vectors
        ),
    )


def rank_deficient_split(kept_rows: tuple[int, ...]) -> RankDeficientSplit:
    """Measure the two torque families when the grip closure keeps ``kept_rows``.

    Dropping a row models a looser hand-club joint: it frees a joint direction,
    so the families can stop spanning the combined nullity, but disjoint column
    support keeps them meeting only at zero.
    """
    if not set(kept_rows) <= set(range(_UPPER.rows)):
        raise ValueError(f"upper closure rows must be within range({_UPPER.rows}), got {kept_rows}")
    upper = _UPPER[list(kept_rows), :] if kept_rows else sp.zeros(0, _UPPER.cols)
    lower_vectors = supported_kernel(_LOWER, support_columns(_LOWER))
    upper_vectors = supported_kernel(upper, support_columns(upper))
    combined = sp.Matrix.vstack(_LOWER, upper)
    return RankDeficientSplit(
        kept_rows=tuple(kept_rows),
        lower_family=len(lower_vectors),
        upper_family=len(upper_vectors),
        intersection=_intersection_dim(lower_vectors, upper_vectors),
        combined_nullity=combined.cols - int(combined.rank()),
        spans_combined_nullity=direct_sum_holds(combined, lower_vectors, upper_vectors),
    )


def support_columns(jacobian: sp.Matrix) -> tuple[int, ...]:
    columns = [
        col
        for col in range(jacobian.cols)
        if any(jacobian[row, col] != 0 for row in range(jacobian.rows))
    ]
    return tuple(columns)


def supported_kernel(jacobian: sp.Matrix, support: tuple[int, ...]) -> list[sp.Matrix]:
    """Kernel vectors that are zero on joints outside ``support``."""
    kept: list[sp.Matrix] = []
    outside = [index for index in range(jacobian.cols) if index not in support]
    for vector in jacobian.nullspace():
        if all(vector[index] == 0 for index in outside):
            kept.append(vector)
    return kept


def direct_sum_holds(jacobian: sp.Matrix, lower: list[sp.Matrix], upper: list[sp.Matrix]) -> bool:
    """True when the two embedded kernels span ker(jacobian) and meet only at 0."""
    if _intersection_dim(lower, upper) != 0:
        return False
    basis = [*lower, *upper]
    if any(jacobian * vector != sp.zeros(jacobian.rows, 1) for vector in basis):
        return False
    return _span_rank(basis) == jacobian.cols - int(jacobian.rank())


def _intersection_dim(left: list[sp.Matrix], right: list[sp.Matrix]) -> int:
    if not left or not right:
        return 0
    return _span_rank(left) + _span_rank(right) - _span_rank([*left, *right])


def _span_rank(vectors: list[sp.Matrix]) -> int:
    if not vectors:
        return 0
    return int(sp.Matrix.hstack(*vectors).rank())


def _dot(left: sp.Matrix, right: sp.Matrix, metric: sp.Matrix | None = None) -> sp.Expr:
    if metric is None:
        return (left.T * right)[0]
    return (left.T * metric * right)[0]


def _inertia() -> sp.Matrix:
    """Identity inertia plus one lower/upper coupling entry. Positive definite."""
    metric = sp.eye(6)
    metric[0, 3] = COUPLING
    metric[3, 0] = COUPLING
    return metric
