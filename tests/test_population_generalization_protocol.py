"""Executable contracts for population generalization issue #4039."""

from __future__ import annotations

from dataclasses import replace

import pytest

from src.affine_control import population_generalization_evidence as ev
from src.affine_control.population_generalization import (
    DatasetCard,
    EvidenceOrigin,
    LockedSplit,
    PopulationPromotionEvidence,
    SplitAssignment,
    evaluate_population_prediction,
    population_claim_authorized,
    validate_split_integrity,
)
from src.affine_control.population_generalization_fixtures import (
    build_manufactured_protocol,
    manufactured_observations,
    manufactured_split,
)


def test_protocol_freezes_population_hierarchy_estimands_and_authority() -> None:
    protocol = build_manufactured_protocol()

    assert protocol.revision == "affinedrift.population-generalization/v1"
    assert protocol.dataset_card.target_population
    assert protocol.dataset_card.sampling_frame == "manufactured balanced fixture only"
    assert protocol.dataset_card.evidence_origin is EvidenceOrigin.MANUFACTURED_SYNTHETIC
    assert protocol.dataset_card.hierarchy == (
        "site",
        "participant",
        "session",
        "equipment",
        "trial",
    )
    assert protocol.estimands == (
        "within-person explanation",
        "between-person association",
        "prediction",
        "causal inference",
    )
    assert protocol.preregistration.status == "template-only"
    assert protocol.external_validation_status == "unavailable"
    assert protocol.authority_limit.endswith("population authority.")


def test_dataset_card_rejects_missing_governance_and_convenience_promotion() -> None:
    card = build_manufactured_protocol().dataset_card

    with pytest.raises(ValueError, match="privacy"):
        replace(card, privacy_plan="")
    with pytest.raises(ValueError, match="strata"):
        replace(card, cohort_strata=())
    with pytest.raises(ValueError, match="sampling frame"):
        DatasetCard(**{**card.__dict__, "sampling_frame": "population representative"})


def test_locked_split_is_group_disjoint_and_rejects_every_leakage_level() -> None:
    observations = manufactured_observations()
    split = manufactured_split()

    validate_split_integrity(observations, split)
    assert split.locked_test_set is True
    assert split.lock_revision

    leaked_participant = replace(
        split,
        assignments=split.assignments + (replace(split.assignments[0], partition="test"),),
    )
    with pytest.raises(ValueError, match="participant leakage"):
        validate_split_integrity(observations, leaked_participant)

    with pytest.raises(ValueError, match="locked test set"):
        validate_split_integrity(observations, replace(split, locked_test_set=False))


@pytest.mark.parametrize(
    ("field", "value", "message"),
    (
        ("participant_id", "p1", "participant leakage"),
        ("session_id", "s1", "session leakage"),
        ("equipment_id", "driver-a", "equipment leakage"),
        ("trial_id", "t1", "trial leakage"),
        ("site_id", "site-a", "site leakage"),
    ),
)
def test_test_partition_rejects_nested_group_leakage(field: str, value: str, message: str) -> None:
    observations = list(manufactured_observations())
    observations[-2] = replace(observations[-2], **{field: value})

    with pytest.raises(ValueError, match=message):
        validate_split_integrity(tuple(observations), manufactured_split())


def test_prediction_report_is_deterministic_hierarchical_and_keeps_adverse_results() -> None:
    observations = manufactured_observations()
    split = manufactured_split()

    first = evaluate_population_prediction(observations, split, minimum_subgroup_size=2)
    second = evaluate_population_prediction(observations, split, minimum_subgroup_size=2)

    assert first == second
    assert (
        first.observed_participant_mean_error_range.lower
        <= first.equal_participant_mean_error
        <= first.observed_participant_mean_error_range.upper
    )
    assert first.observed_participant_mean_error_range.kind == "descriptive-observed-range"
    assert first.participant_mean_bias_ci is None
    assert first.calibration.slope == pytest.approx(0.5)
    assert first.calibration.intercept == pytest.approx(5.0)
    assert {row.outcome_id: row.status for row in first.outcomes} == {
        "calibration-slope": "negative",
        "mean-bias": "unavailable",
        "external-site": "unavailable",
    }
    assert any(row.status == "unavailable" for row in first.subgroup_performance)
    assert first.external_validation_status == "unavailable"
    assert first.authorizes_population_claim is False


def test_population_promotion_fails_closed_without_measured_external_authority() -> None:
    evidence = PopulationPromotionEvidence.manufactured_fixture()

    assert population_claim_authorized(evidence) is False
    assert (
        population_claim_authorized(
            replace(evidence, human_approval=True, external_site_validation=True)
        )
        is False
    )

    with pytest.raises(ValueError, match="measured evidence"):
        replace(evidence, evidence_origin=EvidenceOrigin.MEASURED)


def test_split_contract_rejects_blank_lock_revision() -> None:
    split = manufactured_split()

    with pytest.raises(ValueError, match="lock revision"):
        LockedSplit(**{**split.__dict__, "lock_revision": ""})


