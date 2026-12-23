# Refs #5550
"""Owner-approved 8-trial exploratory report for the vendored Option A fixture.

Dieter approved the 8-trial exploratory scope on 2026-12-20 (see #5550). This
module labels that scope exploratory, keeps the trial count visible in every
rendered artifact, and reports per-trial results from the committed comparison
bundle. It is not a confirmatory design: it adds no trials and does not touch
``MIN_IC_COUNT`` (the separate 10-to-20 IC-family floor in Slice 3).

Design by Contract: ``build_exploratory_report`` requires exactly
``EXPLORATORY_TRIAL_COUNT`` trials; any other bundle is rejected rather than
silently relabelled.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite

from src.affine_control.option_a_comparison import OptionAComparisonResult

EXPLORATORY_TRIAL_COUNT = 8
STUDY_LABEL = "exploratory (not confirmatory)"
_VALID_OUTCOMES = frozenset({"recovered", "unrecoverable"})


@dataclass(frozen=True)
class ExploratoryTrialRow:
    """One fixture trial in the exploratory report, in vendored order."""

    index: int
    outcome: str
    baseline_flag_time_s: float | None
    correction_authority_flag_time_s: float | None
    failure_time_s: float | None
    lead_time_baseline_s: float | None
    lead_time_correction_authority_s: float | None
    control_effort: float
    indeterminate_steps: int


@dataclass(frozen=True)
class ExploratoryReport:
    """Per-trial exploratory summary of the eight-trial Option A fixture."""

    study_label: str
    trial_count: int
    payload_sha256: str
    trials: tuple[ExploratoryTrialRow, ...]
    detection_rates: dict[str, float]
    median_lead_time_baseline_s: float | None
    median_lead_time_correction_authority_s: float | None
    median_lead_time_advantage_s: float | None
    rad_metre_outcome_disagreement_rate: float
    total_indeterminate_steps: int


def _require(condition: bool, message: str) -> None:
    """Raise ``ValueError`` unless ``condition`` holds (contract precondition)."""
    if not condition:
        raise ValueError(message)


def _require_finite(value: float | None, field: str, index: int) -> None:
    """Require a present numeric field to be finite; ``None`` means no event."""
    _require(
        value is None or isfinite(value),
        f"trials[{index}].{field} must be finite or None, got {value!r}",
    )


def build_exploratory_report(result: OptionAComparisonResult) -> ExploratoryReport:
    """Build the exploratory report from a comparison bundle.

    Preconditions: the bundle holds exactly ``EXPLORATORY_TRIAL_COUNT`` trials,
    every outcome is ``recovered`` or ``unrecoverable``, and every present
    numeric field is finite. Violations raise ``ValueError``.
    """
    _require(
        len(result.trials) == EXPLORATORY_TRIAL_COUNT,
        f"exploratory report requires exactly {EXPLORATORY_TRIAL_COUNT} trials, "
        f"got {len(result.trials)}",
    )
    rows: list[ExploratoryTrialRow] = []
    for index, trial in enumerate(result.trials):
        _require(
            trial.outcome in _VALID_OUTCOMES,
            f"trials[{index}].outcome must be one of {sorted(_VALID_OUTCOMES)}, "
            f"got {trial.outcome!r}",
        )
        for field in (
            "baseline_flag_time_s",
            "correction_authority_flag_time_s",
            "failure_time_s",
            "lead_time_baseline_s",
            "lead_time_correction_authority_s",
        ):
            _require_finite(getattr(trial, field), field, index)
        _require_finite(trial.control_effort, "control_effort", index)
        rows.append(
            ExploratoryTrialRow(
                index=index,
                outcome=trial.outcome,
                baseline_flag_time_s=trial.baseline_flag_time_s,
                correction_authority_flag_time_s=trial.correction_authority_flag_time_s,
                failure_time_s=trial.failure_time_s,
                lead_time_baseline_s=trial.lead_time_baseline_s,
                lead_time_correction_authority_s=trial.lead_time_correction_authority_s,
                control_effort=trial.control_effort,
                indeterminate_steps=trial.indeterminate_steps,
            )
        )
    return ExploratoryReport(
        study_label=STUDY_LABEL,
        trial_count=len(rows),
        payload_sha256=result.payload_sha256,
        trials=tuple(rows),
        detection_rates=dict(result.detection_rates),
        median_lead_time_baseline_s=result.median_lead_time_baseline_s,
        median_lead_time_correction_authority_s=result.median_lead_time_correction_authority_s,
        median_lead_time_advantage_s=result.median_lead_time_advantage_s,
        rad_metre_outcome_disagreement_rate=result.rad_metre_outcome_disagreement_rate,
        total_indeterminate_steps=result.total_indeterminate_steps,
    )


def _fmt(value: float | None) -> str:
    """Format an optional seconds value, using an em dash for no event."""
    return "—" if value is None else f"{value:.3f}"


def render_exploratory_markdown(report: ExploratoryReport) -> str:
    """Render the report with the trial count and exploratory label visible."""
    _require(
        report.trial_count == EXPLORATORY_TRIAL_COUNT == len(report.trials),
        f"rendered report must show exactly {EXPLORATORY_TRIAL_COUNT} trials, "
        f"got trial_count={report.trial_count}, rows={len(report.trials)}",
    )
    rates = report.detection_rates
    lines = [
        "# Option A Eight-Trial Exploratory Report — 2026-12-22",
        "",
        "Simulation only. One MuJoCo swing-and-recovery fixture, rad-space state. "
        "No participant data and no population claim; Assessment Board sign-off "
        "remains required before any public correction-authority claim.",
        "",
        f"- Study type: {report.study_label}",
        f"- Trial count: n = {report.trial_count}",
        f"- Fixture payload SHA-256: `{report.payload_sha256}`",
        f"- True-positive rate: {rates['true_positive_rate']:.3f}",
        f"- False-positive rate: {rates['false_positive_rate']:.3f}",
        f"- Rad/metre outcome disagreement rate: "
        f"{report.rad_metre_outcome_disagreement_rate:.3f}",
        f"- Median lead-time advantage (correction authority minus baseline): "
        f"{_fmt(report.median_lead_time_advantage_s)} s",
        f"- Total indeterminate steps: {report.total_indeterminate_steps}",
        "",
        "## Per-Trial Results",
        "",
        "| Trial | Outcome | Baseline Flag (s) | Correction-Authority Flag (s) | "
        "Failure (s) | Baseline Lead (s) | Correction-Authority Lead (s) | "
        "Control Effort | Indeterminate Steps |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in report.trials:
        lines.append(
            f"| {row.index} | {row.outcome} | {_fmt(row.baseline_flag_time_s)} | "
            f"{_fmt(row.correction_authority_flag_time_s)} | {_fmt(row.failure_time_s)} | "
            f"{_fmt(row.lead_time_baseline_s)} | "
            f"{_fmt(row.lead_time_correction_authority_s)} | "
            f"{row.control_effort:.3f} | {row.indeterminate_steps} |"
        )
    lines += [
        "",
        "## Scope",
        "",
        "Exploratory only: this report records the eight vendored fixture trials "
        "as-is. It is not a confirmatory design, adds no trials, and does not "
        "change the separate 10-to-20 IC-family floor (`MIN_IC_COUNT = 10`).",
        "Evidence: `data/humanoid_robotics/option_a/comparison_result_v1.json`, "
        "`src/affine_control/option_a_comparison.py`, "
        "`src/option_a/eight_trial_exploratory_report.py`.",
        "",
    ]
    return "\n".join(lines)
