"""Generate the deterministic non-authorizing population-validation report."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from src.affine_control.population_generalization import evaluate_population_prediction
from src.affine_control.population_generalization_evidence import (
    CALIBRATION_SLOPE_MAX,
    CALIBRATION_SLOPE_MIN,
    CALIBRATION_SLOPE_TARGET,
    MEAN_BIAS_CONFIDENCE_LEVEL,
    MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE,
)
from src.affine_control.population_generalization_fixtures import (
    manufactured_observations,
    manufactured_split,
)

ROOT = Path(__file__).resolve().parents[1]
JSON_TARGET = ROOT / "data" / "population_generalization" / "validation_report.json"
MARKDOWN_TARGET = ROOT / "reports" / "population-generalization-validation.md"


def build_payload() -> dict[str, Any]:
    """Return the stable public projection of the manufactured result."""
    report = evaluate_population_prediction(
        manufactured_observations(), manufactured_split(), minimum_subgroup_size=2
    )
    ci = report.participant_mean_bias_ci
    return {
        "schema_version": "affinedrift.population-generalization-report/v1",
        "evidence_origin": "manufactured-synthetic",
        "split_id": manufactured_split().split_id,
        "locked_test_set": manufactured_split().locked_test_set,
        "mean_error": report.mean_error,
        "equal_participant_mean_error": report.equal_participant_mean_error,
        "mean_absolute_error": report.mean_absolute_error,
        "observed_participant_mean_error_range": asdict(
            report.observed_participant_mean_error_range
        ),
        "participant_mean_bias_ci": None if ci is None else asdict(ci),
        "decision_rules": {
            "calibration_slope_target": CALIBRATION_SLOPE_TARGET,
            "calibration_slope_tolerance_max": CALIBRATION_SLOPE_MAX,
            "calibration_slope_tolerance_min": CALIBRATION_SLOPE_MIN,
            "mean_bias_confidence_level": MEAN_BIAS_CONFIDENCE_LEVEL,
            "min_participant_clusters_for_mean_bias_ci": MIN_PARTICIPANT_CLUSTERS_FOR_INFERENCE,
        },
        "calibration": {
            "intercept": report.calibration.intercept,
            "slope": report.calibration.slope,
        },
        "subgroup_performance": [
            {
                "subgroup": row.subgroup,
                "sample_size": row.sample_size,
                "status": row.status,
                "mean_absolute_error": row.mean_absolute_error,
                "limitation": row.limitation,
            }
            for row in report.subgroup_performance
        ],
        "outcomes": [
            {"outcome_id": row.outcome_id, "status": row.status, "finding": row.finding}
            for row in report.outcomes
        ],
        "sensitivity_result": report.sensitivity_result,
        "external_validation_status": report.external_validation_status,
        "authorizes_population_claim": report.authorizes_population_claim,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    """Render a concise human-readable projection from the JSON payload."""
    calibration = payload["calibration"]
    obs_range = payload["observed_participant_mean_error_range"]
    ci = payload["participant_mean_bias_ci"]
    rules = payload["decision_rules"]
    ci_pct = int(round(rules["mean_bias_confidence_level"] * 100))
    ci_desc = (
        f"unavailable (requires at least {rules['min_participant_clusters_for_mean_bias_ci']} "
        "participant clusters)"
        if ci is None
        else f"{ci['lower']:.3f} to {ci['upper']:.3f} "
        f"(n={ci['participant_count']}, df={ci['degrees_of_freedom']})"
    )
    ci_line = f"- Cluster-level {ci_pct}% mean-bias confidence interval: {ci_desc}"
    outcomes = payload["outcomes"]
    headers = ("Outcome", "Status", "Finding")
    widths = tuple(
        max(len(headers[index]), *(len(str(row[key])) for row in outcomes))
        for index, key in enumerate(("outcome_id", "status", "finding"))
    )
    rows = [
        "# Population-Generalization Manufactured Validation Report",
        "",
        "> **DO NOT use as population authority.** This report contains only "
        "manufactured-synthetic records and validates software/report mechanics.",
        "",
        "## Locked Test Summary",
        "",
        f"- Row-weighted mean error: {payload['mean_error']:.3f} manufactured units",
        f"- Equal-participant mean error: {payload['equal_participant_mean_error']:.3f} "
        "manufactured units",
        f"- Mean absolute error: {payload['mean_absolute_error']:.3f} manufactured units",
        f"- Observed participant mean-error range (descriptive only, not an uncertainty interval; "
        f"n={obs_range['participant_count']} participants): "
        f"{obs_range['lower']:.3f} to {obs_range['upper']:.3f}",
        ci_line,
        f"- Calibration intercept/slope: {calibration['intercept']:.3f} / "
        f"{calibration['slope']:.3f} (declared slope tolerance band: "
        f"{rules['calibration_slope_tolerance_min']:.1f} to "
        f"{rules['calibration_slope_tolerance_max']:.1f})",
        f"- External validation: {payload['external_validation_status']}",
        f"- Authorizes population claim: {str(payload['authorizes_population_claim']).lower()}",
        "",
        "## Retained Outcomes",
        "",
        f"| {headers[0]:<{widths[0]}} | {headers[1]:<{widths[1]}} | {headers[2]:<{widths[2]}} |",
        f"| {'-' * widths[0]} | {'-' * widths[1]} | {'-' * widths[2]} |",
    ]
    rows.extend(
        f"| {row['outcome_id']:<{widths[0]}} | {row['status']:<{widths[1]}} | "
        f"{row['finding']:<{widths[2]}} |"
        for row in outcomes
    )
    rows.extend(
        (
            "",
            "The next gate is a separately approved, preregistered, privacy- and "
            "consent-governed participant study with locked participant/site test data.",
            "",
        )
    )
    return "\n".join(rows)


def generate(*, check: bool) -> None:
    """Write outputs or fail when committed projections are stale."""
    payload = build_payload()
    json_text = json.dumps(payload, indent=2, sort_keys=True) + "\n"
    markdown_text = render_markdown(payload)
    expected = ((JSON_TARGET, json_text), (MARKDOWN_TARGET, markdown_text))
    if check:
        stale = [path for path, text in expected if not path.exists() or path.read_text() != text]
        if stale:
            raise SystemExit("stale population report: " + ", ".join(str(path) for path in stale))
        return
    for path, text in expected:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    generate(check=args.check)


if __name__ == "__main__":
    main()