def _eval(specs: tuple[tuple[str, str, float, float], ...]) -> ev.ValidationReport:
    obs0, sp0 = manufactured_observations(), manufactured_split()
    t0 = obs0[4]
    rows = tuple(
        replace(
            t0,
            record_id=f"r_{t}",
            participant_id=p,
            session_id=f"s_{t}",
            trial_id=f"t_{t}",
            predicted=x,
            observed=y,
        )
        for t, p, x, y in specs
    )
    asgn = sp0.assignments[:4] + tuple(SplitAssignment(r.record_id, "test") for r in rows)
    return evaluate_population_prediction(obs0[:4] + rows, replace(sp0, assignments=asgn), 2)


def _clusters(errs: tuple[float, ...]) -> ev.ValidationReport:
    return _eval(
        tuple((f"c{i}", f"p_{i}", 10.0 + 2 * i, 10.0 + 2 * i + e) for i, e in enumerate(errs, 1))
    )


def _out(rep: ev.ValidationReport, oid: str) -> ev.Outcome:
    return next(r for r in rep.outcomes if r.outcome_id == oid)


def test_evid01_evid02_counterfactual_cluster_ci_and_edge_cases() -> None:
    obs0, sp0 = manufactured_observations(), manufactured_split()
    out = _out
    for s, off, st, ct, bt in (
        (1.0, 0.0, "within-tolerance", "1.000", "0.000 (zero)"),
        (2.0, 10.0, "negative", "above", "25.000 (positive)"),
        (1.0, -5.0, "within-tolerance", "1.000", "-5.000 (negative)"),
    ):
        rep = evaluate_population_prediction(
            tuple(replace(r, observed=s * r.predicted + off) for r in obs0), sp0, 2
        )
        c, b = out(rep, "calibration-slope"), out(rep, "mean-bias")
        assert rep.calibration.slope == pytest.approx(s) and not rep.authorizes_population_claim
        assert (
            c.status == st
            and ct in c.finding.lower()
            and b.status == "unavailable"
            and bt in b.finding.lower()
        )
    stock = evaluate_population_prediction(obs0, sp0, 2)
    r = stock.observed_participant_mean_error_range
    assert not hasattr(stock, "participant_weighted_interval") and (
        r.lower,
        r.upper,
        r.participant_count,
    ) == (-5.0, 0.0, 2)
    assert "[-5.000, 0.000]" in out(stock, "mean-bias").finding
    rep4 = _clusters((-1.0, 100.0, 100.0, 100.0))
    assert (
        rep4.equal_participant_mean_error == pytest.approx(74.75)
        and rep4.participant_mean_bias_ci is None
    )
    assert out(rep4, "mean-bias").status == "unavailable"
    for errs, st, tok in (
        ((-1.0, 100.0, 100.0, 100.0, 100.0, 100.0), "negative", "positive"),
        ((-12.0, -10.0, -11.0, -9.0, -13.0, -11.0), "negative", "negative"),
        ((-2.0, -1.0, 0.0, 0.0, 1.0, 2.0), "null", "includes zero"),
    ):
        rep = _clusters(errs)
        b = out(rep, "mean-bias")
        assert rep.participant_mean_bias_ci is not None and not rep.authorizes_population_claim
        assert b.status == st and tok in b.finding.lower()
    uneven = _eval(
        (("5a", "p5", 10, 10), ("5b", "p5", 12, 12), ("5c", "p5", 14, 14), ("6a", "p6", 20, 16))
    )
    ur = uneven.observed_participant_mean_error_range
    assert uneven.mean_error == pytest.approx(
        -1.0
    ) and uneven.equal_participant_mean_error == pytest.approx(-2.0)
    assert ur.lower == pytest.approx(-4.0) and ur.upper == pytest.approx(0.0)
    for errs in ((0.0,) * 5, (5.0,) * 5, (0.1,) * 7):
        rep = _clusters(errs)
        b = out(rep, "mean-bias")
        assert rep.participant_mean_bias_ci is None and b.status == "unavailable"
        assert "degenerate" in b.finding and "minimum" not in b.finding
    nan = float("nan")
    assert ev._evaluate_calibration_outcome(ev.Calibration(nan, nan)).status == "unavailable"
    ci_nan = ev.ClusterConfidenceInterval(nan, nan, 0.95, 5, 4)
    assert (
        ev._evaluate_mean_bias_outcome(0.0, 0.0, ev.ObservedRange(0.0, 0.0, 5), ci_nan).status
        == "unavailable"
    )
    with pytest.raises(ValueError, match="non-finite"):
        _eval(tuple((f"ov{i}", f"po_{i}", -1e308 + i * 1e307, 1e308) for i in range(1, 6)))
    for preds, s, off in (
        ((0.1, 0.2, 0.3, 0.7, 1.1), 0.8, -2.7),
        ((10.0, 13.0, 17.0, 21.0, 29.0), 1.2, 100.0),
    ):
        rep_b = _eval(
            tuple((f"b{s}_{i}", f"pb_{i}", p, s * p + off) for i, p in enumerate(preds, 1))
        )
        assert out(rep_b, "calibration-slope").status == "within-tolerance"
