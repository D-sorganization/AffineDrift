"""Counterfactual and statistical-contract tests for EVID-01 and EVID-02."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.affine_control.population_generalization import (
    Observation,
    SplitAssignment,
    evaluate_population_prediction,
)
from src.affine_control.population_generalization_evidence import (
    Calibration,
    ClusterConfidenceInterval,
    ObservedRange,
    Outcome,
    ValidationReport,
    _evaluate_calibration_outcome,
    _evaluate_mean_bias_outcome,
)
from src.affine_control.population_generalization_fixtures import (
    manufactured_observations,
    manufactured_split,
)


def _outcome(report: ValidationReport, outcome_id: str) -> Outcome:
    return next(row for row in report.outcomes if row.outcome_id == outcome_id)


def _obs(tag: str, pid: str, predicted: float, observed: float) -> Observation:
    tmpl = manufactured_observations()[4]
    return replace(
        tmpl,
        record_id=f"r_{tag}",
        participant_id=pid,
        session_id=f"s_{tag}",
        trial_id=f"t_{tag}",
        predicted=predicted,
        observed=observed,
    )


def _eval_with_test(test_obs: tuple[Observation, ...]) -> ValidationReport:
    base = manufactured_split()
    split = replace(
        base,
        assignments=base.assignments[:4]
        + tuple(SplitAssignment(row.record_id, "test") for row in test_obs),
    )
    return evaluate_population_prediction(manufactured_observations()[:4] + test_obs, split, 2)


def _eval_clusters(errors: tuple[float, ...]) -> ValidationReport:
    return _eval_with_test(
        tuple(
            _obs(f"c{i}", f"p_test_{i}", 10.0 + 2.0 * i, 10.0 + 2.0 * i + e)
            for i, e in enumerate(errors, 1)
        )
    )


@pytest.mark.parametrize(
    ("slope", "offset", "cal_status", "cal_token", "bias_token"),
    (
        (1.0, 0.0, "within-tolerance", "1.000", "0.000 (zero)"),
        (2.0, 10.0, "negative", "above", "25.000 (positive)"),
        (1.0, -5.0, "within-tolerance", "1.000", "-5.000 (negative)"),
    ),
)
def test_evid01_counterfactual_outcomes_track_evaluated_metrics(
    slope: float, offset: float, cal_status: str, cal_token: str, bias_token: str
) -> None:
    rows = tuple(
        replace(r, observed=slope * r.predicted + offset) for r in manufactured_observations()
    )
    rep = evaluate_population_prediction(rows, manufactured_split(), 2)
    cal, bias = _outcome(rep, "calibration-slope"), _outcome(rep, "mean-bias")
    assert rep.calibration.slope == pytest.approx(slope)
    assert cal.status == cal_status and cal_token in cal.finding.lower()
    assert bias.status == "unavailable" and bias_token in bias.finding.lower()
    assert rep.authorizes_population_claim is False


def test_evid02_tiny_and_four_cluster_zero_crossing_fixtures_are_unavailable() -> None:
    stock = evaluate_population_prediction(manufactured_observations(), manufactured_split(), 2)
    r, bias = stock.observed_participant_mean_error_range, _outcome(stock, "mean-bias")
    assert not hasattr(stock, "participant_weighted_interval")
    assert (r.lower, r.upper, r.participant_count) == (-5.0, 0.0, 2)
    assert r.kind == "descriptive-observed-range" and stock.participant_mean_bias_ci is None
    assert bias.status == "unavailable" and "[-5.000, 0.000]" in bias.finding

    rep4 = _eval_clusters((-1.0, 100.0, 100.0, 100.0))
    bias4 = _outcome(rep4, "mean-bias")
    assert rep4.equal_participant_mean_error == pytest.approx(74.75)
    assert rep4.participant_mean_bias_ci is None and bias4.status == "unavailable"
    assert "74.750" in bias4.finding


@pytest.mark.parametrize(
    ("errors", "expected_status", "expected_token"),
    (
        ((-1.0, 100.0, 100.0, 100.0, 100.0, 100.0), "negative", "positive"),
        ((-12.0, -10.0, -11.0, -9.0, -13.0, -11.0), "negative", "negative"),
        ((-2.0, -1.0, 0.0, 0.0, 1.0, 2.0), "null", "includes zero"),
    ),
)
def test_evid02_cluster_ci_classifies_mean_bias_independently_of_sample_range(
    errors: tuple[float, ...], expected_status: str, expected_token: str
) -> None:
    rep = _eval_clusters(errors)
    bias = _outcome(rep, "mean-bias")
    assert rep.participant_mean_bias_ci is not None
    assert bias.status == expected_status and expected_token in bias.finding.lower()
    assert rep.authorizes_population_claim is False


def test_evid02_distinguishes_row_weighted_from_equal_participant_mean_error() -> None:
    rep = _eval_with_test(
        (
            _obs("5a", "p5", 10.0, 10.0),
            _obs("5b", "p5", 12.0, 12.0),
            _obs("5c", "p5", 14.0, 14.0),
            _obs("6a", "p6", 20.0, 16.0),
        )
    )
    r = rep.observed_participant_mean_error_range
    assert rep.mean_error == pytest.approx(-1.0)
    assert rep.equal_participant_mean_error == pytest.approx(-2.0)
    assert r.lower == pytest.approx(-4.0) and r.upper == pytest.approx(0.0)


def test_evid_edge_cases_zero_variance_non_finite_and_exact_boundaries() -> None:
    for errs in ((0.0,) * 5, (5.0,) * 5, (0.1,) * 7):
        rep = _eval_clusters(errs)
        bias = _outcome(rep, "mean-bias")
        assert rep.participant_mean_bias_ci is None and bias.status == "unavailable"
        assert "degenerate" in bias.finding and "minimum" not in bias.finding

    nan_cal = _evaluate_calibration_outcome(Calibration(intercept=float("nan"), slope=float("nan")))
    assert nan_cal.status == "unavailable" and "non-finite" in nan_cal.finding
    nan_bias = _evaluate_mean_bias_outcome(
        0.0,
        0.0,
        ObservedRange(0.0, 0.0, 5),
        ClusterConfidenceInterval(float("nan"), float("nan"), 0.95, 5, 4),
    )
    assert nan_bias.status == "unavailable" and "non-finite" in nan_bias.finding

    with pytest.raises(ValueError, match="non-finite"):
        _eval_with_test(
            tuple(_obs(f"ov{i}", f"po_{i}", -1e308 + i * 1e307, 1e308) for i in range(1, 6))
        )

    for preds, slope, offset in (
        ((0.1, 0.2, 0.3, 0.7, 1.1), 0.8, -2.7),
        ((10.0, 13.0, 17.0, 21.0, 29.0), 1.2, 100.0),
    ):
        rep_b = _eval_with_test(
            tuple(
                _obs(f"b{slope}_{i}", f"pb_{i}", p, slope * p + offset)
                for i, p in enumerate(preds, 1)
            )
        )
        assert _outcome(rep_b, "calibration-slope").status == "within-tolerance"
