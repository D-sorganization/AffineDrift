"""Deterministic manufactured evidence for the population protocol."""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite, sqrt
from typing import Literal

from scipy import stats

from .population_generalization import LockedSplit, Observation, validate_split_integrity

CALIBRATION_SLOPE_TARGET: float = 1.0
CALIBRATION_SLOPE_TOLERANCE: float = 0.2
CALIBRATION_SLOPE_MIN: float = CALIBRATION_SLOPE_TARGET - CALIBRATION_SLOPE_TOLERANCE
CALIBRATION_SLOPE_MAX: float = CALIBRATION_SLOPE_TARGET + CALIBRATION_SLOPE_TOLERANCE
MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE: int = 5
MEAN_BIAS_CONFIDENCE_LEVEL: float = 0.95
MEAN_BIAS_ZERO_TOLERANCE: float = 1e-12


@dataclass(frozen=True)
class ObservedRange:
    """Descriptive observed min-max range of participant mean errors (not an uncertainty bound)."""

    lower: float
    upper: float
    participant_count: int
    kind: Literal["descriptive-observed-range"] = "descriptive-observed-range"


@dataclass(frozen=True)
class ClusterConfidenceInterval:
    """Two-sided participant-cluster Student-t interval for equal-participant mean error."""

    lower: float
    upper: float
    confidence_level: float
    participant_count: int
    degrees_of_freedom: int
    method: Literal["participant-cluster-t-interval"] = "participant-cluster-t-interval"


@dataclass(frozen=True)
class Calibration:
    """Ordinary linear calibration intercept and slope."""

    intercept: float
    slope: float


@dataclass(frozen=True)
class SubgroupPerformance:
    """Reported or small-cell-suppressed subgroup result."""

    subgroup: str
    sample_size: int
    status: Literal["reported", "unavailable"]
    mean_absolute_error: float | None
    limitation: str


@dataclass(frozen=True)
class Outcome:
    """Retained evaluated outcome with deterministic status and metric-derived finding."""

    outcome_id: str
    status: Literal["within-tolerance", "negative", "null", "unavailable"]
    finding: str


@dataclass(frozen=True)
class ValidationReport:
    """Deterministic non-authorizing manufactured test report."""

    mean_error: float
    equal_participant_mean_error: float
    mean_absolute_error: float
    observed_participant_mean_error_range: ObservedRange
    participant_mean_bias_ci: ClusterConfidenceInterval | None
    calibration: Calibration
    subgroup_performance: tuple[SubgroupPerformance, ...]
    outcomes: tuple[Outcome, ...]
    sensitivity_result: str
    external_validation_status: Literal["unavailable"]
    authorizes_population_claim: Literal[False]


def _clean_zero(value: float) -> float:
    """Normalize tiny signed zeros before formatting."""
    return 0.0 if abs(value) <= MEAN_BIAS_ZERO_TOLERANCE else value


def _linear_calibration(rows: tuple[Observation, ...]) -> Calibration:
    """Fit the deterministic least-squares calibration intercept and slope."""
    x = [row.predicted for row in rows]
    y = [row.observed for row in rows]
    x_mean = sum(x) / len(x)
    y_mean = sum(y) / len(y)
    denominator = sum((value - x_mean) ** 2 for value in x)
    if not isfinite(denominator) or denominator == 0.0:
        raise ValueError("calibration slope is unavailable for constant or non-finite predictions")
    slope = sum((px - x_mean) * (oy - y_mean) for px, oy in zip(x, y, strict=True))
    slope /= denominator
    intercept = y_mean - slope * x_mean
    if not (isfinite(slope) and isfinite(intercept)):
        raise ValueError("calibration slope or intercept is non-finite")
    return Calibration(intercept=intercept, slope=slope)


