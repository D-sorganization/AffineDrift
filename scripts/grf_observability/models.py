"""Result records for the ground-reaction observability verification."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PlateCount:
    """Rank account for one plate configuration in one spatial frame.

    ``reduction`` is how many differential-wrench directions the plate sees.
    ``redundant_checks`` are observation rows already fixed by Newton-Euler.
    """

    frame: str
    configuration: str
    unknowns: int
    ne_rank: int
    observation_rank: int
    reduction: int
    nullity: int
    redundant_checks: int
    measured_channels: int


@dataclass(frozen=True)
class DecouplingReport:
    """Direct-sum account of the lower and upper loop torque nullspaces."""

    lower_columns: tuple[int, ...]
    upper_columns: tuple[int, ...]
    lower_nullity: int
    upper_nullity: int
    combined_nullity: int
    intersection_dimension: int
    direct_sum: bool
    euclidean_inner_product: float
    inertia_inner_product: float
    shared_lower_columns: tuple[int, ...]
    shared_upper_columns: tuple[int, ...]
    shared_column_direct_sum: bool


@dataclass(frozen=True)
class ContactCount:
    """Rank account for one foot contact model in one spatial frame.

    ``model`` is the lead foot's contact model and ``trail_model`` the trail
    foot's; they are equal for the symmetric rows of @tbl-grf-foot-models.
    ``balance_rank`` is the rank of the stacked contact map and ``nullity``
    is the lower-loop family it leaves unknown.
    """

    frame: str
    model: str
    lead_components: int
    trail_components: int
    balance_rank: int
    nullity: int
    trail_model: str | None = None


@dataclass(frozen=True)
class GripCount:
    """Rank account for a two-hand grip model; ``internal_nullity`` is the
    hand-to-hand family the net club wrench leaves unknown."""

    frame: str
    model: str
    lead_components: int
    trail_components: int
    net_rank: int
    internal_nullity: int


@dataclass(frozen=True)
class RankDeficientSplit:
    """Torque-family dimensions when the grip closure drops Jacobian rows."""

    kept_rows: tuple[int, ...]
    lower_family: int
    upper_family: int
    intersection: int
    combined_nullity: int
    spans_combined_nullity: bool


@dataclass(frozen=True)
class ClosureProblem:
    """One perturbed one-foot inference, with the closure residual it absorbs."""

    plate_under: str
    inferred_foot: str
    measured_wrench: tuple[float, ...]
    plate_wrench: tuple[float, ...]
    inferred_wrench: tuple[float, ...]
    true_inferred_wrench: tuple[float, ...]
    origin_residual: tuple[float, ...]
    inferred_position: tuple[float, ...]
    measured_position: tuple[float, ...]
