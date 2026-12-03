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


def _bias_direction(value: float) -> str:
    """Return the descriptive sign direction of an observed mean error."""
    if value > MEAN_BIAS_ZERO_TOLERANCE:
        return "positive"
    if value < -MEAN_BIAS_ZERO_TOLERANCE:
        return "negative"
    return "zero"


def _linear_calibration(rows: tuple[Observation, ...]) -> Calibration:
    """Fit the deterministic least-squares calibration intercept and slope."""
    x, y = [r.predicted for r in rows], [r.observed for r in rows]
    x_mean, y_mean = sum(x) / len(x), sum(y) / len(y)
    denominator = sum((v - x_mean) ** 2 for v in x)
    if not isfinite(denominator) or denominator == 0.0:
        raise ValueError("calibration slope is unavailable for constant or non-finite predictions")
    slope = sum((px - x_mean) * (oy - y_mean) for px, oy in zip(x, y, strict=True)) / denominator
    intercept = y_mean - slope * x_mean
    if not (isfinite(slope) and isfinite(intercept)):
        raise ValueError("calibration slope or intercept is non-finite")
    return Calibration(intercept=intercept, slope=slope)


def _cluster_mean_bias_ci(cluster_means: tuple[float, ...]) -> ClusterConfidenceInterval | None:
    """Compute a two-sided participant-cluster t-interval when enough finite clusters vary."""
    n_clusters = len(cluster_means)
    if n_clusters < MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE or not all(
        isfinite(m) for m in cluster_means
    ):
        return None
    equal_mean = sum(cluster_means) / n_clusters
    df = n_clusters - 1
    variance = sum((m - equal_mean) ** 2 for m in cluster_means) / df
    if not (isfinite(equal_mean) and isfinite(variance)):
        return None
    std_err = sqrt(variance / n_clusters)
    if not isfinite(std_err) or std_err <= MEAN_BIAS_ZERO_TOLERANCE * max(1.0, abs(equal_mean)):
        return None
    half_width = float(stats.t.ppf(0.5 + MEAN_BIAS_CONFIDENCE_LEVEL / 2.0, df=df)) * std_err
    lower, upper = _clean_zero(equal_mean - half_width), _clean_zero(equal_mean + half_width)
    if not (isfinite(lower) and isfinite(upper)):
        return None
    return ClusterConfidenceInterval(
        lower=lower,
        upper=upper,
        confidence_level=MEAN_BIAS_CONFIDENCE_LEVEL,
        participant_count=n_clusters,
        degrees_of_freedom=df,
    )


def _evaluate_calibration_outcome(calibration: Calibration) -> Outcome:
    """Evaluate calibration slope against the declared tolerance band around one."""
    if not (isfinite(calibration.slope) and isfinite(calibration.intercept)):
        return Outcome(
            "calibration-slope",
            "unavailable",
            "Calibration slope or intercept is non-finite; evaluation is unavailable.",
        )
    slope, intercept = _clean_zero(calibration.slope), _clean_zero(calibration.intercept)
    band = f"[{CALIBRATION_SLOPE_MIN:.1f}, {CALIBRATION_SLOPE_MAX:.1f}]"
    lo = CALIBRATION_SLOPE_MIN - MEAN_BIAS_ZERO_TOLERANCE
    hi = CALIBRATION_SLOPE_MAX + MEAN_BIAS_ZERO_TOLERANCE
    if lo <= slope <= hi:
        return Outcome(
            "calibration-slope",
            "within-tolerance",
            f"Calibration slope {slope:.3f} (intercept {intercept:.3f}) is within the declared "
            f"{band} tolerance around {CALIBRATION_SLOPE_TARGET:.1f}; "
            "manufactured-fixture check only.",
        )
    direction = "below" if slope < lo else "above"
    return Outcome(
        "calibration-slope",
        "negative",
        f"Calibration slope {slope:.3f} (intercept {intercept:.3f}) is {direction} the declared "
        f"{band} tolerance around {CALIBRATION_SLOPE_TARGET:.1f}.",
    )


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
    if not all(isfinite(v) for v in vals) or (
        cluster_ci is not None and not (isfinite(cluster_ci.lower) and isfinite(cluster_ci.upper))
    ):
        return Outcome(
            "mean-bias",
            "unavailable",
            "Statistical mean-bias inference is unavailable due to non-finite summary metrics.",
        )
    row_mean, equal_mean = _clean_zero(row_mean_error), _clean_zero(equal_participant_mean_error)
    obs_low, obs_high = _clean_zero(observed_range.lower), _clean_zero(observed_range.upper)
    n_clusters = observed_range.participant_count
    ci_pct = int(round(MEAN_BIAS_CONFIDENCE_LEVEL * 100))
    if cluster_ci is None:
        cluster_word = "cluster" if n_clusters == 1 else "clusters"
        reason = (
            f"minimum {MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE} required for a {ci_pct}% "
            "cluster-level t-interval"
            if n_clusters < MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE
            else f"degenerate zero or non-finite between-cluster variance ({ci_pct}% t-interval)"
        )
        return Outcome(
            "mean-bias",
            "unavailable",
            f"Statistical mean-bias inference is unavailable with {n_clusters} participant "
            f"{cluster_word} ({reason}); descriptive equal-participant mean error is "
            f"{equal_mean:.3f} ({_bias_direction(equal_mean)}), row-weighted mean error is "
            f"{row_mean:.3f}, and observed participant mean-error range is "
            f"[{obs_low:.3f}, {obs_high:.3f}].",
        )
    ci_low, ci_high = _clean_zero(cluster_ci.lower), _clean_zero(cluster_ci.upper)
    ci_header = (
        f"{ci_pct}% participant-cluster t-interval [{ci_low:.3f}, {ci_high:.3f}] "
        f"(n={cluster_ci.participant_count}, df={cluster_ci.degrees_of_freedom})"
    )
    if ci_low > MEAN_BIAS_ZERO_TOLERANCE or ci_high < -MEAN_BIAS_ZERO_TOLERANCE:
        direction = "positive" if ci_low > MEAN_BIAS_ZERO_TOLERANCE else "negative"
        return Outcome(
            "mean-bias",
            "negative",
            f"{ci_header} excludes zero, indicating {direction} equal-participant mean bias "
            f"({equal_mean:.3f}; row-weighted {row_mean:.3f}; observed range "
            f"[{obs_low:.3f}, {obs_high:.3f}]).",
        )
    return Outcome(
        "mean-bias",
        "null",
        f"{ci_header} includes zero (equal-participant mean error {equal_mean:.3f}; "
        f"row-weighted {row_mean:.3f}; observed range [{obs_low:.3f}, {obs_high:.3f}]); "
        "no statistically detectable mean bias at the declared cluster level.",
    )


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