def _cluster_mean_bias_ci(cluster_means: tuple[float, ...]) -> ClusterConfidenceInterval | None:
    """Compute a two-sided participant-cluster t-interval when enough finite clusters vary."""
    n = len(cluster_means)
    if n < MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE or not all(isfinite(m) for m in cluster_means):
        return None
    mean, df = sum(cluster_means) / n, n - 1
    var = sum((m - mean) ** 2 for m in cluster_means) / df
    if not (isfinite(mean) and isfinite(var)):
        return None
    se = sqrt(var / n)
    if not isfinite(se) or se <= MEAN_BIAS_ZERO_TOLERANCE * max(1.0, abs(mean)):
        return None
    hw = float(stats.t.ppf(0.5 + MEAN_BIAS_CONFIDENCE_LEVEL / 2.0, df=df)) * se
    lo, hi = _clean_zero(mean - hw), _clean_zero(mean + hw)
    if not (isfinite(lo) and isfinite(hi)):
        return None
    return ClusterConfidenceInterval(lo, hi, MEAN_BIAS_CONFIDENCE_LEVEL, n, df)


def _evaluate_calibration_outcome(calibration: Calibration) -> Outcome:
    """Evaluate calibration slope against the declared tolerance band around one."""
    if not (isfinite(calibration.slope) and isfinite(calibration.intercept)):
        return Outcome(
            "calibration-slope",
            "unavailable",
            "Calibration slope or intercept is non-finite; evaluation is unavailable.",
        )
    s, ic = _clean_zero(calibration.slope), _clean_zero(calibration.intercept)
    band = f"[{CALIBRATION_SLOPE_MIN:.1f}, {CALIBRATION_SLOPE_MAX:.1f}]"
    lo = CALIBRATION_SLOPE_MIN - MEAN_BIAS_ZERO_TOLERANCE
    hi = CALIBRATION_SLOPE_MAX + MEAN_BIAS_ZERO_TOLERANCE
    head = f"Calibration slope {s:.3f} (intercept {ic:.3f}) is"
    tail = f"the declared {band} tolerance around {CALIBRATION_SLOPE_TARGET:.1f}"
    if lo <= s <= hi:
        return Outcome(
            "calibration-slope",
            "within-tolerance",
            f"{head} within {tail}; manufactured-fixture check only.",
        )
    side = "below" if s < lo else "above"
    return Outcome("calibration-slope", "negative", f"{head} {side} {tail}.")


def _evaluate_mean_bias_outcome(
    row_mean_error: float,
    equal_participant_mean_error: float,
    observed_range: ObservedRange,
    cluster_ci: ClusterConfidenceInterval | None,
) -> Outcome:
    """Evaluate statistical mean bias from a cluster t-interval, never a min-max range."""
    vals = (
        row_mean_error,
        equal_participant_mean_error,
        observed_range.lower,
        observed_range.upper,
    )
    ci_ok = cluster_ci is None or (isfinite(cluster_ci.lower) and isfinite(cluster_ci.upper))
    if not all(isfinite(v) for v in vals) or not ci_ok:
        return Outcome(
            "mean-bias",
            "unavailable",
            "Statistical mean-bias inference is unavailable due to non-finite summary metrics.",
        )
    rm, em = _clean_zero(row_mean_error), _clean_zero(equal_participant_mean_error)
    ol, oh = _clean_zero(observed_range.lower), _clean_zero(observed_range.upper)
    n, pct = observed_range.participant_count, int(round(MEAN_BIAS_CONFIDENCE_LEVEL * 100))
    rng = f"[{ol:.3f}, {oh:.3f}]"
    if cluster_ci is None:
        unit = "cluster" if n == 1 else "clusters"
        side = (
            "positive"
            if em > MEAN_BIAS_ZERO_TOLERANCE
            else ("negative" if em < -MEAN_BIAS_ZERO_TOLERANCE else "zero")
        )
        reason = (
            f"minimum {MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE} required for a {pct}% "
            "cluster-level t-interval"
            if n < MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE
            else f"degenerate zero or non-finite between-cluster variance ({pct}% t-interval)"
        )
        msg = (
            f"Statistical mean-bias inference is unavailable with {n} participant {unit} "
            f"({reason}); descriptive equal-participant mean error is {em:.3f} ({side}), "
            f"row-weighted mean error is {rm:.3f}, and observed participant mean-error range "
            f"is {rng}."
        )
        return Outcome("mean-bias", "unavailable", msg)
    cl, ch = _clean_zero(cluster_ci.lower), _clean_zero(cluster_ci.upper)
    hdr = (
        f"{pct}% participant-cluster t-interval [{cl:.3f}, {ch:.3f}] "
        f"(n={cluster_ci.participant_count}, df={cluster_ci.degrees_of_freedom})"
    )
    if cl > MEAN_BIAS_ZERO_TOLERANCE or ch < -MEAN_BIAS_ZERO_TOLERANCE:
        side = "positive" if cl > MEAN_BIAS_ZERO_TOLERANCE else "negative"
        msg = (
            f"{hdr} excludes zero, indicating {side} equal-participant mean bias "
            f"({em:.3f}; row-weighted {rm:.3f}; observed range {rng})."
        )
        return Outcome("mean-bias", "negative", msg)
    msg = (
        f"{hdr} includes zero (equal-participant mean error {em:.3f}; "
        f"row-weighted {rm:.3f}; observed range {rng}); no statistically detectable "
        "mean bias at the declared cluster level."
    )
    return Outcome("mean-bias", "null", msg)


def _subgroups(rows: tuple[Observation, ...], minimum_size: int) -> tuple[SubgroupPerformance, ...]:
    """Report or suppress deterministic subgroup errors by minimum cell size."""
    groups: dict[str, list[float]] = {}
    for row in rows:
        labels = (
            f"skill:{row.skill_stratum}",
            f"sex:{row.sex_stratum}",
            f"age:{row.age_stratum}",
            f"handedness:{row.handedness}",
            f"anthropometry:{row.anthropometry_stratum}",
            f"equipment:{row.equipment_id}",
        )
        for label in labels:
            groups.setdefault(label, []).append(abs(row.observed - row.predicted))
    output = []
    for label, errors in sorted(groups.items()):
        available = len(errors) >= minimum_size
        output.append(
            SubgroupPerformance(
                subgroup=label,
                sample_size=len(errors),
                status="reported" if available else "unavailable",
                mean_absolute_error=sum(errors) / len(errors) if available else None,
                limitation=(
                    "manufactured-fixture descriptive result only"
                    if available
                    else "suppressed below the preregistered minimum cell size"
                ),
            )
        )
    return tuple(output)


def evaluate_population_prediction(
    observations: tuple[Observation, ...],
    split: LockedSplit,
    minimum_subgroup_size: int,
) -> ValidationReport:
    """Evaluate the untouched manufactured test partition deterministically."""
    validate_split_integrity(observations, split)
    if minimum_subgroup_size < 2:
        raise ValueError("minimum subgroup size must be at least two")
    partition_by_id = {row.record_id: row.partition for row in split.assignments}
    rows = tuple(row for row in observations if partition_by_id[row.record_id] == "test")
    if len(rows) < 2:
        raise ValueError("test partition requires at least two observations")
    errors = tuple(row.observed - row.predicted for row in rows)
    participant_errors: dict[str, list[float]] = {}
    for row, error in zip(rows, errors, strict=True):
        participant_errors.setdefault(row.participant_id, []).append(error)
    cluster_means = tuple(sum(values) / len(values) for values in participant_errors.values())
    row_mean_error = sum(errors) / len(errors)
    equal_participant_mean_error = sum(cluster_means) / len(cluster_means)
    observed_range = ObservedRange(
        lower=min(cluster_means),
        upper=max(cluster_means),
        participant_count=len(cluster_means),
    )
    cluster_ci = _cluster_mean_bias_ci(cluster_means)
    calibration = _linear_calibration(rows)
    return ValidationReport(
        mean_error=row_mean_error,
        equal_participant_mean_error=equal_participant_mean_error,
        mean_absolute_error=sum(abs(error) for error in errors) / len(errors),
        observed_participant_mean_error_range=observed_range,
        participant_mean_bias_ci=cluster_ci,
        calibration=calibration,
        subgroup_performance=_subgroups(rows, minimum_subgroup_size),
        outcomes=(
            _evaluate_calibration_outcome(calibration),
            _evaluate_mean_bias_outcome(
                row_mean_error=row_mean_error,
                equal_participant_mean_error=equal_participant_mean_error,
                observed_range=observed_range,
                cluster_ci=cluster_ci,
            ),
            Outcome("external-site", "unavailable", "No measured external site exists."),
        ),
        sensitivity_result="Complete-case and missingness perturbations are template-only.",
        external_validation_status="unavailable",
        authorizes_population_claim=False,
    )
